"""Integration checks; require the project's actual Flask dependencies."""

import pytest
from sqlalchemy import text
from werkzeug.middleware.proxy_fix import ProxyFix

from application_extensions import content_security_policy, initialize_extensions
from application_factory import create_core_app
from config import TestingConfig


class CoreTestConfig(TestingConfig):
    # Synthetic configuration; never connects to DATABASE_URL.
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SECRET_KEY = 'synthetic-factory-test-only'


def test_independent_cores_preserve_resources_and_extension_isolation():
    first, a = create_core_app('app', 'testing', CoreTestConfig)
    second, b = create_core_app('app', 'testing', CoreTestConfig)
    try:
        assert first is not second
        assert first.root_path == second.root_path
        assert first.template_folder == 'templates'
        assert first.static_url_path == '/static'
        assert a is first.extensions['studio_extensions']
        assert b is second.extensions['studio_extensions']
        for name in ('db', 'mail', 'scheduler', 'login_manager', 'limiter', 'talisman'):
            assert getattr(a, name) is not getattr(b, name)
        assert a.login_manager.login_view == 'login'
        assert a.login_manager.session_protection == 'basic'
        assert first.config['MAIL_SUPPRESS_SEND'] is True
        assert first.config['RATELIMIT_ENABLED'] is False
        assert first.config['SESSION_COOKIE_HTTPONLY'] is True
        assert first.config['SESSION_COOKIE_SAMESITE'] == 'Lax'
        assert first.config['SESSION_COOKIE_SECURE'] is False
        assert not a.scheduler.running and not b.scheduler.running
        with first.app_context():
            assert a.db.session.execute(text('SELECT 1')).scalar_one() == 1
            first_engine = a.db.engine
        with second.app_context():
            assert b.db.session.execute(text('SELECT 1')).scalar_one() == 1
            assert b.db.engine is not first_engine
        with pytest.raises(RuntimeError, match='già inizializzate'):
            initialize_extensions(first, 'testing')
    finally:
        for core, extensions in ((first, a), (second, b)):
            with core.app_context():
                extensions.db.session.remove()
                extensions.db.engine.dispose()


def test_profile_mismatch_rejected_before_binding_extensions():
    with pytest.raises(RuntimeError, match='FLASK_ENV/APP_ENV'):
        create_core_app('app', 'production', CoreTestConfig)


def test_postgres_test_profile_requires_explicit_dedicated_url():
    with pytest.raises(RuntimeError, match='PAZ_A2_TEST_DATABASE_URL'):
        create_core_app('app', 'paz_a2_postgres_testing', CoreTestConfig)


def test_https_policy_and_proxy_are_selected_by_explicit_profile(monkeypatch):
    # The core checks the profile only; the full legacy production validation
    # is intentionally outside this factory. No production service is used.
    class SyntheticStagingConfig(CoreTestConfig):
        APP_ENV = 'staging'
        TESTING = False
        DEBUG = False

    monkeypatch.setenv('FLASK_ENV', 'testing')
    core, extensions = create_core_app('app', 'production', SyntheticStagingConfig)
    try:
        assert isinstance(core.wsgi_app, ProxyFix)
        assert core.config['SESSION_COOKIE_SECURE'] is True
        assert not extensions.scheduler.running
        core.add_url_rule('/probe', view_func=lambda: 'ok')
        with core.test_client() as client:
            response = client.get('/probe', base_url='https://localhost')
            assert response.status_code == 200
            assert response.headers['Referrer-Policy'] == 'no-referrer'
            assert "default-src 'self'" in response.headers['Content-Security-Policy']
    finally:
        with core.app_context():
            extensions.db.session.remove()
            extensions.db.engine.dispose()


def test_csp_fresh_copies_and_expected_external_origins():
    policy = content_security_policy()
    policy['script-src'].clear()
    assert 'https://w.behold.so' in content_security_policy()['script-src']
    assert 'https://www.googletagmanager.com' in content_security_policy()['script-src']
    assert 'https://www.google.com' in content_security_policy()['frame-src']


def test_legacy_entry_point_retains_routes_extensions_cli_and_disabled_scheduler():
    import app as legacy

    core = legacy.app
    ext = core.extensions['studio_extensions']
    for name in ('db', 'mail', 'migrate', 'scheduler', 'login_manager', 'limiter', 'talisman'):
        assert getattr(legacy, name) is getattr(ext, name)
    for endpoint in ('admin', 'login', 'prenota', 'prenota_call_sonno'):
        assert core.view_functions[endpoint] is getattr(legacy, endpoint)
    assert core.jinja_env.globals['csrf_token'] is legacy.generate_csrf_token
    assert {'create-admin', 'bootstrap-admin', 'validate-config', 'patients', 'complete-appointments'} <= set(core.cli.commands)
    assert not ext.scheduler.running
    with core.test_request_context('/healthz'):
        assert legacy._escludi_dal_limite_generale() is True
