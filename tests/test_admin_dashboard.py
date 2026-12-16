"""Read-side dashboard tests using synthetic data and a real SQLite session."""

from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import Column, Integer, String, DateTime, create_engine, event
from sqlalchemy.orm import declarative_base, Session

from admin_dashboard import (
    active_course_seats, agenda_period, build_agenda_context, patient_metrics,
    sleep_funnel, week_layout, weekly_course_metrics,
)
from admin_dashboard_queries import load_appointments

TODAY = date(2026, 12, 16)
MONTHS = 'Gennaio Febbraio Marzo Aprile Maggio Giugno Luglio Agosto Settembre Ottobre Novembre Dicembre'.split()


@pytest.mark.parametrize(('args', 'view', 'start', 'end', 'previous', 'following'), [
    ({}, 'settimana', '2026-12-14', '2026-12-20', '2026-12-07', '2026-12-21'),
    ({'vista': 'ignota', 'data': 'errata'}, 'settimana', '2026-12-14', '2026-12-20', '2026-12-07', '2026-12-21'),
    ({'vista': 'giorno', 'data': '2027-01-01'}, 'giorno', '2027-01-01', '2027-01-01', '2026-12-31', '2027-01-02'),
    ({'vista': 'giorno', 'data': '2026-02-29'}, 'giorno', '2026-12-16', '2026-12-16', '2026-12-15', '2026-12-17'),
    ({'vista': 'mese', 'mese': '2028-02'}, 'mese', '2028-02-01', '2028-02-29', '2028-01-01', '2028-03-01'),
    ({'vista': 'mese', 'mese': '2027-13'}, 'mese', '2026-12-01', '2026-12-31', '2026-11-01', '2027-01-01'),
    ({'vista': 'mese', 'data': '2027-01-14'}, 'mese', '2027-01-01', '2027-01-31', '2026-12-01', '2027-02-01'),
    ({'vista': 'settimana', 'data': '2027-01-01'}, 'settimana', '2026-12-28', '2027-01-03', '2026-12-21', '2027-01-04'),
])
def test_period(args, view, start, end, previous, following):
    result = agenda_period(args, TODAY)
    assert result.view == view
    assert [d.isoformat() for d in (result.start, result.end, result.previous, result.following)] == [start, end, previous, following]


def sample_event(hour, minute, duration):
    start = datetime.combine(TODAY, datetime.min.time()).replace(hour=hour, minute=minute)
    return {'inizio': start, 'fine': start + timedelta(minutes=duration), 'titolo': 'Test'}


@pytest.mark.parametrize(('hour', 'minute', 'duration', 'hidden', 'top', 'height'), [
    (17, 0, 30, False, 600 / 9, 30 / 9),
    (6, 30, 60, False, 0, 30 / 9),
    (6, 0, 60, True, 0, 1.8),
    (22, 0, 30, True, 100, 1.8),
    (21, 45, 60, False, 885 / 9, 1.8),
    (10, 0, 0, False, 180 / 9, 1.8),
    (10, 0, 15, False, 180 / 9, 1.8),
])
def test_layout(hour, minute, duration, hidden, top, height):
    result = week_layout(sample_event(hour, minute, duration))
    assert result['week_hidden'] is hidden
    assert result['week_duration_minutes'] == max(1, duration)
    assert result['week_top_percent'] == pytest.approx(top)
    assert result['week_height_percent'] == pytest.approx(height)


@pytest.mark.parametrize('view', ['giorno', 'settimana', 'mese'])
def test_agenda_context(view):
    item = sample_event(10, 0, 30)
    loader = Mock(return_value=[item])
    result = build_agenda_context({'vista': view}, TODAY, MONTHS, loader)
    loader.assert_called_once_with(result['inizio_agenda'], result['fine_agenda'])
    assert set(result) == {
        'agenda_per_giorno', 'giorni_agenda', 'inizio_agenda', 'fine_agenda',
        'agenda_precedente', 'agenda_successiva', 'calendario_mese',
        'etichetta_mese', 'vista_agenda', 'eventi_oggi_count',
    }
    assert result['eventi_oggi_count'] == 1
    assert result['etichetta_mese'] == 'Dicembre 2026'
    assert len(result['giorni_agenda']) == (7 if view == 'settimana' else 0)
    assert 'week_hidden' not in item
    assert ('week_hidden' in result['agenda_per_giorno'][TODAY][0]) == (view == 'settimana')
    if view == 'mese':
        today_cells = [cell for week in result['calendario_mese'] for cell in week if cell['oggi']]
        assert len(today_cells) == 1 and today_cells[0]['eventi'] == [item]
    else:
        assert result['calendario_mese'] == []


def test_empty_agenda():
    assert build_agenda_context({}, TODAY, MONTHS, lambda *_: [])['eventi_oggi_count'] == 0


def contact(value, kind='telefono', archived=False):
    return SimpleNamespace(tipo=kind, valore_normalizzato=value, archiviato_il=TODAY if archived else None)


def patient(pk, contacts, state='attiva', phone='1', email='a', review=False):
    return SimpleNamespace(id=pk, recapiti=contacts, stato=state, telefono=phone, email=email, anagrafica_da_verificare=review)


def test_patient_collision_and_distinct_owners():
    patients = [
        patient(1, [contact('shared'), contact('shared')]),
        patient(2, [contact('shared')], email=None, review=True),
        patient(3, [contact('shared', archived=True), contact('shared', 'email')]),
        patient(4, [contact('shared')], state='archiviata'),
        patient(5, [contact('unique'), contact('unique')], phone=None),
        patient(6, [contact(None)]),
    ]
    metrics, collisions = patient_metrics(patients)
    assert metrics == {'totali': 5, 'da_verificare': 1, 'recapiti_incompleti': 2, 'collisioni': 2}
    assert collisions == {1, 2}


def test_empty_patient_metrics():
    assert patient_metrics([]) == ({'totali': 0, 'da_verificare': 0, 'recapiti_incompleti': 0, 'collisioni': 0}, set())


Base = declarative_base()


class Appointment(Base):
    __tablename__ = 'appointment_test'
    id = Column(Integer, primary_key=True)
    stato = Column(String)
    data = Column(String)
    ora = Column(String)


class Registration(Base):
    __tablename__ = 'registration_test'
    id = Column(Integer, primary_key=True)
    corso_id = Column(Integer)
    stato = Column(String)
    posti = Column(Integer)
    partecipazione = Column(String)
    archiviata_il = Column(DateTime)


@pytest.fixture
def isolated_db():
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    statements = []
    def capture(_conn, _cursor, statement, _params, _ctx, _many):
        statements.append(statement)
    event.listen(engine, 'before_cursor_execute', capture)
    with Session(engine) as session:
        yield session, statements
    engine.dispose()


@pytest.mark.parametrize(('selected', 'ids', 'queries'), [
    ('in_attesa', [2, 1], 1), ('confermati', [3], 2),
    ('annullati', [4], 2), ('passati', [5, 6, 2], 2), ('unknown', [], 1),
])
def test_appointment_filters_and_query_count(isolated_db, selected, ids, queries):
    session, statements = isolated_db
    session.add_all([Appointment(id=i, stato=s, data=d, ora=t) for i, s, d, t in [
        (1, 'In attesa', '2026-12-17', '10:00'),
        (2, 'In attesa', '2026-12-14', '10:00'),
        (3, 'Confermato', '2026-12-16', '08:00'),
        (4, 'Annullato', '2026-12-14', '09:00'),
        (5, 'Concluso', '2026-12-15', '11:00'),
        (6, 'Confermato', '2026-12-15', '10:00'),
        (7, None, '2026-12-13', '09:00'),
    ]])
    session.commit()
    statements.clear()
    rows, pending = load_appointments(session, Appointment, selected, TODAY.isoformat())
    assert [row.id for row in rows] == ids
    assert pending == 2
    assert len(statements) == queries
    assert all(sql.lstrip().upper().startswith('SELECT') for sql in statements)


@pytest.mark.parametrize('course_count', [1, 10, 40])
def test_seats_match_sql_and_reuse_loaded_rows(isolated_db, course_count):
    session, statements = isolated_db
    for course_id in range(1, course_count + 1):
        for state, seats, participation, archived in [
            ('Confermato', 2, None, None), ('Nuova', 0, 'pair', None),
            ('Contattato', None, 'pair', None), ('Invitato', 9, None, None),
            ('Lista attesa', 9, None, None), ('Annullato', 9, None, None),
            (None, 9, None, None), ('Confermato', 9, None, datetime.now()),
        ]:
            session.add(Registration(corso_id=course_id, stato=state, posti=seats, partecipazione=participation, archiviata_il=archived))
    session.commit()
    def fallback(value):
        return 2 if value == 'pair' else 1
    statements.clear()
    all_rows = session.query(Registration).all()
    by_course = {}
    for row in all_rows:
        by_course.setdefault(row.corso_id, []).append(row)
    result = [active_course_seats(by_course[i], fallback) for i in by_course]
    assert result == [4] * course_count
    assert len(statements) == 1
    statements.clear()
    expected = []
    for course_id in by_course:
        rows = session.query(Registration).filter(
            Registration.corso_id == course_id,
            Registration.stato.notin_(['Annullato', 'Lista attesa', 'Invitato']),
            Registration.archiviata_il.is_(None),
        ).all()
        expected.append(sum(r.posti if r.posti is not None else fallback(r.partecipazione) for r in rows))
    assert result == expected
    assert len(statements) == course_count


def test_weekly_metrics_boundaries_and_empty_capacity():
    rows = [{'corso': SimpleNamespace(data=(TODAY + timedelta(days=offset)).isoformat(), capienza_massima=capacity), 'posti_attivi': seats}
            for offset, capacity, seats in [(-1, 9, 9), (0, 5, 2), (7, None, 3), (8, 9, 9)]]
    assert weekly_course_metrics(rows, TODAY) == (2, 5, 5)
    assert weekly_course_metrics([], TODAY) == (0, 0, 0)


def test_sleep_funnel_counts_all_states_without_queries():
    calls = [SimpleNamespace(stato=s) for s in ['In attesa', 'In attesa', 'Confermata', 'Conclusa', 'Annullata', None]]
    assert sleep_funnel(calls) == {'in_attesa': 2, 'confermate': 1, 'concluse': 1}
    assert sleep_funnel([]) == {'in_attesa': 0, 'confermate': 0, 'concluse': 0}
