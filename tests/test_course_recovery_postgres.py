"""D159 last-seat invitation and double-completion serialization."""
import os
from pathlib import Path
import subprocess
import sys
import pytest


@pytest.mark.skipif(not os.environ.get('BOOKING_TEST_DATABASE_URL'), reason='Disposable PostgreSQL required')
def test_recovery_races():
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
    schema = 'recovery_probe_' + uuid.uuid4().hex
    engine = create_engine(raw)
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    os.environ['PAZ_A2_TEST_DATABASE_URL'] = make_url(raw).update_query_dict(
        {'options': f'-csearch_path={schema}'}).render_as_string(hide_password=False)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import app as site
    from werkzeug.security import generate_password_hash
    from tests.billing_samples import BILLING_FORM
    from billing import read_billing_details
    site.mail.send = lambda message: None
    site.invia_email_conferma_iscrizione_corso = lambda item: True
    try:
        with site.app.app_context():
            site.db.create_all()
            admin = site.Admin(username='synthetic', password=generate_password_hash('synthetic-only'))
            original = site.Corso(tipo='incontro-sonno', titolo='Sintetico', data='2099-05-01', ora='10:00', stato='Aperto')
            target = site.Corso(tipo='incontro-sonno', titolo='Sintetico', data='2099-05-10', ora='10:00', stato='Aperto', capienza_massima=1)
            sources = [site.IscrizioneCorso(corso=original, corso_tipo=original.tipo, corso_titolo=original.titolo,
                nome='Sintetico', telefono='0000000000', email='synthetic@example.invalid', codice_fiscale='',
                stato='Annullato', posti=0, posti_richiesti=1, billing_details=read_billing_details(BILLING_FORM),
                dati_extra=site.json.dumps(dict(condizioni_corso_versione=site.course_recovery.VERSION,
                    full_cancel_d159=True, recovery_pending=True, offer_quote=site.catalog.catalog_quote('incontro-sonno')))) for _ in range(2)]
            site.db.session.add_all([admin, target, *sources]); site.db.session.commit()
            admin_id, ids, target_id = admin.id, [s.id for s in sources], target.id
        def race(paths):
            barrier = Barrier(2)
            def post(value):
                path, data = value
                client = site.app.test_client()
                with client.session_transaction() as session:
                    session['_user_id'] = str(admin_id)
                    session['_fresh'] = True
                    session['_csrf_token'] = 'synthetic-token'
                barrier.wait(timeout=10)
                return client.post(path, data=dict(data, _csrf_token='synthetic-token')).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                return list(pool.map(post, paths))
        assert race([('/admin/recuperi', dict(action='send', registration_id=id)) for id in ids]) == [302, 302]
        with site.app.app_context():
            assert site._posti_attivi_corso(target_id) == 1
            invitations = site.CourseRecoveryInvitation.query.filter(site.CourseRecoveryInvitation.sent_at.isnot(None)).all()
            assert len(invitations) == 1
            invitation_id, token = invitations[0].id, invitations[0].token
        values = dict(conditions='on', privacy='on', telefono='0000000000', email='updated@example.invalid')
        assert race([('/recupero-corso/' + token, values)] * 2) == [200, 200]
        with site.app.app_context():
            assert site._posti_attivi_corso(target_id) == 1
            assert site.IscrizioneCorso.query.filter_by(corso_id=target_id).count() == 1
            assert site.db.session.get(site.CourseRecoveryInvitation, invitation_id).completed_registration_id
        # A decline and a completion must serialize on both editions and the source.
        with site.app.app_context():
            original = site.Corso(tipo='incontro-sonno', titolo='Sintetico', data='2099-06-01', ora='10:00', stato='Aperto')
            target = site.Corso(tipo='incontro-sonno', titolo='Sintetico', data='2099-06-10', ora='10:00', stato='Aperto', capienza_massima=1)
            source = site.IscrizioneCorso(corso=original, corso_tipo=original.tipo, corso_titolo=original.titolo,
                nome='Sintetico', telefono='0000000000', email='synthetic@example.invalid', codice_fiscale='',
                stato='Annullato', posti=0, posti_richiesti=1, billing_details=read_billing_details(BILLING_FORM),
                dati_extra=site.json.dumps(dict(condizioni_corso_versione=site.course_recovery.VERSION,
                    full_cancel_d159=True, recovery_pending=True, offer_quote=site.catalog.catalog_quote('incontro-sonno'))))
            site.db.session.add_all([target, source]); site.db.session.commit()
            source_id, target_id = source.id, target.id
            with site.app.test_request_context('/admin/recuperi'):
                assert site.course_recovery_service['send_invitation'](source, target)
            invitation = site.CourseRecoveryInvitation.query.filter_by(source_registration_id=source_id).one()
            token, invitation_id = invitation.token, invitation.id
        results = race([(f'/admin/iscrizione-corso/{source_id}/gestione-quota', dict(action='decline_recovery')),
                        ('/recupero-corso/' + token, values)])
        assert results in ([302, 409], [409, 200]), results
        with site.app.app_context():
            invitation = site.db.session.get(site.CourseRecoveryInvitation, invitation_id)
            source = site.db.session.get(site.IscrizioneCorso, source_id)
            if results == [302, 409]:
                assert not invitation.completed_registration_id
                assert invitation.send_status == 'Rinunciato'
                assert not source.extra_dict()['recovery_pending']
                assert site._posti_attivi_corso(target_id) == 0
            else:
                assert invitation.completed_registration_id
                assert site._posti_attivi_corso(target_id) == 1
    finally:
        with site.app.app_context():
            site.db.session.remove()
            site.db.engine.dispose()
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


if __name__ == '__main__':
    probe()
