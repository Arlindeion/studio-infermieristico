import pytest

from auth_security import (
    basic_credentials_match,
    safe_redirect_path,
    valid_https_origin,
    valid_login_fields,
    validate_runtime_profile,
)


@pytest.mark.parametrize(('profile', 'environment'), [
    ('development', 'development'), ('default', 'development'),
    ('production', 'staging'), ('production', 'production'),
    ('testing', 'testing'), ('paz_a2_postgres_testing', 'testing'),
    ('payment_sandbox', 'payment_sandbox'),
])
def test_runtime_accepts_only_supported_profiles(profile, environment):
    validate_runtime_profile(profile, environment)


@pytest.mark.parametrize(('profile', 'environment'), [
    ('production', 'development'), ('production', 'prodution'),
    ('production', None), ('development', 'production'),
    ('testing', 'staging'), ('payment_sandbox', 'production'),
    ('unknown', 'development'), ('production', 'testing'),
])
def test_runtime_rejects_mismatches(profile, environment):
    with pytest.raises(RuntimeError, match='FLASK_ENV/APP_ENV'):
        validate_runtime_profile(profile, environment)


@pytest.mark.parametrize('origin', [
    'https://example.invalid', 'https://example.invalid/',
    'https://example.invalid:443', 'https://[::1]:443/',
])
def test_valid_origin(origin):
    assert valid_https_origin(origin)


@pytest.mark.parametrize('origin', [
    None, '', 'http://example.invalid', '//example.invalid',
    'https://user@example.invalid', 'https://user:pass@example.invalid',
    'https://example.invalid:444', 'https://example.invalid:bad',
    'https://example.invalid:', 'https://example.invalid/path',
    'https://example.invalid?x=1', 'https://example.invalid#fragment',
    'https://example.invalid?', 'https://example.invalid#',
    'https://example.invalid\n', 'https://example.invalid\\other.invalid',
    'https://%65xample.invalid', 'https://[broken', 'https://bad_host.invalid',
])
def test_invalid_origin(origin):
    assert not valid_https_origin(origin)


@pytest.mark.parametrize(('target', 'expected'), [
    ('/admin', '/admin'), ('/admin?filtro=tutti', '/admin?filtro=tutti'),
    ('https://localhost/admin', '/admin'), ('http://localhost/admin', '/admin'),
    ('/admin#agenda', '/admin#agenda'), ('/admin?q=a%20b', '/admin?q=a%20b'),
])
def test_redirect_stays_relative(target, expected):
    assert safe_redirect_path(target, 'https://localhost/') == expected


@pytest.mark.parametrize('target', [
    None, '', 'admin', 'javascript:alert(1)', 'data:text/html,unsafe',
    'https://example.invalid/admin', '//example.invalid/admin',
    '///example.invalid/admin', '/\\example.invalid/admin',
    '/%2fexample.invalid', '/%5cexample.invalid', '/%0aexample.invalid',
    'https://localhost//example.invalid', 'https://localhost/%2fexample.invalid',
    'https://user@localhost/admin', '\t/admin', '/admin\r\n',
    'https://[broken', '/%ff',
])
def test_unsafe_redirect(target):
    assert safe_redirect_path(target, 'https://localhost/') is None


@pytest.mark.parametrize(('username', 'password', 'expected'), [
    ('tester', 'synthetic', True), ('utente', 'è', True),
    ('', 'synthetic', False), ('tester', '', False),
    ('x' * 101, 'synthetic', False), ('tester', 'x' * 1025, False),
    ('a\x00b', 'synthetic', False), ('tester', 'a\x00b', False),
    (None, 'synthetic', False), ('tester', None, False),
])
def test_login_field_bounds(username, password, expected):
    assert valid_login_fields(username, password) is expected


@pytest.mark.parametrize(('username', 'password', 'expected'), [
    ('utente', 'sintètico', True), ('utente', 'wrong', False),
    ('altro', 'sintètico', False), ('utente', 'è', False),
    ('utente', None, False), (None, 'sintètico', False),
    ('utente', '\ud800', False), ('utente', '', False),
])
def test_basic_credentials_unicode_safe(username, password, expected):
    assert basic_credentials_match(username, password, 'utente', 'sintètico') is expected
