"""Transaction-scoped coordination for local agenda reservations.

Every participating writer must acquire the same lock before its final
availability check and retain it until commit or rollback. The lock does not
coordinate external Calendar writers or legacy routes that do not use it.
"""

from collections.abc import Callable
from copy import deepcopy

from sqlalchemy import false, inspect, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm.exc import ObjectDeletedError


# Stable signed 64-bit key, scoped to this PostgreSQL database. Do not change
# it during rolling upgrades or derive it from a Python process hash.
AGENDA_LOCK_KEY = 0x534353545544494F


class AgendaBusyError(RuntimeError):
    """The local agenda could not be locked safely; retry the request."""


def acquire_agenda_lock(session, appointment_table, *, interval_lock=None):
    """Acquire a database lock on the caller's current transaction.

    PostgreSQL uses a transaction-level advisory lock (not a session lock).
    SQLite obtains its single writer lock via a no-op UPDATE. Unlike BEGIN
    IMMEDIATE this also works with SQLAlchemy's already-open transactions;
    an old read snapshot that cannot be upgraded fails closed.
    """
    connection = session.connection()
    dialect = connection.dialect.name
    if connection.get_execution_options().get('isolation_level') == 'AUTOCOMMIT':
        raise RuntimeError('Agenda reservations require a database transaction.')
    if dialect == 'postgresql':
        if connection.get_isolation_level().upper() != 'READ COMMITTED':
            raise RuntimeError('Agenda reservations require PostgreSQL READ COMMITTED.')
        # Single-slot writers share the gate, then take ordered time buckets.
        # Multi-slot changes and maintenance take the gate exclusively.
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        statement = (
            'SELECT pg_advisory_xact_lock_shared(:agenda_key)' if interval_lock
            else 'SELECT pg_advisory_xact_lock(:agenda_key)'
        )
        connection.execute(text(statement), {'agenda_key': AGENDA_LOCK_KEY})
    elif dialect == 'sqlite':
        connection.execute(
            appointment_table.update().where(false()).values(id=appointment_table.c.id)
        )
    else:
        raise RuntimeError('Unsupported database dialect for agenda reservations.')
    if interval_lock:
        interval_lock()


def _is_lock_contention(error: OperationalError) -> bool:
    original = error.orig
    # SQLite extended result codes retain the primary code in the low byte.
    sqlite_code = getattr(original, 'sqlite_errorcode', None)
    if isinstance(sqlite_code, int) and (sqlite_code & 0xFF) in {5, 6}:
        return True
    return getattr(original, 'sqlstate', None) in {'55P03', '40001', '40P01'}


def lock_agenda_writer(session, appointment_table):
    """Acquire the exclusive gate before a legacy writer takes any row lock."""
    try:
        acquire_agenda_lock(session, appointment_table)
    except OperationalError as error:
        session.rollback()
        if _is_lock_contention(error):
            raise AgendaBusyError('Agenda temporarily busy.') from None
        raise


def reserve_new_booking(
    session,
    appointment_table,
    record,
    is_occupied: Callable[[], bool],
    *,
    interval_lock: Callable[[], None] | None = None,
    prepare: Callable[[], None] | None = None,
) -> bool:
    """Check and save a new reservation atomically, owning this transaction.

    Call only before unrelated changes are staged or flushed. ``prepare`` may
    add related database rows but must not commit, roll back or call external
    services. Return False for a conflict, without persisting the reservation.
    Database failures roll back; recognized contention is safe to retry.
    """
    def apply_change():
        session.add(record)
        if prepare is not None:
            prepare()

    saved, _ = commit_agenda_change(
        session, appointment_table, (), (), lambda: not is_occupied(), apply_change,
        interval_lock=interval_lock,
    )
    return saved


def agenda_snapshot(*records):
    """Capture mapped column values for an optimistic recheck after locking.

    This is transient in-memory state, never a log or an audit payload.
    """
    return tuple(
        tuple(deepcopy(getattr(record, attr.key)) for attr in inspect(record).mapper.column_attrs)
        for record in records
    )


def commit_agenda_change(
    session, appointment_table, records, expected_snapshot,
    is_allowed: Callable[[], bool], apply_change: Callable[[], object],
    *, interval_lock: Callable[[], None] | None = None,
):
    """Own one local transaction, checking stale rows and availability.

    Call after external read-only checks, before modifying any ORM object.
    Callbacks must not commit, roll back or perform external I/O. Return
    (False, None) on a stale row or unavailable slot, otherwise (True, result).
    """
    if session.new or session.dirty or session.deleted:
        raise RuntimeError('Agenda change requires a clean unit of work.')
    try:
        acquire_agenda_lock(session, appointment_table, interval_lock=interval_lock)
        session.expire_all()
        try:
            # PostgreSQL row locks also protect these particular rows against
            # writers that do not yet participate in the common agenda lock.
            for record in records:
                state = inspect(record)
                if state.identity is None:
                    raise RuntimeError('Agenda change requires persisted records.')
                current = session.get(
                    state.mapper.class_, state.identity,
                    populate_existing=True, with_for_update=True,
                )
                if current is None:
                    session.rollback()
                    return False, None
            current_snapshot = agenda_snapshot(*records)
        except ObjectDeletedError:
            session.rollback()
            return False, None
        if current_snapshot != expected_snapshot or not is_allowed():
            session.rollback()
            return False, None
        result = apply_change()
        session.commit()
        return True, result
    except OperationalError as error:
        session.rollback()
        if _is_lock_contention(error):
            raise AgendaBusyError('Agenda temporarily busy.') from None
        raise
    except Exception:
        session.rollback()
        raise
