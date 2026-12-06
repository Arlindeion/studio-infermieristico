"""Nexi test checkout for isolated or explicitly enabled staging courses."""

from datetime import datetime, timedelta
import json
import secrets
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, current_app, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from nexi_gateway import (
    NexiError, NexiSandboxClient, ORDER_PATTERN, safe_checkout_url, token_digest, valid_public_origin,
)
from patient_service import AmbiguousPatientMatchError
from payment_sandbox import (
    FAILURE_RESULTS, TOKEN_PATTERN, sandbox_enabled, sandbox_ready, utc_now,
    verified_order_operations,
)


COURSE_PRICES = {'Singolo 34 euro': 3400, 'Coppia 60 euro': 6000}


def staging_course_sandbox_enabled():
    config = current_app.config
    return bool(
        config.get('APP_ENV') == 'staging'
        and config.get('NEXI_COURSE_SANDBOX_ENABLED')
        and config.get('NEXI_COURSE_SANDBOX_API_KEY')
        and config.get('STAGING_AUTH_USERNAME') and config.get('STAGING_AUTH_PASSWORD')
        and valid_public_origin(config.get('PUBLIC_BASE_URL'))
    )


def course_sandbox_enabled():
    return sandbox_enabled() or staging_course_sandbox_enabled()


def course_sandbox_ready():
    return sandbox_ready() or staging_course_sandbox_enabled()


def deposit_quote(participation):
    total = COURSE_PRICES[participation]
    return {'total_cents': total, 'deposit_cents': total // 2, 'balance_cents': total // 2}


def expected_payment_amount(registration):
    # Historical full-price attempts keep their original consent and workflow.
    deposit = registration.extra_dict().get('nexi_deposit')
    if deposit is None:
        return COURSE_PRICES.get(registration.partecipazione)
    if deposit != deposit_quote(registration.partecipazione):
        return None
    return deposit['deposit_cents']


def purchase_digest(registration):
    course = registration.corso
    extra = registration.extra_dict()
    snapshot = {
        'course_id': registration.corso_id,
        'date': course.data if course else None,
        'time': course.ora if course else None,
        'location': course.luogo if course else None,
        'participation': registration.partecipazione,
        'seats': registration.posti,
        'requested_seats': registration.posti_richiesti,
        'terms': extra.get('condizioni_corso_versione'),
        'accepted_at': extra.get('condizioni_corso_accettate_il'),
    }
    if extra.get('condizioni_corso_documento'):
        snapshot['terms_document'] = extra['condizioni_corso_documento']
    if extra.get('nexi_deposit') is not None:
        snapshot.update({
            'deposit': extra['nexi_deposit'],
            'name': registration.nome, 'tax_code': registration.codice_fiscale,
            'email': registration.email,
            'second_name': extra.get('nome_secondo_partecipante'),
            'deposit_accepted_at': extra.get('acconto_condizioni_accettate_il'),
        })
        if extra.get('course_conditions_acceptance'):
            snapshot['acceptance_method'] = extra['course_conditions_acceptance']
    return token_digest(json.dumps(snapshot, sort_keys=True))


def registration_eligible(registration):
    if registration is None:
        return False
    course = registration.corso
    expected_seats = 2 if registration.partecipazione == 'Coppia 60 euro' else 1
    return bool(
        registration.corso_tipo == 'disostruzione-pediatrica'
        and registration.partecipazione in COURSE_PRICES
        and registration.tipo_richiesta == 'richiesta_iscrizione'
        and registration.stato in {'Nuova', 'Confermato'}
        and registration.archiviata_il is None and registration.dati_anonimizzati_il is None
        and registration.posti == registration.posti_richiesti == expected_seats
        and registration.extra_dict().get('condizioni_corso_versione')
        and registration.extra_dict().get('condizioni_corso_accettate_il')
        and course and course.tipo == 'disostruzione-pediatrica'
        and course.stato in {'Aperto', 'Completo'} and course.archiviato_il is None
        and course.data >= datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    )


def register_course_payment_sandbox(app, db, registration_model, payment_model, validate_csrf,
                                    record_event, limit, prepare_confirmation, send_confirmation):
    blueprint = Blueprint('nexi_course_sandbox', __name__, url_prefix='/payments/nexi/sandbox/courses')

    def client():
        key_name = ('NEXI_COURSE_SANDBOX_API_KEY' if staging_course_sandbox_enabled()
                    else 'NEXI_SANDBOX_API_KEY')
        return NexiSandboxClient(current_app.config.get(key_name))

    def record_error(payment, message):
        record_event('nexi_course_sandbox', 'errore', message, 'IscrizioneCorso',
                     payment.registration_id, {'order_id': payment.order_id})

    def result_location(payment):
        return url_for('nexi_course_sandbox.result', access_token=payment.access_token)

    def start_checkout(registration):
        if not course_sandbox_ready():
            abort(404)
        existing = payment_model.query.filter(
            payment_model.registration_id == registration.id,
            db.or_(payment_model.active_registration_id == registration.id,
                   payment_model.status == 'confirmed'),
        ).order_by(payment_model.id.desc()).first()
        if existing:
            return redirect(result_location(existing), code=303)
        if not registration_eligible(registration):
            abort(409)
        payment = payment_model(
            registration_id=registration.id, active_registration_id=registration.id,
            order_id='NX' + secrets.token_hex(8), access_token=secrets.token_urlsafe(48),
            amount_cents=expected_payment_amount(registration), currency='EUR',
            participation=registration.partecipazione, purchase_digest=purchase_digest(registration),
            status='creating', expires_at=utc_now() + timedelta(minutes=15),
        )
        db.session.add(payment)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            existing = payment_model.query.filter_by(active_registration_id=registration.id).first()
            if not existing:
                abort(409)
            return redirect(result_location(existing), code=303)
        try:
            payment.checkout_url, payment.security_token_hash = client().create_checkout(
                payment.order_id, payment.amount_cents, current_app.config['PUBLIC_BASE_URL'],
                payment.access_token, checkout_kind='course',
            )
            payment.status = 'pending'
        except NexiError as error:
            payment.status = 'uncertain' if error.uncertain else 'initialization_failed'
            if not error.uncertain:
                payment.active_registration_id = None
            db.session.commit()
            record_error(payment, 'Avvio Nexi non riuscito: iscrizione di prova conservata.')
            return redirect(result_location(payment), code=303)
        db.session.commit()
        return redirect(payment.checkout_url, code=303)

    def reconcile(payment):
        if payment.status in {'confirmed', 'review'}:
            return
        operations = verified_order_operations(payment, client().get_order(payment.order_id))
        successful = [op for op in operations if op.get('operationResult') == 'EXECUTED']
        # Claim the attempt after the gateway read. A late response must observe
        # terminal outcomes already committed by another callback or return.
        claimed = payment_model.query.filter(
            payment_model.id == payment.id,
            payment_model.status.notin_(['confirmed', 'review']),
        ).update({payment_model.verified_at: utc_now()}, synchronize_session=False)
        if not claimed:
            db.session.rollback()
            return
        db.session.refresh(payment)
        if successful:
            registration = registration_model.query.filter_by(id=payment.registration_id).with_for_update().first()
            other = payment_model.query.filter(
                payment_model.registration_id == payment.registration_id,
                payment_model.id != payment.id,
                db.or_(payment_model.active_registration_id == payment.registration_id,
                       payment_model.status == 'confirmed'),
            ).first()
            if (
                len(successful) != 1 or other or not registration_eligible(registration)
                or purchase_digest(registration) != payment.purchase_digest
                or expected_payment_amount(registration) != payment.amount_cents
            ):
                payment.status = 'review'
                db.session.commit()
                record_error(payment, 'Pagamento di prova ricevuto; iscrizione o corso da verificare manualmente.')
                return
            confirmation_context = None
            if registration.extra_dict().get('nexi_deposit'):
                try:
                    with db.session.begin_nested():
                        confirmation_context = prepare_confirmation(registration, payment)
                except AmbiguousPatientMatchError:
                    payment.status = 'review'
                    db.session.commit()
                    record_error(payment, 'Acconto verificato; anagrafica da controllare prima della conferma.')
                    return
            payment.status = 'confirmed'
            payment.active_registration_id = None
            payment.operation_id = successful[0]['operationId']
            db.session.commit()
            record_event('nexi_course_sandbox', 'successo', 'Pagamento corso di prova verificato.',
                         'IscrizioneCorso', registration.id, {'order_id': payment.order_id})
            if confirmation_context is not None:
                try:
                    send_confirmation(registration, payment, confirmation_context)
                except Exception:
                    db.session.rollback()
                    record_error(payment, 'Iscrizione confermata; email o registrazione secondaria non riuscita.')
            return
        if payment.status == 'failed':
            db.session.commit()
            return
        if any(op.get('operationResult') == 'AUTHORIZED' for op in operations):
            payment.status = 'authorized'
        elif operations and all(op.get('operationResult') in FAILURE_RESULTS for op in operations):
            payment.status = 'failed'
            payment.active_registration_id = None
        elif not operations and payment.expires_at + timedelta(minutes=5) < utc_now():
            payment.status = 'review'
        db.session.commit()

    @blueprint.before_request
    def require_test_mode():
        if not course_sandbox_enabled():
            abort(404)

    @blueprint.after_request
    def private_response(response):
        response.headers['Cache-Control'] = 'no-store, private, max-age=0'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @blueprint.route('/result/<access_token>')
    def result(access_token):
        if not TOKEN_PATTERN.fullmatch(access_token):
            abort(404)
        payment = payment_model.query.filter_by(access_token=access_token).first_or_404()
        unavailable = False
        if payment.status != 'initialization_failed':
            try:
                reconcile(payment)
            except NexiError:
                unavailable = True
                record_error(payment, 'Verifica del pagamento corso Nexi temporaneamente non disponibile.')
        registration = db.session.get(registration_model, payment.registration_id)
        return render_template(
            'nexi_course_sandbox_result.html', payment=payment, registration=registration,
            deposit=registration.extra_dict().get('nexi_deposit'),
            delivery_status=registration.extra_dict().get('nexi_payment', {}).get('email_status'),
            mail_suppressed=current_app.config.get('MAIL_SUPPRESS_SEND', True),
            verification_unavailable=unavailable,
            retry_available=payment.status in {'failed', 'initialization_failed'} and registration_eligible(registration),
            checkout_available=payment.status == 'pending' and payment.expires_at > utc_now()
            and safe_checkout_url(payment.checkout_url),
        )

    @blueprint.route('/result/<access_token>/retry', methods=['POST'])
    @limit('5 per minute', methods=['POST'])
    def retry(access_token):
        if not validate_csrf():
            abort(400)
        if not TOKEN_PATTERN.fullmatch(access_token):
            abort(404)
        payment = payment_model.query.filter_by(access_token=access_token).first_or_404()
        if payment.status not in {'failed', 'initialization_failed'}:
            return redirect(result_location(payment), code=303)
        return start_checkout(db.session.get(registration_model, payment.registration_id))

    @blueprint.route('/notification', methods=['POST'])
    def notification():
        request.max_content_length = 32768
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get('operation'), dict):
            abort(400)
        order_id, supplied = body['operation'].get('orderId'), body.get('securityToken')
        if (
            not isinstance(order_id, str) or not ORDER_PATTERN.fullmatch(order_id)
            or not isinstance(supplied, str) or not 16 <= len(supplied) <= 512
        ):
            abort(400)
        payment = payment_model.query.filter_by(order_id=order_id).first()
        if not payment or not payment.security_token_hash or not secrets.compare_digest(
            token_digest(supplied), payment.security_token_hash,
        ):
            abort(403)
        try:
            reconcile(payment)
        except NexiError:
            record_error(payment, 'Notifica corso ricevuta: verifica indipendente Nexi non disponibile.')
            abort(503)
        return '', 200

    app.register_blueprint(blueprint)
    return {'ready': course_sandbox_ready, 'start_checkout': start_checkout}
