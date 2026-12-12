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
