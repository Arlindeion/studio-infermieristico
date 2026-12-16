from datetime import timedelta
from unittest.mock import Mock, patch

import pytest
import agenda_delivery as queue
import app as web
from studio_models import AgendaDelivery, Appuntamento, CallSonno, RegistroEvento, db, utc_now
from tests.test_app import app, client, _dati_call_sonno, _login_admin


def enqueue(action='alert', commit=True):
    record = Appuntamento(nome='Test', email='fixture@example.invalid', telefono='0000000000',
                          servizio='Test', data='2030-01-03', ora='10:00')
    db.session.add(record)
    batch = queue.DeliveryBatch()
    batch.enqueue(record, action)
    if commit:
        db.session.commit()
    return batch.key


def make_due():
    AgendaDelivery.query.update({'available_at': utc_now() - timedelta(seconds=1)})
    db.session.commit()


def test_crash_before_dispatch_restarts_once(client):
    with patch.object(web, '_run_agenda_effect'):
        response = client.post('/prenota-call-sonno', data=_dati_call_sonno(client))
    assert response.status_code == 302
    assert CallSonno.query.count() == 1
    assert AgendaDelivery.query.filter_by(state='pending').count() == 3
    db.session.remove()
    make_due()
    with patch.object(web, '_send_agenda_action', return_value=True) as send:
        assert web.recover_agenda_deliveries() == 3
        assert web.recover_agenda_deliveries() == 0
    assert [call.args[1] for call in send.call_args_list] == ['sync', 'receipt', 'alert']


def test_rollback_removes_intent_and_booking(app):
    key = enqueue(commit=False)
    with pytest.raises(RuntimeError):
        queue.deliver(key, 'alert', Mock())
    with pytest.raises(RuntimeError):
        queue.recover(Mock())
    db.session.rollback()
    assert not AgendaDelivery.query.count() and not Appuntamento.query.count()


def test_interrupted_claim_requires_review(client):
    key = enqueue()
    assert queue._claim(key, 'alert', utc_now(), False)
    make_due()
    send = Mock()
    assert queue.recover(send) == queue.recover(send) == 0
    assert not queue.deliver(key, 'alert', send)
    send.assert_not_called()
    row = AgendaDelivery.query.one()
    assert row.state == 'review'
    assert RegistroEvento.query.filter_by(categoria='agenda_delivery').count() == 1
    event = RegistroEvento.query.one()
    path = f'/admin/errore/{event.id}/risolvi'
    csrf = _login_admin(client)
    assert client.post(path, data={'_csrf_token': csrf}).status_code == 302
    assert row.state == 'review'
    assert client.post(path, data={'_csrf_token': csrf, 'nota_risoluzione': 'Verificato'}).status_code == 302
    assert row.state == 'resolved'
    assert event.risolto_il
    assert not queue.recover(send)
    send.assert_not_called()


@pytest.mark.parametrize('kind', ['changed', 'deleted', 'archived', 'expired', 'conflict'])
def test_obsolete_or_uncertain_never_replayed(app, kind):
    enqueue('sync')
    row = AgendaDelivery.query.one()
    booking = Appuntamento.query.one()
    if kind == 'changed':
        booking.email = 'changed@example.invalid'
    elif kind == 'deleted':
        db.session.delete(booking)
    elif kind == 'archived':
        booking.archiviato_il = utc_now()
    elif kind == 'expired':
        row.created_at = utc_now() - timedelta(days=2)
    else:
        booking.sincronizzazione = 'difforme'
    make_due()
    send = Mock()
    assert not queue.recover(send)
    send.assert_not_called()
    assert row.state == ('review' if kind in {'expired', 'conflict'} else 'obsolete')


@pytest.mark.parametrize('error,attempts', [(ConnectionRefusedError, 4), (TimeoutError, 1)])
def test_retry_only_before_submission(app, error, attempts):
    key = enqueue()

    def send(record, action):
        msg = web.Message('Test', recipients=[record.email], body='Test')
        return web._invia_email_tracciata(msg, 'Appuntamento', record.id)

    with patch.object(web.mail, 'send', side_effect=error('private')) as smtp:
        assert not queue.deliver(key, 'alert', send)
        for delay in queue.RETRY_DELAYS[:attempts - 1]:
            row = AgendaDelivery.query.one()
            assert row.state == 'pending'
            assert row.available_at > utc_now() + timedelta(minutes=delay, seconds=-5)
            assert not queue.deliver(key, 'alert', send)
            assert not queue.recover(send)
            make_due()
            assert not queue.recover(send)
        assert not queue.recover(send)
    assert smtp.call_count == attempts
    assert AgendaDelivery.query.one().state == 'review'
    assert all('private' not in str(event.dettagli) for event in RegistroEvento.query.all())


def test_calendar_manual_and_automatic_retries_wait_for_review(client):
    key = enqueue('sync')
    booking = Appuntamento.query.one()
    booking.stato = 'Confermato'
    db.session.commit()
    with patch.object(web, '_sincronizza_entita_admin', return_value=True) as manual, \
            patch.object(web, '_recupera_evento_calendar_esistente', return_value=None) as lookup:
        csrf = _login_admin(client)
        data = {'_csrf_token': csrf, 'elementi': f'Appuntamento:{booking.id}'}
        for state in ('pending', 'sending', 'review'):
            row = AgendaDelivery.query.filter_by(batch=key).one()
            row.state = state
            db.session.commit()
            assert client.post('/admin/calendar/sincronizza', data=data).status_code == 302
            assert client.post(f'/admin/calendar/forza/Appuntamento/{booking.id}', data=data).status_code == 302
            assert web.riallinea_calendar_automaticamente()['tentati'] == 0
        manual.assert_not_called()
        lookup.assert_not_called()
        row.state = 'resolved'
        db.session.commit()
        data['elementi'] = [data['elementi']] * 2
        client.post('/admin/calendar/sincronizza', data=data)
        manual.assert_called_once()
