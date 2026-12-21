"""Crash, expiry and privacy regressions for scheduled notifications."""
from datetime import date, datetime, timedelta
from unittest.mock import patch

import pytest
import app as site
from studio_models import AgendaDelivery, CourseReminder, db, utc_now
from tests.test_app import app, client, _login_admin, _csrf_admin
from tests.test_course_operations import edition, registration


def test_uncertain_course_reminder_is_not_replayed_by_next_job(app):
    course = edition('bls-d')
    registration(course)
    with patch.object(site.mail, 'send', side_effect=TimeoutError('synthetic')) as send:
        site.send_course_reminders(date(2099, 5, 1))
        site.send_course_reminders(date(2099, 5, 1))
    assert send.call_count == 1
    assert AgendaDelivery.query.filter_by(action='reminder_course', state='review').count() == 1


def test_claim_survives_interruption_before_smtp_completion(app):
    registration(edition('bls-d'))
    with patch.object(site.mail, 'send', side_effect=SystemExit('simulated restart')):
        with pytest.raises(SystemExit):
            site.send_course_reminders(date(2099, 5, 1))
    db.session.remove()
    assert CourseReminder.query.count() == 1
    assert AgendaDelivery.query.filter_by(action='reminder_course', state='sending').count() == 1


def test_birth_outcome_timeout_cannot_be_retried_by_saving_again(client):
    person = registration(edition('accompagnamento-nascita'))
    person.tipo_richiesta = 'open_day'
    db.session.commit()
    path = f'/admin/open-day/{person.id}/esito'
    form = dict(attendance='presente', outcome='iscritta', _csrf_token=_login_admin(client))
    with patch.object(site.mail, 'send', side_effect=TimeoutError('synthetic')) as send:
        client.post(path, data=form)
        form['_csrf_token'] = _csrf_admin(client)
        client.post(path, data=form)
    assert send.call_count == 1
    assert AgendaDelivery.query.filter_by(action='birth_enrollment', state='review').count() == 1


def test_verified_retry_is_explicit_and_expiry_is_checked_again(client):
    registration(edition('bls-d'))
    with patch.object(site.mail, 'send', side_effect=TimeoutError('synthetic')):
        site.send_course_reminders(date(2099, 5, 1))
    row = AgendaDelivery.query.filter_by(action='reminder_course').one()
    event = site.RegistroEvento.query.filter_by(categoria='agenda_delivery').one()
    token = _login_admin(client)
    path = f'/admin/errore/{event.id}/risolvi'
    assert client.post(path, data={'_csrf_token': token, 'delivery_action': 'retry'}).status_code == 302
    assert row.state == 'review'
    client.post(path, data={'_csrf_token': token, 'delivery_action': 'retry',
                           'nota_risoluzione': 'Verificato che la comunicazione non è partita'})
    assert row.state == 'pending'
    context = dict(row.context)
    context['expires_at'] = (utc_now() - timedelta(seconds=1)).isoformat()
    row.context = context
    db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 0
    send.assert_not_called()
    assert row.state == 'obsolete'


def test_restart_recovers_unsent_course_reminder_once(app):
    import scheduled_delivery
    registration(edition('bls-d'))
    with patch.object(scheduled_delivery, 'send'):
        site.send_course_reminders(date(2099, 5, 1))
    db.session.remove()
    row = AgendaDelivery.query.filter_by(action='reminder_course').one()
    assert row.state == 'pending'
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 1
        assert site.recover_agenda_deliveries() == 0
    send.assert_called_once()
    assert row.state == 'done'


@pytest.mark.parametrize('change', ['cancel', 'anonymize', 'address', 'course_cancel', 'course_date'])
def test_queued_reminder_revalidates_current_registration(app, change):
    import scheduled_delivery
    course = edition('bls-d')
    item = registration(course)
    with patch.object(scheduled_delivery, 'send'):
        site.send_course_reminders(date(2099, 5, 1))
    if change == 'cancel':
        item.stato = 'Annullato'
    elif change == 'anonymize':
        item.dati_anonimizzati_il = utc_now()
    elif change == 'address':
        item.email = 'changed@example.invalid'
    elif change == 'course_cancel':
        course.stato = 'Annullato'
    else:
        course.data = '2099-06-03'
    db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 0
    send.assert_not_called()
    assert AgendaDelivery.query.one().state == 'obsolete'


def test_queue_and_legacy_marker_roll_back_with_domain_update(app):
    import scheduled_delivery
    item = registration(edition('bls-d'), status='Nuova')
    item.stato = 'Confermato'
    scheduled_delivery.enqueue(item, 'reminder_course', item.email, 'synthetic',
        legacy_key='a' * 64, event_date=date(2099, 5, 1))
    db.session.rollback()
    db.session.expire_all()
    assert item.stato == 'Nuova'
    assert not CourseReminder.query.count() and not AgendaDelivery.query.count()


def test_recipient_selector_does_not_store_address_or_body(app):
    import scheduled_delivery
    item = registration(edition('bls-d'))
    key = scheduled_delivery.enqueue(item, 'reminder_course', item.email, 'synthetic')
    db.session.commit()
    row = AgendaDelivery.query.filter_by(batch=key).one()
    assert item.email not in str(row.context)
    assert set(row.context) == {'recipient'}
    assert len(row.context['recipient']) == 64
    assert 'body' not in row.context and 'token' not in row.context


def birth_meeting():
    series = site.PercorsoAccompagnamento(titolo='Serie di prova', slug='scheduled-birth',
                                         reminder_emails=['first@example.invalid', 'second@example.invalid'])
    meeting = site.IncontroAccompagnamento(percorso=series, numero=1, data='2099-05-03', ora='17:00',
        end_time='18:15', professionista='Infermiera', tema='Tema', luogo='Studio')
    db.session.add(meeting)
    db.session.commit()
    return meeting


def test_removed_recipient_does_not_receive_pending_meeting_reminder(app):
    import scheduled_delivery
    meeting = birth_meeting()
    with patch.object(scheduled_delivery, 'send'):
        site.send_course_reminders(date(2099, 5, 1))
    meeting.percorso.reminder_emails = ['second@example.invalid']
    db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 1
    assert send.call_args.args[0].recipients == ['second@example.invalid']
    assert sorted(row.state for row in AgendaDelivery.query.all()) == ['done', 'obsolete']


def test_meeting_update_crash_recovers_individual_messages(client):
    import scheduled_delivery
    meeting = birth_meeting()
    token = _login_admin(client)
    with patch.object(scheduled_delivery, 'send'), patch.object(site, 'crea_o_aggiorna_evento_calendario_incontro', return_value=True):
        response = client.post(f'/admin/incontro-accompagnamento/{meeting.id}/modifica', data={
            '_csrf_token': token, 'data': meeting.data, 'ora': '18:00', 'end_time': '19:15',
            'luogo': 'Nuova sede', 'tema': 'Tema aggiornato', 'notify': 'yes',
        })
    assert response.status_code == 302 and meeting.ora == '18:00'
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 2
        assert site.recover_agenda_deliveries() == 0
    assert send.call_count == 2
    assert all(len(call.args[0].recipients) == 1 and 'Nuova sede' in call.args[0].body for call in send.call_args_list)


def test_birth_outcome_recovers_after_restart(client):
    import scheduled_delivery
    person = registration(edition('accompagnamento-nascita'))
    person.tipo_richiesta = 'open_day'
    db.session.commit()
    token = _login_admin(client)
    with patch.object(scheduled_delivery, 'send'):
        client.post(f'/admin/open-day/{person.id}/esito', data={
            '_csrf_token': token, 'attendance': 'assente', 'outcome': 'iscritta',
        })
    assert person.extra_dict()['birth_enrollment']['enrollment_email'] == 'pending'
    db.session.remove()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 1
    send.assert_called_once()
    assert 'info@scstudioinfermieristico.it' in send.call_args.args[0].body
    assert 'Telefono:' in send.call_args.args[0].body
    person = db.session.get(site.IscrizioneCorso, person.id)
    assert person.extra_dict()['birth_enrollment']['enrollment_email'] == 'sent'


def test_retry_requires_authentication_and_rejects_repeated_submission(client):
    registration(edition('bls-d'))
    with patch.object(site.mail, 'send', side_effect=TimeoutError('synthetic')):
        site.send_course_reminders(date(2099, 5, 1))
    event = site.RegistroEvento.query.filter_by(categoria='agenda_delivery').one()
    path = f'/admin/errore/{event.id}/risolvi'
    assert '/admin/login' in client.post(path).location
    csrf = _login_admin(client)
    assert client.post(path, data={'delivery_action': 'retry', 'nota_risoluzione': 'Verificato'}).status_code == 400
    form = {'_csrf_token': csrf, 'delivery_action': 'retry', 'nota_risoluzione': 'Verificato'}
    assert client.post(path, data=form).status_code == 302
    assert client.post(path, data=form).status_code == 409


def test_obsolete_unsent_reminder_can_be_prepared_again_with_current_details(app):
    import scheduled_delivery
    course = edition('bls-d', luogo='Sede iniziale')
    registration(course)
    with patch.object(scheduled_delivery, 'send'):
        site.send_course_reminders(date(2099, 5, 1))
    course.luogo = 'Sede aggiornata'
    db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 0
        assert AgendaDelivery.query.one().state == 'obsolete'
        site.send_course_reminders(date(2099, 5, 1))
        site.send_course_reminders(date(2099, 5, 1))
    send.assert_called_once()
    assert 'Sede aggiornata' in send.call_args.args[0].body


def test_appointment_without_email_does_not_stop_other_reminders(app):
    first = site.Appuntamento(nome='Test', telefono='0000000000', email='',
        servizio='Test', data='2099-05-03', ora='10:00', stato='Confermato')
    second = site.Appuntamento(nome='Test', telefono='0000000000', email='valid@example.invalid',
        servizio='Test', data='2099-05-03', ora='11:00', stato='Confermato')
    db.session.add_all([first, second])
    db.session.commit()
    now = datetime(2099, 5, 2, 12, tzinfo=site.FUSO_ORARIO)
    with patch.object(site, 'local_now', return_value=now), patch.object(site.mail, 'send') as send:
        site.controlla_e_invia_ricordi_24h()
    send.assert_called_once()
    assert send.call_args.args[0].recipients == ['valid@example.invalid']


def test_notification_labels_identify_the_operation():
    import scheduled_delivery
    assert set(scheduled_delivery.LABELS) == scheduled_delivery.ACTIONS
    assert scheduled_delivery.LABELS['reminder_call_2'] != scheduled_delivery.LABELS['reminder_call_24']


def test_existing_legacy_reminder_is_not_sent_again(app):
    import scheduled_delivery
    item = registration(edition('bls-d'))
    db.session.add(CourseReminder(delivery_key='c' * 64, event_date=date(2099, 5, 1)))
    db.session.commit()
    assert scheduled_delivery.enqueue(item, 'reminder_course', item.email, 'legacy',
        legacy_key='c' * 64, event_date=date(2099, 5, 1)) is None
    assert not AgendaDelivery.query.count()
    assert scheduled_delivery.enqueue(item, 'reminder_course', '', 'missing') is None


def test_duplicate_constraint_does_not_discard_outer_transaction(app):
    import scheduled_delivery
    item = registration(edition('bls-d'))
    scheduled_delivery.enqueue(item, 'reminder_course', item.email, 'race')
    db.session.commit()
    item.note = 'Modifica sintetica conservata'
    with patch.object(db.session, 'scalar', side_effect=[None, 1]):
        assert scheduled_delivery.enqueue(item, 'reminder_course', item.email, 'race') is None
    db.session.commit()
    assert AgendaDelivery.query.count() == 1 and item.note == 'Modifica sintetica conservata'


def test_unrecognized_constraint_error_surfaces(app):
    import scheduled_delivery
    from sqlalchemy.exc import IntegrityError
    item = registration(edition('bls-d'))
    with pytest.raises(IntegrityError):
        scheduled_delivery.enqueue(item, 'reminder_course', item.email, 'invalid', legacy_key='d' * 64)
    db.session.rollback()
    assert not AgendaDelivery.query.count()


@pytest.mark.parametrize('invalidate', ['archive', 'anonymize', 'remove', 'other_series'])
def test_meeting_update_rechecks_registered_recipient(app, invalidate):
    import scheduled_delivery
    meeting = birth_meeting()
    item = registration(edition('accompagnamento-nascita'))
    item.percorso_accompagnamento = meeting.percorso
    db.session.commit()
    key = scheduled_delivery.enqueue(meeting, 'birth_meeting_update', item.email, 'update', registration_id=item.id)
    db.session.commit()
    if invalidate == 'archive':
        item.archiviata_il = utc_now()
    elif invalidate == 'anonymize':
        item.dati_anonimizzati_il = utc_now()
    elif invalidate == 'remove':
        db.session.delete(item)
    else:
        item.percorso_accompagnamento = None
    db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 0
    send.assert_not_called()
    assert AgendaDelivery.query.filter_by(batch=key).one().state == 'obsolete'


def test_meeting_update_reaches_legacy_registered_participant(app):
    import scheduled_delivery
    meeting = birth_meeting()
    item = registration(edition('accompagnamento-nascita'))
    item.percorso_accompagnamento = meeting.percorso
    db.session.commit()
    key = scheduled_delivery.enqueue(meeting, 'birth_meeting_update', item.email, 'update', registration_id=item.id)
    db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 1
    assert item.nome in send.call_args.args[0].body
    assert AgendaDelivery.query.filter_by(batch=key).one().state == 'done'


@pytest.mark.parametrize('invalidated', [False, True])
def test_questionnaire_reminder_recovery_rechecks_receipt(app, invalidated):
    import scheduled_delivery
    item = registration(edition('incontro-sonno'))
    key = scheduled_delivery.enqueue(item, 'reminder_questionnaire', item.email, 'questionnaire',
                                    expires_at=datetime(2099, 5, 3))
    db.session.commit()
    if invalidated:
        item.dati_extra = site.json.dumps({'questionnaire_received': True})
        db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == (0 if invalidated else 1)
    if invalidated:
        send.assert_not_called()
    else:
        assert 'questionario' in send.call_args.args[0].subject
        assert item.extra_dict()['questionnaire_reminder']
    assert AgendaDelivery.query.filter_by(batch=key).one().state == ('obsolete' if invalidated else 'done')


@pytest.mark.parametrize('invalidate', ['cancel', 'remove_recipient', 'archive_meeting'])
def test_birth_calendar_revalidates_current_series(client, invalidate):
    import scheduled_delivery
    meeting = birth_meeting()
    person = registration(edition('accompagnamento-nascita'))
    person.tipo_richiesta = 'open_day'
    db.session.commit()
    with patch.object(scheduled_delivery, 'send'):
        client.post(f'/admin/open-day/{person.id}/esito', data={
            '_csrf_token': _login_admin(client), 'outcome': 'iscritta',
            'series_id': meeting.percorso.id, 'delivery': 'calendar',
        })
    if invalidate == 'cancel':
        meeting.percorso.stato = 'Annullato'
    elif invalidate == 'remove_recipient':
        meeting.percorso.reminder_emails = []
    else:
        meeting.archiviato_il = utc_now()
    db.session.commit()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 0
    send.assert_not_called()
    assert AgendaDelivery.query.filter_by(action='birth_calendar').one().state == 'obsolete'
