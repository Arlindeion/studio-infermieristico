"""Shared form CSRF validation, independent of Flask and persistence."""

from collections.abc import MutableMapping
from secrets import compare_digest


CSRF_SESSION_KEY = "_csrf_token"


def validate_form_csrf(
    session_data: MutableMapping[str, object],
    supplied: object,
    *,
    consume: bool = False,
) -> bool:
    """Fail closed for missing or malformed tokens; compare ASCII in constant time.

    ``consume=True`` preserves legacy form behavior: remove the stored token
    even on failure. Reusable admin/AJAX flows leave the token untouched.
    This is a validation primitive, not a global request guard or an
    idempotency guarantee across concurrent Flask cookie sessions.
    """
    expected = (
        session_data.pop(CSRF_SESSION_KEY, None)
        if consume
        else session_data.get(CSRF_SESSION_KEY)
    )
    if not isinstance(expected, str) or not isinstance(supplied, str):
        return False
    if not expected or not supplied or not expected.isascii() or not supplied.isascii():
        return False
    return compare_digest(expected, supplied)
