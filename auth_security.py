"""Pure security policies for environment selection and administrative login."""

import ipaddress
import re
import secrets
from urllib.parse import unquote, urlsplit, urlunsplit


_RUNTIME_PROFILES = {
    'paypal_sandbox': frozenset({'paypal_sandbox'}),
    'development': frozenset({'development'}),
    'default': frozenset({'development'}),
    'production': frozenset({'staging', 'production'}),
    'testing': frozenset({'testing'}),
    'paz_a2_postgres_testing': frozenset({'testing'}),
    'payment_sandbox': frozenset({'payment_sandbox'}),
}


def validate_runtime_profile(profile: str, environment: str) -> None:
    """Fail closed if a runtime typo could skip external-environment checks."""
    if environment not in _RUNTIME_PROFILES.get(profile, frozenset()):
        raise RuntimeError('Configurazione FLASK_ENV/APP_ENV non valida o incompatibile.')


def _unsafe_url_characters(value: str) -> bool:
    return any(c.isspace() or ord(c) < 32 or ord(c) == 127 or c == '\\' for c in value)


def valid_https_origin(value: object) -> bool:
    """Accept a single HTTPS origin, without credentials or URL suffixes."""
    if not isinstance(value, str) or not value or _unsafe_url_characters(value):
        return False
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        if (
            parsed.scheme != 'https' or not host or parsed.port not in {None, 443}
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {'', '/'} or '?' in value or '#' in value
        ):
            return False
        if '%' in host or parsed.netloc.endswith(':'):
            return False
        try:
            ipaddress.ip_address(host)
        except ValueError:
            # Permit ordinary DNS names and localhost; IDNs use punycode.
            labels = host.rstrip('.').split('.')
            if len(host) > 253 or not all(
                re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?', label)
                for label in labels
            ):
                return False
        return True
    except ValueError:
        return False


def safe_redirect_path(target: object, host_url: str) -> str | None:
    """Return a relative local Location, never an externally supplied origin."""
    if not isinstance(target, str) or not target or _unsafe_url_characters(target):
        return None
    if target.startswith('//'):
        return None
    try:
        parsed = urlsplit(target)
        current = urlsplit(host_url)
        if parsed.scheme:
            if (
                parsed.scheme not in {'http', 'https'} or not parsed.netloc
                or parsed.netloc != current.netloc
                or parsed.username is not None or parsed.password is not None
            ):
                return None
            path = parsed.path or '/'
        else:
            if parsed.netloc or not target.startswith('/'):
                return None
            path = parsed.path
        # Reject encoded separators and controls that could be interpreted
        # differently by clients and proxies. Preserve the actual encoded path.
        decoded = unquote(path, errors='strict')
        if not path.startswith('/') or path.startswith('//') or decoded.startswith('//'):
            return None
        if any(c == '\\' or ord(c) < 32 or ord(c) == 127 for c in decoded):
            return None
        return urlunsplit(('', '', path, parsed.query, parsed.fragment))
    except (ValueError, UnicodeError):
        return None


def valid_login_fields(username: object, password: object) -> bool:
    """Bound input before database lookup and expensive password verification."""
    return (
        isinstance(username, str) and isinstance(password, str)
        and 1 <= len(username) <= 100 and 1 <= len(password) <= 1024
        and '\x00' not in username and '\x00' not in password
    )


def basic_credentials_match(
    username: object, password: object, expected_username: object, expected_password: object,
) -> bool:
    """Compare UTF-8 bytes, including non-ASCII input, without leaking errors."""
    values = (username, password, expected_username, expected_password)
    if not all(isinstance(value, str) and value for value in values):
        return False
    try:
        user, supplied, expected_user, expected = (value.encode('utf-8') for value in values)
    except UnicodeError:
        return False
    user_ok = secrets.compare_digest(user, expected_user)
    password_ok = secrets.compare_digest(supplied, expected)
    return user_ok and password_ok
