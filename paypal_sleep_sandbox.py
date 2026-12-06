"""Disposable Pay Later experiment; attempts and invoice details exist only in RAM."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import secrets
from threading import RLock

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session, url_for

from nexi_gateway import token_digest
from paypal_sandbox_gateway import ORDER_ID, PayPalError, PayPalSandboxClient, amount_in_cents


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def sandbox_enabled():
    c = current_app.config
    return bool(
        c.get('PAYPAL_SANDBOX_ENABLED') and c.get('PAYPAL_SANDBOX_ISOLATED')
        and c.get('APP_ENV') in {'paypal_sandbox', 'testing'}
        and c.get('PUBLIC_SITE_MODE') == 'full'
        and c.get('SQLALCHEMY_DATABASE_URI') == 'sqlite:///:memory:'
        and str(current_app.extensions['sqlalchemy'].engine.url) == 'sqlite:///:memory:'
        and c.get('MAIL_SUPPRESS_SEND') and not c.get('GOOGLE_CALENDAR_ID')
        and not c.get('GOOGLE_SERVICE_ACCOUNT_FILE')
        and not c.get('NEXI_SANDBOX_ENABLED') and not c.get('NEXI_COURSE_SANDBOX_ENABLED')
    )


def sandbox_ready():
    return bool(sandbox_enabled() and current_app.config.get('PAYPAL_SANDBOX_CLIENT_ID')
                and current_app.config.get('PAYPAL_SANDBOX_CLIENT_SECRET'))


@dataclass
class Attempt:
    call_id: int
    amount_cents: int
    formula: str
    terms_version: str
    accepted_at: datetime
    proposal_digest: str
    early_start: bool
    billing_details: dict
    access_token: str = field(default_factory=lambda: secrets.token_urlsafe(48))
    reference: str = field(default_factory=lambda: 'SL' + secrets.token_hex(14))
    order_id: str | None = None
    merchant_id: str | None = None
    status: str = 'prepared'
    capture_id: str | None = None
    evidence: dict = field(default_factory=dict)


def verify_order(attempt, order, *, completed=False):
    """Check the order snapshot, not the funding-source label supplied by a browser."""
    units = order.get('purchase_units')
    if (order.get('id') != attempt.order_id or order.get('intent') != 'CAPTURE'
            or not isinstance(units, list) or len(units) != 1):
        raise PayPalError()
    unit = units[0]
    if not isinstance(unit, dict) or not isinstance(unit.get('amount'), dict) or not isinstance(unit.get('payee'), dict):
        raise PayPalError()
    amount = unit.get('amount', {})
    merchant = unit.get('payee', {}).get('merchant_id')
    if (unit.get('reference_id') != attempt.reference or unit.get('custom_id') != attempt.reference
            or amount.get('currency_code') != 'EUR'
            or amount_in_cents(amount.get('value')) != attempt.amount_cents
            or not isinstance(merchant, str) or not merchant
            or (attempt.merchant_id and attempt.merchant_id != merchant)):
        raise PayPalError()
    if completed:
        payments = unit.get('payments')
        captures = payments.get('captures') if isinstance(payments, dict) else None
        if order.get('status') != 'COMPLETED' or not isinstance(captures, list) or len(captures) != 1:
            raise PayPalError()
        capture = captures[0]
        if not isinstance(capture, dict) or not isinstance(capture.get('amount'), dict):
            raise PayPalError()
        value = capture.get('amount', {})
        if (capture.get('status') != 'COMPLETED' or not capture.get('id')
                or value.get('currency_code') != 'EUR'
                or amount_in_cents(value.get('value')) != attempt.amount_cents):
            raise PayPalError()
        return capture['id']
    return merchant


def register_paypal_sleep_sandbox(app, db, call_model, valid_proposal, send_questionnaire, record_event, talisman, limit):
    bp = Blueprint('paypal_sleep_sandbox', __name__, url_prefix='/payments/paypal/sandbox')
    attempts = {}
    lock = RLock()

    def latest(call_id):
        if not sandbox_enabled():
            return None
        return next((p for p in reversed(list(attempts.values())) if p.call_id == call_id), None)

    def client():
        c = current_app.config
        return PayPalSandboxClient(c.get('PAYPAL_SANDBOX_CLIENT_ID'), c.get('PAYPAL_SANDBOX_CLIENT_SECRET'))

    def result_location(payment):
        return url_for('paypal_sleep_sandbox.checkout', access_token=payment.access_token)

    def prepare(call, billing):
        if not sandbox_ready():
            abort(404)
        with lock:
            payment = latest(call.id)
            if payment is None:
                payment = Attempt(call.id, call.prezzo_centesimi, call.formula_scelta,
                                  call.condizioni_versione, call.condizioni_accettate_il,
                                  token_digest(call.proposta_token), call.avvio_anticipato, billing)
                attempts[payment.access_token] = payment
        return redirect(result_location(payment), code=303)

    def load(access_token):
        payment = attempts.get(access_token)
        if payment is None:
            abort(404)
        return payment, db.get_or_404(call_model, payment.call_id)

    def unchanged(payment, call):
        return bool(
            call.proposta_token and token_digest(call.proposta_token) == payment.proposal_digest
            and call.proposta_revocata_il is None and call.metodo_pagamento == 'paypal_sandbox'
            and call.prezzo_centesimi == payment.amount_cents and call.formula_scelta == payment.formula
            and call.condizioni_versione == payment.terms_version
            and call.condizioni_accettate_il == payment.accepted_at
            and call.avvio_anticipato == payment.early_start
        )

    def require_post_csrf():
        supplied = request.headers.get('X-CSRF-Token', '')
        expected = session.get('_csrf_token', '')
        if not supplied or not expected or not supplied.isascii() or not secrets.compare_digest(supplied, expected):
            abort(400)
        request.max_content_length = 4096

    @bp.before_request
    def isolation():
        if not sandbox_enabled() or request.host.split(':')[0] not in {'127.0.0.1', 'localhost'}:
            abort(404)

    @bp.after_request
    def private_response(response):
        response.headers['Cache-Control'] = 'no-store, private, max-age=0'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @bp.get('/checkout/<access_token>')
    @talisman(content_security_policy={
        'default-src': "'self'", 'font-src': "'self'",
        'script-src': ["'self'", "'unsafe-inline'", 'https://*.paypal.com', 'https://*.paypalobjects.com'],
        'style-src': ["'self'", "'unsafe-inline'"],
        'img-src': ["'self'", 'data:', 'https://*.paypal.com', 'https://*.paypalobjects.com'],
        'connect-src': ["'self'", 'https://*.paypal.com', 'https://*.paypalobjects.com'],
        'frame-src': ['https://*.paypal.com', 'https://*.paypalobjects.com'],
    })
    def checkout(access_token):
        payment, call = load(access_token)
        return render_template('paypal_sandbox_checkout.html', payment=payment, call=call,
                               client_id=app.config.get('PAYPAL_SANDBOX_CLIENT_ID'),
                               sdk_v6=request.args.get('sdk') == 'v6',
                               ready=sandbox_ready(), still_valid=unchanged(payment, call) and valid_proposal(call))

    @bp.post('/checkout/<access_token>/order')
    @limit('20 per hour')
    def create_order(access_token):
        require_post_csrf()
        payment, call = load(access_token)
        if not sandbox_ready() or not unchanged(payment, call) or not valid_proposal(call) or call.pagamento_confermato_il:
            abort(409)
        with lock:
            if payment.order_id and payment.merchant_id:
                return jsonify(orderId=payment.order_id)
            payment.status = 'creating'
            try:
                gateway = client()
                order = (gateway.get_order(payment.order_id) if payment.order_id else
                         gateway.create_order(payment.reference, payment.amount_cents,
                                              request.host_url.rstrip('/'), result_location(payment)))
                order_id = order.get('id')
                if not isinstance(order_id, str) or not ORDER_ID.fullmatch(order_id):
                    raise PayPalError()
                payment.order_id = order_id
                payment.merchant_id = verify_order(payment, order)
                payment.status = 'pending'
                return jsonify(orderId=order_id)
            except PayPalError:
                payment.status = 'uncertain'
                record_event('paypal_sandbox', 'errore', 'Avvio PayPal sandbox non verificato.', 'CallSonno', call.id)
                return jsonify(error='Non è stato possibile verificare l’ordine di prova. Puoi riprovare: il riferimento resta lo stesso.'), 502

    @bp.post('/checkout/<access_token>/capture')
    @limit('30 per hour')
    def capture(access_token):
        require_post_csrf()
        payment, call = load(access_token)
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not payment.order_id or body.get('orderId') != payment.order_id:
            abort(400)
        with lock:
            if payment.status == 'confirmed':
                return jsonify(status='confirmed', installments_verified=False)
            if not sandbox_ready() or not unchanged(payment, call) or call.pagamento_confermato_il:
                abort(409)
            try:
                gateway = client()
                order = gateway.get_order(payment.order_id)
                verify_order(payment, order)
                if order.get('status') == 'APPROVED':
                    gateway.capture_order(payment.order_id, payment.reference)
                    order = gateway.get_order(payment.order_id)
                payment.capture_id = verify_order(payment, order, completed=True)
            except PayPalError:
                payment.status = 'uncertain'
                record_event('paypal_sandbox', 'errore', 'Pagamento PayPal sandbox ancora da verificare.', 'CallSonno', call.id)
                return jsonify(error='Pagamento non ancora verificato. Controlla di nuovo l’esito prima di riprovare.'), 502
            payment.evidence = {
                'order_status': order.get('status'), 'capture_status': 'COMPLETED',
                'payment_source_keys': sorted(order.get('payment_source', {}).keys()),
                'installments_verified': False,
            }
            call.stato_pagamento = 'Confermato'
            call.riferimento_pagamento = payment.order_id
            call.pagamento_confermato_il = now()
            call.token_questionario = call.token_questionario or secrets.token_urlsafe(48)
            call.questionario_inviato_il = now()
            db.session.commit()
            payment.status = 'confirmed'
            try:
                sent = send_questionnaire(call)
            except Exception:
                sent = False
            if not sent:
                record_event('paypal_sandbox', 'errore', 'Pagamento di prova salvato; questionario non inviato.', 'CallSonno', call.id)
            return jsonify(status='confirmed', installments_verified=False)

    app.register_blueprint(bp)
    return {'enabled': sandbox_enabled, 'ready': sandbox_ready, 'latest': latest,
            'prepare': prepare, 'result_location': result_location, 'attempts': attempts}
