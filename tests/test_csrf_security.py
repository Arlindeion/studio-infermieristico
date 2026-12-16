"""Regression tests for the shared CSRF primitive; no database or network."""

import pytest

from csrf_security import CSRF_SESSION_KEY, validate_form_csrf


TOKEN = "a" * 64


@pytest.mark.parametrize("consume", [False, True])
@pytest.mark.parametrize("supplied", [None, "", "b" * 64, "é", b"a", 123, [], {}])
def test_invalid_submission_is_rejected(supplied, consume):
    session = {CSRF_SESSION_KEY: TOKEN, "other": "preserved"}
    assert not validate_form_csrf(session, supplied, consume=consume)
    assert session["other"] == "preserved"
    assert (CSRF_SESSION_KEY in session) is not consume


@pytest.mark.parametrize("expected", [None, "", "é", b"a", 123, [], {}])
def test_malformed_stored_token_fails_closed(expected):
    assert not validate_form_csrf({CSRF_SESSION_KEY: expected}, TOKEN)


def test_missing_session_token_is_rejected():
    assert not validate_form_csrf({}, TOKEN)


def test_reusable_token_remains_valid():
    session = {CSRF_SESSION_KEY: TOKEN}
    assert validate_form_csrf(session, TOKEN)
    assert validate_form_csrf(session, TOKEN)
    assert session[CSRF_SESSION_KEY] == TOKEN


def test_legacy_consumption_preserved():
    session = {CSRF_SESSION_KEY: TOKEN}
    assert validate_form_csrf(session, TOKEN, consume=True)
    assert CSRF_SESSION_KEY not in session
    assert not validate_form_csrf(session, TOKEN, consume=True)


def test_session_tokens_are_not_interchangeable():
    assert not validate_form_csrf({CSRF_SESSION_KEY: "c" * 64}, TOKEN)
