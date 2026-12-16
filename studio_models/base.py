"""Shared, initially unbound ORM registry and stable column defaults."""

from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

# One registry for all mapped classes. Binding happens in the application factory.
db = SQLAlchemy()
DURATA_SLOT_MINUTI = 30
DURATA_CORSO_DEFAULT_ORE = 2


def utc_now():
    """Return an unambiguous UTC instant for timezone-naive DB columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
