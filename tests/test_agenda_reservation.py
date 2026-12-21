"""Database-level tests; no Flask, real patient data or external services."""

import os
import threading
from datetime import date
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import Integer, create_engine, func, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from agenda_reservation import (
    AgendaBusyError, agenda_snapshot, commit_agenda_change, reserve_new_booking,
)
from post_commit_effects import run_post_commit_effect


class Base(DeclarativeBase):
    pass


class Appointment(Base):
    __tablename__ = 'agenda_test_appointment'
    id: Mapped[int] = mapped_column(primary_key=True)
    start: Mapped[int] = mapped_column(Integer)
    end: Mapped[int] = mapped_column(Integer)


class SleepCall(Base):
    __tablename__ = 'agenda_test_call'
    id: Mapped[int] = mapped_column(primary_key=True)
    start: Mapped[int] = mapped_column(Integer)
    end: Mapped[int] = mapped_column(Integer)


@pytest.fixture(params=['sqlite', 'postgresql'])
def engine(request, tmp_path):
    if request.param == 'sqlite':
        engine = create_engine(f'sqlite:///{tmp_path / "agenda.sqlite"}',
                               connect_args={'timeout': 5})
        Base.metadata.create_all(engine)
        try:
            yield engine
        finally:
            engine.dispose()
        return
    url = os.environ.get('AGENDA_TEST_DATABASE_URL')
    if not url:
        pytest.skip('AGENDA_TEST_DATABASE_URL must target a disposable PostgreSQL database')
    # Never use DATABASE_URL or drop existing tables. The explicitly supplied
    # disposable server must allow creation of an isolated temporary schema.
    raw = create_engine(url)
    if raw.dialect.name != 'postgresql':
        raw.dispose()
        pytest.fail('AGENDA_TEST_DATABASE_URL must be PostgreSQL')
    schema = 'agenda_test_' + uuid.uuid4().hex
    try:
        with raw.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA {schema}'))
        engine = raw.execution_options(schema_translate_map={None: schema})
        Base.metadata.create_all(engine)
        yield engine
    finally:
        with raw.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS {schema} CASCADE'))
        raw.dispose()


def occupied(session, start, end):
    return any(session.scalar(select(func.count()).select_from(model).where(
        model.start < end, model.end > start,
    )) for model in (Appointment, SleepCall))


def reserve(session, model, start, end, prepare=None):
    return reserve_new_booking(
        session, Appointment.__table__, model(start=start, end=end),
        lambda: occupied(session, start, end), prepare=prepare,
    )


def count_all(engine):
    with Session(engine) as session:
        return sum(session.scalar(select(func.count()).select_from(model))
                   for model in (Appointment, SleepCall))


@pytest.mark.parametrize('first,second', [
    (Appointment, Appointment), (SleepCall, SleepCall),
    (Appointment, SleepCall), (SleepCall, Appointment),
])
def test_concurrent_overlapping_reservations(engine, first, second):
    # Force both initial checks to observe a free slot before either writes.
    checked = threading.Barrier(2, timeout=10)
    def worker(model, start, end):
        with Session(engine) as session:
            assert not occupied(session, start, end)
            checked.wait()
            return reserve(session, model, start, end)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(worker, first, 30, 60)
        b = pool.submit(worker, second, 45, 75)
        results = [a.result(timeout=15), b.result(timeout=15)]
    assert sorted(results) == [False, True]
    assert count_all(engine) == 1


def test_adjacent_slots_allowed(engine):
    with Session(engine) as session:
        assert reserve(session, Appointment, 30, 60)
        assert reserve(session, SleepCall, 60, 90)
    assert count_all(engine) == 2


def test_rejected_booking_releases_lock(engine):
    with Session(engine) as session:
        assert reserve(session, Appointment, 30, 60)
        assert not reserve(session, SleepCall, 30, 60)
    with Session(engine) as session:
        assert reserve(session, SleepCall, 90, 120)
    assert count_all(engine) == 2


def test_prepare_failure_rolls_back_related_changes(engine):
    with Session(engine) as session:
        def prepare():
            session.flush()
            session.add(SleepCall(start=120, end=150))
            session.flush()
            raise ValueError('synthetic failure')
        with pytest.raises(ValueError, match='synthetic failure'):
            reserve(session, Appointment, 30, 60, prepare)
    assert count_all(engine) == 0
    with Session(engine) as session:
        assert reserve(session, SleepCall, 30, 60)


def test_dirty_session_rejected_without_discarding_changes(engine):
    with Session(engine) as session:
        unrelated = Appointment(start=30, end=60)
        session.add(unrelated)
        with pytest.raises(RuntimeError, match='clean unit of work'):
            reserve(session, SleepCall, 120, 150)
        assert unrelated in session.new
        session.rollback()
    assert count_all(engine) == 0


def test_sqlite_contention_is_retryable(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "busy.sqlite"}',
                           connect_args={'timeout': 0.05})
    Base.metadata.create_all(engine)
    try:
        with engine.connect() as blocker:
            blocker.exec_driver_sql('BEGIN IMMEDIATE')
            with Session(engine) as session:
                with pytest.raises(AgendaBusyError):
                    reserve(session, Appointment, 30, 60)
                assert not session.in_transaction()
            blocker.rollback()
        with Session(engine) as session:
            assert reserve(session, Appointment, 30, 60)
    finally:
        engine.dispose()



def move_booking(session, record, expected, start, end):
    def apply():
        record.start, record.end = start, end
        return record.id
    return commit_agenda_change(
        session, Appointment.__table__, (record,), expected,
        lambda: not occupied(session, start, end), apply,
    )


@pytest.mark.parametrize('first,second', [(Appointment, Appointment), (Appointment, SleepCall)])
def test_concurrent_moves_to_same_interval(engine, first, second):
    with Session(engine) as session:
        a, b = first(start=30, end=60), second(start=90, end=120)
        session.add_all([a, b])
        session.commit()
        identities = (a.id, b.id)
    barrier = threading.Barrier(2, timeout=10)
    def worker(model, identity):
        with Session(engine) as session:
            record = session.get(model, identity)
            expected = agenda_snapshot(record)
            assert not occupied(session, 150, 180)
            barrier.wait()
            return move_booking(session, record, expected, 150, 180)[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(worker, first, identities[0])
        b = pool.submit(worker, second, identities[1])
        assert sorted([a.result(timeout=15), b.result(timeout=15)]) == [False, True]
    assert count_all(engine) == 2


def test_move_competes_with_new_reservation(engine):
    with Session(engine) as session:
        record = Appointment(start=30, end=60)
        session.add(record)
        session.commit()
        identity = record.id
    barrier = threading.Barrier(2, timeout=10)
    def move():
        with Session(engine) as session:
            record = session.get(Appointment, identity)
            expected = agenda_snapshot(record)
            assert not occupied(session, 90, 120)
            barrier.wait()
            return move_booking(session, record, expected, 90, 120)[0]
    def book():
        with Session(engine) as session:
            assert not occupied(session, 90, 120)
            barrier.wait()
            return reserve(session, SleepCall, 90, 120)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(move), pool.submit(book)
        assert sorted([a.result(timeout=15), b.result(timeout=15)]) == [False, True]
    with Session(engine) as session:
        assert occupied(session, 90, 120)


def test_concurrent_edits_same_record_reject_stale_snapshot(engine):
    with Session(engine) as session:
        record = Appointment(start=30, end=60)
        session.add(record)
        session.commit()
        identity = record.id
    barrier = threading.Barrier(2, timeout=10)
    def worker(start):
        with Session(engine) as session:
            record = session.get(Appointment, identity)
            expected = agenda_snapshot(record)
            barrier.wait()
            return move_booking(session, record, expected, start, start + 30)[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(worker, 90), pool.submit(worker, 150)
        assert sorted([a.result(timeout=15), b.result(timeout=15)]) == [False, True]
    with Session(engine) as session:
        assert session.get(Appointment, identity).start in {90, 150}


def test_deleted_record_is_conflict(engine):
    with Session(engine) as reader, Session(engine) as writer:
        record = Appointment(start=30, end=60)
        reader.add(record)
        reader.commit()
        identity = record.id
        expected = agenda_snapshot(record)
        writer.delete(writer.get(Appointment, identity))
        writer.commit()
        assert move_booking(reader, record, expected, 90, 120) == (False, None)
        assert not reader.in_transaction()


def test_change_rolls_back_related_rows_on_failure(engine):
    with Session(engine) as session:
        record = Appointment(start=30, end=60)
        session.add(record)
        session.commit()
        identity = record.id
        expected = agenda_snapshot(record)
        def fail():
            record.start = 90
            session.add(SleepCall(start=120, end=150))
            session.flush()
            raise ValueError('synthetic failure')
        with pytest.raises(ValueError, match='synthetic failure'):
            commit_agenda_change(session, Appointment.__table__, (record,), expected, lambda: True, fail)
        assert not session.in_transaction()
        assert session.get(Appointment, identity).start == 30
    assert count_all(engine) == 1


def test_proposal_and_booking_snapshot_is_atomic(engine):
    # Model two related persisted records; a concurrent edit to either must
    # reject the whole unit before the apply callback runs.
    with Session(engine) as reader, Session(engine) as writer:
        record = Appointment(start=30, end=60)
        related = SleepCall(start=90, end=120)
        reader.add_all([record, related])
        reader.commit()
        expected = agenda_snapshot(record, related)
        changed = writer.get(SleepCall, related.id)
        changed.start = 100
        writer.commit()
        def should_not_apply():
            pytest.fail('stale compound update must not run')
        assert commit_agenda_change(
            reader, Appointment.__table__, (record, related), expected,
            lambda: True, should_not_apply,
        ) == (False, None)
        assert record.start == 30


def test_failed_effect_does_not_undo_commit_or_block_next_effect(engine):
    with Session(engine) as session:
        record = Appointment(start=30, end=60)
        assert reserve_new_booking(session, Appointment.__table__, record, lambda: False)
        identity = record.id
        reported, called = [], []
        def failing_effect():
            session.add(SleepCall(start=90, end=120))
            session.flush()
            raise RuntimeError('synthetic private payload')
        assert not run_post_commit_effect(session, failing_effect, reported.append)
        assert reported == ['RuntimeError']
        assert run_post_commit_effect(session, lambda: (called.append('email') or True), reported.append)
        assert called == ['email']
        assert session.get(Appointment, identity) is not None
    assert count_all(engine) == 1


def test_reporter_failure_rolls_back_but_keeps_primary_commit(engine):
    with Session(engine) as session:
        assert reserve(session, Appointment, 30, 60)
        def fail():
            raise OSError('synthetic')
        def reporter(_error_type):
            session.add(SleepCall(start=90, end=120))
            session.flush()
            raise RuntimeError('synthetic reporter failure')
        assert not run_post_commit_effect(session, fail, reporter)
        assert not session.in_transaction()
    assert count_all(engine) == 1


def test_false_result_does_not_duplicate_existing_failure_reporting(engine):
    with Session(engine) as session:
        reported = []
        assert not run_post_commit_effect(session, lambda: False, reported.append)
        assert not reported


def test_post_commit_effect_rejects_pending_writes(engine):
    with Session(engine) as session:
        record = Appointment(start=30, end=60)
        session.add(record)
        with pytest.raises(RuntimeError, match='clean unit of work'):
            run_post_commit_effect(session, lambda: pytest.fail('must not run'), lambda _: None)
        assert record in session.new
        session.rollback()


def test_shared_reservation_serializes_with_exclusive_change(engine):
    from agenda_reservation import lock_agenda_writer

    entered = threading.Event()
    release = threading.Event()

    def create():
        with Session(engine) as session:
            def pause():
                entered.set()
                assert release.wait(5)
            return reserve_new_booking(
                session, Appointment.__table__, Appointment(start=30, end=60),
                lambda: occupied(session, 30, 60), interval_lock=pause,
            )

    def change():
        with Session(engine) as session:
            lock_agenda_writer(session, Appointment.__table__)
            return occupied(session, 45, 75)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(create)
        assert entered.wait(5)
        second = pool.submit(change)
        try:
            with pytest.raises(TimeoutError):
                second.result(timeout=0.1)
        finally:
            release.set()
        assert first.result(timeout=10)
        assert second.result(timeout=10)


@pytest.mark.parametrize('dialect,isolation,message', [
    pytest.param('postgresql', 'AUTOCOMMIT', 'transaction', id='mock-autocommit'),
    pytest.param('postgresql', 'REPEATABLE READ', 'READ COMMITTED', id='mock-isolation'),
    ('unsupported', 'READ COMMITTED', 'Unsupported'),
])
def test_rejects_unsafe_connection_before_writes(dialect, isolation, message):
    from unittest.mock import Mock
    from agenda_reservation import acquire_agenda_lock

    session = Mock()
    connection = session.connection.return_value
    connection.dialect.name = dialect
    connection.get_execution_options.return_value = {'isolation_level': isolation}
    connection.get_isolation_level.return_value = isolation
    with pytest.raises(RuntimeError, match=message):
        acquire_agenda_lock(session, Appointment.__table__)
    connection.execute.assert_not_called()


@pytest.mark.parametrize('code', ['55P03', '40001', '40P01', '08006'])
def test_writer_rolls_back_and_only_translates_contention(code):
    from unittest.mock import Mock
    from sqlalchemy.exc import OperationalError
    from agenda_reservation import lock_agenda_writer

    session = Mock()
    original = RuntimeError('synthetic')
    original.sqlstate = code
    session.connection.side_effect = OperationalError(None, None, original)
    with pytest.raises(OperationalError if code == '08006' else AgendaBusyError):
        lock_agenda_writer(session, Appointment.__table__)
    session.rollback.assert_called_once_with()


def test_writer_rejects_transient_record_and_rolls_back():
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session:
            record = Appointment(start=30, end=60)
            with pytest.raises(RuntimeError, match='persisted records'):
                move_booking(session, record, agenda_snapshot(record), 45, 75)
            assert not session.in_transaction()
    finally:
        engine.dispose()


def test_only_one_worker_claims_delivery(engine, monkeypatch):
    from types import SimpleNamespace
    from sqlalchemy.orm import scoped_session, sessionmaker
    import agenda_delivery as queue
    from studio_models import AgendaDelivery, utc_now

    AgendaDelivery.__table__.create(engine)
    sessions = scoped_session(sessionmaker(bind=engine))
    monkeypatch.setattr(queue, 'db', SimpleNamespace(session=sessions))
    now = utc_now()
    with Session(engine) as session:
        session.add(AgendaDelivery(batch='sample', entity='CallSonno', entity_id=1,
                                   action='receipt', fingerprint='test', available_at=now))
        session.commit()
    barrier = threading.Barrier(2)

    def claim(recovering):
        try:
            barrier.wait(timeout=5)
            return queue._claim('sample', 'receipt', now, recovering)
        finally:
            sessions.remove()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, [True, False]))
    assert results.count(None) == 1
    with Session(engine) as session:
        row = session.scalars(select(AgendaDelivery)).one()
        assert (row.state, row.attempts) == ('sending', 1)


def test_writer_contention_rolls_back_and_can_retry(engine):
    from agenda_reservation import lock_agenda_writer

    with Session(engine) as first, Session(engine) as second:
        lock_agenda_writer(first, Appointment.__table__)
        if engine.dialect.name == 'postgresql':
            assert first.scalar(text('SHOW lock_timeout')) == '5s'
        with pytest.raises(AgendaBusyError):
            lock_agenda_writer(second, Appointment.__table__)
        assert not second.in_transaction()
        first.rollback()
        lock_agenda_writer(second, Appointment.__table__)
        assert second.in_transaction()


def test_concurrent_scheduler_reserves_one_recipient_intent(engine, monkeypatch):
    from types import SimpleNamespace
    from flask import Flask
    from sqlalchemy.orm import scoped_session, sessionmaker
    import secrets
    import scheduled_delivery
    from studio_models import db as models_db, Corso, IscrizioneCorso, AgendaDelivery, CourseReminder

    models_db.metadata.create_all(engine)
    with Session(engine) as session:
        course = Corso(tipo='bls-d', titolo='Test', data='2099-05-03', ora='10:00')
        record = IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
            nome='Test', telefono='0000000000', email='test@example.invalid', codice_fiscale='', stato='Confermato')
        session.add(record)
        session.commit()
        identity = record.id
    sessions = scoped_session(sessionmaker(bind=engine))
    monkeypatch.setattr(scheduled_delivery, 'db', SimpleNamespace(session=sessions))
    local = Flask(__name__)
    local.secret_key = secrets.token_hex(32)
    barrier = threading.Barrier(2)

    def enqueue(_):
        try:
            with local.app_context():
                barrier.wait(timeout=5)
                record = sessions.get(IscrizioneCorso, identity)
                key = scheduled_delivery.enqueue(record, 'reminder_course', record.email, 'synthetic',
                    legacy_key='b' * 64, event_date=date(2099, 5, 1))
                sessions.commit()
                return key
        finally:
            sessions.remove()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(enqueue, [1, 2]))
    assert results.count(None) == 1
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(AgendaDelivery)) == 1
        assert session.scalar(select(func.count()).select_from(CourseReminder)) == 1


def test_calendar_claims_for_same_course_are_serialized(engine, monkeypatch):
    from types import SimpleNamespace
    from sqlalchemy.orm import scoped_session, sessionmaker
    import agenda_delivery
    from studio_models import db as models_db, Corso, AgendaDelivery, utc_now

    models_db.metadata.create_all(engine)
    now = utc_now()
    with Session(engine) as session:
        course = Corso(tipo='bls-d', titolo='Test', data='2099-05-03', ora='10:00')
        session.add(course)
        session.flush()
        for batch in ['first', 'second']:
            session.add(AgendaDelivery(batch=batch, entity='Corso', entity_id=course.id,
                action='sync', fingerprint='test', available_at=now))
        session.commit()
    sessions = scoped_session(sessionmaker(bind=engine))
    monkeypatch.setattr(agenda_delivery, 'db', SimpleNamespace(session=sessions))
    barrier = threading.Barrier(2)

    def claim(batch):
        try:
            barrier.wait(timeout=5)
            return agenda_delivery._claim(batch, 'sync', now, False)
        finally:
            sessions.remove()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(claim, ['first', 'second']))
    assert claims.count(None) == 1
    with Session(engine) as session:
        rows = session.scalars(select(AgendaDelivery)).all()
        assert sorted(row.state for row in rows) == ['pending', 'sending']
