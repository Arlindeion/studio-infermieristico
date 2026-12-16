"""Full-app regression tests; run in the repository's isolated test config."""

from datetime import date, timedelta
from unittest.mock import patch

import pytest
from flask import template_rendered
from sqlalchemy import event

import app as module
from tests.test_app import app, client, _login_admin


@pytest.mark.parametrize('view', ['giorno', 'settimana', 'mese'])
def test_admin_keeps_template_contract(client, app, view):
    _login_admin(client)
    rendered = []
    def capture(sender, template, context, **extra):
        rendered.append((template.name, context))
    with template_rendered.connected_to(capture, app):
        with patch.object(module, '_agenda_operativa', return_value=[]) as loader:
            response = client.get('/admin?vista=' + view + '&data=2026-12-16')
    assert response.status_code == 200
    loader.assert_called_once()
    context = next(context for name, context in rendered if name == 'admin.html')
    assert context['vista_agenda'] == view
    assert context['agenda_per_giorno'] == {}
    assert context['eventi_oggi_count'] == 0
    assert context['call_sonno_in_attesa_count'] == context['funnel_sonno']['in_attesa']
    assert 'metriche_pazienti' in context
    assert 'appuntamenti' in context
    assert 'panoramica_corsi' in context
    assert 'corsi_settimana_count' in context


@pytest.mark.parametrize("course_count", [1, 10, 40])
def test_course_overview_no_per_course_query(app, course_count):
    db = module.db
    today = date(2026, 12, 16)
    courses = [module.Corso(titolo='Test', tipo='blsd', data=(today + timedelta(days=i)).isoformat(), ora='10:00', capienza_massima=5) for i in range(course_count)]
    db.session.add_all(courses)
    db.session.flush()
    for course in courses:
        db.session.add(module.IscrizioneCorso(corso=course, corso_tipo='blsd', corso_titolo='Test', nome='Persona sintetica', telefono='0000000000', codice_fiscale='SYNTHETIC', stato='Confermato', posti=2))
    db.session.commit()
    courses = module.Corso.query.order_by(module.Corso.id).all()
    queries = []
    def capture(_conn, _cursor, sql, _params, _context, _many):
        queries.append(sql)
    engine = db.engine
    event.listen(engine, 'before_cursor_execute', capture)
    try:
        with patch.object(module, '_posti_attivi_corso', side_effect=AssertionError('unexpected per-course query')):
            overview = module._panoramica_corsi(courses)
    finally:
        event.remove(engine, 'before_cursor_execute', capture)
    assert len(overview) == course_count
    assert [row['posti_attivi'] for row in overview] == [2] * course_count
    assert len(queries) == 2  # Registrations and active D-159 holds, independent of course count.
    assert queries[0].lstrip().upper().startswith('SELECT')


def test_block_cannot_overlap_previous_evening_booking(client, app):
    token = _login_admin(client)
    module.db.session.add(module.Appuntamento(
        nome='Test', telefono='0000000', email='test@example.invalid',
        servizio='Test', data='2099-01-05', ora='23:45', duration_minutes=45,
    ))
    module.db.session.commit()
    assert module.slot_occupato_db('2099-01-06', '00:15', 30)
    assert not module.slot_occupato_db('2099-01-06', '00:30', 30)
    with patch.object(module, 'crea_o_aggiorna_evento_calendario_blocco') as sync:
        response = client.post('/admin/blocco/aggiungi', data={
            '_csrf_token': token, 'data': '2099-01-06', 'ora': '00:15', 'durata_minuti': '30',
        })
        assert response.status_code == 409
        sync.assert_not_called()
    assert module.BloccoAgenda.query.count() == 0
