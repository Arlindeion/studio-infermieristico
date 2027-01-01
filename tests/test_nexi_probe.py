import re
from unittest.mock import Mock

import pytest

import app as site
from nexi_gateway import NexiClient, NexiError
from nexi_probe import ORIGIN, PREFIX

PAGE = '/admin/prova-nexi'
HPP = 'https://xpay.nexigroup.com/checkout/synthetic'
TOKEN = 'synthetic-notification-token'


@pytest.fixture
def probe(monkeypatch):
    config = site.app.config
    assert config['TESTING']
    for key, value in dict(APP_ENV='production', PUBLIC_SITE_MODE='full', PUBLIC_BASE_URL=ORIGIN,
                           NEXI_ENABLED=False, NEXI_ENVIRONMENT='production',
                           NEXI_PROBE_ID='visa-01', NEXI_API_KEY='synthetic').items():
        monkeypatch.setitem(config, key, value)
    transport = Mock(return_value={'hostedPage': HPP, 'securityToken': TOKEN})
    monkeypatch.setattr(NexiClient, '_request', transport)
    with site.app.app_context():
        site.db.create_all()
        admin = site.Admin(username='probe', password='unused')
        site.db.session.add(admin)
        site.db.session.commit()
        client = site.app.test_client()
        with client.session_transaction() as state:
            state['_user_id'] = str(admin.id)
            state['_fresh'] = True
        yield client, transport
        site.db.session.remove()
        site.db.drop_all()


def form(client):
    page = client.get(PAGE)
    assert page.status_code == 200 and page.text.count('<button') == 1
    assert '0,01 €' in page.text and 'no-store' in page.headers['Cache-Control']
    return dict(re.findall('name="([^"]+)" value="([^"]+)"', page.text))


def test_probe_is_private_and_fail_closed(probe, monkeypatch):
    client, transport = probe
    with site.app.app_context():
        assert site.app.test_client().post(PAGE).status_code in (302, 401, 403)
    assert client.post(PAGE).status_code == 400
    assert client.post(PAGE, data=dict(form(client), probe_id='old')).status_code == 409
    for key, value in [('NEXI_PROBE_ID', ''), ('NEXI_ENABLED', True), ('APP_ENV', 'development'),
                       ('NEXI_ENVIRONMENT', 'sandbox'), ('NEXI_API_KEY', ''), ('PUBLIC_BASE_URL', 'https://example.org')]:
        with monkeypatch.context() as patch:
            patch.setitem(site.app.config, key, value)
            assert client.post(PAGE).status_code == 404
    transport.assert_not_called()


def test_single_cent_and_independent_confirmation(probe):
    client, transport = probe
    data = dict(form(client), amount='5000')
    response = client.post(PAGE, data=data)
    assert response.status_code == 303 and response.location == HPP
    payment = site.NexiPaymentAttempt.query.one()
    assert payment.registration_id is None and payment.sleep_call_id is None
    method, path, payload = transport.call_args.args
    assert (method, path) == ('POST', '/orders/hpp')
    assert payload['order'] == dict(currency='EUR', amount='1', orderId=payment.order_id)
    session = payload['paymentSession']
    assert session['amount'] == '1' and session['paymentService'] == 'CARDS'
    assert session['notificationUrl'] == ORIGIN + PREFIX + '/notification'
    result = client.post(PAGE, data=data).location
    assert session['resultUrl'].startswith(ORIGIN + result + '?')
    assert client.get('/payments/nexi/result/' + payment.access_token).status_code == 404
    op = dict(orderId=payment.order_id, operationId='test', operationResult='EXECUTED',
              operationAmount='1', operationCurrency='EUR', operationType='AUTHORIZATION')
    callback = dict(operation=op, securityToken='wrong')
    assert client.post(PREFIX + '/notification', json=callback).status_code == 403
    transport.assert_called_once()
    callback['securityToken'] = TOKEN
    transport.return_value = {'operations': [dict(op, operationAmount='2')]}
    assert client.post(PREFIX + '/notification', json=callback).status_code == 503
    assert payment.status == 'pending'
    transport.return_value = {'operations': [op]}
    assert client.post(PREFIX + '/notification', json=callback).status_code == 200
    assert client.post(PREFIX + '/notification', json=callback).status_code == 200
    assert 'eseguito e verificato' in client.get(result).text
    assert client.post(PAGE, data=data).location == result
    assert site.NexiPaymentAttempt.query.count() == 1


def test_timeout_never_creates_a_second_order(probe):
    client, transport = probe
    data = form(client)
    transport.side_effect = NexiError(uncertain=True)
    first = client.post(PAGE, data=data)
    assert first.status_code == 303 and client.post(PAGE, data=data).location == first.location
    assert site.NexiPaymentAttempt.query.one().status == 'uncertain'
    transport.assert_called_once()


def test_probe_stays_out_of_public_checkout_after_switch(probe, monkeypatch):
    client, transport = probe
    client.post(PAGE, data=form(client))
    payment = site.NexiPaymentAttempt.query.one()
    monkeypatch.setitem(site.app.config, 'NEXI_ENABLED', True)
    assert client.get(PAGE).status_code == 404
    assert client.get('/payments/nexi/result/' + payment.access_token).status_code == 404
    callback = dict(operation={'orderId': payment.order_id}, securityToken=TOKEN)
    assert client.post('/payments/nexi/notification', json=callback).status_code == 403
    transport.assert_called_once()


@pytest.mark.parametrize('outcome,expected', [('CANCELED', 'failed'), ('AUTHORIZED', 'authorized')])
def test_probe_requires_capture_before_success(probe, outcome, expected):
    client, transport = probe
    client.post(PAGE, data=form(client))
    payment = site.NexiPaymentAttempt.query.one()
    transport.return_value = {'operations': [
        dict(orderId=payment.order_id, operationId='test', operationResult=outcome,
             operationAmount='1', operationCurrency='EUR', operationType='AUTHORIZATION')
    ]}
    result = client.get(PREFIX + '/result/' + payment.access_token)
    assert result.status_code == 200 and 'eseguito e verificato' not in result.text
    assert payment.status == expected
