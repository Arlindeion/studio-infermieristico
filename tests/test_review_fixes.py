"""Regressions for the owner's decisions after the full-site review."""
import json
import re
from unittest.mock import Mock

import pytest

import app as site
from tests.billing_samples import BILLING_FORM
from tests.test_app import app, client, _login_admin, _csrf_admin


def edition(kind='bls-d', capacity=6, **kwargs):
    course = site.Corso(tipo=kind, titolo='Edizione sintetica', data='2028-05-10', ora='10:00',
                        stato='Aperto', capienza_massima=capacity, **kwargs)
    site.db.session.add(course)
    site.db.session.commit()
    return course


def registration(course, seats=1, status='Confermato'):
    item = site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
        nome='Persona sintetica', telefono='3330000000', email='test@example.invalid',
        codice_fiscale='', stato=status, posti=seats, posti_richiesti=1)
    site.db.session.add(item)
    site.db.session.commit()
    return item


def patient():
    person = site._crea_persona_v2_da_snapshot('Persona Sintetica', '3330000001',
                                             'original@example.invalid', 'SYNTHETIC0000')
    person.anagrafica_da_verificare = False
    site.db.session.commit()
    return person


def test_public_waitlist_preserves_verified_contacts_and_queues_review(client, monkeypatch):
    person = patient()
    course = edition('baby-first-aid', 1)
    registration(course)
    monkeypatch.setattr(site, 'invia_email_alert_nuova_iscrizione', Mock(return_value=True))
    path = '/iscrizione-corsi/baby-first-aid'
    token = re.search(r'name="_csrf_token" value="([^"]+)"', client.get(path).text).group(1)
    response = client.post(path, data=dict(BILLING_FORM, _csrf_token=token, nome='Persona Sintetica',
        telefono='3330000999', email='replacement@example.invalid', codice_fiscale='SYNTHETIC0000',
        condizioni_corso='on', consenso_privacy='on', adult_count='1', data_corso=str(course.id)))
    assert response.status_code == 302 and 'lista_attesa=1' in response.location
    assert person.telefono == '3330000001' and person.email == 'original@example.invalid'
    assert site.PatientContactReview.query.filter_by(patient_id=person.id, status='pending').count() == 2
    item = site.IscrizioneCorso.query.filter_by(stato='Lista attesa').one()
    assert item.email == 'replacement@example.invalid' and item.persona_v2_id == person.id


@pytest.mark.parametrize('action,status', [('replace', 'accepted'), ('add', 'added'), ('dismiss', 'dismissed')])
def test_contact_review_actions_and_repeated_resolution(client, action, status):
    person = patient()
    site._aggiorna_persona_v2_da_snapshot(person, email='new@example.invalid')
    site.db.session.commit()
    review = site.PatientContactReview.query.one()
    path = f'/admin/paziente/{person.id}/recapiti/{review.id}/decisione'
    response = client.post(path, data={'action': action})
    assert response.status_code == 302 and '/admin/login' in response.location
    token = _login_admin(client)
    assert client.post(path, data={'action': action}).status_code == 400
    response = client.post(path, data={'action': action, '_csrf_token': token})
    assert response.status_code == 302 and review.status == status
    assert review.resolved_at is not None and review.resolved_by_admin_id is not None
    assert person.email == ('new@example.invalid' if action == 'replace' else 'original@example.invalid')
    active = {r.valore for r in person.recapiti if r.tipo == 'email' and r.archiviato_il is None}
    assert active == ({'new@example.invalid'} if action == 'replace' else
                      {'original@example.invalid', 'new@example.invalid'} if action == 'add' else
                      {'original@example.invalid'})
    assert client.post(path, data={'action': action, '_csrf_token': _csrf_admin(client)}).status_code == 409
    if action == 'add':
        site._imposta_recapito_principale(person, 'email', person.email)
        site.db.session.commit()
        assert len([r for r in person.recapiti if r.tipo == 'email' and r.archiviato_il is None]) == 2


def test_contact_reviews_normalize_deduplicate_and_appear_in_admin(client):
    person = patient()
    site._aggiorna_persona_v2_da_snapshot(person, email='ORIGINAL@example.invalid')
    site.db.session.commit()
    assert not site.PatientContactReview.query.count()
    for value in ['new@example.invalid', 'NEW@example.invalid']:
        site._aggiorna_persona_v2_da_snapshot(person, email=value)
        site.db.session.commit()
    assert site.PatientContactReview.query.count() == 1
    _login_admin(client)
    assert 'new@example.invalid' in client.get(f'/admin/paziente/{person.id}').text
    assert person.nome_completo in client.get('/admin?stato_paziente=verifica').text
    person.stato = 'archiviata'
    person.archiviato_il = site.utc_now()
    site.db.session.commit()
    review = site.PatientContactReview.query.one()
    assert client.post(f'/admin/paziente/{person.id}/recapiti/{review.id}/decisione', data={
        'action': 'replace', '_csrf_token': _csrf_admin(client)}).status_code == 404


@pytest.mark.parametrize('kind,count,label,total,due,balance', [
    ('incontro-sonno', '2', 'Coppia', 3500, 1500, 2000),
    ('disostruzione-pediatrica', '2', 'Coppia', 6000, 3000, 3000),
    ('incontro-sonno', None, 'Coppia 35 euro', 3500, 1500, 2000),
])
def test_manual_couple_prices_use_participant_count(client, monkeypatch, kind, count, label, total, due, balance):
    course = edition(kind, site.catalog.CAPACITY[kind])
    monkeypatch.setattr(site, 'invia_email_conferma_iscrizione_corso', Mock(return_value=True))
    form = dict(BILLING_FORM, _csrf_token=_login_admin(client), corso_id=course.id,
        nome='Persona sintetica', telefono='3330000000', email='test@example.invalid',
        manual_payment='Acconto saldato', partecipazione=label, posti='1' if kind == 'incontro-sonno' else '2')
    if count is not None:
        form['participant_count'] = count
    assert client.post('/admin/iscrizione-corso/aggiungi', data=form).status_code == 302
    extra = site.IscrizioneCorso.query.one().extra_dict()
    assert extra['offer_quote']['total_cents'] == total
    assert extra['offer_quote']['due_cents'] == due and extra['balance_cents'] == balance


def test_confirmation_over_capacity_requires_explicit_current_acknowledgement(client, monkeypatch):
    course = edition()
    occupied = registration(course, 6)
    waiting = registration(course, 0, 'Lista attesa')
    sender = Mock(return_value=True)
    monkeypatch.setattr(site, 'invia_email_conferma_iscrizione_corso', sender)
    path = f'/admin/iscrizione-corso/{waiting.id}/Confermato'
    form = {'_csrf_token': _login_admin(client)}
    response = client.post(path, data=form)
    assert response.status_code == 200 and 'data-capacity-dialog' in response.text
    assert 'css/admin.css' in response.text and '<header class="site-header"' not in response.text
    assert waiting.stato == 'Lista attesa' and site._posti_attivi_corso(course.id) == 6
    sender.assert_not_called()
    snapshot = re.search(r'name="capacity_snapshot" value="([^"]+)"', response.text).group(1)
    occupied.posti = 7
    site.db.session.commit()
    form.update(confirm_capacity='1', capacity_snapshot=snapshot)
    response = client.post(path, data=form)
    assert response.status_code == 200 and waiting.stato == 'Lista attesa'
    form['capacity_snapshot'] = re.search(r'name="capacity_snapshot" value="([^"]+)"', response.text).group(1)
    assert client.post(path, data=form).status_code == 302
    assert waiting.stato == 'Confermato' and site._posti_attivi_corso(course.id) == 8
    sender.assert_called_once()


@pytest.mark.parametrize('merge', [False, True])
@pytest.mark.parametrize('source_kind,target_kind,target_weaning', [
    ('baby-first-aid', 'bls-d', False), ('laboratorio-infanzia', 'laboratorio-infanzia', True)])
def test_cross_activity_moves_and_merges_are_rejected(client, monkeypatch, merge, source_kind, target_kind, target_weaning):
    source = edition(source_kind)
    target = edition(target_kind, weaning=target_weaning)
    item = registration(source)
    monkeypatch.setattr(site, 'elimina_evento_calendario_corso', Mock(return_value=True))
    path = f'/admin/corso/{source.id}/unisci' if merge else f'/admin/iscrizione-corso/{item.id}/sposta'
    response = client.post(path, data={'_csrf_token': _login_admin(client), 'corso_destinazione_id': target.id})
    assert response.status_code == 409
    assert item.corso_id == source.id and source.archiviato_il is None


def test_contact_proposals_are_deleted_with_patient_anonymization(client):
    person = patient()
    site._aggiorna_persona_v2_da_snapshot(person, email='new@example.invalid')
    site.db.session.commit()
    now = site.utc_now()
    person.aggiornato_il = now - site.timedelta(days=site.GIORNI_CONSERVAZIONE_PRENOTAZIONI + 1)
    site.db.session.commit()
    site.applica_conservazione_privacy(now)
    assert person.dati_anonimizzati_il is not None
    assert site.PatientContactReview.query.count() == 0


@pytest.mark.parametrize('count', ['0', '3', 'two'])
def test_manual_couple_rejects_invalid_count_without_saving(client, count):
    course = edition('incontro-sonno')
    response = client.post('/admin/iscrizione-corso/aggiungi', data=dict(BILLING_FORM,
        _csrf_token=_login_admin(client), corso_id=course.id, nome='Persona sintetica',
        telefono='3330000000', email='test@example.invalid', manual_payment='Acconto saldato',
        participant_count=count, posti='1'))
    assert response.status_code == 302 and site.IscrizioneCorso.query.count() == 0


def test_manual_over_capacity_keeps_form_and_requires_confirmation(client, monkeypatch):
    course = edition('baby-first-aid', 1)
    registration(course)
    monkeypatch.setattr(site, 'invia_email_conferma_iscrizione_corso', Mock(return_value=True))
    form = dict(BILLING_FORM, _csrf_token=_login_admin(client), corso_id=course.id,
        nome='Persona aggiunta', telefono='3330000000', email='new@example.invalid',
        manual_payment='Pagamento già effettuato', posti='1')
    response = client.post('/admin/iscrizione-corso/aggiungi', data=form)
    assert response.status_code == 200 and 'data-capacity-dialog' in response.text
    assert site.IscrizioneCorso.query.count() == 1 and site.Persona.query.count() == 0
    form.update(confirm_capacity='1', capacity_snapshot=re.search(
        r'name="capacity_snapshot" value="([^"]+)"', response.text).group(1))
    assert client.post('/admin/iscrizione-corso/aggiungi', data=form).status_code == 302
    added = site.IscrizioneCorso.query.filter_by(nome='Persona aggiunta').one()
    assert added.stato == 'Confermato' and added.superamento_capienza_motivo
    assert site._posti_attivi_corso(course.id) == 2


def test_svezzamento_has_no_admin_capacity_override(client):
    course = edition('svezzamento', 8)
    registration(course, 8)
    waiting = registration(course, 0, 'Lista attesa')
    response = client.post(f'/admin/iscrizione-corso/{waiting.id}/Confermato', data={
        '_csrf_token': _login_admin(client), 'confirm_capacity': '1', 'capacity_snapshot': 'anything'})
    assert response.status_code == 302 and waiting.stato == 'Lista attesa'
    assert site._posti_attivi_corso(course.id) == 8


def test_confirmation_with_room_and_same_activity_transfer_still_work(client, monkeypatch):
    source = edition('baby-first-aid', 20)
    target = edition('baby-first-aid', 20)
    waiting = registration(source, 0, 'Lista attesa')
    monkeypatch.setattr(site, 'invia_email_conferma_iscrizione_corso', Mock(return_value=True))
    token = _login_admin(client)
    assert client.post(f'/admin/iscrizione-corso/{waiting.id}/Confermato', data={'_csrf_token': token}).status_code == 302
    assert waiting.stato == 'Confermato'
    assert client.post(f'/admin/iscrizione-corso/{waiting.id}/sposta', data={
        '_csrf_token': _csrf_admin(client), 'corso_destinazione_id': target.id, 'send_email': 'no'}).status_code == 302
    assert waiting.corso_id == target.id


def test_course_lock_precedes_registration_lock_on_confirmation(client, monkeypatch):
    from sqlalchemy import event
    course = edition()
    waiting = registration(course, 0, 'Lista attesa')
    token = _login_admin(client)
    locks = []
    def record_lock(execute_state):
        statement = execute_state.statement
        if execute_state.is_select and getattr(statement, '_for_update_arg', None) is not None:
            locks.append(str(statement))
    monkeypatch.setattr(site, 'invia_email_conferma_iscrizione_corso', Mock(return_value=True))
    event.listen(site.db.session(), 'do_orm_execute', record_lock)
    try:
        assert client.post(f'/admin/iscrizione-corso/{waiting.id}/Confermato',
                           data={'_csrf_token': token}).status_code == 302
    finally:
        event.remove(site.db.session(), 'do_orm_execute', record_lock)
    assert 'FROM corso' in locks[0]
    assert 'FROM iscrizione_corso' in locks[1]
