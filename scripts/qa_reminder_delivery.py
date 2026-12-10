"""Finite reminder probe for Render Shell; never connects to the operational DB.

Run against a detached copy of the full-site commit. Default mode suppresses mail.
--send-live enables SMTP exclusively to the authorized test inbox.
"""
import argparse
from datetime import datetime, timedelta
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import threading

INBOX = 'conti_gabriele_94@hotmail.it'
MARKER = 'QA-REM-20261210-f523c42'
REVISION = 'f523c42effb58ed4267f24272e35979d1f5b05f4'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', required=True, type=Path)
    parser.add_argument('--send-live', action='store_true')
    args = parser.parse_args()
    root = args.source_root.resolve()
    revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != REVISION:
        raise SystemExit('Unexpected source commit; probe stopped.')
    # These are process-local settings. No Render service configuration is changed.
    os.environ.update(FLASK_ENV='testing', APP_ENV='testing', PUBLIC_SITE_MODE='full',
                      DISABLE_SCHEDULER='true', PYTHON_DOTENV_DISABLED='1',
                      STAGING_LIVE_EMAILS='false', STAGING_LIVE_INTEGRATIONS='false',
                      GOOGLE_CALENDAR_ID='', GOOGLE_SERVICE_ACCOUNT_FILE='')
    os.environ.pop('DATABASE_URL', None)
    os.chdir(root)
    sys.path.insert(0, str(root))
    import app as site
    from apscheduler.events import EVENT_JOB_ERROR
    from apscheduler.schedulers.background import BackgroundScheduler

    logging.getLogger('apscheduler').setLevel(logging.WARNING)
    site.app.config.update(MAIL_SUPPRESS_SEND=not args.send_live, MAIL_DEBUG=False,
                           MAIL_ADMIN_RECIPIENT=INBOX, MAIL_RECIPIENT_OVERRIDE=INBOX,
                           SONNO_CALL_URL='https://scstudioinfermieristico.it/consulenze-online')
    if args.send_live:
        site._valida_email_reale()
    else:
        site.app.config['MAIL_DEFAULT_SENDER'] = 'studio@example.invalid'
    site.mail.init_app(site.app)
    original_send = site.mail.send
    deliveries = []

    def safe_send(message):
        if message.recipients != [INBOX] or message.cc or message.bcc:
            raise RuntimeError('Recipient outside the test inbox; SMTP stopped.')
        if len(deliveries) >= 14:
            raise RuntimeError('Test delivery budget exceeded.')
        message.reply_to = INBOX
        message.subject = f'[{MARKER}] {message.subject}'
        original_send(message)
        deliveries.append(message.subject)

    def calendar_forbidden(*args, **kwargs):
        raise RuntimeError('Calendar access attempted; probe stopped.')

    site.mail.send = safe_send
    site._ottieni_servizio_calendario = calendar_forbidden
    site._integrazione_calendar_abilitata = lambda: False
    site.genera_promemoria_richieste = lambda: None
    clock = [datetime(2028, 5, 1, 10, tzinfo=site.FUSO_ORARIO)]
    site.local_now = lambda: clock[0]
    site.local_today = lambda: clock[0].date()
    with site.app.app_context():
        if site.db.engine.url.render_as_string(hide_password=False) != 'sqlite:///:memory:':
            raise SystemExit('Non-disposable database; probe stopped.')
        site.db.create_all()
        site.db.session.add(site.Appuntamento(nome='TEST Promemoria 2028', telefono='3330000000', email=INBOX,
            servizio='Iniezione intramuscolare', data='2028-05-02', ora='10:00', stato='Confermato'))
        site.db.session.add(site.CallSonno(nome='TEST Call 2028', telefono='3330000000', email=INBOX,
            eta_bambino_mesi=12, difficolta_principale='Risvegli', data='2028-05-02', ora='10:00', stato='Confermata'))
        course = site.Corso(tipo='bls-d', titolo='TEST BLS-D 2028', data='2028-05-03', ora='10:00', stato='Aperto', luogo='Studio TEST')
        site.db.session.add(site.IscrizioneCorso(corso=course, corso_tipo='bls-d', corso_titolo=course.titolo,
            nome='TEST Partecipante 2028', telefono='3330000000', email=INBOX, codice_fiscale='', stato='Confermato'))
        series = site.PercorsoAccompagnamento(titolo='TEST Percorso nascita 9+1 2028', slug='qa-reminder-2028', reminder_emails=[INBOX])
        for number in range(1, 11):
            day = clock[0].date() + timedelta(days=2 + (number-1)*7)
            site.db.session.add(site.IncontroAccompagnamento(percorso=series, numero=number,
                professionista='TEST Professionista', tema=f'TEST Incontro {number}/10', data=day.isoformat(),
                ora='17:00', end_time='18:15', luogo='Farmacia TEST' if number == 10 else 'Studio TEST'))
        site.db.session.commit()
    done = threading.Event()
    failures = []
    phases = [clock[0], clock[0] + timedelta(hours=22)]
    phases += [clock[0] + timedelta(weeks=week) for week in range(1, 10)]
    phases.append(phases[-1])
    completed = []

    def tick():
        clock[0] = phases[len(completed)]
        for _ in range(2):
            site.esegui_ricordi_24h_con_contesto()
            site.esegui_promemoria_call_sonno_con_contesto()
            site.esegui_promemoria_richieste_con_contesto()
        with site.app.app_context():
            if site.RegistroEvento.query.filter_by(categoria='email', esito='errore').count():
                raise RuntimeError('Email error recorded; receipt not certified.')
        completed.append(clock[0].isoformat())
        print(json.dumps({'qa': MARKER, 'phase': len(completed), 'messages': len(deliveries)}), flush=True)
        if len(completed) == len(phases):
            done.set()

    def failed(event):
        failures.append(type(event.exception).__name__)
        done.set()

    timer = BackgroundScheduler()
    timer.add_listener(failed, EVENT_JOB_ERROR)
    timer.add_job(tick, trigger='interval', seconds=2, id=MARKER, max_instances=1)
    print(json.dumps({'qa': MARKER, 'revision': revision, 'database': 'sqlite memory',
                      'calendar': 'simulated', 'smtp': args.send_live, 'phases': len(phases)}), flush=True)
    timer.start()
    try:
        if not done.wait(150):
            raise RuntimeError('Finite scheduler probe timed out.')
    finally:
        timer.shutdown(wait=True)
    if failures or len(deliveries) != 14:
        raise RuntimeError('Reminder probe did not complete all 14 deliveries.')
    with site.app.app_context():
        state = 'inviata' if args.send_live else 'soppressa'
        if site.EmailOperativa.query.filter_by(stato=state).count() != 14:
            raise RuntimeError('Delivery ledger mismatch.')
        site.db.session.remove()
        site.db.engine.dispose()
    print(json.dumps({'qa': MARKER, 'result': 'PASS', 'deliveries': 14,
                      'periodic_test_ticks': len(completed), 'production_scheduler_changed': False}), flush=True)


if __name__ == '__main__':
    main()
