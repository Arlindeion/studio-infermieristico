"""Receipt double submission and correction serialization on disposable PostgreSQL."""
import os
from pathlib import Path
import subprocess
import sys
import pytest


@pytest.mark.skipif(not os.environ.get('BOOKING_TEST_DATABASE_URL'), reason='Disposable PostgreSQL required')
def test_receipt_races():
    result = subprocess.run([sys.executable, str(Path(__file__).resolve())],
        env=dict(os.environ, FLASK_ENV='paz_a2_postgres_testing', DISABLE_SCHEDULER='true'),
        capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr


def probe():
    import uuid
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url
    raw = os.environ['BOOKING_TEST_DATABASE_URL']
    schema = 'receipts_probe_' + uuid.uuid4().hex
    engine = create_engine(raw)
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    os.environ['PAZ_A2_TEST_DATABASE_URL'] = make_url(raw).update_query_dict(
        {'options': f'-csearch_path={schema}'}).render_as_string(hide_password=False)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import app as site
    from werkzeug.security import generate_password_hash
    try:
        with site.app.app_context():
            site.db.create_all()
            admin = site.Admin(username='synthetic', password=generate_password_hash('synthetic-only'))
            course = site.Corso(tipo='incontro-sonno', titolo='Sintetico', data='2099-05-10', stato='Aperto')
            item = site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
                nome='Sintetico', telefono='', codice_fiscale='', stato='Confermato', posti=1,
                dati_extra=site.json.dumps(dict(offer_quote=site.catalog.catalog_quote('incontro-sonno'), balance_cents=2000)))
            site.db.session.add_all([admin, item]); site.db.session.commit()
            admin_id, item_id = admin.id, item.id
        def race(values):
            barrier = Barrier(2)
            def post(_):
                client = site.app.test_client()
                with client.session_transaction() as session:
                    session['_user_id'] = str(admin_id)
                    session['_fresh'] = True
                    session['_csrf_token'] = 'synthetic-token'
                barrier.wait(timeout=10)
                return client.post(f'/admin/iscrizione-corso/{item_id}/incasso',
                    data=dict(values, _csrf_token='synthetic-token')).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                return sorted(pool.map(post, range(2)))
        assert race(dict(action='settle', method='POS')) == [302, 409]
        with site.app.app_context():
            record = site.CourseReceipt.query.one()
            record_id = record.id
        assert race(dict(action='correct', operation_id=record_id, reason='Errore sintetico')) == [302, 409]
        with site.app.app_context():
            assert site.CourseReceipt.query.count() == 2
            assert site.course_receipts.balance(site.db.session.get(site.IscrizioneCorso, item_id)) == 2000
            site.db.session.remove(); site.db.engine.dispose()
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


if __name__ == '__main__':
    probe()
