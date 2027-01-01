"""One real, admin-initiated cent per explicit Render probe ID."""
from datetime import timedelta
import re
import secrets

from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy.exc import IntegrityError

from nexi_gateway import NexiClient, NexiError, safe_checkout_url, token_digest
from payment_sandbox import FAILURE_RESULTS, utc_now, verified_order_operations


ORIGIN = 'https://scstudioinfermieristico.it'
PREFIX = '/payments/nexi/probe'


def register_nexi_probe(app, db, payment_model, validate_csrf, limit):
    bp = Blueprint('nexi_probe', __name__)
    config = app.config

    def client():
        return NexiClient(config['NEXI_API_KEY'], 'production')

    def require_probe():
        if not (
            re.fullmatch(r'[A-Za-z0-9_-]{1,48}', config.get('NEXI_PROBE_ID') or '')
            and config.get('APP_ENV') == 'production'
            and config.get('PUBLIC_SITE_MODE') == 'full'
            and config.get('NEXI_ENVIRONMENT') == 'production'
            and config.get('NEXI_API_KEY')
            and not config.get('NEXI_ENABLED')
            and not config.get('NEXI_COURSE_SANDBOX_ENABLED')
            and (config.get('PUBLIC_BASE_URL') or '').rstrip('/') == ORIGIN
        ):
            abort(404)

    @bp.after_request
    def private(response):
        response.headers.update({'Cache-Control': 'no-store, private',
                                 'Referrer-Policy': 'no-referrer',
                                 'X-Robots-Tag': 'noindex, nofollow, noarchive'})
        return response

    def probes():
        return payment_model.query.filter_by(kind='probe', environment='production',
                                             amount_cents=1, currency='EUR')

    def result_url(payment):
        return url_for('nexi_probe.result', access_token=payment.access_token)

    @bp.route('/admin/prova-nexi', methods=['GET', 'POST'])
    @login_required
    @limit('5 per minute', methods=['POST'])
    def start():
        require_probe()
        key = 'probe:' + config['NEXI_PROBE_ID']
        if request.method == 'POST' and not validate_csrf():
            abort(400)
        if request.method == 'POST' and request.form.get('probe_id') != config['NEXI_PROBE_ID']:
            abort(409)
        payment = probes().filter_by(active_purchase_key=key).first()
        if payment:
            return redirect(result_url(payment), code=303)
        if request.method == 'GET':
            return render_template('nexi_probe.html', probe_id=config['NEXI_PROBE_ID'])

        # Retain this unique key even after failure or timeout, including across workers.
        payment = payment_model(
            kind='probe', environment='production', active_purchase_key=key,
            order_id='NX' + secrets.token_hex(8), access_token=secrets.token_urlsafe(48),
            amount_cents=1, currency='EUR', purchase_digest=token_digest(key),
            status='creating', expires_at=utc_now() + timedelta(minutes=15))
        db.session.add(payment)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            existing = probes().filter_by(active_purchase_key=key).first_or_404()
            return redirect(result_url(existing), code=303)
        try:
            checkout, digest = client().create_checkout(
                payment.order_id, 1, ORIGIN, payment.access_token, route_prefix=PREFIX)
        except NexiError as error:
            payment.status = 'uncertain' if error.uncertain else 'initialization_failed'
            db.session.commit()
            return redirect(result_url(payment), code=303)
        payment.security_token_hash = digest
        payment.checkout_url = checkout
        payment.status = 'pending'
        db.session.commit()
        return redirect(checkout, code=303)

    def verify(payment):
        if payment.status in {'creating', 'confirmed', 'initialization_failed'}:
            return
        operations = verified_order_operations(payment, client().get_order(payment.order_id))
        successful = [op for op in operations if op.get('operationResult') == 'EXECUTED']
        changes = {'verified_at': utc_now()}
        if len(successful) == 1:
            changes.update(status='confirmed', operation_id=successful[0]['operationId'])
        elif successful:
            changes.update(status='review')
        elif any(op.get('operationResult') == 'AUTHORIZED' for op in operations):
            changes.update(status='authorized')
        elif operations and all(op.get('operationResult') in FAILURE_RESULTS for op in operations):
            changes.update(status='failed')
        probes().filter(payment_model.id == payment.id,
                        payment_model.status.notin_(['confirmed', 'review'])).update(
                            changes, synchronize_session=False)
        db.session.commit()

    @bp.get(PREFIX + '/result/<access_token>')
    @login_required
    @limit('30 per minute')
    def result(access_token):
        require_probe()
        payment = probes().filter_by(access_token=access_token).first_or_404()
        try:
            verify(payment)
        except NexiError:
            return render_template('nexi_probe.html', payment=payment, unavailable=True), 503
        resume = (payment.status == 'pending' and payment.expires_at > utc_now()
                  and safe_checkout_url(payment.checkout_url, 'production'))
        return render_template('nexi_probe.html', payment=payment, resume=resume)

    @bp.post(PREFIX + '/notification')
    @limit('60 per minute')
    def notification():
        require_probe()
        request.max_content_length = 32768
        data = request.get_json(silent=True)
        operation = data.get('operation') if isinstance(data, dict) else None
        order_id = operation.get('orderId') if isinstance(operation, dict) else None
        if not isinstance(order_id, str) or not isinstance(data.get('securityToken'), str):
            abort(400)
        payment = probes().filter_by(order_id=order_id).first_or_404()
        if not payment.security_token_hash or not secrets.compare_digest(
                payment.security_token_hash, token_digest(data['securityToken'])):
            abort(403)
        try:
            verify(payment)
        except NexiError:
            abort(503)
        return '', 200

    app.register_blueprint(bp)
