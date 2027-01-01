"""Shared hosted checkout for paid sleep offers, courses and workshops."""
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import json
import secrets
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, current_app, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from course_catalog import CAPACITY, catalog_quote, edition_key
from nexi_gateway import NexiClient, NexiError, ORDER_PATTERN, safe_checkout_url, token_digest, valid_public_origin
from payment_sandbox import FAILURE_RESULTS, TOKEN_PATTERN, utc_now, verified_order_operations
from patient_service import AmbiguousPatientMatchError


def nexi_only_mode():
    c = current_app.config
    return bool(c.get('NEXI_ONLY') and c.get('PUBLIC_SITE_MODE') == 'full'
                and c.get('APP_ENV') not in {'payment_sandbox', 'paypal_sandbox'}
                and not c.get('NEXI_COURSE_SANDBOX_ENABLED'))


def checkout_ready():
    c = current_app.config
    environment = c.get('NEXI_ENVIRONMENT')
    return bool(c.get('NEXI_ENABLED') and c.get('NEXI_API_KEY')
                and c.get('APP_ENV') in {'testing', 'development', 'staging', 'production'}
                and (c.get('APP_ENV') != 'staging' or (c.get('STAGING_AUTH_USERNAME') and c.get('STAGING_AUTH_PASSWORD')))
                and c.get('PUBLIC_SITE_MODE') == 'full'
                and valid_public_origin(c.get('PUBLIC_BASE_URL'))
                and environment in {'sandbox', 'production'}
                and (environment != 'production' or c.get('APP_ENV') == 'production'))


def quote_for_edition(edition, participation=None, people=None, *, children=1):
    kind = edition_key(edition)
    if kind in CAPACITY:
        if people is None:
            people = 2 if (participation or '').strip().casefold().startswith('coppia') else 1
        return catalog_quote(kind, people, children=children)
    total = edition.payment_price_cents
    percent = edition.payment_due_percent
    if type(total) is not int or total <= 0 or type(percent) is not int or not 1 <= percent <= 100:
        return None
    due = (total * percent + 50) // 100
    return {'total_cents': total, 'due_cents': due, 'balance_cents': total - due,
            'due_percent': percent}


def read_edition_pricing(form):
    value = form.get('payment_price', '').strip().replace(',', '.')
    percent = form.get('payment_due_percent', '').strip()
    if not value and not percent:
        return None, None
    try:
        amount = Decimal(value)
        if (not amount.is_finite() or not 0 < amount <= 100000
                or amount * 100 != int(amount * 100) or percent not in {'50', '100'}):
            raise ValueError()
        return int(amount * 100), int(percent)
    except (InvalidOperation, ValueError, OverflowError):
        raise ValueError('Indica una quota positiva con al massimo due decimali e scegli 50% o intera quota, oppure lascia entrambi vuoti.') from None


def purchase_snapshot(subject, kind):
    if kind == 'sleep':
        values = [subject.id, subject.proposta_token, subject.proposta_revocata_il,
                  subject.formula_scelta, subject.prezzo_centesimi, subject.metodo_pagamento,
                  subject.condizioni_versione, subject.condizioni_accettate_il,
                  subject.avvio_anticipato, subject.billing_details]
    else:
        extra = subject.extra_dict()
        edition = subject.percorso_accompagnamento or subject.corso
        values = [subject.id, subject.corso_id, subject.percorso_accompagnamento_id,
                  subject.nome, subject.codice_fiscale, subject.email, subject.partecipazione,
                  subject.posti, subject.posti_richiesti, subject.billing_details,
                  extra.get('condizioni_corso_versione'), extra.get('condizioni_corso_accettate_il'),
                  extra.get('nexi_quote'), extra.get('nome_secondo_partecipante'),
                  getattr(edition, 'data', None), getattr(edition, 'ora', None),
                  getattr(edition, 'luogo', None)]
        if extra.get('offer_quote'):
            values.extend([extra.get('adult_count'), extra.get('guests'), extra.get('second_email')])
        if extra.get('condizioni_corso_documento'):
            values.append(extra['condizioni_corso_documento'])
        if extra.get('weaning_family'):
            values.extend([extra['weaning_family'], extra.get('weaning')])
    return token_digest(json.dumps(values, default=str, sort_keys=True))


def register_nexi_checkout(app, db, call_model, registration_model, payment_model,
                           valid_proposal, validate_csrf, record_event, limit,
                           prepare_registration, send_registration, send_questionnaire):
    bp = Blueprint('nexi_checkout', __name__, url_prefix='/payments/nexi')

    def client():
        return NexiClient(current_app.config['NEXI_API_KEY'], current_app.config['NEXI_ENVIRONMENT'])

    def result_location(payment):
        return url_for('nexi_checkout.result', access_token=payment.access_token)

    def active(subject, kind):
        key = f'{kind}:{subject.id}'
        return payment_model.query.filter_by(active_purchase_key=key).first()

    def source(payment, lock=False):
        model = call_model if payment.kind == 'sleep' else registration_model
        query = model.query.filter_by(id=payment.sleep_call_id if payment.kind == 'sleep' else payment.registration_id)
        return (query.populate_existing().with_for_update() if lock else query).first()

    def eligible(subject, kind):
        if not subject or not subject.billing_details:
            return False
        if kind == 'sleep':
            return (valid_proposal(subject) and subject.metodo_pagamento == 'nexi'
                    and not subject.pagamento_confermato_il and subject.prezzo_centesimi > 0)
        edition = subject.percorso_accompagnamento or subject.corso
        extra = subject.extra_dict()
        return bool(edition and edition.stato in {'Aperto', 'Completo'}
                    and (not subject.corso or subject.corso.data >= datetime.now(ZoneInfo('Europe/Rome')).date().isoformat())
                    and not getattr(edition, 'archiviato_il', None)
                    and subject.stato == 'Nuova' and subject.posti > 0
                    and not subject.archiviata_il and not subject.dati_anonimizzati_il
                    and extra.get('condizioni_corso_versione') and extra.get('condizioni_corso_accettate_il')
                    and extra.get('nexi_quote') and extra.get('nexi_payment', {}).get('status') != 'paid')

    def start(subject, kind):
        if not checkout_ready():
            abort(503)
        existing = active(subject, kind)
        if existing:
            return redirect(result_location(existing), code=303)
        if not eligible(subject, kind):
            abort(409)
        if kind == 'course':
            previous = payment_model.query.filter_by(registration_id=subject.id, status='confirmed').first()
            if previous:
                return redirect(result_location(previous), code=303)
        amount = subject.prezzo_centesimi if kind == 'sleep' else subject.extra_dict()['nexi_quote']['due_cents']
        payment = payment_model(
            kind=kind, environment=app.config['NEXI_ENVIRONMENT'],
            sleep_call_id=subject.id if kind == 'sleep' else None,
            registration_id=subject.id if kind == 'course' else None,
            active_purchase_key=f'{kind}:{subject.id}',
            order_id='NX' + secrets.token_hex(8), access_token=secrets.token_urlsafe(48),
            amount_cents=amount, currency='EUR', purchase_digest=purchase_snapshot(subject, kind),
            status='creating', expires_at=utc_now() + timedelta(minutes=15))
        db.session.add(payment)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            existing = active(subject, kind)
            if not existing:
                abort(409)
            return redirect(result_location(existing), code=303)
        try:
            payment.checkout_url, payment.security_token_hash = client().create_checkout(
                payment.order_id, amount, app.config['PUBLIC_BASE_URL'], payment.access_token,
                route_prefix='/payments/nexi')
            payment.status = 'pending'
        except NexiError as error:
            payment.status = 'uncertain' if error.uncertain else 'initialization_failed'
            if not error.uncertain:
                payment.active_purchase_key = None
        db.session.commit()
        if payment.status != 'pending':
            error_event(payment, 'Avvio Nexi non riuscito; richiesta e tentativo conservati.')
        return redirect(payment.checkout_url if payment.status == 'pending' else result_location(payment), code=303)

    def error_event(payment, message):
        record_event('nexi', 'errore', message,
                     'CallSonno' if payment.kind == 'sleep' else 'IscrizioneCorso',
                     payment.sleep_call_id or payment.registration_id, {'order_id': payment.order_id})

    def reconcile(payment):
        if payment.status in {'confirmed', 'review', 'initialization_failed'}:
            return
        operations = verified_order_operations(payment, client().get_order(payment.order_id))
        claimed = payment_model.query.filter(payment_model.id == payment.id,
            payment_model.status.notin_(['confirmed', 'review'])).update(
                {payment_model.verified_at: utc_now()}, synchronize_session=False)
        if not claimed:
            db.session.rollback()
            return
        db.session.refresh(payment)
        successful = [op for op in operations if op.get('operationResult') == 'EXECUTED']
        if successful:
            subject = source(payment, lock=True)
            other = payment_model.query.filter(payment_model.id != payment.id,
                payment_model.active_purchase_key == f'{payment.kind}:{payment.sleep_call_id or payment.registration_id}').first()
            if other or len(successful) != 1 or not eligible(subject, payment.kind) or purchase_snapshot(subject, payment.kind) != payment.purchase_digest:
                payment.status = 'review'
                db.session.commit()
                error_event(payment, 'Pagamento ricevuto; pratica da verificare prima della conferma.')
                return
            context = None
            if payment.kind == 'course':
                try:
                    with db.session.begin_nested():
                        context = prepare_registration(subject, payment)
                except AmbiguousPatientMatchError:
                    payment.status = 'review'
                    db.session.commit()
                    error_event(payment, 'Pagamento verificato; anagrafica da controllare.')
                    return
            else:
                subject.stato_pagamento = 'Confermato'
                subject.riferimento_pagamento = payment.order_id
                subject.pagamento_confermato_il = utc_now()
                subject.token_questionario = subject.token_questionario or secrets.token_urlsafe(48)
                subject.questionario_inviato_il = utc_now()
            payment.status, payment.active_purchase_key = 'confirmed', None
            payment.operation_id = successful[0]['operationId']
            db.session.commit()
            try:
                sent = send_registration(subject, payment, context) if payment.kind == 'course' else send_questionnaire(subject)
                if sent is False:
                    error_event(payment, 'Pagamento salvato; invio della conferma da verificare.')
            except Exception:
                db.session.rollback()
                error_event(payment, 'Pagamento salvato; invio della conferma da verificare.')
            return
        if payment.status == 'failed':
            db.session.commit()
            return
        if any(op.get('operationResult') == 'AUTHORIZED' for op in operations):
            payment.status = 'authorized'
        elif operations and all(op.get('operationResult') in FAILURE_RESULTS for op in operations):
            payment.status, payment.active_purchase_key = 'failed', None
        elif not operations and payment.expires_at + timedelta(minutes=5) < utc_now():
            payment.status = 'review'
        db.session.commit()

    @bp.before_request
    def require_configuration():
        if not checkout_ready():
            abort(404)

    @bp.after_request
    def private_response(response):
        response.headers.update({'Cache-Control': 'no-store, private', 'X-Robots-Tag': 'noindex, nofollow, noarchive',
                                 'Referrer-Policy': 'no-referrer'})
        return response

    def load(access_token):
        if not TOKEN_PATTERN.fullmatch(access_token):
            abort(404)
        return payment_model.query.filter(payment_model.kind != 'probe').filter_by(access_token=access_token,
                                            environment=app.config['NEXI_ENVIRONMENT']).first_or_404()

    @bp.get('/result/<access_token>')
    @limit('30 per minute')
    def result(access_token):
        payment = load(access_token)
        unavailable = False
        try:
            reconcile(payment)
        except NexiError:
            unavailable = True
            error_event(payment, 'Verifica indipendente Nexi temporaneamente non disponibile.')
        subject = source(payment)
        return render_template('nexi_result.html', payment=payment, subject=subject,
            quote=subject.extra_dict().get('nexi_quote') if payment.kind == 'course' else None,
            verification_unavailable=unavailable,
            checkout_available=payment.status == 'pending' and payment.expires_at > utc_now()
                and safe_checkout_url(payment.checkout_url, payment.environment),
            retry_available=payment.status in {'failed', 'initialization_failed'} and eligible(subject, payment.kind))

    @bp.post('/result/<access_token>/retry')
    @limit('5 per minute')
    def retry(access_token):
        if not validate_csrf():
            abort(400)
        payment = load(access_token)
        if payment.status not in {'failed', 'initialization_failed'}:
            return redirect(result_location(payment), code=303)
        return start(source(payment), payment.kind)

    @bp.post('/notification')
    @limit('120 per minute')
    def notification():
        request.max_content_length = 32768
        body = request.get_json(silent=True)
        operation = body.get('operation') if isinstance(body, dict) else None
        order_id = operation.get('orderId') if isinstance(operation, dict) else None
        supplied = body.get('securityToken') if isinstance(body, dict) else None
        if (not isinstance(order_id, str) or not ORDER_PATTERN.fullmatch(order_id)
                or not isinstance(supplied, str) or not 16 <= len(supplied) <= 512):
            abort(400)
        payment = payment_model.query.filter(payment_model.kind != 'probe').filter_by(order_id=order_id,
                                               environment=app.config['NEXI_ENVIRONMENT']).first()
        if not payment or not payment.security_token_hash or not secrets.compare_digest(token_digest(supplied), payment.security_token_hash):
            abort(403)
        try:
            reconcile(payment)
        except NexiError:
            error_event(payment, 'Notifica Nexi ricevuta; verifica indipendente non disponibile.')
            abort(503)
        return '', 200

    app.register_blueprint(bp)
    return {'start': start, 'active': active, 'result_location': result_location}
