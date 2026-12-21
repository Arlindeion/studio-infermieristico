import re
import secrets
from unittest.mock import Mock

import pytest

import app as site
from config import TestingConfig
from nexi_checkout import checkout_ready, quote_for_edition, read_edition_pricing
from nexi_gateway import NexiClient, safe_checkout_url, token_digest
from tests.billing_samples import ACADEMY_FORM, BILLING_FORM

CHECKOUT = 'https://xpaysandbox.nexigroup.com/checkout/synthetic'
SECURITY_TOKEN = 'synthetic-nexi-notification-token'


@pytest.fixture
def client(monkeypatch):
    site.app.config.from_object(TestingConfig)
    for key, value in {'NEXI_ONLY': True, 'NEXI_ENABLED': True,
                       'NEXI_API_KEY': 'synthetic-key', 'PUBLIC_BASE_URL': 'https://test.example.invalid'}.items():
        monkeypatch.setitem(site.app.config, key, value)
    monkeypatch.setattr(site, 'invia_email_alert_nuova_iscrizione', Mock(return_value=True))
    monkeypatch.setattr(site, 'invia_email_alert_iscrizione_accompagnamento', Mock(return_value=True))
    with site.app.app_context():
        site.db.create_all()
        yield site.app.test_client()
        site.db.session.remove()
        site.db.drop_all()


@pytest.fixture
def gateway(monkeypatch):
    create = Mock(return_value=(CHECKOUT, token_digest(SECURITY_TOKEN)))
    read = Mock(return_value={'operations': []})
    monkeypatch.setattr(NexiClient, 'create_checkout', create)
    monkeypatch.setattr(NexiClient, 'get_order', read)
    sender = Mock(return_value=True)
    monkeypatch.setattr(site, 'invia_email_questionario_sonno', sender)
    return create, read, sender


@pytest.fixture
def proposal(client):
    call = site.CallSonno(nome='Famiglia di prova', telefono='0000000000', email='prova@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
        data='2026-12-01', ora='10:00', stato='Conclusa', proposta_tipo='percorso',
        proposta_token=secrets.token_urlsafe(48), proposta_scade_il=site.utc_now() + site.timedelta(days=7))
    site.db.session.add(call)
    site.db.session.commit()
    return call


def csrf(client, path):
    return re.search(r'name="_csrf_token" value="([^"]+)"', client.get(path).text).group(1)


def buy_sleep(client, call, **changes):
    path = '/offerta-sonno/' + call.proposta_token
    form = {**BILLING_FORM, '_csrf_token': csrf(client, path + '?modifica=1'),
            'formula_scelta': 'percorso', 'metodo_pagamento': 'nexi', 'condizioni_sonno': 'on',
            'terms_version': site.SLEEP_TERMS_VERSION}
    form.update(changes)
    return client.post(path, data=form)


def attempt():
    return site.NexiPaymentAttempt.query.order_by(site.NexiPaymentAttempt.id.desc()).first()


def operation(p, **changes):
    op = {'orderId': p.order_id, 'operationId': 'synthetic-operation', 'operationType': 'AUTHORIZATION',
          'operationResult': 'EXECUTED', 'operationAmount': str(p.amount_cents), 'operationCurrency': 'EUR'}
    op.update(changes)
    return op


def notify(client, p, token=SECURITY_TOKEN):
    return client.post('/payments/nexi/notification', json={'operation': operation(p), 'securityToken': token})


@pytest.mark.parametrize('formula,amount', [('mirata', 7500), ('percorso', 20000), ('affiancamento', 32000)])
def test_sleep_total_server_side_and_invoice_snapshot(client, proposal, gateway, formula, amount):
    if formula == 'mirata':
        proposal.proposta_tipo = 'mirata'
        site.db.session.commit()
    response = buy_sleep(client, proposal, formula_scelta=formula, amount='1')
    assert response.status_code == 303 and response.location == CHECKOUT
    p = attempt()
    assert p.amount_cents == amount
    assert proposal.billing_details['street'] == BILLING_FORM['billing_street']
    gateway[0].assert_called_once_with(p.order_id, amount, 'https://test.example.invalid', p.access_token,
                                     route_prefix='/payments/nexi')
    gateway[1].return_value = {'operations': [operation(p)]}
    assert notify(client, p).status_code == 200
    assert notify(client, p).status_code == 200
    assert proposal.pagamento_confermato_il and proposal.token_questionario
    gateway[2].assert_called_once()


@pytest.mark.parametrize('changes', [{'metodo_pagamento': 'paypal'}, {'metodo_pagamento': 'bonifico'},
    {'billing_street': ''}, {'condizioni_sonno': ''}, {'_csrf_token': 'bad'},
    {'terms_version': '2026-12-12'}])
def test_sleep_rejects_fallbacks_missing_invoice_and_bad_consents(client, proposal, gateway, changes):
    assert buy_sleep(client, proposal, **changes).status_code == 400
    assert attempt() is None
    gateway[0].assert_not_called()


def test_missing_key_leaves_preview_and_refuses_purchase(client, proposal, gateway, monkeypatch):
    monkeypatch.setitem(site.app.config, 'NEXI_API_KEY', None)
    page = client.get('/offerta-sonno/' + proposal.proposta_token).text
    assert 'Prosegui al pagamento Nexi' in page and 'disabled' in page
    assert 'value="bonifico"' not in page and 'value="paypal"' not in page
    assert buy_sleep(client, proposal).status_code == 400
    assert proposal.condizioni_accettate_il is None
    assert attempt() is None
    assert client.post('/payments/nexi/notification', json={}).status_code == 404
    gateway[0].assert_not_called()


@pytest.mark.parametrize('op_changes', [{'operationResult': 'AUTHORIZED'}, {'operationCurrency': 'USD'},
    {'operationAmount': '1'}, {'orderId': 'NX' + 'f' * 16}, {'operationType': 'REFUND'}])
def test_unverified_operations_never_confirm(client, proposal, gateway, op_changes):
    buy_sleep(client, proposal)
    p = attempt()
    gateway[1].return_value = {'operations': [operation(p, **op_changes)]}
    notify(client, p)
    assert proposal.pagamento_confermato_il is None
    gateway[2].assert_not_called()


def test_forged_notification_does_not_read_gateway(client, proposal, gateway):
    buy_sleep(client, proposal)
    assert notify(client, attempt(), 'forged-notification-token').status_code == 403
    gateway[1].assert_not_called()


def test_revoked_proposal_requires_review(client, proposal, gateway):
    buy_sleep(client, proposal)
    p = attempt()
    proposal.proposta_revocata_il = site.utc_now()
    site.db.session.commit()
    gateway[1].return_value = {'operations': [operation(p)]}
    assert notify(client, p).status_code == 200
    assert p.status == 'review' and not proposal.pagamento_confermato_il


def test_email_failure_keeps_payment(client, proposal, gateway):
    buy_sleep(client, proposal)
    p = attempt()
    gateway[1].return_value = {'operations': [operation(p)]}
    gateway[2].side_effect = RuntimeError('synthetic email failure')
    notify(client, p)
    assert p.status == 'confirmed' and proposal.pagamento_confermato_il


@pytest.mark.parametrize('key,value', [('NEXI_ENABLED', False), ('PUBLIC_SITE_MODE', 'showcase'),
    ('PUBLIC_BASE_URL', 'http://localhost'), ('NEXI_ENVIRONMENT', 'other'), ('NEXI_ENVIRONMENT', 'production')])
def test_runtime_gate_requires_every_setting(client, key, value, monkeypatch):
    monkeypatch.setitem(site.app.config, key, value)
    assert checkout_ready() is False


@pytest.mark.parametrize('course_type,participation,total,percent,expected', [
    ('disostruzione-pediatrica', 'Singolo 34 euro', None, None, 1700),
    ('disostruzione-pediatrica', 'Coppia 60 euro', None, None, 3000),
    ('bls-d', 'Iscrizione individuale', 7000, 100, 3000),
    ('laboratorio-infanzia', 'Iscrizione individuale', 2500, 50, 1250),
])
def test_course_quote_and_verified_confirmation(client, gateway, course_type, participation, total, percent, expected):
    course = site.Corso(titolo='Edizione di prova', tipo=course_type, stato='Aperto',
        data=(site.local_today() + site.timedelta(days=30)).isoformat(), ora='10:00',
        capienza_massima=10, payment_price_cents=total, payment_due_percent=percent)
    site.db.session.add(course)
    site.db.session.commit()
    slug = site.CORSI_SLUG_PUBBLICI.get(course_type, course_type)
    path = '/iscrizione-corsi/' + slug
    form = {**BILLING_FORM, '_csrf_token': csrf(client, path), 'nome': 'Partecipante di prova',
        'codice_fiscale': 'TESTONLY00000000', 'telefono': '3330000000', 'email': 'prova@example.invalid',
        'data_corso': str(course.id), 'partecipazione': participation, 'consenso_privacy': 'on',
        'condizioni_corso': 'on', 'conferma_finale': 'on', 'buono_stato_salute': 'on',
        'richiesta_non_conferma': 'on', 'prove_pratiche': 'on',
        'nome_secondo_partecipante': 'Secondo partecipante di prova'}
    if course_type == 'bls-d':
        form.update(ACADEMY_FORM)
    response = client.post(path, data=form)
    assert response.status_code == 303, response.text
    p = attempt()
    assert p is not None and p.amount_cents == expected
    registration = site.db.session.get(site.IscrizioneCorso, p.registration_id)
    assert registration.stato == 'Nuova'
    from course_terms import course_terms_document, course_terms_text
    assert registration.extra_dict()['condizioni_corso_documento'] == course_type
    assert registration.extra_dict()['condizioni_corso_versione'] == site.current_course_document(course_type)['version']
    assert site.current_course_document(course_type)['sections'][0][1][0] in registration.extra_dict()['condizioni_corso_testo']
    gateway[1].return_value = {'operations': [operation(p)]}
    assert notify(client, p).status_code == 200
    assert registration.stato == 'Confermato' and registration.persona_v2_id
    assert registration.extra_dict()['nexi_payment']['paid_cents'] == expected
    assert notify(client, p).status_code == 200
    assert site.EmailOperativa.query.filter_by(entita_tipo='IscrizioneCorso').count() == 1


def test_unpriced_workshop_has_no_default_charge(client):
    course = site.Corso(titolo='Prova', tipo='laboratorio-infanzia', data='2027-01-01')
    assert quote_for_edition(course) is None
    assert read_edition_pricing({}) == (None, None)
    assert read_edition_pricing({'payment_price': '25,50', 'payment_due_percent': '50'}) == (2550, 50)
    for value in ['NaN', 'Infinity', '-1', '25.001', '1e99']:
        with pytest.raises(ValueError):
            read_edition_pricing({'payment_price': value, 'payment_due_percent': '100'})


def test_checkout_redirect_hosts_are_separate():
    assert safe_checkout_url(CHECKOUT)
    assert not safe_checkout_url(CHECKOUT, 'production')
    assert safe_checkout_url('https://xpay.nexigroup.com/checkout/synthetic', 'production')
    assert not safe_checkout_url('https://xpay.nexigroup.com.evil.invalid/', 'production')
    assert NexiClient('synthetic', 'production').api_base.startswith('https://xpay.nexigroup.com/')

def test_offline_birth_course_cannot_start_checkout(client, gateway):
    path = site.PercorsoAccompagnamento(titolo='Percorso di prova', slug='percorso-test',
        stato='Aperto', capienza_coppie=8, payment_price_cents=22500, payment_due_percent=50)
    site.db.session.add(path)
    site.db.session.commit()
    url = '/iscrizione-accompagnamento/' + path.slug
    response = client.post(url, data=BILLING_FORM)
    assert response.status_code == 410
    assert attempt() is None
    gateway[0].assert_not_called()


def test_return_cannot_overwrite_a_successful_concurrent_callback(client, proposal, gateway):
    buy_sleep(client, proposal)
    p = attempt()
    success = operation(p)
    outer_session = site.db.session()

    def read_during_callback(order_id):
        gateway[1].side_effect = None
        gateway[1].return_value = {'operations': [success]}
        with site.app.app_context():
            assert site.db.session() is not outer_session
            assert notify(site.app.test_client(), p).status_code == 200
        return {'operations': [operation(p, operationResult='DECLINED')]}

    gateway[1].side_effect = read_during_callback
    response = client.get('/payments/nexi/result/' + p.access_token)
    assert response.status_code == 200 and 'Pagamento confermato' in response.text
    site.db.session.refresh(p)
    assert p.status == 'confirmed'
    gateway[2].assert_called_once()


def test_uncertain_initialization_blocks_a_second_order(client, proposal, gateway):
    from nexi_gateway import NexiError
    gateway[0].side_effect = NexiError(uncertain=True)
    assert buy_sleep(client, proposal).status_code == 303
    p = attempt()
    assert p.status == 'uncertain'
    assert buy_sleep(client, proposal).status_code == 303
    assert site.NexiPaymentAttempt.query.count() == 1
    gateway[0].assert_called_once()
    with client.session_transaction() as session:
        token = session['_csrf_token'] if '_csrf_token' in session else 'bad'
    assert client.post('/payments/nexi/result/' + p.access_token + '/retry',
                       data={'_csrf_token': token}).status_code in {303, 400}
    gateway[0].assert_called_once()


def test_missing_price_refuses_course_even_with_credentials(client, gateway):
    course = site.Corso(titolo='Laboratorio di prova', tipo='laboratorio-infanzia', stato='Aperto',
        data=(site.local_today()+site.timedelta(days=30)).isoformat(), capienza_massima=4)
    site.db.session.add(course)
    site.db.session.commit()
    path = '/iscrizione-corsi/laboratorio-infanzia'
    response = client.post(path, data={**BILLING_FORM, '_csrf_token': csrf(client, path),
        'nome': 'Partecipante di prova', 'telefono': '3330000000', 'email': 'prova@example.invalid',
        'codice_fiscale': 'TESTONLY00000000', 'data_corso': str(course.id),
        'partecipazione': 'Iscrizione individuale', 'consenso_privacy': 'on',
        'condizioni_corso': 'on', 'conferma_finale': 'on'})
    assert response.status_code == 200 and 'non è ancora disponibile' in response.text
    assert site.IscrizioneCorso.query.count() == 0
    gateway[0].assert_not_called()


def test_waitlist_never_opens_checkout_even_without_key(client, gateway, monkeypatch):
    course = site.Corso(titolo='Edizione piena', tipo='disostruzione-pediatrica', stato='Aperto',
        data=(site.local_today()+site.timedelta(days=30)).isoformat(), capienza_massima=1)
    site.db.session.add(course)
    site.db.session.flush()
    site.db.session.add(site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
        nome='Persona di prova', telefono='3330000000', codice_fiscale='TESTONLY00000001',
        stato='Confermato', posti=1, posti_richiesti=1))
    site.db.session.commit()
    monkeypatch.setitem(site.app.config, 'NEXI_API_KEY', None)
    path = '/iscrizione-corsi/disostruzione-pediatrica'
    response = client.post(path, data={**BILLING_FORM, '_csrf_token': csrf(client, path),
        'nome': 'Partecipante di prova', 'telefono': '3330000000', 'email': 'prova@example.invalid',
        'codice_fiscale': 'TESTONLY00000000', 'data_corso': str(course.id),
        'partecipazione': 'Singolo 34 euro', 'condizioni_corso': 'on', 'consenso_privacy': 'on'})
    assert response.status_code == 302 and 'lista_attesa=1' in response.location
    assert attempt() is None
    gateway[0].assert_not_called()




def test_new_gateway_requests_cards_only_without_customer_data(monkeypatch):
    request = Mock(return_value={'hostedPage': CHECKOUT, 'securityToken': SECURITY_TOKEN})
    monkeypatch.setattr(NexiClient, '_request', request)
    NexiClient('synthetic-key').create_checkout('NX'+'a'*16, 20000,
        'https://test.example.invalid', 'a'*64, route_prefix='/payments/nexi')
    payload = request.call_args.args[2]
    assert payload['paymentSession']['paymentService'] == 'CARDS'
    assert payload['paymentSession']['captureType'] == 'IMPLICIT'
    assert payload['paymentSession']['notificationUrl'] == 'https://test.example.invalid/payments/nexi/notification'
    assert 'customerInfo' not in payload['order'] and 'description' not in payload['order']
