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

    from sqlalchemy import create_engine, text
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
                site.db.session.query(site.EmailOperativa).delete()
                site.db.session.query(site.RegistroEvento).delete()
                site.db.session.query(site.Appuntamento).delete()
                site.db.session.query(site.CallSonno).delete()
                site.db.session.commit()
        from tests.test_course_operations import test_open_day_confirmation_persists_after_public_request
        for smtp_failure in (False, True):
            with site.app.app_context():
                site.db.drop_all()
                site.db.create_all()
                with pytest.MonkeyPatch.context() as monkeypatch:
                    test_open_day_confirmation_persists_after_public_request(
                        site.app.test_client(), monkeypatch, smtp_failure)
        print('3 overlapping route races passed; 2 open day PostgreSQL cases passed')
    finally:
        with site.app.app_context():
            site.db.session.remove()
            site.db.engine.dispose()
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


if __name__ == '__main__':
    run_probe()
