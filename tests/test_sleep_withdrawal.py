import re
from datetime import timedelta
from unittest.mock import Mock
from werkzeug.security import generate_password_hash

import pytest

import app as site
from config import TestingConfig
from studio_models import SleepWithdrawal


@pytest.fixture
def client(monkeypatch):
    site.app.config.from_object(TestingConfig)
    monkeypatch.setitem(site.app.config, 'MAIL_ADMIN_RECIPIENT', 'studio@example.invalid')
    monkeypatch.setattr(site, '_invia_email_tracciata', Mock(return_value=True))
    with site.app.app_context():
        site.db.create_all()
        yield site.app.test_client()
        site.db.session.remove()
        site.db.drop_all()


def form(client):
    response = client.get('/recesso-sonno')
    return {
        '_csrf_token': re.search(r'name="_csrf_token" value="([^"]+)"', response.text)[1],
        'submission_token': re.search(r'name="submission_token" value="([^"]+)"', response.text)[1],
        'requester_name': 'Cliente sintetico',
        'requester_email': 'cliente@example.invalid',
        'contract_reference': 'Percorso 200 EUR, acquisto sintetico',
        'action': 'confirm',
    }


def test_preview_and_edit_do_not_submit_or_send(client):
    values = form(client)
    response = client.post('/recesso-sonno', data={**values, 'action': 'preview'})
    assert response.status_code == 200
    assert 'Conferma recesso' in response.text
    response = client.post('/recesso-sonno', data={**values, 'action': 'edit'})
    assert 'Continua alla conferma' in response.text
    assert SleepWithdrawal.query.count() == 0
    site._invia_email_tracciata.assert_not_called()


def test_committed_before_email_and_replay_preserves_first_declaration(client, monkeypatch):
    messages = []

    def send(message, kind, item_id):
        assert kind == 'SleepWithdrawal'
        assert site.db.session.get(SleepWithdrawal, item_id) is not None
        messages.append(message)
        return True

    monkeypatch.setattr(site, '_invia_email_tracciata', send)
    values = form(client)
    response = client.post('/recesso-sonno', data=values)
    assert response.status_code == 303
    location = response.headers['Location']
    replay = client.post('/recesso-sonno', data={**values, 'contract_reference': 'Changed'})
    assert replay.headers['Location'] == location
    assert SleepWithdrawal.query.count() == 1
    assert SleepWithdrawal.query.one().contract_reference == values['contract_reference']
    assert len(messages) == 2
    receipt = client.get(location)
    assert 'RS-1' in receipt.text
    download = client.get(location + '/scarica')
    assert 'attachment' in download.headers['Content-Disposition']
    assert values['contract_reference'] in download.text
    assert 'UTC' in download.text
    assert 'no-store' in download.headers['Cache-Control']
    assert download.headers['Referrer-Policy'] == 'no-referrer'


@pytest.mark.parametrize('outcome', [False, RuntimeError('synthetic SMTP failure')])
def test_email_failure_never_loses_declaration_or_retries_on_replay(client, monkeypatch, outcome):
    sender = Mock(side_effect=outcome) if isinstance(outcome, Exception) else Mock(return_value=outcome)
    monkeypatch.setattr(site, '_invia_email_tracciata', sender)
    values = form(client)
    response = client.post('/recesso-sonno', data=values)
    assert response.status_code == 303
    item = SleepWithdrawal.query.one()
    assert item.receipt_state == item.alert_state == 'review'
    assert 'Scarica subito' in client.get(response.headers['Location']).text
    client.post('/recesso-sonno', data=values)
    assert sender.call_count == 2
    events = site.RegistroEvento.query.filter_by(categoria='recesso_sonno').all()
    assert len(events) == 2
    assert all(values['requester_email'] not in event.messaggio for event in events)


@pytest.mark.parametrize('changes', [
    {'_csrf_token': ''}, {'submission_token': 'forged'},
    {'requester_name': ''}, {'requester_name': 'x' * 181},
    {'requester_email': 'bad'}, {'requester_email': 'a@example.invalid\r\nBcc: other'},
    {'contract_reference': ''}, {'contract_reference': 'x' * 256},
])
def test_invalid_requests_do_not_persist(client, changes):
    response = client.post('/recesso-sonno', data={**form(client), **changes})
    assert response.status_code == 400
    assert SleepWithdrawal.query.count() == 0
    site._invia_email_tracciata.assert_not_called()


def test_escaped_preview_and_unknown_receipts_do_not_disclose_contracts(client):
    values = {**form(client), 'contract_reference': '<script>alert(1)</script>', 'action': 'preview'}
    response = client.post('/recesso-sonno', data=values)
    assert '&lt;script&gt;' in response.text
    assert '<script>alert(1)</script>' not in response.text
    assert client.get('/recesso-sonno/ricevuta/unknown').status_code == 404
    assert client.get('/recesso-sonno/ricevuta/unknown/scarica').status_code == 404
    assert client.get('/admin/recessi-sonno').status_code in {302, 401}


def test_conditions_link_and_form_remain_available_in_showcase(client, monkeypatch):
    monkeypatch.setitem(site.app.config, 'PUBLIC_SITE_MODE', 'showcase')
    assert 'href="/recesso-sonno"' in client.get('/condizioni-consulenza-sonno').text
    values = form(client)
    response = client.post('/recesso-sonno', data=values)
    assert response.status_code == 303
    assert client.get(response.headers['Location']).status_code == 200


def test_retention_removes_only_expired_declarations(client):
    values = form(client)
    client.post('/recesso-sonno', data=values)
    item = SleepWithdrawal.query.one()
    now = site.utc_now()
    site.applica_conservazione_privacy(now)
    assert SleepWithdrawal.query.count() == 1
    item.submitted_at = now - timedelta(days=731)
    site.db.session.commit()
    site.applica_conservazione_privacy(now)
    assert SleepWithdrawal.query.count() == 0


def test_admin_can_read_declarations_without_changing_booking_or_payment(client):
    client.post('/recesso-sonno', data=form(client))
    admin = site.Admin(username='withdrawal-review-synthetic', password=generate_password_hash('synthetic-password'))
    site.db.session.add(admin)
    site.db.session.commit()
    login = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login.text)[1]
    client.post('/admin/login', data={'_csrf_token': csrf,
                                    'username': admin.username, 'password': 'synthetic-password'})
    legacy = client.get('/admin/recessi-sonno?page=1')
    assert legacy.status_code == 302
    assert legacy.headers['Location'] == '/admin/sonno/recessi?page=1'
    response = client.get('/admin/sonno/recessi')
    assert response.status_code == 200
    assert 'Cliente sintetico' in response.text
    assert 'Inviata' in response.text
    assert 'Torna alla Dashboard Sonno' in response.text
    assert 'css/admin.css' in response.text
    assert site.CallSonno.query.count() == 0
    assert site.NexiPaymentAttempt.query.count() == 0
