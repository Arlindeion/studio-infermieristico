"""Opt-in route races on a disposable PostgreSQL schema, with no live integrations."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.skipif(not os.environ.get('BOOKING_TEST_DATABASE_URL'),
                    reason='BOOKING_TEST_DATABASE_URL requires disposable PostgreSQL.')
def test_booking_routes_on_postgres():
    env = dict(os.environ, FLASK_ENV='paz_a2_postgres_testing', DISABLE_SCHEDULER='true',
               PAZ_A2_TEST_DATABASE_URL=os.environ['BOOKING_TEST_DATABASE_URL'])
    result = subprocess.run([sys.executable, str(Path(__file__).resolve())],
                            env=env, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    assert '3 overlapping route races passed' in result.stdout


def run_probe():
    from concurrent.futures import ThreadPoolExecutor
    import threading
    import time
    import uuid
    from unittest.mock import patch

    from sqlalchemy import create_engine, event, text
    from sqlalchemy.engine import make_url

    # The dedicated URL is never inferred from DATABASE_URL or a dotenv file.
    raw = os.environ['BOOKING_TEST_DATABASE_URL']
    assert raw.startswith('postgresql+psycopg://')
    engine = create_engine(raw)
    schema = 'booking_probe_' + uuid.uuid4().hex
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    url = make_url(raw)
    os.environ['PAZ_A2_TEST_DATABASE_URL'] = url.update_query_dict(
        {'options': f'-csearch_path={schema}'}).render_as_string(hide_password=False)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import app as site
    from tests.billing_samples import BILLING_FORM

    try:
        with site.app.app_context():
            assert site.db.engine.dialect.name == 'postgresql'
            site.db.create_all()
        from werkzeug.security import generate_password_hash
        with site.app.app_context():
            operator = site.Admin(username='agenda-qa', password=generate_password_hash('synthetic-only'))
            site.db.session.add(operator)
            site.db.session.commit()
            operator_id = operator.id
        original_lock = site.lock_booking_interval
        for pair in [('appointment', 'appointment'), ('call', 'call'), ('appointment', 'call')]:
            barrier = threading.Barrier(2)
            acquired = threading.Event()
            release = threading.Event()
            guard = threading.Lock()
            first = []

            def coordinated_lock(*args):
                barrier.wait(timeout=10)
                original_lock(*args)
                with guard:
                    hold = not first
                    first.append(True)
                if hold:
                    acquired.set()
                    assert release.wait(10)

            def request(kind):
                client = site.app.test_client()
                with client.session_transaction() as session:
                    session['_csrf_token'] = 'synthetic-token'
                data = dict(nome='Persona Prova', telefono='3330000000', email='test@example.invalid',
                            data='2028-04-18', ora='09:00', consenso_privacy='on',
                            _csrf_token='synthetic-token')
                if kind == 'appointment':
                    data.update(BILLING_FORM, servizio='Iniezione intramuscolare')
                    path = '/prenota'
                else:
                    data.update(eta_bambino_mesi='18',
                                ruolo_richiedente='Genitore con responsabilità genitoriale',
                                difficolta_principale='Risvegli notturni frequenti',
                                durata_difficolta='Da 1 a 3 mesi', presa_visione_offerta='on',
                                conferma_ambito='on')
                    path = '/prenota-call-sonno'
                return client.post(path, data=data)

            with patch.object(site, 'lock_booking_interval', coordinated_lock), \
                    patch.object(site.mail, 'send'), \
                    patch.object(site, '_ottieni_servizio_calendario', return_value=None):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    futures = [pool.submit(request, kind) for kind in pair]
                    try:
                        assert acquired.wait(10), [(f.result().status_code, f.result().text[:2000]) for f in futures]
                        waiting = False
                        deadline = time.monotonic() + 10
                        while time.monotonic() < deadline:
                            with engine.connect() as connection:
                                waiting = connection.execute(text(
                                    "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND NOT granted"
                                )).scalar_one() > 0
                            if waiting:
                                break
                            time.sleep(.02)
                        assert waiting, 'Second PostgreSQL transaction never waited on advisory lock'
                    finally:
                        release.set()
                    responses = [future.result(timeout=15) for future in futures]
                assert sorted(response.status_code for response in responses) == [200, 302]
                assert sum('non è più disponibile' in response.text for response in responses) == 1
            with site.app.app_context():
                assert site.Appuntamento.query.count() + site.CallSonno.query.count() == 1
                expected = 3 if site.CallSonno.query.count() else 1
                assert site.AgendaDelivery.query.count() == expected
                assert not site.AgendaDelivery.query.filter_by(state='pending').count()
                site.db.session.query(site.AgendaDelivery).delete()
                site.db.session.query(site.EmailOperativa).delete()
                site.db.session.query(site.RegistroEvento).delete()
                site.db.session.query(site.Appuntamento).delete()
                site.db.session.query(site.CallSonno).delete()
                site.db.session.commit()
        # Force the public booking to hold its shared lock before a real
        # administrative writer starts. Its conflict check must see the commit.
        for kind, activity in [('appointment', 'block'), ('call', 'course'), ('appointment', 'series')]:
            acquired = threading.Event()
            release = threading.Event()

            def hold_booking(*args):
                original_lock(*args)
                acquired.set()
                assert release.wait(10)

            def admin_request():
                client = site.app.test_client()
                with client.session_transaction() as session:
                    session.update(_user_id=str(operator_id), _fresh=True, _csrf_token='synthetic-token')
                data = dict(titolo='Test', data='2028-04-18', ora='09:00', _csrf_token='synthetic-token')
                if activity == 'block':
                    return client.post('/admin/blocco/aggiungi', data=data)
                if activity == 'course':
                    data.update(tipo='disostruzione-pediatrica', durata_ore='2')
                else:
                    data.update(tipo='birth-series', meeting_date=data['data'], meeting_start='09:00',
                                meeting_end='10:00', meeting_place='Test', meeting_topic='Test')
                return client.post('/admin/corso/aggiungi', data=data)

            with (patch.object(site, 'lock_booking_interval', hold_booking),
                  patch.object(site.mail, 'send'),
                  patch.object(site, '_ottieni_servizio_calendario', return_value=None),
                  ThreadPoolExecutor(max_workers=2) as pool):
                public = pool.submit(request, kind)
                try:
                    assert acquired.wait(5)
                    admin_write = pool.submit(admin_request)
                    deadline = time.monotonic() + 4
                    while time.monotonic() < deadline and not admin_write.done():
                        with engine.connect() as connection:
                            if connection.scalar(text(
                                "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND NOT granted"
                            )):
                                break
                        time.sleep(.02)
                    else:
                        raise AssertionError(f'No waiting writer for {activity}')
                finally:
                    release.set()
                assert public.result().status_code == 302
                assert admin_write.result().status_code == 409
            with site.app.app_context():
                assert site.Appuntamento.query.count() + site.CallSonno.query.count() == 1
                assert not any(model.query.count() for model in (
                    site.BloccoAgenda, site.Corso, site.IncontroAccompagnamento, site.PercorsoAccompagnamento))
                for model in (site.AgendaDelivery, site.EmailOperativa, site.RegistroEvento,
                              site.Appuntamento, site.CallSonno):
                    model.query.delete()
                site.db.session.commit()
        from tests.test_course_operations import test_open_day_confirmation_persists_after_public_request
        for smtp_failure in (False, True):
            with site.app.app_context():
                site.db.drop_all()
                site.db.create_all()
                with pytest.MonkeyPatch.context() as monkeypatch:
                    test_open_day_confirmation_persists_after_public_request(
                        site.app.test_client(), monkeypatch, smtp_failure)
        # Public booking and manual waitlist confirmation compete for one family seat.
        with site.app.app_context():
            site.db.drop_all()
            site.db.create_all()
            admin = site.Admin(username='open-day-qa', password=generate_password_hash('synthetic-only'))
            course = site.Corso(tipo='accompagnamento-nascita', titolo='Open day sintetico',
                data='2099-05-03', ora='10:00', stato='Aperto', capienza_massima=1)
            item = site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
                nome='Famiglia in attesa', telefono='3330000000', email='attesa@example.invalid',
                codice_fiscale='', tipo_richiesta='open_day', stato='Lista attesa', posti=0, posti_richiesti=1)
            site.db.session.add_all([admin, course, item])
            site.db.session.commit()
            admin_id, course_id, item_id = admin.id, course.id, item.id
            application_engine = site.db.engine
        started = threading.Event()
        unblock = threading.Event()
        observed = threading.Event()
        def pause_course_lock(connection, cursor, statement, parameters, context, many):
            if 'FOR UPDATE' in statement and not started.is_set():
                started.set()
                assert unblock.wait(10)
        def open_day_request(manual):
            client = site.app.test_client()
            with client.session_transaction() as session:
                session['_csrf_token'] = 'open-day-csrf'
                if manual:
                    session['_user_id'] = str(admin_id)
                    session['_fresh'] = True
            if manual:
                return client.post(f'/admin/iscrizione-corso/{item_id}/Confermato',
                    data={'_csrf_token': 'open-day-csrf', 'confirm_capacity': '1'})
            return client.post('/iscrizione-corsi/accompagnamento-nascita', data=dict(
                nome='Famiglia pubblica', telefono='3330000000', email='pubblica@example.invalid',
                data_corso=str(course_id), data_presunta_parto='2099-08-01', partner_presente='Si',
                consenso_dati_gravidanza='on', consenso_privacy='on', condizioni_corso='on',
                _csrf_token='open-day-csrf'))
        event.listen(application_engine, 'after_cursor_execute', pause_course_lock)
        try:
            with patch.object(site.mail, 'send'), ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(open_day_request, False)
                assert started.wait(10)
                second = pool.submit(open_day_request, True)
                # Verify the second request actually waits for PostgreSQL's row lock.
                deadline = time.monotonic() + 10
                waiting = False
                while time.monotonic() < deadline:
                    with engine.connect() as connection:
                        waiting = connection.execute(text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type='Lock' AND query LIKE '%FOR UPDATE%'")).scalar_one() > 0
                    if waiting:
                        break
                    time.sleep(.02)
                unblock.set()
                assert waiting
                assert first.result(timeout=15).status_code == 302
                assert second.result(timeout=15).status_code == 409
            with site.app.app_context():
                assert site.IscrizioneCorso.query.filter_by(stato='Confermato').count() == 1
                assert site._posti_attivi_corso(course_id) == 1
        finally:
            unblock.set()
            event.remove(application_engine, 'after_cursor_execute', pause_course_lock)
        print('Open day public/admin last-family-seat race passed')
        # A merge and a state change must acquire course/registration locks in
        # the same order. Pause the status request after its first actual lock,
        # let the merge wait, then release it; registration-first order deadlocks.
        with site.app.app_context():
            site.db.drop_all()
            site.db.create_all()
            admin = site.Admin(username='synthetic', password=generate_password_hash('synthetic-only'))
            source = site.Corso(tipo='baby-first-aid', titolo='Origine sintetica', data='2028-05-10',
                                ora='10:00', stato='Aperto', capienza_massima=20)
            target = site.Corso(tipo='baby-first-aid', titolo='Destinazione sintetica', data='2028-05-11',
                                ora='10:00', stato='Aperto', capienza_massima=20)
            site.db.session.add_all([admin, source, target])
            site.db.session.flush()
            item = site.IscrizioneCorso(corso=source, corso_tipo=source.tipo, corso_titolo=source.titolo,
                nome='Persona sintetica', telefono='3330000000', email='test@example.invalid',
                codice_fiscale='', stato='Lista attesa', posti=0, posti_richiesti=1)
            site.db.session.add(item)
            site.db.session.commit()
            admin_id, source_id, target_id, item_id = admin.id, source.id, target.id, item.id
            application_engine = site.db.engine
        first_lock = threading.Event()
        release_status = threading.Event()
        request_role = threading.local()

        def pause_first_lock(connection, cursor, statement, parameters, context, many):
            if getattr(request_role, 'status', False) and 'FOR UPDATE' in statement and not first_lock.is_set():
                first_lock.set()
                assert release_status.wait(10)

        def admin_request(status):
            request_role.status = status
            client = site.app.test_client()
            with client.session_transaction() as session:
                session.update(_user_id=str(admin_id), _fresh=True, _csrf_token='synthetic-token')
            path = f'/admin/iscrizione-corso/{item_id}/Confermato' if status else f'/admin/corso/{source_id}/unisci'
            return client.post(path, data={'_csrf_token': 'synthetic-token', 'corso_destinazione_id': target_id})

        event.listen(application_engine, 'after_cursor_execute', pause_first_lock)
        try:
            with patch.object(site, 'invia_email_conferma_iscrizione_corso', return_value=True), \
                    patch.object(site, 'elimina_evento_calendario_corso', return_value=True):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    status_future = pool.submit(admin_request, True)
                    assert first_lock.wait(10)
                    merge_future = pool.submit(admin_request, False)
                    try:
                        deadline = time.monotonic() + 5
                        waiting = False
                        while time.monotonic() < deadline:
                            with engine.connect() as connection:
                                waiting = connection.execute(text('SELECT count(*) FROM pg_locks WHERE NOT granted')).scalar_one() > 0
                            if waiting:
                                break
                            time.sleep(.02)
                        assert waiting, 'Merge did not wait for the other administrative transaction'
                    finally:
                        release_status.set()
                    assert status_future.result(timeout=15).status_code == 302
                    assert merge_future.result(timeout=15).status_code == 302
        finally:
            release_status.set()
            event.remove(application_engine, 'after_cursor_execute', pause_first_lock)
        with site.app.app_context():
            assert site.db.session.get(site.IscrizioneCorso, item_id).corso_id == target_id
            assert site._posti_attivi_corso(target_id) == 1
        print('3 overlapping route races passed; 2 open day PostgreSQL cases passed; admin merge/status race passed')
    finally:
        with site.app.app_context():
            site.db.session.remove()
            site.db.engine.dispose()
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


if __name__ == '__main__':
    run_probe()
