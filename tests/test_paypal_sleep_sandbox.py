import re
import secrets
from unittest.mock import Mock
from werkzeug.security import generate_password_hash

import pytest

import app as site
from tests.billing_samples import BILLING_FORM
from config import TestingConfig, PayPalSandboxConfig
from paypal_sandbox_gateway import PayPalError, PayPalSandboxClient, amount_in_cents


@pytest.fixture
def client(monkeypatch):
    site.app.config.from_object(TestingConfig)
    monkeypatch.setitem(site.app.config, 'PAYPAL_SANDBOX_ENABLED', True)
    monkeypatch.setitem(site.app.config, 'PAYPAL_SANDBOX_ISOLATED', True)
    monkeypatch.setitem(site.app.config, 'PAYPAL_SANDBOX_CLIENT_ID', 'synthetic-client-id')
    monkeypatch.setitem(site.app.config, 'PAYPAL_SANDBOX_CLIENT_SECRET', 'synthetic-client-secret')
    with site.app.app_context():
        site.db.create_all()
        site.paypal_sleep_sandbox['attempts'].clear()
        yield site.app.test_client()
        site.paypal_sleep_sandbox['attempts'].clear()
        site.db.session.remove()
        site.db.drop_all()


@pytest.fixture
def proposal(client):
    call = site.CallSonno(
        nome='Famiglia di prova', telefono='0000000000', email='prova@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
        data='2026-12-01', ora='10:00', stato='Conclusa', proposta_tipo='percorso',
        proposta_token=secrets.token_urlsafe(48), proposta_scade_il=site.utc_now() + site.timedelta(days=7),
    )
    site.db.session.add(call)
    site.db.session.commit()
    return call


def payment(proposal):
    return site.paypal_sleep_sandbox['latest'](proposal.id)


def gateway_order(p, status='COMPLETED'):
    value = f'{p.amount_cents / 100:.2f}'
    return {
        'id': 'TESTORDER123456789', 'intent': 'CAPTURE', 'status': status,
        'payment_source': {'paypal': {}},
        'purchase_units': [{
            'reference_id': p.reference, 'custom_id': p.reference,
            'payee': {'merchant_id': 'TESTMERCHANT'},
            'amount': {'value': value, 'currency_code': 'EUR'},
            'payments': {'captures': [{'id': 'TESTCAPTURE12345', 'status': 'COMPLETED',
                                      'amount': {'value': value, 'currency_code': 'EUR'}}]},
        }],
    }


@pytest.fixture
def gateway(proposal, monkeypatch):
    create = Mock(side_effect=lambda *args: gateway_order(payment(proposal), 'CREATED'))
    get = Mock(side_effect=lambda *args: gateway_order(payment(proposal)))
    capture = Mock(return_value={})
    sender = Mock(return_value=True)
    monkeypatch.setattr(PayPalSandboxClient, 'create_order', create)
    monkeypatch.setattr(PayPalSandboxClient, 'get_order', get)
    monkeypatch.setattr(PayPalSandboxClient, 'capture_order', capture)
    monkeypatch.setattr(site, 'invia_email_questionario_sonno', sender)
    return create, get, capture, sender


def prepare(client, proposal, **changes):
    url = '/offerta-sonno/' + proposal.proposta_token
    page = client.get(url + '?modifica=1').text
    token = re.search(r'name="_csrf_token" value="([^"]+)"', page).group(1)
    form = {**BILLING_FORM, '_csrf_token': token, 'formula_scelta': 'percorso',
            'metodo_pagamento': 'paypal_sandbox', 'condizioni_sonno': 'on',
            'terms_version': site.SLEEP_TERMS_VERSION}
    form.update(changes)
    return client.post(url, data=form)


def post(client, p, action, body=None, csrf=True):
    with client.session_transaction() as s:
        s.setdefault('_csrf_token', secrets.token_hex(32))
        token = s['_csrf_token']
    return client.post(f'/payments/paypal/sandbox/checkout/{p.access_token}/{action}',
                       json=body or {}, headers={'X-CSRF-Token': token} if csrf else {})


def test_only_paypal_rate_choice_and_invoice_snapshot(client, proposal, gateway):
    page = client.get('/offerta-sonno/' + proposal.proposta_token).text
    assert 'value="paypal_sandbox"' in page
    assert 'value="bonifico"' not in page and 'value="nexi_sandbox"' not in page
    assert prepare(client, proposal, prezzo_centesimi='1').status_code == 303
    p = payment(proposal)
    assert p.amount_cents == 20000
    assert p.billing_details['street'] == BILLING_FORM['billing_street']
    assert proposal.pagamento_confermato_il is None
    gateway[0].assert_not_called()
    checkout = client.get('/payments/paypal/sandbox/checkout/' + p.access_token)
    assert 'synthetic-client-secret' not in checkout.text
    assert 'paypal-sleep-sandbox.js' in checkout.text
    assert 'no-store' in checkout.headers['Cache-Control']


def test_v6_checkout_uses_sandbox_sdk_and_omits_capture_controls(client, proposal, gateway):
    prepare(client, proposal)
    p = payment(proposal)
    page = client.get('/payments/paypal/sandbox/checkout/' + p.access_token + '?sdk=v6').text
    assert 'https://www.sandbox.paypal.com/web-sdk/v6/core' in page
    assert 'paypal-sleep-sandbox-v6.js' in page
    assert 'https://www.paypal.com/sdk/js?' not in page
    assert '<paypal-pay-later-button hidden>' in page
    assert 'id="paypal-sandbox-recheck"' not in page
    assert 'synthetic-client-secret' not in page
    gateway[0].assert_not_called()


@pytest.mark.parametrize('changes', [{'_csrf_token': 'wrong'}, {'condizioni_sonno': ''},
                                    {'billing_street': ''}, {'metodo_pagamento': 'bonifico'},
                                    {'metodo_pagamento': 'nexi_sandbox'}, {'formula_scelta': 'mirata'}])
def test_invalid_choice_does_not_create_attempt(client, proposal, gateway, changes):
    assert prepare(client, proposal, **changes).status_code == 400
    assert payment(proposal) is None
    gateway[0].assert_not_called()


@pytest.mark.parametrize('key,value', [
    ('PAYPAL_SANDBOX_ENABLED', False), ('PAYPAL_SANDBOX_ISOLATED', False),
    ('APP_ENV', 'production'), ('APP_ENV', 'staging'), ('MAIL_SUPPRESS_SEND', False),
    ('GOOGLE_CALENDAR_ID', 'synthetic'), ('NEXI_SANDBOX_ENABLED', True),
    ('SQLALCHEMY_DATABASE_URI', 'sqlite:///other.db'), ('PUBLIC_SITE_MODE', 'showcase'),
])
def test_endpoints_fail_closed(client, proposal, monkeypatch, key, value):
    monkeypatch.setitem(site.app.config, key, value)
    response = client.get('/payments/paypal/sandbox/checkout/' + 'a' * 64)
    assert response.status_code in {401, 404, 503}


def test_create_and_capture_are_csrf_protected_and_idempotent(client, proposal, gateway):
    prepare(client, proposal)
    p = payment(proposal)
    assert post(client, p, 'order', csrf=False).status_code == 400
    for _ in range(2):
        assert post(client, p, 'order').json['orderId'] == 'TESTORDER123456789'
    gateway[0].assert_called_once()
    assert post(client, p, 'capture', {'orderId': p.order_id}, csrf=False).status_code == 400
    for _ in range(2):
        result = post(client, p, 'capture', {'orderId': p.order_id})
        assert result.json == {'status': 'confirmed', 'installments_verified': False}
    assert proposal.stato_pagamento == 'Confermato'
    assert proposal.token_questionario
    gateway[3].assert_called_once()
    assert p.evidence['installments_verified'] is False
    assert 'non sono verificate' in client.get('/payments/paypal/sandbox/checkout/' + p.access_token).text


def test_approved_order_is_captured_then_independently_verified(client, proposal, gateway):
    prepare(client, proposal)
    p = payment(proposal)
    post(client, p, 'order')
    gateway[1].side_effect = [gateway_order(p, 'APPROVED'), gateway_order(p)]
    assert post(client, p, 'capture', {'orderId': p.order_id}).status_code == 200
    gateway[2].assert_called_once_with(p.order_id, p.reference)


@pytest.mark.parametrize('change', ['amount', 'currency', 'merchant', 'custom_id', 'pending', 'capture_amount', 'duplicate_capture'])
def test_mismatch_or_pending_never_confirms(client, proposal, gateway, change):
    prepare(client, proposal)
    p = payment(proposal)
    post(client, p, 'order')
    order = gateway_order(p)
    unit = order['purchase_units'][0]
    if change == 'amount': unit['amount']['value'] = '1.00'
    if change == 'currency': unit['amount']['currency_code'] = 'USD'
    if change == 'merchant': unit['payee']['merchant_id'] = 'OTHER'
    if change == 'custom_id': unit['custom_id'] = 'OTHER'
    if change == 'pending': unit['payments']['captures'][0]['status'] = 'PENDING'
    if change == 'capture_amount': unit['payments']['captures'][0]['amount']['value'] = '1.00'
    if change == 'duplicate_capture': unit['payments']['captures'] *= 2
    gateway[1].side_effect = None
    gateway[1].return_value = order
    assert post(client, p, 'capture', {'orderId': p.order_id}).status_code == 502
    assert proposal.pagamento_confermato_il is None
    gateway[3].assert_not_called()


def test_revoked_proposal_is_not_captured(client, proposal, gateway):
    prepare(client, proposal)
    p = payment(proposal)
    post(client, p, 'order')
    proposal.proposta_revocata_il = site.utc_now()
    site.db.session.commit()
    assert post(client, p, 'capture', {'orderId': p.order_id}).status_code == 409
    gateway[2].assert_not_called()


def test_missing_create_response_reuses_idempotency_reference(client, proposal, gateway):
    prepare(client, proposal)
    p = payment(proposal)
    gateway[0].side_effect = PayPalError()
    for _ in range(2): assert post(client, p, 'order').status_code == 502
    assert gateway[0].call_args_list[0] == gateway[0].call_args_list[1]


def test_invoice_snapshot_is_visible_only_in_admin_detail(client, proposal, gateway):
    prepare(client, proposal)
    detail = f'/admin/pratica/CallSonno/{proposal.id}'
    assert client.get(detail).status_code == 302
    site.db.session.add(site.Admin(username='synthetic-admin', password=generate_password_hash('synthetic-password')))
    site.db.session.commit()
    page = client.get('/admin/login').text
    token = re.search(r'name="_csrf_token" value="([^"]+)"', page).group(1)
    client.post('/admin/login', data={'_csrf_token': token, 'username': 'synthetic-admin', 'password': 'synthetic-password'})
    response = client.get(detail)
    assert response.status_code == 200
    assert 'Fatturazione PayPal di prova' in response.text
    assert BILLING_FORM['billing_street'] in response.text


def test_email_failure_keeps_verified_payment(client, proposal, gateway):
    prepare(client, proposal)
    p = payment(proposal)
    post(client, p, 'order')
    gateway[3].side_effect = RuntimeError('synthetic mail failure')
    assert post(client, p, 'capture', {'orderId': p.order_id}).status_code == 200
    assert proposal.pagamento_confermato_il is not None
    assert payment(proposal).status == 'confirmed'


def test_foreign_order_and_unknown_reference_cannot_be_captured(client, proposal, gateway):
    prepare(client, proposal)
    p = payment(proposal)
    post(client, p, 'order')
    assert post(client, p, 'capture', {'orderId': 'FOREIGNORDER1234'}).status_code == 400
    assert client.get('/payments/paypal/sandbox/checkout/' + 'x' * 64).status_code == 404
    gateway[2].assert_not_called()


def test_transport_uses_sandbox_only_and_stable_request_id():
    client = PayPalSandboxClient('synthetic-id', 'synthetic-secret')
    client._request = Mock(side_effect=[{'access_token': 'synthetic-token'}, {'id': 'TESTORDER123456789'}])
    client.create_order('synthetic-reference', 20000, 'http://127.0.0.1:5059', '/checkout/test')
    call = client._request.call_args
    import json
    payload = json.loads(call.args[2])
    assert payload['purchase_units'][0]['amount'] == {'currency_code': 'EUR', 'value': '200.00'}
    assert 'email_address' not in payload['payment_source']['paypal']
    assert call.args[3]['PayPal-Request-Id'] == 'synthetic-reference-create'
    from paypal_sandbox_gateway import SANDBOX_API
    assert SANDBOX_API == 'https://api-m.sandbox.paypal.com'


@pytest.mark.parametrize('value', ['NaN', 'Infinity', '-1', '1.001', None, True])
def test_invalid_amounts_are_rejected(value):
    with pytest.raises(PayPalError): amount_in_cents(value)


def test_config_never_enables_real_payment_endpoints():
    assert TestingConfig.PAYPAL_SANDBOX_ENABLED is False
    assert PayPalSandboxConfig.NEXI_SANDBOX_ENABLED is False
    assert PayPalSandboxConfig.SQLALCHEMY_DATABASE_URI == 'sqlite:///:memory:'
    assert PayPalSandboxConfig.GOOGLE_CALENDAR_ID is None
