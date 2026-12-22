"""Analytics never initializes on operational or private pages."""
import pytest
import app as site
from tests.test_nexi_checkout import client

@pytest.mark.parametrize('path', ['/admin/login', '/prenota', '/prenota-call-sonno',
    '/questionario-sonno/synthetic-invalid', '/offerta-sonno/synthetic-invalid',
    '/iscrizione-accompagnamento/synthetic-invalid', '/iscrizione-corsi/interesse',
    '/aziende-e-gruppi', '/pagina-sintetica-inesistente'])
def test_analytics_excluded_from_private_and_operational_pages(client, monkeypatch, path):
    monkeypatch.setitem(site.app.config, 'GOOGLE_ANALYTICS_ID', 'G-SYNTHETIC123')
    response = client.get(path)
    assert 'google-analytics-id' not in response.text
    assert 'analytics-consent.js' not in response.text

@pytest.mark.parametrize('mode', ['full', 'showcase'])
def test_public_analytics_metadata_drops_query_and_has_fixed_label(client, monkeypatch, mode):
    monkeypatch.setitem(site.app.config, 'GOOGLE_ANALYTICS_ID', 'G-SYNTHETIC123')
    monkeypatch.setitem(site.app.config, 'PUBLIC_SITE_MODE', mode)
    response = client.get('/consulenze-online?token=synthetic-secret&email=test@example.invalid')
    assert 'name="google-analytics-id"' in response.text
    assert 'name="analytics-page-path" content="/consulenze-online"' in response.text
    assert 'name="analytics-page-url" content="https://test.example.invalid/consulenze-online"' in response.text
    assert 'name="analytics-page-title" content="Consulenza del sonno infantile"' in response.text


def test_privacy_keeps_preferences_without_initializing_measurement(client, monkeypatch):
    monkeypatch.setitem(site.app.config, 'GOOGLE_ANALYTICS_ID', 'G-SYNTHETIC123')
    page = client.get('/privacy').text
    assert 'id="cookie-preferences"' in page
    assert 'analytics-consent.js' in page
    assert 'name="analytics-page-path"' not in page
    assert 'name="analytics-page-url"' not in page
    assert 'name="analytics-page-title"' not in page
    assert 'id="cookie"' in page and '180 giorni' in page and 'sei mesi' in page
    assert 'dati del partecipante e la fototessera' in page
    assert 'indirizzo completo di residenza' in page


@pytest.mark.parametrize('path', ['/', '/faq', '/prestazioni-infermieristiche'])
def test_optional_external_embeds_are_not_loaded_automatically(client, path):
    page = client.get(path).text
    assert '<iframe' not in page
    if path == '/':
        assert '<behold-widget feed-id="kyzqTRnF2F6aeX6HaeUS"></behold-widget>' in page
        assert 'js/behold-widget.js' in page
    else:
        assert '<behold-widget' not in page
        assert 'js/behold-widget.js' not in page
