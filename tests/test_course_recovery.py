from datetime import datetime
from types import SimpleNamespace
import course_recovery as recovery


def test_only_new_terms_eligible():
    assert recovery.applies({'condizioni_corso_versione': recovery.VERSION})
    assert not recovery.applies({'condizioni_corso_versione': '2026-12-13'})


def test_credit_is_not_cash():
    extra = {'balance_cents': 800, 'weaning_family': {'paid_cents': 1700},
             'weaning_credits_received': [{'amount_cents': 500}]}
    corrected = recovery.without_received_credit(extra)
    assert corrected['balance_cents'] == 1300
    assert corrected['weaning_family']['paid_cents'] == 1200
    assert extra['balance_cents'] == 800

import app as site
from unittest.mock import Mock
from tests.test_nexi_checkout import client, gateway, csrf
from tests.test_full_course_offers import edition, enroll, fee_action
from tests.test_app import _login_admin, _csrf_admin


def pending(client, gateway):
    course = edition('incontro-sonno')
    target = edition('incontro-sonno', '2099-05-10')
    payment = enroll(client, gateway, course, 1)
    source = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    assert fee_action(client, source, 'cancel', notice='yes').status_code == 302
    return source, target


def send(client, source):
    return client.post('/admin/recuperi', data={'_csrf_token': _csrf_admin(client),
        'registration_id': str(source.id), 'action': 'send'})


def complete(client, invitation):
    path = '/recupero-corso/' + invitation.token
    client.get(path)
    with client.session_transaction() as session:
        token = session['_csrf_token']
    return client.post(path, data=dict(_csrf_token=token, conditions='on', privacy='on',
        telefono='3330000000', email='new@example.invalid'))


def test_uncertain_send_holds_until_review_and_preserves_original_deadline(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    original = source.dati_extra
    sender = Mock(side_effect=RuntimeError('synthetic'))
    monkeypatch.setattr(site.mail, 'send', sender)
    assert send(client, source).status_code == 302
    invitation = site.CourseRecoveryInvitation.query.one()
    assert invitation.sent_at is None and site._posti_attivi_corso(target.id) == 1
    assert invitation.reserved_at and invitation.send_status == 'Da verificare'
    original_deadline = invitation.hold_until
    assert source.extra_dict()['recovery_pending']
    sender.side_effect = None
    assert send(client, source).status_code == 302
    assert sender.call_count == 1
    review = next(event for event in site.RegistroEvento.query.filter_by(categoria='agenda_delivery')
                  if event.dettagli_dict().get('action') == 'recovery_invite')
    client.post(f'/admin/errore/{review.id}/risolvi', data={
        '_csrf_token': _csrf_admin(client), 'nota_risoluzione': 'Verificato invio non avvenuto',
    })
    assert send(client, source).status_code == 302
    assert invitation.hold_until == original_deadline
    assert invitation.sent_at and site._posti_attivi_corso(target.id) == 1
    expiry = invitation.hold_until
    assert send(client, source).status_code == 302
    assert invitation.hold_until == expiry
    assert complete(client, invitation).status_code == 200
    recovered = site.db.session.get(site.IscrizioneCorso, invitation.completed_registration_id)
    assert recovered.id != source.id and recovered.corso_id == target.id
    assert source.dati_extra == original and source.stato == 'Annullato'
    assert recovered.billing_details == source.billing_details
    assert recovered.extra_dict()['recovery_used'] and site._posti_attivi_corso(target.id) == 1
    count = site.IscrizioneCorso.query.count()
    assert complete(client, invitation).status_code == 200
    assert site.IscrizioneCorso.query.count() == count
    assert fee_action(client, recovered, 'cancel', notice='yes').status_code == 302
    assert not recovered.extra_dict().get('recovery_pending')


def test_expired_link_checks_real_capacity_and_private_get(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    invitation.hold_until = datetime(2020, 1, 1)
    target.capienza_massima = 0
    site.db.session.commit()
    path = '/recupero-corso/' + invitation.token
    response = client.get(path)
    assert response.headers['X-Robots-Tag'] == 'noindex, nofollow, noarchive'
    assert invitation.completed_registration_id is None
    # Fill target normally: expired reservations cannot bypass occupancy.
    competitor = site.IscrizioneCorso(corso=target, corso_tipo=target.tipo, corso_titolo=target.titolo,
        nome='Synthetic', codice_fiscale='', telefono='', posti=6, stato='Confermato')
    site.db.session.add(competitor); site.db.session.commit()
    assert complete(client, invitation).status_code == 409
    competitor.posti = 0
    site.db.session.commit()
    assert complete(client, invitation).status_code == 200


def test_short_notice_and_historical_orders_have_no_new_hold(client, gateway, monkeypatch):
    from datetime import timedelta
    source, target = pending(client, gateway)
    target.data = (site.local_today() + timedelta(days=2)).isoformat()
    site.db.session.commit()
    sender = Mock()
    monkeypatch.setattr(site.mail, 'send', sender)
    assert send(client, source).status_code == 302
    assert not sender.called
    assert site._posti_attivi_corso(target.id) == 0
    assert source.extra_dict()['recovery_pending']
    extra = source.extra_dict()
    extra['condizioni_corso_versione'] = '2026-12-13'
    source.dati_extra = site.json.dumps(extra)
    site.db.session.commit()
    assert source.nome not in client.get('/admin/recuperi').text


def test_changed_contact_queues_review_without_overwriting_patient(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    patient = source.persona_v2
    before = [(r.tipo, r.valore) for r in patient.recapiti]
    monkeypatch.setattr(site.mail, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    assert complete(client, invitation).status_code == 200
    assert [(r.tipo, r.valore) for r in patient.recapiti] == before
    assert site.PatientContactReview.query.filter_by(patient_id=patient.id, contact_type='email').count() == 1


def test_active_hold_blocks_override_and_admin_screen_is_real(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    target.capienza_massima = 1
    site.db.session.commit()
    monkeypatch.setattr(site.mail, 'send', Mock())
    assert source.nome in client.get('/admin/recuperi').text
    assert send(client, source).status_code == 302
    from werkzeug.exceptions import Conflict
    import pytest
    with site.app.test_request_context('/admin/test', method='POST', data=dict(confirm_capacity='1', capacity_snapshot=f'{target.id}:1:1:1')):
        with pytest.raises(Conflict):
            site.confirm_admin_course_capacity(target, 1, '/admin')
    assert site._posti_attivi_corso(target.id) == 1
    assert site._panoramica_corsi([target])[0]['posti_attivi'] == 1
    target.capienza_massima = 3
    site.db.session.commit()
    assert site.online_seat_limit(target) == 2


def test_recovery_keeps_confirmed_registration_if_email_fails(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    monkeypatch.setattr(site.mail, 'send', Mock(side_effect=RuntimeError('synthetic')))
    assert complete(client, invitation).status_code == 200
    recovered = site.db.session.get(site.IscrizioneCorso, invitation.completed_registration_id)
    assert recovered.stato == 'Confermato' and site._posti_attivi_corso(target.id) == 1
    assert site.RegistroEvento.query.filter_by(categoria='email', esito='errore').count() >= 1


def test_studio_cancellation_does_not_consume_invitation(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    target.stato = 'Annullato'; site.db.session.commit()
    assert complete(client, invitation).status_code == 409
    assert invitation.completed_registration_id is None
    assert source.extra_dict()['recovery_pending']


import pytest


@pytest.mark.parametrize('completed', [False, True])
def test_merge_cannot_rewrite_recovery_source(client, gateway, monkeypatch, completed):
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock())
    calendar_delete = Mock()
    monkeypatch.setattr(site, 'elimina_evento_calendario_corso', calendar_delete)
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    if completed:
        assert complete(client, invitation).status_code == 200
    before = (source.corso_id, source.corso_titolo, source.data_corso, source.dati_extra)
    response = client.post(f'/admin/corso/{source.corso_id}/unisci', data=dict(
        _csrf_token=_csrf_admin(client), corso_destinazione_id=target.id))
    assert response.status_code == 409
    assert (source.corso_id, source.corso_titolo, source.data_corso, source.dati_extra) == before
    assert not calendar_delete.called


def test_decline_releases_hold_and_invalidates_personal_link(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    evidence = (invitation.sent_at, invitation.hold_until, invitation.token)
    assert site._posti_attivi_corso(target.id) == 1
    assert fee_action(client, source, 'decline_recovery').status_code == 302
    assert site._posti_attivi_corso(target.id) == 0
    assert complete(client, invitation).status_code == 409
    assert site.CourseRecoveryInvitation.query.count() == 1
    assert (invitation.sent_at, invitation.hold_until, invitation.token) == evidence


def test_bls_group_parent_preview_matches_individual_recovery(client, gateway, monkeypatch):
    from tests.billing_samples import ACADEMY_FORM
    origin = edition('bls-d'); target = edition('bls-d', '2099-05-10')
    fields = dict(ACADEMY_FORM, partecipazione='Iscrizione individuale', person_2_email='two@example.invalid',
        person_2_tax_code='SYNTHETIC2000', person_2_phone='3330000002')
    fields.update({'person_2_' + key: value for key, value in ACADEMY_FORM.items()})
    payment = enroll(client, gateway, origin, 2, fields)
    source = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    fee_action(client, source, 'cancel', notice='yes')
    before = source.dati_extra
    monkeypatch.setattr(site.mail, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    path = '/recupero-corso/' + invitation.token
    page = client.get(path).text
    assert 'Quota: 65.00 €' in page and 'Acconto: 30.00 €' in page and 'Saldo: 35.00 €' in page
    values = dict(ACADEMY_FORM, _csrf_token=csrf(client,path), conditions='on', privacy='on',
        telefono='3330000000', email='new@example.invalid')
    assert client.post(path, data=values).status_code == 200
    recovered = site.db.session.get(site.IscrizioneCorso, invitation.completed_registration_id)
    assert recovered.extra_dict()['offer_quote']['total_cents'] == 6500
    assert recovered.extra_dict()['offer_quote']['due_cents'] == 3000
    assert recovered.extra_dict()['balance_cents'] == 3500
    assert source.dati_extra == before


def test_completed_recovery_cannot_be_declined_from_original_source(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    assert complete(client, invitation).status_code == 200
    before = source.dati_extra
    assert fee_action(client, source, 'decline_recovery').status_code == 409
    assert source.dati_extra == before
    assert invitation.send_status == 'Inviato'
    assert site._posti_attivi_corso(target.id) == 1


def test_recovery_admin_uses_admin_shell_assets(client):
    _login_admin(client)
    page = client.get('/admin/recuperi')
    assert page.status_code == 200
    assert 'css/admin.css' in page.text
    assert 'is-admin-area' in page.text
    assert 'data-admin-shell-link="corsi"' in page.text


def test_uncertain_invite_released_only_by_explicit_verified_action(client, gateway, monkeypatch):
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock(side_effect=TimeoutError('synthetic')))
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    assert site._posti_attivi_corso(target.id) == 1
    action = dict(action='release_hold', registration_id=source.id)
    assert client.post('/admin/recuperi', data=action).status_code == 400
    action['_csrf_token'] = _csrf_admin(client)
    assert client.post('/admin/recuperi', data=action).status_code == 302
    assert site._posti_attivi_corso(target.id) == 0
    assert invitation.send_status == 'Riserva liberata'
    row = site.AgendaDelivery.query.filter_by(action='recovery_invite').one()
    assert row.state == 'resolved'
    assert send(client, source).status_code == 409


def test_crash_before_invitation_send_preserves_hold_and_can_recover(client, gateway, monkeypatch):
    from course_delivery import CourseNotifications
    from datetime import timedelta
    source, target = pending(client, gateway)
    monkeypatch.setattr(CourseNotifications, 'send', Mock())
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    deadline = invitation.hold_until
    assert not invitation.sent_at and site._posti_attivi_corso(target.id) == 1
    row = site.AgendaDelivery.query.filter_by(action='recovery_invite').one()
    row.available_at = site.utc_now() - timedelta(seconds=1)
    site.db.session.commit()
    monkeypatch.setattr(site.mail, 'send', Mock())
    assert site.recover_agenda_deliveries() == 1
    assert site.recover_agenda_deliveries() == 0
    assert invitation.sent_at and invitation.hold_until == deadline


def test_uncertain_invitation_reservation_expires_without_extending(client, gateway, monkeypatch):
    from datetime import timedelta
    source, target = pending(client, gateway)
    monkeypatch.setattr(site.mail, 'send', Mock(side_effect=TimeoutError('synthetic')))
    send(client, source)
    invitation = site.CourseRecoveryInvitation.query.one()
    invitation.hold_until = site.utc_now() - timedelta(seconds=1)
    site.db.session.commit()
    assert site._posti_attivi_corso(target.id) == 0
    assert send(client, source).status_code == 302
    assert invitation.hold_until < site.utc_now()


def test_missing_email_never_creates_a_new_seat_hold(client, gateway):
    source, target = pending(client, gateway)
    source.email = None
    site.db.session.commit()
    assert send(client, source).status_code == 302
    invitation = site.CourseRecoveryInvitation.query.one()
    assert not invitation.sent_at and not invitation.reserved_at
    assert invitation.send_status == 'Indirizzo mancante'
    assert not site.AgendaDelivery.query.filter_by(action='recovery_invite').count()
    assert site._posti_attivi_corso(target.id) == 0
