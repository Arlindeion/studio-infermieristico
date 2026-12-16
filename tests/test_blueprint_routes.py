"""Regression tests with the real Flask composition root and its templates."""

import pytest
from flask import url_for

import app as module
from tests.test_app import app, client  # noqa: F401 - existing isolated fixtures
from tests.test_endpoint_contract import EXPECTED


@pytest.mark.parametrize('endpoint, expected', EXPECTED.items())
def test_route_and_legacy_import_contract(app, endpoint, expected):
    name, path = expected
    with app.test_request_context():
        assert url_for(name) == url_for(endpoint) == path
    assert getattr(module, name) is app.view_functions[endpoint]
    rules = [rule for rule in app.url_map.iter_rules() if rule.rule == path and not rule.build_only]
    assert len(rules) == 1 and rules[0].endpoint == endpoint


@pytest.mark.parametrize('mode', ['full', 'showcase'])
@pytest.mark.parametrize('path, endpoint', [
    ('/', 'homepage'), ('/chi-sono', 'chi_siamo'), ('/faq', 'faq'),
    ('/prestazioni-infermieristiche', 'prestazioni'), ('/da-dove-parto', 'da_dove_parto'),
    ('/corso-accompagnamento-nascita', 'prima_della_nascita'),
    ('/consulenze-online', 'consulenze_online'), ('/privacy', 'privacy'),
    ('/condizioni-iscrizione-corsi', 'condizioni_iscrizione_corsi'),
    ('/condizioni-consulenza-sonno', 'condizioni_consulenza_sonno'),
])
def test_public_page_keeps_css_class_and_both_site_modes(app, client, mode, path, endpoint):
    app.config['PUBLIC_SITE_MODE'] = mode
    response = client.get(path)
    assert response.status_code == 200
    assert f'page-{endpoint.replace("_", "-")}' in response.text
    if mode == 'showcase':
        assert 'no-store' in response.headers['Cache-Control']


@pytest.mark.parametrize('mode', ['full', 'showcase'])
def test_legacy_maternity_redirect(app, client, mode):
    app.config['PUBLIC_SITE_MODE'] = mode
    response = client.get('/prima-della-nascita')
    assert response.status_code == 301
    assert response.headers['Location'] == '/corso-accompagnamento-nascita'


@pytest.mark.parametrize('endpoint, expected', [
    (endpoint, expected) for endpoint, expected in EXPECTED.items()
    if endpoint.startswith('booking_confirmations.')
])
def test_showcase_keeps_exact_confirmation_allowlist(app, client, endpoint, expected):
    app.config['PUBLIC_SITE_MODE'] = 'showcase'
    name, path = expected
    response = client.get(path)
    assert response.status_code == (200 if name in {'richiesta_azienda_conferma', 'course_interest_confirmation'} else 503)


def test_showcase_still_blocks_stale_booking_posts_and_preserves_admin_auth(app, client):
    app.config['PUBLIC_SITE_MODE'] = 'showcase'
    for path in ('/prenota', '/prenota-call-sonno', '/iscrizione-accompagnamento/private'):
        assert client.get(path).status_code == 303
        assert client.post(path, data={}).status_code == 503
    assert client.get('/admin').status_code == 302
    assert module.Appuntamento.query.count() == module.CallSonno.query.count() == 0


@pytest.mark.parametrize('endpoint, expected', EXPECTED.items())
def test_read_routes_support_head_options_without_database_writes(
    app, client, endpoint, expected, database_writes,
):
    app.config['PUBLIC_SITE_MODE'] = 'full'
    _, path = expected
    head = client.head(path)
    assert head.status_code in (200, 301) and head.data == b''
    options = client.options(path)
    assert options.status_code == 200
    methods = {'GET', 'HEAD', 'OPTIONS'}
    # Flask also advertises POST for the overlapping dynamic course/slug URLs.
    if path in {'/iscrizione-corsi/conferma', '/iscrizione-accompagnamento/conferma'}:
        methods.add('POST')
    assert set(options.allow) == methods
    assert all('POST' not in rule.methods for rule in app.url_map.iter_rules(endpoint))
    assert not database_writes
