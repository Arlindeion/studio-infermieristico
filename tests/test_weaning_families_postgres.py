"""Opt-in child-capacity and one-use credit races on a disposable PostgreSQL schema."""
import os
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.skipif(not os.environ.get('BOOKING_TEST_DATABASE_URL'), reason='Requires disposable PostgreSQL.')
def test_weaning_capacity_and_credit_races():
    env = dict(os.environ, FLASK_ENV='paz_a2_postgres_testing', DISABLE_SCHEDULER='true',
               PYTHON_DOTENV_DISABLED='1')
    result = subprocess.run([sys.executable, str(Path(__file__).resolve())],
                            env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Child capacity and single-use credit races passed' in result.stdout


def run_probe():
    import json
    import re
    import threading
    import uuid
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime
    from unittest.mock import patch

    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    raw = os.environ['BOOKING_TEST_DATABASE_URL']
    assert raw.startswith('postgresql+psycopg://')
    engine = create_engine(raw)
    schema = 'weaning_probe_' + uuid.uuid4().hex
    with engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    os.environ['PAZ_A2_TEST_DATABASE_URL'] = make_url(raw).update_query_dict(
        {'options': f'-csearch_path={schema}'}).render_as_string(hide_password=False)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import app as site
    from course_workshops import weaning_details
    from weaning_families import new_family
    from tests.billing_samples import BILLING_FORM
    from werkzeug.security import generate_password_hash

    try:
        with site.app.app_context():
            site.db.create_all()
            source = site.Corso(tipo='laboratorio-infanzia', weaning=True, titolo='Origine sintetica',
                data='2099-05-10', ora='10:00', stato='Aperto', capienza_massima=8)
            target = site.Corso(tipo=source.tipo, weaning=True, titolo='Successiva sintetica',
                data='2099-05-17', ora='10:00', stato='Aperto', capienza_massima=8)
            admin = site.Admin(username='synthetic', password=generate_password_hash('synthetic-only'))
            site.db.session.add_all([source, target, admin]);site.db.session.flush()
            occupied = site.IscrizioneCorso(corso=source,corso_tipo=source.tipo,corso_titolo=source.titolo,
                nome='Occupazione sintetica',telefono='',codice_fiscale='',stato='Confermato',posti=7)
            site.db.session.add(occupied);site.db.session.commit()
            source_id,target_id,admin_id=source.id,target.id,admin.id

        barrier=threading.Barrier(2)
        original_limit=site.online_seat_limit
        request_state=threading.local()
        def coordinated_limit(course):
            limit=original_limit(course)
            if not getattr(request_state,'started',False):
                request_state.started=True
                barrier.wait(timeout=10)
            return limit
        values=dict(BILLING_FORM,nome='Famiglia sintetica',telefono='3330000000',email='test@example.invalid',
            codice_fiscale='SYNTHETIC0000',data_corso=str(source_id),partecipazione='Iscrizione individuale',
            weaning_adults='1',weaning_children='1',age_months='9',weaning_started='No',known_allergies='No',
            allergy_consent='on',weaning_declaration='on',condizioni_corso='on',consenso_privacy='on')
        def public_request():
            client=site.app.test_client()
            with client.session_transaction() as session:session['_csrf_token']='synthetic-token'
            return client.post('/iscrizione-corsi/svezzamento',data=dict(values,_csrf_token='synthetic-token'))
        with patch.object(site,'online_seat_limit',coordinated_limit), \
                patch.object(site,'invia_email_alert_nuova_iscrizione',return_value=True):
            with ThreadPoolExecutor(max_workers=2) as pool:
                responses=list(pool.map(lambda unused:public_request(),range(2)))
        assert all(response.status_code==302 for response in responses), [(response.status_code, re.findall(r'data-course-form-error[\s\S]*?</div>', response.text)) for response in responses]
        with site.app.app_context():
            assert site._posti_attivi_corso(source_id)==8
            assert site.IscrizioneCorso.query.filter_by(corso_id=source_id,stato='Lista attesa').count()==1
            for existing in site.IscrizioneCorso.query.filter_by(corso_id=source_id):
                existing.stato='Annullato';existing.posti=0
            person=site._crea_persona_v2_da_snapshot('Persona sintetica','3330000000','test@example.invalid')
            children_form=dict(weaning_adults='2',weaning_children='2',age_months='9',weaning_started='No',
                known_allergies='No',child_2_age_months='10',child_2_weaning_started='No',
                child_2_known_allergies='No',allergy_consent='on',weaning_declaration='on')
            details=weaning_details(children_form,datetime(2026,12,13))
            source_quote=site.catalog.catalog_quote('svezzamento',2,children=2)
            target_quote=site.catalog.catalog_quote('svezzamento',2,children=1)
            registrations=[]
            for course_id,quote,detail in [(source_id,source_quote,details),(target_id,target_quote,
                    dict(details,child_count=1,children=details['children'][:1]))]:
                extra=dict(weaning=detail,weaning_family=new_family(detail,quote,'Acconto saldato'),
                           offer_quote=quote,balance_cents=quote['balance_cents'])
                item=site.IscrizioneCorso(corso_id=course_id,corso_tipo='laboratorio-infanzia',
                    corso_titolo='Laboratorio sintetico',persona_v2=person,nome='Persona sintetica',
                    telefono='',codice_fiscale='',stato='Confermato',posti=len(detail['children']),
                    posti_richiesti=len(detail['children']),dati_extra=json.dumps(extra))
                site.db.session.add(item);registrations.append(item)
            site.db.session.commit()
            source_item_id,target_item_id=[item.id for item in registrations]
        def admin_request(action,**fields):
            client=site.app.test_client()
            with client.session_transaction() as session:
                session.update(_user_id=str(admin_id),_fresh=True,_csrf_token='synthetic-token')
            return client.post(f'/admin/iscrizione-corso/{source_item_id}/gestione-quota',
                data=dict(action=action,_csrf_token='synthetic-token',**fields))
        assert admin_request('reduce_weaning',adults='2',children=['1'],notice='yes').status_code==302
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses=list(pool.map(lambda unused:admin_request('apply_weaning_credit',
                credit_index='0',target_id=str(target_item_id)),range(2)))
        assert sorted(response.status_code for response in responses)==[302,409]
        with site.app.app_context():
            target=site.db.session.get(site.IscrizioneCorso,target_item_id)
            assert target.extra_dict()['balance_cents']==1000
            assert len(target.extra_dict()['weaning_credits_received'])==1
        print('Child capacity and single-use credit races passed')
    finally:
        with site.app.app_context():
            site.db.session.remove()
            site.db.engine.dispose()
        with engine.begin() as connection:connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


if __name__=='__main__':
    run_probe()
