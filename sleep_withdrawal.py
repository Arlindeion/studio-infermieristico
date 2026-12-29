"""Receive withdrawal declarations without changing payments or Calendar."""

import re
import secrets

from flask import Blueprint, Response, abort, redirect, render_template, request, url_for
from flask_login import login_required
from flask_mail import Message
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError

from studio_models import SleepWithdrawal, db


DECLARATION = 'Comunico il recesso dal contratto relativo alla consulenza sonno identificato nella presente richiesta.'


def receipt_text(item):
    return (
        'Ricevuta di recesso — S.C. Studio Infermieristico\n\n'
        f'Richiesta: RS-{item.id}\n'
        f'Ricevuta il: {item.submitted_at:%d/%m/%Y %H:%M:%S} UTC\n'
        f'Nome e cognome: {item.requester_name}\n'
        f'Email per la ricevuta: {item.requester_email}\n'
        f'Contratto indicato: {item.contract_reference}\n\n'
        f'{item.declaration}\n\n'
        'La dichiarazione è stata ricevuta. Lo Studio verificherà il contratto e '
        'comunicherà il conteggio dell’eventuale rimborso. La ricevuta non attesta '
        'l’identità del richiedente né l’avvenuta esecuzione di un rimborso.\n'
    )


def register_sleep_withdrawal(app, validate_csrf, limit, send_email, record_event):
    bp = Blueprint('sleep_withdrawal', __name__)

    def signer():
        return URLSafeTimedSerializer(app.secret_key, salt='sleep-withdrawal-submission')

    @bp.after_request
    def private_response(response):
        response.headers['Cache-Control'] = 'no-store, private, max-age=0'
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    def notify(item, state_field, recipient, subject, body):
        # Claim before SMTP: a replay must never send another receipt after a timeout.
        setattr(item, state_field, 'sending')
        db.session.commit()
        try:
            sent = send_email(Message(subject=subject, recipients=[recipient], body=body),
                              'SleepWithdrawal', item.id)
            setattr(item, state_field, 'sent' if sent else 'review')
        except Exception:
            db.session.rollback()
            setattr(item, state_field, 'review')
        db.session.commit()
        if getattr(item, state_field) == 'review':
            record_event('recesso_sonno', 'errore',
                         'Recesso salvato; invio email da verificare.', 'SleepWithdrawal', item.id)

    @bp.route('/recesso-sonno', methods=['GET', 'POST'])
    @limit('5 per hour', methods=['POST'])
    def form():
        values = {key: request.form.get(key, '').strip() for key in
                  ('requester_name', 'requester_email', 'contract_reference')}
        if request.method == 'GET':
            return render_template('sleep_withdrawal.html', values={},
                                   submission_token=signer().dumps(secrets.token_hex(24)))
        if not validate_csrf():
            abort(400)
        token = request.form.get('submission_token', '')
        try:
            key = signer().loads(token, max_age=86400)
            if not isinstance(key, str) or not re.fullmatch(r'[0-9a-f]{48}', key):
                raise BadSignature('Invalid submission')
        except BadSignature:
            abort(400)
        errors = []
        for field, label, maximum in [('requester_name', 'nome e cognome', 180),
                                      ('requester_email', 'email', 255),
                                      ('contract_reference', 'riferimento del contratto', 255)]:
            if not values[field] or len(values[field]) > maximum or any(ord(c) < 32 for c in values[field]):
                errors.append(f'Controlla il campo {label}.')
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', values['requester_email']):
            errors.append('Inserisci un indirizzo email valido.')
        if errors:
            return render_template('sleep_withdrawal.html', values=values,
                                   submission_token=token, errors=errors), 400
        if request.form.get('action') == 'edit':
            return render_template('sleep_withdrawal.html', values=values, submission_token=token)
        if request.form.get('action') != 'confirm':
            return render_template('sleep_withdrawal.html', values=values,
                                   submission_token=token, preview=True, declaration=DECLARATION)
        item = db.session.execute(db.select(SleepWithdrawal).filter_by(submission_key=key)).scalar_one_or_none()
        if item is None:
            item = SleepWithdrawal(submission_key=key, access_token=secrets.token_urlsafe(48),
                                   declaration=DECLARATION, **values)
            db.session.add(item)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                item = db.session.execute(db.select(SleepWithdrawal).filter_by(submission_key=key)).scalar_one()
            else:
                notify(item, 'receipt_state', item.requester_email,
                       'Ricevuta della dichiarazione di recesso', receipt_text(item))
                admin_email = app.config.get('MAIL_ADMIN_RECIPIENT')
                if admin_email:
                    notify(item, 'alert_state', admin_email, 'Nuovo recesso consulenza sonno',
                           f'È stata ricevuta la richiesta RS-{item.id}. Consultala nel registro recessi sonno dell’admin.')
                else:
                    item.alert_state = 'review'
                    db.session.commit()
                    record_event('recesso_sonno', 'errore', 'Recesso salvato; destinatario admin non configurato.',
                                 'SleepWithdrawal', item.id)
        return redirect(url_for('sleep_withdrawal.receipt', access_token=item.access_token), code=303)

    @bp.route('/recesso-sonno/ricevuta/<access_token>')
    def receipt(access_token):
        item = db.session.execute(db.select(SleepWithdrawal).filter_by(access_token=access_token)).scalar_one_or_none()
        if item is None:
            abort(404)
        return render_template('sleep_withdrawal_receipt.html', item=item)

    @bp.route('/recesso-sonno/ricevuta/<access_token>/scarica')
    def download(access_token):
        item = db.session.execute(db.select(SleepWithdrawal).filter_by(access_token=access_token)).scalar_one_or_none()
        if item is None:
            abort(404)
        return Response(receipt_text(item), content_type='text/plain; charset=utf-8',
                        headers={'Content-Disposition': 'attachment; filename="ricevuta-recesso.txt"'})

    @bp.route('/admin/sonno/recessi')
    @login_required
    def admin():
        page = db.paginate(db.select(SleepWithdrawal).order_by(SleepWithdrawal.submitted_at.desc()),
                           per_page=25, max_per_page=25)
        return render_template('admin/sleep_withdrawals.html', pagination=page)

    @bp.route('/admin/recessi-sonno')
    @login_required
    def legacy_admin():
        return redirect(url_for('sleep_withdrawal.admin', page=request.args.get('page', type=int)))

    app.register_blueprint(bp)
