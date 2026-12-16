"""Reminder acceptance tests: disposable DB, real loopback SMTP and simulated 2028 time."""
from datetime import date, datetime, timedelta
from email import policy
from email.parser import BytesParser
import socketserver
import threading

import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.background import BackgroundScheduler

import app as site
from tests.test_app import app

INBOX = 'conti_gabriele_94@hotmail.it'
NOW = datetime(2028, 5, 1, 10, tzinfo=site.FUSO_ORARIO)


@pytest.fixture
def smtp(app, monkeypatch):
    messages = []
    failures = []

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.wfile.write(b'220 localhost test SMTP\r\n')
            while line := self.rfile.readline():
                command = line.split(b' ', 1)[0].strip().upper()
                if command in (b'EHLO', b'HELO'):
                    self.wfile.write(b'250 localhost\r\n')
                elif command == b'DATA':
                    if failures:
                        failures.pop()
                        self.wfile.write(b'451 Temporary test failure\r\n')
                        continue
                    self.wfile.write(b'354 Send data\r\n')
                    data = bytearray()
                    while (part := self.rfile.readline()) != b'.\r\n':
                        if not part:
                            return
                        data.extend(part[1:] if part.startswith(b'..') else part)
                    messages.append(BytesParser(policy=policy.default).parsebytes(bytes(data)))
                    self.wfile.write(b'250 Accepted\r\n')
                elif command == b'QUIT':
                    self.wfile.write(b'221 Bye\r\n')
                    return
                else:
                    self.wfile.write(b'250 OK\r\n')

    server = socketserver.ThreadingTCPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    previous_mail = app.extensions['mail']
    for key, value in dict(MAIL_SERVER='127.0.0.1', MAIL_PORT=server.server_address[1],
                           MAIL_USE_TLS=False, MAIL_USE_SSL=False, MAIL_USERNAME=None,
                           MAIL_PASSWORD=None, MAIL_SUPPRESS_SEND=False,
                           MAIL_DEFAULT_SENDER='studio@example.invalid', MAIL_RECIPIENT_OVERRIDE=None, MAIL_DEBUG=False,
                           MAIL_ADMIN_RECIPIENT=None, SONNO_CALL_URL='https://example.invalid/call').items():
        monkeypatch.setitem(app.config, key, value)
    site.mail.init_app(app)
    monkeypatch.setattr(site, 'local_now', lambda: NOW)
    monkeypatch.setattr(site, 'local_today', lambda: NOW.date())
    monkeypatch.setattr(site, '_ottieni_servizio_calendario',
                        lambda: pytest.fail('A reminder attempted Calendar access'))
    try:
        yield messages, failures
        assert all(str(message['To']) == INBOX for message in messages)
        assert all(not message['Cc'] and not message['Bcc'] for message in messages)
    finally:
        app.extensions['mail'] = previous_mail
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def appointment(**values):
    record = site.Appuntamento(nome='Persona Prova', telefono='3330000000', email=INBOX,
        servizio='Iniezione intramuscolare', data='2028-05-02', ora='10:00', stato='Confermato')
    for key, value in values.items():
        setattr(record, key, value)
    site.db.session.add(record)
    site.db.session.commit()
    return record


def run_job(function):
    """Exercise the context wrapper through APScheduler, without starting site jobs."""
    done = threading.Event()
    errors = []
    scheduler = BackgroundScheduler()
    def completed(event):
        if event.exception:
            errors.append(event.exception)
        done.set()
    scheduler.add_listener(completed, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR)
    scheduler.add_job(function, trigger='date')
    scheduler.start()
    try:
        assert done.wait(8), 'Scheduler did not execute reminder job'
        assert not errors, errors
    finally:
        scheduler.shutdown(wait=True)


def test_appointment_scheduler_delivery_is_once_and_retries(app, smtp, monkeypatch):
    messages, failures = smtp
    record = appointment()
    failures.append(True)
    run_job(site.esegui_ricordi_24h_con_contesto)
    assert not messages
    assert site.RegistroEvento.query.filter_by(entita_id=record.id, categoria='email', esito='errore').count() == 1
    monkeypatch.setattr(site, 'local_now', lambda: NOW + timedelta(hours=1))
    run_job(site.esegui_ricordi_24h_con_contesto)
    run_job(site.esegui_ricordi_24h_con_contesto)
    assert len(messages) == 1
    assert '2028-05-02' in messages[0].get_body().get_content()
    assert '10:00' in messages[0].get_body().get_content()
    site.db.session.expire_all()
    assert site.db.session.get(site.Appuntamento, record.id).stato == 'Confermato'


def test_appointment_window_covers_midnight(app, smtp, monkeypatch):
    monkeypatch.setattr(site, 'local_now', lambda: NOW.replace(hour=0, minute=10))
    appointment(data='2028-05-01', ora='23:50')
    site.controlla_e_invia_ricordi_24h()
    assert len(smtp[0]) == 1


@pytest.mark.parametrize('state,archived', [('In attesa', False), ('Annullato', False), ('Confermato', True)])
def test_appointment_ineligible_records_are_not_sent(app, smtp, state, archived):
    appointment(stato=state, archiviato_il=NOW.replace(tzinfo=None) if archived else None)
    site.controlla_e_invia_ricordi_24h()
    assert not smtp[0]


def test_sleep_call_both_deadlines_and_smtp_retry(app, smtp, monkeypatch):
    messages, failures = smtp
    call = site.CallSonno(nome='Persona Prova', telefono='3330000000', email=INBOX,
        eta_bambino_mesi=12, difficolta_principale='Risvegli', stato='Confermata',
        data='2028-05-02', ora='10:00')
    site.db.session.add(call)
    site.db.session.commit()
    for hours in (24, 2):
        now = NOW + timedelta(hours=24-hours)
        monkeypatch.setattr(site, 'local_now', lambda: now)
        failures.append(True)
        run_job(site.esegui_promemoria_call_sonno_con_contesto)
        site.db.session.expire_all()
        assert getattr(call, f'promemoria_email_{hours}h_il') is None
        run_job(site.esegui_promemoria_call_sonno_con_contesto)
        run_job(site.esegui_promemoria_call_sonno_con_contesto)
        site.db.session.expire_all()
        assert getattr(call, f'promemoria_email_{hours}h_il') is not None
    assert len(messages) == 2
    assert all('https://example.invalid/call' in m.get_body().get_content() for m in messages)


def test_courses_and_ten_birth_meetings_retry_and_deduplicate(app, smtp, monkeypatch):
    messages, failures = smtp
    course = site.Corso(tipo='bls-d', titolo='BLS-D prova', data='2028-05-03', ora='10:00', stato='Aperto', luogo='Studio prova')
    registration = site.IscrizioneCorso(corso=course, corso_tipo='bls-d', corso_titolo=course.titolo,
        nome='Persona Prova', telefono='3330000000', email=INBOX, codice_fiscale='', stato='Confermato')
    series = site.PercorsoAccompagnamento(titolo='Percorso prova 9+1', slug='prova-2028', reminder_emails=[INBOX])
    site.db.session.add_all([course, registration, series])
    for index in range(10):
        site.db.session.add(site.IncontroAccompagnamento(percorso=series, numero=index+1,
            data=(date(2028, 5, 3) + timedelta(days=index*7)).isoformat(), ora='17:00',
            end_time='18:15', professionista='Professionista prova', tema=f'Incontro {index+1}', luogo='Farmacia' if index == 9 else 'Studio prova'))
    site.db.session.commit()
    monkeypatch.setattr(site, 'genera_promemoria_richieste', lambda: None)
    for index in range(10):
        now = NOW + timedelta(days=index*7)
        monkeypatch.setattr(site, 'local_now', lambda: now)
        monkeypatch.setattr(site, 'local_today', lambda: now.date())
        failures.append(True)
        run_job(site.esegui_promemoria_richieste_con_contesto)
        run_job(site.esegui_promemoria_richieste_con_contesto)
        run_job(site.esegui_promemoria_richieste_con_contesto)
    assert len(messages) == 11
    assert sum('abiti comodi' in m.get_body().get_content() for m in messages) == 1
    assert sum('Farmacia' in m.get_body().get_content() for m in messages) == 1
    assert all('2028' in m.get_body().get_content() for m in messages)


@pytest.mark.parametrize('job', [site.esegui_ricordi_24h_con_contesto,
    site.esegui_promemoria_call_sonno_con_contesto, site.esegui_promemoria_richieste_con_contesto])
def test_showcase_never_sends_reminders(app, smtp, monkeypatch, job):
    appointment()
    site.db.session.add(site.CallSonno(nome='Persona Prova', telefono='3330000000', email=INBOX,
        eta_bambino_mesi=12, difficolta_principale='Risvegli', stato='Confermata',
        data='2028-05-02', ora='10:00'))
    course = site.Corso(tipo='bls-d', titolo='Corso prova', data='2028-05-03', ora='10:00', stato='Aperto')
    site.db.session.add(site.IscrizioneCorso(corso=course, corso_tipo='bls-d', corso_titolo=course.titolo,
        nome='Persona Prova', telefono='3330000000', email=INBOX, codice_fiscale='', stato='Confermato'))
    site.db.session.commit()
    monkeypatch.setitem(app.config, 'PUBLIC_SITE_MODE', 'showcase')
    run_job(job)
    assert not smtp[0]


@pytest.mark.parametrize('hours_before,expected', [(25, 0), (24, 1), (2, 1), (0, 0), (-1, 0)])
def test_sleep_call_time_boundaries(app, smtp, hours_before, expected):
    start = NOW + timedelta(hours=hours_before)
    site.db.session.add(site.CallSonno(nome='Persona Prova', telefono='3330000000', email=INBOX,
        eta_bambino_mesi=12, difficolta_principale='Risvegli', stato='Confermata',
        data=start.date().isoformat(), ora=start.strftime('%H:%M')))
    site.db.session.commit()
    site.controlla_e_invia_promemoria_call_sonno()
    assert len(smtp[0]) == expected


@pytest.mark.parametrize('state,archived', [('In attesa', False), ('Annullata', False), ('Confermata', True)])
def test_sleep_call_ineligible_records_are_not_sent(app, smtp, state, archived):
    site.db.session.add(site.CallSonno(nome='Persona Prova', telefono='3330000000', email=INBOX,
        eta_bambino_mesi=12, difficolta_principale='Risvegli', stato=state,
        archiviata_il=NOW.replace(tzinfo=None) if archived else None, data='2028-05-02', ora='10:00'))
    site.db.session.commit()
    site.controlla_e_invia_promemoria_call_sonno()
    assert not smtp[0]


@pytest.mark.parametrize('kind', ['bls-d', 'disostruzione-pediatrica', 'laboratorio-infanzia',
                                  'baby-first-aid', 'incontro-sonno', 'accompagnamento-nascita'])
def test_each_course_type_is_due_only_two_days_before(app, smtp, monkeypatch, kind):
    course = site.Corso(tipo=kind, titolo='Corso prova', data='2028-05-03', ora='10:00', stato='Aperto', luogo='Studio prova')
    site.db.session.add(site.IscrizioneCorso(corso=course, corso_tipo=kind, corso_titolo=course.titolo,
        nome='Persona Prova', telefono='3330000000', email=INBOX, codice_fiscale='', stato='Confermato',
        tipo_richiesta='open_day' if kind == 'accompagnamento-nascita' else 'richiesta_iscrizione'))
    site.db.session.commit()
    site.send_course_reminders(date(2028, 4, 30))
    assert not smtp[0]
    monkeypatch.setattr(site, 'local_now', lambda: NOW.replace(hour=8))
    site.send_course_reminders()
    assert not smtp[0]
    monkeypatch.setattr(site, 'local_now', lambda: NOW)
    site.send_course_reminders()
    site.send_course_reminders()
    if kind == 'accompagnamento-nascita':
        assert not smtp[0]  # Open day uses the actual 24-hour window.
        site.send_open_day_reminders(NOW.replace(day=2, hour=9))
        assert not smtp[0]
        site.send_open_day_reminders(NOW.replace(day=2))
        site.send_open_day_reminders(NOW.replace(day=2))
    assert len(smtp[0]) == 1
    assert 'Studio prova' in smtp[0][0].get_body().get_content()


@pytest.mark.parametrize('state,archived', [('Nuova', False), ('Lista attesa', False),
    ('Annullato', False), ('Confermato', True)])
def test_course_ineligible_registrations_are_not_sent(app, smtp, state, archived):
    course = site.Corso(tipo='bls-d', titolo='Corso prova', data='2028-05-03', ora='10:00', stato='Aperto')
    site.db.session.add(site.IscrizioneCorso(corso=course, corso_tipo='bls-d', corso_titolo=course.titolo,
        nome='Persona Prova', telefono='3330000000', email=INBOX, codice_fiscale='', stato=state,
        archiviata_il=NOW.replace(tzinfo=None) if archived else None))
    site.db.session.commit()
    site.send_course_reminders()
    assert not smtp[0]


@pytest.mark.parametrize('hours_before,expected', [(25, 0), (24.5, 1), (23, 1), (0, 0), (-1, 0)])
def test_appointment_time_boundaries(app, smtp, hours_before, expected):
    start = NOW + timedelta(hours=hours_before)
    appointment(data=start.date().isoformat(), ora=start.strftime('%H:%M'))
    site.controlla_e_invia_ricordi_24h()
    assert len(smtp[0]) == expected


@pytest.mark.parametrize('state', ['Annullato', 'Concluso'])
def test_birth_series_cancelled_or_completed_is_not_sent(app, smtp, state):
    series = site.PercorsoAccompagnamento(titolo='Percorso prova', slug='prova-2028', stato=state, reminder_emails=[INBOX])
    site.db.session.add(site.IncontroAccompagnamento(percorso=series, numero=1, professionista='Professionista prova',
        data='2028-05-03', ora='17:00', end_time='18:15', tema='Incontro prova', luogo='Studio prova'))
    site.db.session.commit()
    site.send_course_reminders()
    assert not smtp[0]
