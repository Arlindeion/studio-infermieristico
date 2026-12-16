"""Synthetic-only regression tests for redaction and logging configuration."""

import io
import logging
import sys

import pytest

from secure_logging import (
    REDACTED,
    SecureLogFormatter,
    access_message,
    configure_secure_logging,
    redact_text,
    safe_error_label,
)


@pytest.mark.parametrize('message, forbidden', [
    ('password: fake-password-001', 'fake-password-001'),
    ('SECRET_KEY caricata: fake-secret-001...', 'fake-secret-001'),
    ('MAIL_PASSWORD="fake password with spaces"', 'fake password with spaces'),
    ('NEXI_COURSE_SANDBOX_API_KEY=fake-nexi-001', 'fake-nexi-001'),
    ('{"securityToken": "fake-gateway-001"}', 'fake-gateway-001'),
    ('Authorization: Bearer fake-bearer-001', 'fake-bearer-001'),
    ('Authorization: Basic ZmFrZS1hdXRo', 'ZmFrZS1hdXRo'),
    ('Cookie: session=fake-session; other=fake-cookie', 'fake-cookie'),
    ('Set-Cookie: session=fake-session; HttpOnly', 'fake-session'),
    ('postgresql+psycopg://user:fake-db-password@db.example.invalid/db', 'fake-db-password'),
    ('recipient person@example.invalid', 'person@example.invalid'),
    ('telefono="+39 123 456 7890"', '+39 123 456 7890'),
    ('?code=sample-auth-code&state=sample-state', 'sample-auth-code'),
    ('?code=sample-auth-code&state=sample-state', 'sample-state'),
    ('WEBHOOK_TOKEN=sample-hook', 'sample-hook'),
    ('oauth_client_secret=sample-client', 'sample-client'),
    ('?token=fake-query-token&other=1', 'fake-query-token'),
    ('-----BEGIN ' 'PRIVATE KEY-----\nfake-private-key\n-----END PRIVATE KEY-----', 'fake-private-key'),
    ('-----BEGIN RSA PRIVATE KEY-----\nfake-incomplete-key', 'fake-incomplete-key'),
    ('ghp_' + 'X' * 36, 'ghp_' + 'X' * 36),
])
def test_redacts_sensitive_values(message, forbidden):
    result = redact_text(message)
    assert forbidden not in result
    assert REDACTED in result
    assert redact_text(result) == result


@pytest.mark.parametrize('path', [
    '/questionario-sonno/', '/offerta-sonno/', '/proposta-slot/', '/lista-attesa/',
    '/iscrizione-accompagnamento/', '/payments/nexi/sandbox/result/',
    '/payments/nexi/sandbox/courses/result/',
])
def test_redacts_private_path(path):
    assert redact_text(f'GET {path}fake-private-value?token=fake-query') == (
        f'GET {path}{REDACTED}?token={REDACTED}'
    )


@pytest.mark.parametrize('logger_name', ['werkzeug', 'gunicorn.access'])
@pytest.mark.parametrize('target', [
    '/questionario-sonno/fake-secret?name=Alice',
    '/%71uestionario-sonno/fake-secret?token=fake-query',
    '/unknown-path/fake-secret?unknown=Alice',
])
def test_access_logs_allowlist_only_method_and_status(logger_name, target):
    message = f'192.0.2.1 - - [01/Jan/2026] "POST {target} HTTP/1.1" 303 123 "fake-referer" "fake-agent"'
    rec = logging.LogRecord(logger_name, logging.INFO, __file__, 1, '%s', (message,), None)
    result = SecureLogFormatter(logging.Formatter('%(message)s')).format(rec)
    assert result == 'HTTP POST 303'
    assert target in rec.getMessage()  # formatter does not mutate shared records


def test_werkzeug_ansi_and_unknown_request_formats():
    assert access_message('192.0.2.1 - - [date] "\x1b[32mGET /private HTTP/1.1\x1b[0m" 200 -') == 'HTTP GET 200'
    assert access_message('malformed request containing untrusted data') == 'HTTP diagnostic (request details omitted)'


def test_exception_diagnostic_keeps_type_without_payload_or_source():
    try:
        raise ValueError('fake patient name and medical information')
    except ValueError:
        exc_info = sys.exc_info()
        assert safe_error_label(exc_info[1]) == 'ValueError'
        rec = logging.LogRecord('app', logging.ERROR, __file__, 1, 'Calendar failed', (), exc_info)
        rec.exc_text = 'preformatted fake-secret-exception'
        rec.stack_info = 'preformatted fake-secret-stack'
        result = SecureLogFormatter(logging.Formatter('%(message)s')).format(rec)
    assert 'Calendar failed' in result
    assert 'exception=ValueError' in result
    assert 'test_secure_logging.py:' in result
    assert 'fake' not in result
    assert rec.exc_text == 'preformatted fake-secret-exception'


def test_parameterised_message_redacted_without_mutating_record():
    rec = logging.LogRecord('app', logging.ERROR, __file__, 1, 'password=%s', ('fake-password',), None)
    result = SecureLogFormatter(logging.Formatter('%(message)s')).format(rec)
    assert result == 'password=[REDACTED]'
    assert rec.args == ('fake-password',)


def test_log_injection_control_characters():
    assert redact_text('first\nsecond\r\x00') == 'first\\x0asecond\\x0d\\x00'


def test_formatting_error_never_dumps_original_record():
    rec = logging.LogRecord('app', logging.ERROR, __file__, 1, 'secret %d', ('fake-secret',), None)
    assert SecureLogFormatter().format(rec) == 'ERROR:secure_logging: diagnostic omitted (formatting failure)'


def test_configuration_wraps_existing_handlers_idempotently(monkeypatch):
    root = logging.getLogger()
    root_stream = io.StringIO()
    root_handler = logging.StreamHandler(root_stream)
    root_handler.setFormatter(logging.Formatter('%(message)s'))
    monkeypatch.setattr(root, 'handlers', [root_handler])
    gunicorn = logging.getLogger('gunicorn.access')
    access_stream = io.StringIO()
    access_handler = logging.StreamHandler(access_stream)
    access_handler.setFormatter(logging.Formatter('%(message)s'))
    monkeypatch.setattr(gunicorn, 'handlers', [access_handler])
    monkeypatch.setattr(gunicorn, 'propagate', False)
    # Avoid modifying unrelated existing test runner handlers.
    for name in ('werkzeug', 'gunicorn.error', 'flask.app'):
        monkeypatch.setattr(logging.getLogger(name), 'handlers', [])
    configure_secure_logging('testing')
    formatter = root_handler.formatter
    configure_secure_logging('testing')
    assert root_handler.formatter is formatter
    assert isinstance(access_handler.formatter, SecureLogFormatter)
    root_handler.handle(logging.LogRecord('app', logging.INFO, __file__, 1, 'password=fake-secret', (), None))
    access_handler.handle(logging.LogRecord('gunicorn.access', logging.INFO, __file__, 1, '"GET /private/fake-secret HTTP/1.1" 200 1', (), None))
    assert root_stream.getvalue() == 'password=[REDACTED]\n'
    assert access_stream.getvalue() == 'HTTP GET 200\n'


@pytest.mark.parametrize('path', [
    '/open-day/cancel/private-code',
    '/recupero-corso/private-code',
    '/payments/nexi/result/private-code/retry',
    '/payments/paypal/sandbox/checkout/private-code/order',
    '/payments/paypal/sandbox/checkout/private-code/capture',
])
def test_private_links_redacted_in_application_messages(path):
    assert redact_text('POST ' + path) == 'POST ' + path.replace('private-code', REDACTED)
