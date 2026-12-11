"""The temporary Nexi tunnel must never publish admin or other booking flows."""
import pytest
from flask import Flask

from scripts.nexi_sandbox import restrict_sandbox_routes


@pytest.mark.parametrize('course', [False, True])
def test_temporary_gateway_proxy_only_serves_explicit_checkout_routes(course):
    app = Flask(__name__)
    app.add_url_rule('/<path:path>', view_func=lambda path: 'synthetic', methods=['GET', 'POST'])
    restrict_sandbox_routes(app, include_course=course)
    client = app.test_client()
    for path in ('/admin', '/admin/login', '/prenota', '/prenota-call-sonno', '/api/orari-occupati/2028-04-18'):
        response = client.get(path)
        assert response.status_code == 404
        assert response.headers['X-Robots-Tag'].startswith('noindex')
    for path in ('/offerta-sonno/synthetic', '/questionario-sonno/synthetic',
                 '/condizioni-consulenza-sonno', '/privacy'):
        assert client.get(path).status_code == 200
    assert client.post('/payments/nexi/sandbox/notification').status_code == 200
    assert client.get('/iscrizione-corsi/disostruzione-pediatrica').status_code == (200 if course else 404)
