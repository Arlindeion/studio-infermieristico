"""Exercise public open day request and admin confirmation on disposable SQLite.

Default: SMTP suppressed. --send-live uses inherited SMTP only to the authorized
inbox. Run against a separate checkout at SOURCE_REVISION, never a deployed DB.
"""
import argparse
import os
from pathlib import Path
import secrets
import subprocess
import sys

INBOX = 'conti_gabriele_94@hotmail.it'
MARKER = 'QA-OPEN-DAY-20261211'
SOURCE_REVISION = '1dc1e4a91a8eb6ba65af39a15efa7d6b8957ff32'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--send-live', action='store_true')
    args = parser.parse_args()
    root = args.source_root.resolve()
    revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != SOURCE_REVISION:
        raise SystemExit('Unexpected source revision.')
    os.environ.update(FLASK_ENV='testing', APP_ENV='testing', PUBLIC_SITE_MODE='full',
                      DISABLE_SCHEDULER='true', PYTHON_DOTENV_DISABLED='1',
                      STAGING_LIVE_EMAILS='false', STAGING_LIVE_INTEGRATIONS='false',
                      GOOGLE_CALENDAR_ID='', GOOGLE_SERVICE_ACCOUNT_FILE='')
    os.environ.pop('DATABASE_URL', None)
    os.chdir(root)
    sys.path.insert(0, str(root))
    import app as site
    from werkzeug.security import generate_password_hash

    site.app.config.update(NEXI_ONLY=True, NEXI_ENABLED=False,
                           MAIL_SUPPRESS_SEND=not args.send_live, MAIL_DEBUG=False,
                           MAIL_ADMIN_RECIPIENT=INBOX, MAIL_RECIPIENT_OVERRIDE=INBOX)
    if args.send_live:
        site._valida_email_reale()
    else:
        site.app.config['MAIL_DEFAULT_SENDER'] = 'studio@example.invalid'
    site.mail.init_app(site.app)
    original_send = site.mail.send
    subjects = []

    def safe_send(message):
        if message.recipients != [INBOX] or message.cc or message.bcc or len(subjects) >= 4:
            raise RuntimeError('Test recipient or delivery limit violated.')
        message.subject = f'[{MARKER}] {message.subject}'
        original_send(message)
        subjects.append(message.subject)

    site.mail.send = safe_send
    # Admin builds its agenda through this getter; provide no external service.
    site._ottieni_servizio_calendario = lambda: None
    site._integrazione_calendar_abilitata = lambda: False
    client = site.app.test_client()
    password = secrets.token_urlsafe(32)
    with site.app.app_context():
        if str(site.db.engine.url) != 'sqlite:///:memory:':
            raise SystemExit('Non-disposable database.')
        site.db.create_all()
        course = site.Corso(tipo='accompagnamento-nascita', titolo='TEST Open day 2028',
                            data='2028-04-18', ora='10:00', luogo='Studio TEST', stato='Aperto')
        site.db.session.add(course)
        site.db.session.add(site.Admin(username='qa-open-day', password=generate_password_hash(password)))
        site.db.session.commit()
        course_id = course.id

    def token(path):
        response = client.get(path)
        assert response.status_code == 200
        with client.session_transaction() as session:
            return session['_csrf_token']

    response = client.post('/iscrizione-corsi/accompagnamento-nascita', data={
        'nome': 'Persona Open Day Prova', 'codice_fiscale': 'VRDLSU90A41G482Y',
        'telefono': '3330000000', 'email': INBOX, 'data_nascita': '1990-01-01',
        'luogo_nascita': 'Comune prova', 'indirizzo': 'Via Prova 1',
        'citta': 'Comune prova', 'provincia': 'PE', 'cap': '65015',
        'data_presunta_parto': '2028-08-01', 'settimana_gravidanza': '20',
        'gravidanza_regolare': 'Si', 'data_corso': str(course_id),
        'consenso_privacy': 'on', 'condizioni_corso': 'on',
        'consenso_dati_gravidanza': 'on', 'conferma_finale': 'on',
        '_csrf_token': token('/iscrizione-corsi/accompagnamento-nascita'),
    })
    assert response.status_code == 302
    with site.app.app_context():
        item = site.IscrizioneCorso.query.one()
        assert item.tipo_richiesta == 'open_day' and item.stato == 'Nuova'
        record_id = item.id
    login = client.post('/admin/login', data={'username': 'qa-open-day', 'password': password,
                                             '_csrf_token': token('/admin/login')})
    assert login.status_code == 302
    before_confirmation = len(subjects)
    path = f'/admin/iscrizione-corso/{record_id}/Confermato'
    response = client.post(path, data={'_csrf_token': token('/admin')}, follow_redirects=True)
    assert response.status_code == 200 and 'email inviata al partecipante' in response.text
    assert len(subjects) == before_confirmation + 1
    with site.app.app_context():
        item = site.db.session.get(site.IscrizioneCorso, record_id)
        assert item.stato == 'Confermato' and item.persona_v2_id is not None
        state = 'inviata' if args.send_live else 'soppressa'
        assert site.EmailOperativa.query.filter_by(stato=state).count() == len(subjects)
        assert site.RegistroEvento.query.filter_by(categoria='email', esito='errore').count() == 0
    client.post(path, data={'_csrf_token': token('/admin')})
    assert len(subjects) == before_confirmation + 1
    with site.app.app_context():
        site.db.session.remove()
        site.db.engine.dispose()
    print({'qa': MARKER, 'result': 'PASS', 'state': 'Confermato',
           'smtp_deliveries': len(subjects), 'confirmation_deliveries': 1,
           'duplicate_confirmation_deliveries': 0, 'calendar': 'simulated'}, flush=True)


if __name__ == '__main__':
    main()
