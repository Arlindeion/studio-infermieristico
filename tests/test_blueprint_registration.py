"""Integration tests on an isolated Flask app, without database or integrations."""

import pytest
from flask import Flask, request, url_for

from endpoint_contract import BLUEPRINT_ROUTES
from studio_routes.registration import register_read_routes
from tests.test_endpoint_contract import EXPECTED


def make_app():
    app = Flask(__name__)
    app.config['TESTING'] = True
    for group, routes in BLUEPRINT_ROUTES.items():
        register_read_routes(app, group, __name__, {
            name: lambda: request.endpoint for name, _ in routes
        })
    return app


@pytest.mark.parametrize('endpoint, expected', EXPECTED.items())
def test_both_names_build_same_url_but_only_native_rule_dispatches(endpoint, expected):
    app = make_app()
    name, path = expected
    with app.test_request_context():
        assert url_for(name, test='1', _anchor='section') == url_for(endpoint, test='1', _anchor='section')
        assert url_for(name) == path
    rules = [rule for rule in app.url_map.iter_rules() if rule.rule == path]
    assert len(rules) == 2
    assert [(rule.endpoint, rule.build_only) for rule in rules if not rule.build_only] == [(endpoint, False)]
    assert name not in app.view_functions
    client = app.test_client()
    response = client.get(path)
    assert response.status_code == 200 and response.text == endpoint
    assert client.head(path).status_code == 200
    assert client.post(path).status_code == 405
    assert set(client.options(path).headers['Allow'].replace(' ', '').split(',')) == {'GET', 'HEAD', 'OPTIONS'}


def test_blueprints_execute_app_hooks_exactly_once_and_cannot_bypass_them():
    app = make_app()
    seen = []

    @app.before_request
    def protect():
        seen.append(request.endpoint)
        return 'blocked', 503

    assert app.test_client().get('/').status_code == 503
    assert seen == ['public_pages.homepage']


def test_bad_view_mapping_is_rejected_without_partial_registration():
    app = Flask(__name__)
    with pytest.raises(ValueError):
        register_read_routes(app, 'public_pages', __name__, {})
    assert not app.blueprints


def test_duplicate_registration_is_rejected():
    app = make_app()
    routes = BLUEPRINT_ROUTES['public_pages']
    with pytest.raises(RuntimeError):
        register_read_routes(app, 'public_pages', __name__, {name: lambda: 'ok' for name, _ in routes})


def test_legacy_endpoint_collision_is_rejected_before_registration():
    app = Flask(__name__)
    app.add_url_rule('/old', endpoint='homepage', view_func=lambda: 'old')
    with pytest.raises(RuntimeError):
        register_read_routes(app, 'public_pages', __name__, {
            name: lambda: 'ok' for name, _ in BLUEPRINT_ROUTES['public_pages']
        })
    assert not app.blueprints
