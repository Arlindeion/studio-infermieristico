"""Durable course and birth-meeting Calendar effects with simulated providers."""
from datetime import timedelta
from unittest.mock import patch

import pytest
import app as site
from studio_models import AgendaDelivery, Corso, db, utc_now
from tests.test_app import app, client, _login_admin
from tests.test_course_operations import edition


def test_calendar_exception_preserves_new_course_and_records_review(client):
    form = dict(tipo='disostruzione-pediatrica', titolo='Corso di prova', data='2099-05-03',
                ora='10:00', luogo='Studio', durata_ore='2', _csrf_token=_login_admin(client))
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso', side_effect=RuntimeError('synthetic')):
        response = client.post('/admin/corso/aggiungi', data=form)
    assert response.status_code == 302 and Corso.query.count() == 1
    assert AgendaDelivery.query.filter_by(entity='Corso', action='sync', state='review').count() == 1


def test_one_calendar_failure_does_not_interrupt_birth_series(client):
    form = dict(tipo='birth-series', titolo='Serie di prova', meeting_date=['2099-05-03', '2099-05-10'],
        meeting_start=['17:00'] * 2, meeting_end=['18:15'] * 2, meeting_topic=['Tema 1', 'Tema 2'],
        meeting_place=['Studio'] * 2, reminder_emails='test@example.invalid', _csrf_token=_login_admin(client))
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_incontro', side_effect=[RuntimeError('synthetic'), True]) as sync:
        response = client.post('/admin/corso/aggiungi', data=form)
    assert response.status_code == 302 and sync.call_count == 2
    assert site.IncontroAccompagnamento.query.count() == 2
    assert sorted(row.state for row in AgendaDelivery.query.filter_by(action='sync')) == ['done', 'review']


def make_due():
    AgendaDelivery.query.update({'available_at': utc_now() - timedelta(seconds=1)})
    db.session.commit()


def test_restart_recovers_course_creation_once(app):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    change = CalendarChange(course)
    db.session.commit()
    db.session.remove()
    make_due()
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso', return_value=True) as sync:
        assert site.recover_agenda_deliveries() == 1
        assert site.recover_agenda_deliveries() == 0
    sync.assert_called_once()
    assert AgendaDelivery.query.one().state == 'done'


def test_rollback_removes_intent_and_domain_change(app):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    course.titolo = 'Titolo aggiornato'
    CalendarChange(course)
    db.session.rollback()
    db.session.refresh(course)
    assert course.titolo == 'Edizione di prova' and not AgendaDelivery.query.count()


def test_pending_sync_is_superseded_by_cancellation_and_archived_delete_runs(app):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    CalendarChange(course)
    db.session.commit()
    course.archiviato_il = utc_now()
    course.stato = 'Annullato'
    CalendarChange(course)
    db.session.commit()
    make_due()
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso') as sync, \
            patch.object(site, 'elimina_evento_calendario_corso', return_value=True) as delete:
        assert site.recover_agenda_deliveries() == 1
    sync.assert_not_called()
    delete.assert_called_once()
    assert sorted(row.state for row in AgendaDelivery.query.all()) == ['done', 'obsolete']


def test_uncertain_predecessor_blocks_later_calendar_write(app):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    first = CalendarChange(course)
    db.session.commit()
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso', side_effect=TimeoutError('synthetic')) as sync:
        assert not first.send(site._send_agenda_action)
        course.luogo = 'Nuova sede'
        second = CalendarChange(course)
        db.session.commit()
        assert not second.send(site._send_agenda_action)
        make_due()
        assert site.recover_agenda_deliveries() == 0
    assert sync.call_count == 1
    assert sorted(row.state for row in AgendaDelivery.query.all()) == ['pending', 'review']


def test_calendar_queue_does_not_obsolete_meeting_notifications(app):
    import scheduled_delivery
    from course_calendar import CalendarChange
    from tests.test_scheduled_delivery import birth_meeting
    meeting = birth_meeting()
    scheduled_delivery.enqueue(meeting, 'birth_meeting_update', meeting.percorso.reminder_emails[0], 'synthetic')
    CalendarChange(meeting)
    db.session.commit()
    assert AgendaDelivery.query.filter_by(action='birth_meeting_update').one().state == 'pending'


def event(record, identity='synthetic-event', *, legacy=False):
    import course_calendar
    props = dict(studioSource='sito-admin', studioEntity=type(record).__name__, studioEntityId=str(record.id))
    if not legacy:
        props['studioEntityCreatedAt'] = course_calendar.generation(record)
    return dict(id=identity, extendedProperties={'private': props})


def service_for(*pages):
    from unittest.mock import Mock
    service = Mock()
    service.events().list.side_effect = [Mock(execute=Mock(return_value=page)) for page in pages]
    return service


def test_search_checks_all_pages_before_reusing_single_matching_event(app):
    import course_calendar
    course = edition('bls-d')
    service = service_for({'items': [], 'nextPageToken': 'next'}, {'items': [event(course)]})
    assert course_calendar.find_existing(course, service, 'calendar@example.invalid', lambda req: req.execute()) == 'synthetic-event'
    assert service.events().list.call_args.kwargs['pageToken'] == 'next'


@pytest.mark.parametrize('case', ['duplicate', 'legacy', 'generation', 'invalid', 'loop', 'non_dict'])
def test_ambiguous_search_never_allows_insert(app, case):
    import course_calendar
    course = edition('bls-d')
    found = event(course)
    if case == 'duplicate':
        pages = [{'items': [found, event(course, 'second-event')]}]
    elif case == 'legacy':
        pages = [{'items': [event(course, legacy=True)]}]
    elif case == 'generation':
        found['extendedProperties']['private']['studioEntityCreatedAt'] = 'another-generation'
        pages = [{'items': [found]}]
    elif case == 'invalid':
        pages = [{'items': 'invalid'}]
    elif case == 'non_dict':
        pages = [{'items': ['invalid']}]
    else:
        pages = [{'items': [], 'nextPageToken': 'same'}] * 2
    service = service_for(*pages)
    with pytest.raises(course_calendar.CalendarLinkUncertain):
        course_calendar.find_existing(course, service, 'calendar@example.invalid', lambda req: req.execute())
    service.events().insert.assert_not_called()


def test_missing_response_event_is_relinked_before_patch_instead_of_insert(app, monkeypatch):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    service = service_for({'items': [event(course)]})
    monkeypatch.setitem(site.app.config, 'GOOGLE_CALENDAR_ID', 'calendar@example.invalid')
    monkeypatch.setattr(site, '_ottieni_servizio_calendario', lambda: service)
    change = CalendarChange(course)
    db.session.commit()
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso', return_value=True) as sync:
        assert change.send(site._send_agenda_action)
    assert course.google_event_id == 'synthetic-event'
    sync.assert_called_once()
    service.events().insert.assert_not_called()


def test_external_conflict_requires_explicit_force(app):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    course.sincronizzazione = 'difforme'
    change = CalendarChange(course)
    db.session.commit()
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso') as sync:
        assert not change.send(site._send_agenda_action)
    sync.assert_not_called()
    row = AgendaDelivery.query.one()
    row.state = 'resolved'
    db.session.commit()
    forced = CalendarChange(course, force=True)
    db.session.commit()
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso', return_value=True) as sync:
        assert forced.send(site._send_agenda_action)
    sync.assert_called_once()


def test_legacy_event_without_generation_requires_review_before_delete(app, monkeypatch):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    course.archiviato_il = utc_now()
    service = service_for({'items': [event(course, legacy=True)]})
    monkeypatch.setitem(site.app.config, 'GOOGLE_CALENDAR_ID', 'calendar@example.invalid')
    monkeypatch.setattr(site, '_ottieni_servizio_calendario', lambda: service)
    change = CalendarChange(course)
    db.session.commit()
    assert not change.send(site._send_agenda_action)
    service.events().delete.assert_not_called()
    assert AgendaDelivery.query.one().state == 'review'


def test_archived_meeting_delete_recovers_even_without_local_event_id(app, monkeypatch):
    from course_calendar import CalendarChange
    from tests.test_scheduled_delivery import birth_meeting
    meeting = birth_meeting()
    meeting.archiviato_il = utc_now()
    service = service_for({'items': [event(meeting)]})
    monkeypatch.setitem(site.app.config, 'GOOGLE_CALENDAR_ID', 'calendar@example.invalid')
    monkeypatch.setattr(site, '_ottieni_servizio_calendario', lambda: service)
    change = CalendarChange(meeting)
    db.session.commit()
    assert change.send(site._send_agenda_action)
    service.events().delete.assert_called_once()
    assert meeting.google_event_id is None and meeting.sincronizzazione == 'non_collegato'


def test_search_ignores_other_entity_types_and_deleted_events(app):
    import course_calendar
    course = edition('bls-d')
    other = event(course)
    other['extendedProperties']['private']['studioEntity'] = 'CallSonno'
    deleted = event(course)
    deleted['status'] = 'cancelled'
    service = service_for({'items': [other, deleted]})
    assert course_calendar.find_existing(course, service, 'calendar@example.invalid', lambda req: req.execute()) is None


def test_incomplete_or_unbounded_search_fails_closed(app):
    import course_calendar
    course = edition('bls-d')
    cases = [[None], [{'items': [], 'nextPageToken': 1}],
             [{'items': [], 'nextPageToken': str(index)} for index in range(1, 11)]]
    for pages in cases:
        service = service_for(*pages)
        with pytest.raises(course_calendar.CalendarLinkUncertain):
            course_calendar.find_existing(course, service, 'calendar@example.invalid', lambda req: req.execute())
    course.creato_il = None
    service = service_for({'items': []})
    with pytest.raises(course_calendar.CalendarLinkUncertain):
        course_calendar.find_existing(course, service, 'calendar@example.invalid', lambda req: req.execute())
    db.session.rollback()


def test_absent_remote_event_completes_delete_without_provider_write(app, monkeypatch):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    course.archiviato_il = utc_now()
    service = service_for({'items': []})
    monkeypatch.setitem(site.app.config, 'GOOGLE_CALENDAR_ID', 'calendar@example.invalid')
    monkeypatch.setattr(site, '_ottieni_servizio_calendario', lambda: service)
    change = CalendarChange(course)
    db.session.commit()
    assert change.send(site._send_agenda_action)
    service.events().delete.assert_not_called()
    assert course.sincronizzazione == 'non_collegato'


def test_calendar_patch_explicitly_clears_removed_course_venue(app):
    course = edition('bls-d', luogo='Sede precedente')
    course.luogo = ''
    assert site._corpo_evento_da_corso(course)['location'] == ''


def test_calendar_unavailable_before_request_can_retry_without_review(app):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    change = CalendarChange(course)
    db.session.commit()
    with patch.object(site, '_ottieni_servizio_calendario', return_value=None):
        assert not change.send(site._send_agenda_action)
    row = AgendaDelivery.query.one()
    assert row.state == 'pending' and row.attempts == 1
    assert row.available_at > utc_now()


def test_calendar_review_asks_operator_to_verify_calendar(client):
    from course_calendar import CalendarChange
    course = edition('bls-d')
    change = CalendarChange(course)
    db.session.commit()
    with patch.object(site, 'crea_o_aggiorna_evento_calendario_corso', side_effect=TimeoutError('synthetic')):
        assert not change.send(site._send_agenda_action)
    _login_admin(client)
    page = client.get('/admin').text
    assert 'Riprova l’operazione Calendar verificata' in page
    assert 'Hai verificato l’esito su Calendar?' in page
