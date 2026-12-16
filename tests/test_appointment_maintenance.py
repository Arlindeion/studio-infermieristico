"""Database tests with synthetic rows; no Flask, email or Google Calendar."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from appointment_maintenance import complete_elapsed_appointments


class Base(DeclarativeBase):
    pass


class Appointment(Base):
    __tablename__ = 'appointment_maintenance_test'
    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[str]
    ora: Mapped[str]
    duration_minutes: Mapped[int]
    stato: Mapped[str]
    archiviato_il: Mapped[datetime | None]


class Audit(Base):
    __tablename__ = 'appointment_maintenance_audit_test'
    id: Mapped[int] = mapped_column(primary_key=True)
    azione: Mapped[str]
    entita_tipo: Mapped[str]
    entita_id: Mapped[int]
    dettagli: Mapped[str]
    admin_id: Mapped[int | None]


NOW = datetime(2099, 6, 10, 11, 0, tzinfo=ZoneInfo('Europe/Rome'))


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "maintenance.sqlite"}',
                           connect_args={'timeout': 5})
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        engine.dispose()


def end_of(appointment):
    start = datetime.fromisoformat(f'{appointment.data}T{appointment.ora}')
    return start.replace(tzinfo=NOW.tzinfo) + timedelta(minutes=appointment.duration_minutes)


def seed(engine, *rows):
    with Session(engine) as session:
        for row in rows:
            values = dict(data='2099-06-10', ora='10:00', duration_minutes=30,
                          stato='Confermato', archiviato_il=None)
            values.update(row)
            session.add(Appointment(**values))
        session.commit()


def complete(session, **kwargs):
    return complete_elapsed_appointments(session, Appointment, Audit,
                                         **({'now': NOW, 'interval_end': end_of} | kwargs))


def read(engine):
    with Session(engine) as session:
        statuses = session.scalars(select(Appointment.stato).order_by(Appointment.id)).all()
        audits = session.scalars(select(Audit).order_by(Audit.id)).all()
        return statuses, [(a.entita_id, a.admin_id, a.azione, a.dettagli) for a in audits]


def test_elapsed_and_audit_in_same_commit(engine):
    seed(engine, {}, {'data': '2099-06-09', 'ora': '18:00'}, {'ora': '12:00'})
    with Session(engine) as session:
        assert complete(session) == 2
    statuses, audits = read(engine)
    assert statuses == ['Concluso', 'Concluso', 'Confermato']
    assert [(a[0], a[1], a[2]) for a in audits] == [(1, None, 'stato_automatico'), (2, None, 'stato_automatico')]
    assert all('Concluso' in a[3] for a in audits)


@pytest.mark.parametrize('row', [
    {'stato': 'In attesa'}, {'stato': 'Annullato'}, {'stato': 'Concluso'},
    {'stato': 'Assente'}, {'archiviato_il': NOW}, {'ora': '10:30'},
    {'ora': '10:45'}, {'data': '2099-06-11'}, {'ora': 'non-valida'},
    {'data': '2099-06-00'},
])
def test_preserve_non_elapsed_inactive_or_invalid_rows(engine, row):
    seed(engine, row)
    with Session(engine) as session:
        assert complete(session) == 0
    assert read(engine) == ([row.get('stato', 'Confermato')], [])


def test_repeated_job_is_idempotent(engine):
    seed(engine, {})
    with Session(engine) as session:
        assert complete(session) == 1
        assert complete(session) == 0
    assert len(read(engine)[1]) == 1


def test_concurrent_jobs_do_not_duplicate_audit(engine):
    seed(engine, {}, {})
    barrier = Barrier(2, timeout=5)

    def worker():
        with Session(engine) as session:
            barrier.wait()
            return complete(session)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        assert sorted(f.result(timeout=10) for f in futures) == [0, 2]
    assert len(read(engine)[1]) == 2


def test_unexpected_error_rolls_back_status_and_audit(engine):
    seed(engine, {}, {})

    def fail_second(appointment):
        if appointment.id == 2:
            raise RuntimeError('synthetic fault')
        return end_of(appointment)

    with Session(engine) as session:
        with pytest.raises(RuntimeError, match='synthetic fault'):
            complete(session, interval_end=fail_second)
    assert read(engine) == (['Confermato', 'Confermato'], [])


def test_requires_aware_clock(engine):
    seed(engine, {})
    with Session(engine) as session:
        with pytest.raises(ValueError, match='aware clock'):
            complete(session, now=NOW.replace(tzinfo=None))
    assert read(engine) == (['Confermato'], [])
