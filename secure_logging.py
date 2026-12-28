"""Minimise personal data and secrets in application diagnostics.

This is defence in depth, not a licence to log request bodies or arbitrary
provider responses. Prefer constant messages and safe_error_label at source.
"""

import copy
import logging
import os
import re
import traceback


REDACTED = '[REDACTED]'
_LOG_FORMAT = '%(asctime)s %(levelname)s:%(name)s: %(message)s'
_ACCESS_LOGGERS = ('werkzeug', 'gunicorn.access')
_ACCESS_LINE = re.compile(
    r'\b(?P<method>GET|HEAD|POST|PUT|PATCH|DELETE|OPTIONS|CONNECT|TRACE)\s+'
    r'[^\s]+\s+HTTP/\d(?:\.\d)?["\']?\s+(?P<status>[1-5]\d{2})\b',
    re.IGNORECASE,
)
_ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')
PRIVATE_TOKEN_PREFIXES = (
    '/sonno/', '/diario-sonno', '/offerta-sonno/', '/questionario-sonno/',
    '/proposta-slot/', '/lista-attesa/',
    '/iscrizione-accompagnamento/', '/open-day/cancel/', '/recupero-corso/',
    '/payments/nexi/result/', '/payments/nexi/sandbox/result/',
    '/payments/nexi/sandbox/courses/result/', '/payments/paypal/sandbox/checkout/',
)
_PRIVATE_PATH = re.compile(
    '(' + '|'.join(map(re.escape, PRIVATE_TOKEN_PREFIXES)) + r""")[^/?#\s"'<>]+""",
    re.IGNORECASE,
)
_PRIVATE_KEY = re.compile(
    r'-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----.*?(?:-----END (?:[A-Z]+ )*PRIVATE KEY-----|\Z)',
    re.DOTALL,
)
_CREDENTIAL_URL = re.compile(r'([a-z][a-z0-9+.-]*://)[^\s/@]+:[^\s/@]+@', re.IGNORECASE)
_COOKIE_HEADER = re.compile(r'(\b(?:set-cookie|cookie)[\"\']?\s*[:=]\s*)[^\r\n]+', re.IGNORECASE)
_AUTH_HEADER = re.compile(r'(\b(?:authorization\s*[:=]\s*["\']?)?(?:Bearer|Basic)\s+)[A-Za-z0-9._~+/=-]+', re.IGNORECASE)
_SECRET_FIELD = re.compile(
    r'(?P<prefix>\b(?:[a-z0-9_-]*password|passwd|secret(?:[_-]key)?|'
    r'[a-z0-9_-]*api[_-]?key|x-api-key|'
    r'[a-z0-9_-]*token|[a-z0-9_-]*secret|private[_-]?key|session|signature|signed[_-]?url|'
    r'cookie|set-cookie|email|telefono|phone|codice[_-]?fiscale)'
    r'["\']?\s*(?:caricata\s*)?[:=]\s*)'
    r'(?P<value>\[REDACTED\]|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[^\s,;&}\]"\']+)',
    re.IGNORECASE,
)
_EMAIL = re.compile(r'(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])', re.IGNORECASE)
_PROVIDER_TOKEN = re.compile(r'\b(?:AIza[\w-]{35}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk_(?:live|test)_[A-Za-z0-9]{12,})\b')
_CONTROL = re.compile(r'[\x00-\x1f\x7f]')


def safe_error_label(error):
    """Never include exception arguments, SQL parameters or response bodies."""
    return type(error).__name__


def redact_text(text):
    """Best-effort redaction for diagnostic messages, not general PII detection."""
    text = _ANSI.sub('', text)
    text = _PRIVATE_KEY.sub(REDACTED, text)
    text = _PRIVATE_PATH.sub(lambda match: match.group(1) + REDACTED, text)
    text = _CREDENTIAL_URL.sub(lambda match: match.group(1) + REDACTED + '@', text)
    text = _COOKIE_HEADER.sub(lambda match: match.group(1) + REDACTED, text)
    text = _AUTH_HEADER.sub(lambda match: match.group(1) + REDACTED, text)
    text = re.sub(r'([?&](?:code|state|sig|key)=)[^&\s#]+', r'\g<1>' + REDACTED, text, flags=re.I)
    text = _SECRET_FIELD.sub(lambda match: match.group('prefix') + REDACTED, text)
    text = _EMAIL.sub(REDACTED, text)
    text = _PROVIDER_TOKEN.sub(REDACTED, text)
    return _CONTROL.sub(lambda match: '\\x%02x' % ord(match.group()), text)


def access_message(message):
    """Allowlist only method and status; never emit URL, IP, query or headers."""
    match = _ACCESS_LINE.search(_ANSI.sub('', message))
    if match is None:
        return 'HTTP diagnostic (request details omitted)'
    return 'HTTP %s %s' % (match.group('method').upper(), match.group('status'))


def _exception_diagnostic(exc_info):
    if not exc_info or exc_info[0] is None:
        return ''
    # Do not use format_exception: it includes exception values, chained
    # exception messages and possibly source lines containing secrets.
    exc_type, _, tb = exc_info
    frames = traceback.extract_tb(tb, limit=12) if tb is not None else ()
    locations = ', '.join(
        f'{os.path.basename(frame.filename)}:{frame.lineno}:{frame.name}'
        for frame in frames
    )
    return f' | exception={exc_type.__name__}' + (f' frames={locations}' if locations else '')


class SecureLogFormatter(logging.Formatter):
    """Sanitise a copy: other handlers must not receive mutated LogRecords."""

    def __init__(self, base_formatter=None):
        super().__init__()
        self.base_formatter = base_formatter or logging.Formatter(_LOG_FORMAT)

    def format(self, record):
        clean = copy.copy(record)
        try:
            message = record.getMessage()
            if record.name in _ACCESS_LOGGERS or record.name.startswith(('werkzeug.', 'gunicorn.access.')):
                message = access_message(message)
            clean.msg = message + _exception_diagnostic(record.exc_info)
            clean.args = ()
            clean.exc_info = None
            clean.exc_text = None
            clean.stack_info = None
            return redact_text(self.base_formatter.format(clean))
        except Exception:
            # Never fall back to the original message or logging's error dump.
            return 'ERROR:secure_logging: diagnostic omitted (formatting failure)'


def configure_secure_logging(config_name):
    """Configure app sinks and pre-existing WSGI server handlers idempotently."""
    root = logging.getLogger()
    if not root.handlers:
        handlers = [logging.StreamHandler()]
        if config_name == 'development':
            handlers.insert(0, logging.FileHandler('app.log', encoding='utf-8'))
        logging.basicConfig(level=logging.INFO, format=_LOG_FORMAT, handlers=handlers)
    # Gunicorn installs its own non-propagating handlers before app import.
    # Werkzeug normally propagates to root, or already has a stream handler.
    targets = [root, *(logging.getLogger(name) for name in (
        'werkzeug', 'gunicorn.error', 'gunicorn.access', 'flask.app',
    ))]
    for target in targets:
        for handler in target.handlers:
            if not isinstance(handler.formatter, SecureLogFormatter):
                handler.setFormatter(SecureLogFormatter(handler.formatter))
