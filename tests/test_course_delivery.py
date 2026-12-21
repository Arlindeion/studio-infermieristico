"""Durable course notifications with disposable data and simulated services."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
import app as site
import agenda_delivery as queue
from course_delivery import CourseNotifications
from studio_models import AgendaDelivery, IscrizioneCorso, RegistroEvento, db, utc_now
from tests.test_app import app, client, _login_admin
from tests.test_course_operations import edition, registration, open_day_form


def due():
    AgendaDelivery.query.update({'available_at': utc_now() - timedelta(seconds=1)})
    db.session.commit()


def test_public_open_day_crash_recovers_studio_and_family_once(client):
    course = edition('accompagnamento-nascita', capienza_massima=2)
    form = open_day_form(client, course)
    with patch.object(CourseNotifications, 'send'):
        response = client.post('/iscrizione-corsi/accompagnamento-nascita', data=form)
    assert response.status_code == 302
    assert IscrizioneCorso.query.one().stato == 'Confermato'
    assert AgendaDelivery.query.filter_by(state='pending').count() == 2
    db.session.remove()
    due()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 2
        assert site.recover_agenda_deliveries() == 0
    assert send.call_count == 2
    assert all(row.state == 'done' for row in AgendaDelivery.query.all())


def test_intent_rolls_back_with_registration(app):
    course = edition('disostruzione-pediatrica')
    item = IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
                          nome='Test', telefono='0000000000', email='test@example.invalid', codice_fiscale='')
    db.session.add(item)
    notifications = CourseNotifications()
    notifications.enqueue(item, 'confirm')
    db.session.rollback()
    assert not IscrizioneCorso.query.count() and not AgendaDelivery.query.count()


def test_paid_confirmation_intent_survives_missing_post_commit_callback(app, monkeypatch):
    course = edition('disostruzione-pediatrica')
    item = registration(course, status='Nuova')
    monkeypatch.setattr(site, '_ensure_patient_for_course_registration', lambda _: (None, False))
    payment = SimpleNamespace(order_id='synthetic-order', amount_cents=1000, environment='sandbox')
    site.prepare_paid_course_registration(item, payment)
    db.session.commit()
    assert item.stato == 'Confermato'
    assert item.extra_dict()['nexi_payment']['email_status'] == 'pending'
    due()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 1
    assert send.call_count == 1
    assert item.extra_dict()['nexi_payment']['email_status'] == 'sent'


@pytest.mark.parametrize('change', ['address', 'date', 'course_cancel', 'archive', 'anonymize', 'delete'])
def test_pending_confirmation_obsolete_after_changes(app, change):
    course = edition('disostruzione-pediatrica')
    item = registration(course)
    notifications = CourseNotifications()
    notifications.enqueue(item, 'confirm')
    db.session.commit()
    if change == 'address':
        item.email = 'changed@example.invalid'
    elif change == 'date':
        course.data = '2099-06-03'
    elif change == 'course_cancel':
        course.stato = 'Annullato'
    elif change == 'archive':
        item.archiviata_il = utc_now()
    elif change == 'anonymize':
        item.dati_anonimizzati_il = utc_now()
    else:
        db.session.delete(item)
    due()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 0
    send.assert_not_called()
    assert AgendaDelivery.query.one().state == 'obsolete'


def test_cancellation_of_archived_registration_is_recovered(client):
    course = edition('disostruzione-pediatrica')
    item = registration(course)
    token = _login_admin(client)
    with patch.object(CourseNotifications, 'send'):
        response = client.post(f'/admin/iscrizione-corso/{item.id}/Annullato', data={'_csrf_token': token})
    assert response.status_code == 302 and item.archiviata_il
    due()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 1
    assert 'iscrizione' in send.call_args.args[0].body
    assert AgendaDelivery.query.one().state == 'done'


def test_edition_cancellation_failure_isolated_per_recipient(client):
    course = edition('disostruzione-pediatrica')
    first, second = registration(course), registration(course, 'Secondo Test')
    token = _login_admin(client)
    with patch.object(CourseNotifications, 'send'), patch.object(site, 'elimina_evento_calendario_corso', return_value=True):
        response = client.post(f'/admin/corso/elimina/{course.id}', data={'_csrf_token': token})
    assert response.status_code == 302 and course.archiviato_il
    assert AgendaDelivery.query.filter_by(entity='IscrizioneCorso').count() == 2
    assert AgendaDelivery.query.filter_by(entity='Corso', action='delete', state='done').count() == 1
    due()
    with patch.object(site.mail, 'send', side_effect=[TimeoutError('synthetic'), None]) as send:
        assert site.recover_agenda_deliveries() == 1
        assert site.recover_agenda_deliveries() == 0
    assert send.call_count == 2
    assert sorted(row.state for row in AgendaDelivery.query.filter_by(entity='IscrizioneCorso')) == ['done', 'review']
    event = RegistroEvento.query.filter_by(categoria='agenda_delivery').one()
    assert event.entita_id == first.id and event.entita_id != second.id


def test_move_recovers_previous_and_current_edition(client):
    source, target = edition('disostruzione-pediatrica'), edition('disostruzione-pediatrica')
    target.data = '2099-06-03'
    item = registration(source)
    item.data_corso = 'Edizione sintetica precedente'
    db.session.commit()
    token = _login_admin(client)
    with patch.object(CourseNotifications, 'send'):
        response = client.post(f'/admin/iscrizione-corso/{item.id}/sposta', data={
            '_csrf_token': token, 'corso_destinazione_id': target.id,
        })
    assert response.status_code == 302
    due()
    with patch.object(site.mail, 'send') as send:
        assert site.recover_agenda_deliveries() == 1
    body = send.call_args.args[0].body
    assert 'Edizione sintetica precedente' in body and '03/06/2099' in body


@pytest.mark.parametrize('status,email', [('Lista attesa', 'test@example.invalid'), ('Invitato', 'test@example.invalid'), ('Confermato', None)])
def test_no_family_message_for_waitlist_or_missing_address(app, status, email):
    item = registration(edition('disostruzione-pediatrica'), status=status)
    item.email = email
    notifications = CourseNotifications()
    notifications.enqueue(item, 'confirm')
    db.session.commit()
    assert notifications.send(item, 'confirm', Mock()) is None
    assert not AgendaDelivery.query.count()
