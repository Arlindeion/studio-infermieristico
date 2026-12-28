from datetime import timedelta
import io
import importlib
import re
import secrets
from unittest.mock import Mock

import pytest
from pypdf import PdfReader
from werkzeug.security import generate_password_hash

import app as site
import sleep_terms
from config import TestingConfig
from sleep_contracts import freeze_purchase, latest_start_record, purchase_record
from studio_models import SleepContractRecord


@pytest.fixture
def client(monkeypatch):
    site.app.config.from_object(TestingConfig)
    monkeypatch.setattr(site.mail, "send", Mock())
    monkeypatch.setattr(site, 'invia_email_alert_questionario_sonno_compilato', Mock(return_value=True))
    with site.app.app_context():
        site.db.create_all()
        yield site.app.test_client()
        site.db.session.remove()
        site.db.drop_all()


@pytest.fixture
def contract(client):
    now = site.utc_now()
    call = site.CallSonno(
        nome='Cliente sintetico', telefono='0000000000', email='cliente@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
        data='2026-12-20', ora='10:00', stato='Conclusa', formula_scelta='affiancamento',
        prezzo_centesimi=32000, metodo_pagamento='nexi', condizioni_versione=sleep_terms.SLEEP_TERMS_VERSION,
        condizioni_accettate_il=now, pagamento_confermato_il=now,
        token_questionario=secrets.token_urlsafe(48), fase_percorso='non_avviato',
    )
    site.db.session.add(call)
    site.db.session.flush()
    freeze_purchase(call, site._render_sleep_contract_pdf)
    site.db.session.commit()
    return call


def payload(client, call, choice='wait'):
    page = client.get('/questionario-sonno/' + call.token_questionario)
    return {
        '_csrf_token': re.search(r'name="_csrf_token" value="([^"]+)"', page.text)[1],
        'nome_bambino': 'Nome sintetico', 'data_nascita': '2026-04-01',
        'alimentazione': 'Dato sintetico', 'dove_dorme': 'Dato sintetico',
        'durata_difficolta': 'Dato sintetico', 'cambiamento_desiderato': 'Dato sintetico',
        'consenso_dati_sanitari': 'on', 'start_choice': choice,
        'start_choice_version': sleep_terms.SLEEP_TERMS_VERSION,
    }


@pytest.mark.parametrize('choice,early,refund', [('early', True, 27000), ('wait', False, 32000)])
def test_choice_is_saved_with_questionnaire_and_receipt(client, contract, choice, early, refund):
    page = client.get('/questionario-sonno/' + contract.token_questionario)
    assert page.text.count('name="start_choice"') == 2
    assert not re.search(r'name="start_choice"[^>]*checked', page.text)
    response = client.post('/questionario-sonno/' + contract.token_questionario,
                           data=payload(client, contract, choice), follow_redirects=True)
    assert response.status_code == 200
    assert 'inviato via email il riepilogo' in response.text
    assert 'ricevuta-avvio' not in response.text
    assert contract.avvio_anticipato is early
    assert bool(contract.avvio_anticipato_accettato_il) is early
    assert site._rimborso_sonno_centesimi(contract) == refund
    record = latest_start_record(contract)
    assert record.snapshot()['choice'] == choice
    assert record.recorded_at == contract.questionario.compilato_il
    if early:
        assert contract.fase_percorso == 'diario_in_lavorazione'
    else:
        assert site._data_avvio_lavoro_sonno(contract) > site.utc_now()
        assert contract.fase_percorso == 'non_avviato'
    receipt = client.get('/questionario-sonno/' + contract.token_questionario + '/ricevuta-avvio')
    assert receipt.status_code == 404
    email = site.EmailOperativa.query.filter_by(entita_tipo='CallSonno', entita_id=contract.id).one()
    assert email.destinatario == contract.email
    assert record.snapshot()['declaration'] in email.corpo
    assert record.snapshot()['label'] in email.corpo
    assert 'Nome sintetico' not in email.corpo and 'Dato sintetico' not in email.corpo
    assert contract.token_questionario not in email.corpo
    assert 'Nome sintetico' not in record.snapshot_json
    assert 'cliente@example.invalid' not in record.snapshot_json
    site.invia_email_alert_questionario_sonno_compilato.assert_called_once()


@pytest.mark.parametrize('choice', ['', 'yes', 'on'])
def test_missing_or_invalid_choice_cannot_start_work(client, contract, choice):
    response = client.post('/questionario-sonno/' + contract.token_questionario,
                           data=payload(client, contract, choice))
    assert response.status_code == 400
    assert contract.questionario is None
    assert contract.avvio_anticipato is False
    assert SleepContractRecord.query.filter_by(kind='start_choice').count() == 0


def test_after_fourteen_days_does_not_invent_an_early_request(client, contract):
    contract.pagamento_confermato_il = site.utc_now() - timedelta(days=15)
    site.db.session.commit()
    page = client.get('/questionario-sonno/' + contract.token_questionario)
    assert 'name="start_choice"' not in page.text
    response = client.post('/questionario-sonno/' + contract.token_questionario,
                           data=payload(client, contract, 'early'))
    assert response.status_code == 302
    assert not contract.avvio_anticipato
    assert latest_start_record(contract).snapshot()['choice'] == 'elapsed'


def test_legacy_invitation_does_not_invent_a_withdrawal_deadline(client, contract):
    old_consent = site.utc_now() - timedelta(days=1)
    contract.pagamento_confermato_il = None
    contract.condizioni_versione = None
    contract.questionario_inviato_il = site.utc_now()
    contract.avvio_anticipato = True
    contract.avvio_anticipato_accettato_il = old_consent
    site.db.session.commit()
    response = client.post('/questionario-sonno/' + contract.token_questionario,
                           data=payload(client, contract))
    assert response.status_code == 302
    assert contract.avvio_anticipato
    assert contract.avvio_anticipato_accettato_il == old_consent
    record = latest_start_record(contract)
    assert record.snapshot()['choice'] == 'legacy'
    assert record.snapshot()['label'] == 'Autorizzazioni precedenti conservate'
    assert 'Periodo di attesa già trascorso' not in record.snapshot_json


def test_repeated_submission_cannot_overwrite_choice(client, contract):
    data = payload(client, contract, 'wait')
    client.post('/questionario-sonno/' + contract.token_questionario, data=data)
    client.post('/questionario-sonno/' + contract.token_questionario, data={**data, 'start_choice': 'early'})
    assert not contract.avvio_anticipato
    assert SleepContractRecord.query.filter_by(kind='start_choice').count() == 1
    assert site.EmailOperativa.query.count() == 1
    site.invia_email_alert_questionario_sonno_compilato.assert_called_once()


def test_stale_questionnaire_declaration_is_not_recorded_as_current(client, contract):
    data = {**payload(client, contract, 'early'), 'start_choice_version': '2026-12-12'}
    assert client.post('/questionario-sonno/' + contract.token_questionario, data=data).status_code == 400
    assert contract.questionario is None
    assert latest_start_record(contract) is None


def test_purchase_copy_and_pdf_survive_later_source_and_practice_changes(client, contract, monkeypatch):
    record = purchase_record(contract)
    frozen_json, frozen_pdf = record.snapshot_json, record.pdf_content
    assert frozen_pdf.startswith(b'%PDF')
    pdf_text = '\n'.join(page.extract_text() for page in PdfReader(io.BytesIO(frozen_pdf)).pages)
    assert 'finalità' in pdf_text and 'è un servizio' in pdf_text
    contract.prezzo_centesimi = 7500
    contract.formula_scelta = 'mirata'
    site.db.session.commit()
    monkeypatch.setattr(sleep_terms, 'SLEEP_TERMS_SECTIONS', [])
    assert site.crea_pdf_condizioni_sonno(contract) == frozen_pdf
    assert record.snapshot_json == frozen_json
    with pytest.raises(ValueError, match='Aggiornare versione'):
        sleep_terms.verify_current_archive()


def test_contract_records_reject_orm_updates(client, contract):
    record = purchase_record(contract)
    original = record.snapshot_json
    record.snapshot_json = '{}'
    with pytest.raises(ValueError, match='append-only'):
        site.db.session.commit()
    site.db.session.rollback()
    assert site.db.session.get(SleepContractRecord, record.id).snapshot_json == original


def test_historical_releases_never_fall_back_to_current_terms():
    old = sleep_terms.sections_for_version('2026-12-12')
    assert 'Prima del pagamento' in old[4]['paragraphs'][1]
    assert 'Al momento dell’invio del questionario' in sleep_terms.sections_for_version(sleep_terms.SLEEP_TERMS_VERSION)[4]['paragraphs'][1]
    with pytest.raises(ValueError, match='non disponibile'):
        sleep_terms.sections_for_version('2026-01-01')
    sleep_terms.verify_current_archive()


def test_admin_download_requires_login_and_matching_practice(client, contract):
    record = purchase_record(contract)
    path = f'/admin/call-sonno/{contract.id}/copie/{record.id}'
    assert client.get(path).status_code == 302
    admin = site.Admin(username='terms-synthetic', password=generate_password_hash('synthetic-password'))
    site.db.session.add(admin)
    site.db.session.commit()
    login = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login.text)[1]
    client.post('/admin/login', data={'_csrf_token': csrf, 'username': admin.username, 'password': 'synthetic-password'})
    response = client.get(path)
    assert response.status_code == 200
    assert response.data == record.pdf_content
    assert client.get(f'/admin/call-sonno/{contract.id + 1}/copie/{record.id}').status_code == 404


def test_email_attaches_the_saved_pdf_and_explains_later_choice(client, contract, monkeypatch):
    sender = Mock(return_value=True)
    monkeypatch.setattr(site, '_invia_email_tracciata', sender)
    with site.app.test_request_context():
        assert site.invia_email_questionario_sonno(contract)
    message = sender.call_args.args[0]
    assert 'Nel questionario sceglierai' in message.body
    assert message.attachments[0].data == purchase_record(contract).pdf_content


def test_archive_guard_covers_the_exact_start_declaration(monkeypatch):
    monkeypatch.setattr(sleep_terms, 'SLEEP_START_DECLARATION', 'Changed without a new version')
    with pytest.raises(ValueError, match='Aggiornare versione'):
        sleep_terms.verify_current_archive()


def test_release_freezer_refuses_to_replace_an_existing_release(tmp_path, monkeypatch):
    from tools import freeze_sleep_terms
    monkeypatch.setattr(freeze_sleep_terms, 'ARCHIVE_DIR', tmp_path)
    path = freeze_sleep_terms.freeze()
    previous = path.read_bytes()
    monkeypatch.setattr(freeze_sleep_terms, 'SLEEP_TERMS_SECTIONS', [])
    with pytest.raises(ValueError, match='Non sovrascrivere'):
        freeze_sleep_terms.freeze()
    assert path.read_bytes() == previous


def test_downgrade_cannot_drop_accepted_contracts(client, contract, monkeypatch):
    migration = importlib.import_module('migrations.versions.b126c0a12001_sleep_contract_records')
    with site.db.engine.connect() as connection:
        monkeypatch.setattr(migration.op, 'get_bind', lambda: connection)
        with pytest.raises(RuntimeError, match='Conservare le copie contrattuali'):
            migration.downgrade()
    assert SleepContractRecord.query.filter_by(kind='purchase').count() == 1
