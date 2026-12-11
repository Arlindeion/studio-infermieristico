"""Release gates on the complete candidate, using disposable application fixtures."""
import re
import time
from xml.etree import ElementTree

import pytest
from flask import g

from tests.test_app import app, client, _login_admin


@pytest.mark.parametrize('mode', ['full', 'showcase'])
def test_every_sitemap_page_has_consistent_conversion_metadata(app, client, monkeypatch, mode):
    origin = 'https://scstudioinfermieristico.it'
    monkeypatch.setitem(app.config, 'PUBLIC_BASE_URL', origin)
    monkeypatch.setitem(app.config, 'PUBLIC_SITE_MODE', mode)
    urls = [node.text for node in ElementTree.fromstring(client.get('/sitemap.xml').data).findall('.//{*}loc')]
    titles = []
    descriptions = []
    for url in urls:
        response = client.get(url.removeprefix(origin))
        assert response.status_code == 200, url
        page = response.text
        assert len(re.findall(r'<h1\b', page)) == 1, url
        assert f'<link rel="canonical" href="{url}">' in page, url
        assert f'<meta property="og:url" content="{url}">' in page, url
        title = re.search(r'<title>(.*?)</title>', page, re.S)
        description = re.search(r'<meta name="description" content="([^"]+)"', page)
        assert title and title.group(1).strip(), url
        assert description and description.group(1).strip(), url
        titles.append(title.group(1).strip())
        descriptions.append(description.group(1).strip())
    assert len(set(titles)) == len(titles), 'Pages share their title'
    assert len(set(descriptions)) == len(descriptions), 'Pages share their description'


def test_expired_admin_cookie_cannot_reopen_private_pages(app, client, monkeypatch):
    _login_admin(client)
    lifetime = app.config['PERMANENT_SESSION_LIFETIME'].total_seconds()
    future = time.time() + lifetime + 2
    # Keep the client's cookie, but let the signature age beyond its lifetime.
    monkeypatch.setattr('itsdangerous.timed.time.time', lambda: future)
    # The fixture retains an outer application context; real requests don't share g.
    g.pop('_login_user', None)
    response = client.get('/admin')
    assert response.status_code == 302
    assert '/admin/login' in response.location
    assert response.headers['Cache-Control'] == 'no-store, private, max-age=0'
