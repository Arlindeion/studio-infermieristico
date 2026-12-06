"""Full site prices, individual seats and course credits following a verified order."""
from datetime import datetime

import pytest

import app as site
from tests.billing_samples import ACADEMY_FORM, BILLING_FORM
from tests.test_app import _login_admin, _csrf_admin
from tests.test_nexi_checkout import client, gateway, csrf, attempt, operation, notify


def edition(kind, day='2099-05-03'):
    course = site.Corso(tipo=kind, titolo='Edizione di prova', data=day, ora='10:00', stato='Aperto',
                        capienza_massima=site.catalog.CAPACITY[kind])
    site.db.session.add(course)
    site.db.session.commit()
    return course


def enroll(client, gateway, course, count, fields=None):
    path = '/iscrizione-corsi/' + site.CORSI_SLUG_PUBBLICI.get(course.tipo, course.tipo)
    form = dict(BILLING_FORM, _csrf_token=csrf(client, path), nome='Persona Test', telefono='3330000000',
                codice_fiscale='TESTONLY00000000', email='studio@example.invalid', condizioni_corso='on',
                consenso_privacy='on', adult_count=str(count), data_corso=str(course.id))
    form.update(fields or {})
    assert client.post(path, data=form).status_code == 303
    payment = attempt()
    gateway[1].return_value = {'operations': [operation(payment)]}
    assert notify(client, payment).status_code == 200
    return payment


def fee_action(client, item, action, **fields):
    return client.post(f'/admin/iscrizione-corso/{item.id}/gestione-quota', data=dict(
        action=action, _csrf_token=_csrf_admin(client), **fields))


@pytest.mark.parametrize('kind,count,due,balance,seats', [
    ('bls-d', 2, 6000, 7000, 2), ('baby-first-aid', 4, 4000, 4000, 4), ('incontro-sonno', 2, 1500, 2000, 1)])
def test_group_payment_and_individual_records(client, gateway, kind, count, due, balance, seats):
    course = edition(kind)
    fields = {}
    if kind == 'bls-d':
        fields.update(ACADEMY_FORM, partecipazione='Iscrizione individuale', person_2_email='due@example.invalid',
                      person_2_tax_code='SYNTHETIC2000', person_2_phone='3330000002')
        fields.update({'person_2_' + key: value for key, value in ACADEMY_FORM.items()})
    p = enroll(client, gateway, course, count, fields)
    assert p.amount_cents == due and site.db.session.get(site.IscrizioneCorso, p.registration_id).extra_dict()['nexi_quote']['balance_cents'] == balance
    assert site._posti_attivi_corso(course.id) == seats
    assert len(course.iscrizioni) == seats
    assert notify(client, p).status_code == 200
    assert len(course.iscrizioni) == seats
    if kind == 'baby-first-aid':
        _login_admin(client)
        member = course.iscrizioni[-1]
        assert fee_action(client, member, 'cancel', notice='yes').status_code == 302
        assert member.extra_dict()['refund_status'] == 'Da rimborsare'
        assert site._posti_attivi_corso(course.id) == seats - 1
        fee_action(client, member, 'refund')
        assert member.extra_dict()['refund_status'] == 'Rimborsato'
        assert fee_action(client, member, 'refund').status_code == 409


@pytest.mark.parametrize('notice,balance', [('yes', 1900), ('no', 1500)])
def test_choking_pair_separated_on_notice(client, gateway, notice, balance):
    course = edition('disostruzione-pediatrica')
    next_course = edition(course.tipo, '2099-05-10')
    payment = enroll(client, gateway, course, 2, dict(partecipazione='Coppia 60 euro',
                     nome_secondo_partecipante='Seconda persona', second_email='due@example.invalid'))
    _login_admin(client)
    assert fee_action(client, site.db.session.get(site.IscrizioneCorso, payment.registration_id), 'cancel', notice=notice, member='second').status_code == 302
    first, second = course.iscrizioni
    assert first.extra_dict()['balance_cents'] == balance and first.posti == 1
    assert second.stato == 'Annullato' and second.email == 'due@example.invalid'
    if notice == 'yes':
        assert second.extra_dict()['recovery_pending']
        before = site.EmailOperativa.query.count()
        client.post(f'/admin/iscrizione-corso/{second.id}/sposta', data=dict(_csrf_token=_csrf_admin(client),
                    corso_destinazione_id=next_course.id, send_email='no'))
        assert second.corso_id == next_course.id and second.extra_dict()['balance_cents'] == 1900
        assert site.EmailOperativa.query.count() == before
    else:
        assert not second.extra_dict().get('recovery_pending')


def test_questionnaire_deadline_and_reminder(client, gateway, monkeypatch):
    course = edition('incontro-sonno', '2099-05-09')
    item = site.db.session.get(site.IscrizioneCorso, enroll(client, gateway, course, 1).registration_id)
    deadline = site.questionnaire_deadline(course)
    assert deadline == datetime(2099, 5, 6, 18)
    monkeypatch.setattr(site, 'local_now_naive', lambda: deadline)
    monkeypatch.setattr(site, 'local_today', lambda: deadline.date())
    monkeypatch.setattr(site.mail, 'send', lambda msg: None)
    before = site.EmailOperativa.query.count()
    site.send_questionnaire_reminders()
    site.send_questionnaire_reminders()
    assert site.EmailOperativa.query.count() == before + 1
    _login_admin(client)
    fee_action(client, item, 'questionnaire')
    assert item.extra_dict()['questionnaire_on_time']
    fee_action(client, item, 'cancel', notice='yes')
    assert not item.extra_dict().get('recovery_pending')


def test_capacity_at_eighteen(client):
    course = edition('disostruzione-pediatrica')
    existing = site.IscrizioneCorso(corso=course, nome='Gruppo test', codice_fiscale='', telefono='',
        corso_tipo=course.tipo, corso_titolo=course.titolo, stato='Confermato', posti=18)
    site.db.session.add(existing)
    site.db.session.commit()
    assert site._corso_accetta_prenotazione_online(course, 1)
    assert site._corso_accetta_prenotazione_online(course, 2)
    existing.posti = 19
    site.db.session.commit()
    assert not site._corso_accetta_prenotazione_online(course, 1)


def test_fee_cancellation_creates_call_for_first_waiting_group_that_fits(client, gateway):
    course = edition('baby-first-aid')
    payment = enroll(client, gateway, course, 1)
    registration = site.db.session.get(site.IscrizioneCorso, payment.registration_id)

    def booking(status, seats, requested):
        return site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
                                    nome='Persona di prova', telefono='', codice_fiscale='',
                                    stato=status, posti=seats, posti_richiesti=requested)

    occupied = booking('Confermato', 19, 19)
    group = booking('Lista attesa', 0, 2)
    single = booking('Lista attesa', 0, 1)
    site.db.session.add_all([occupied, group, single])
    site.db.session.commit()
    _login_admin(client)
    before = site.EmailOperativa.query.count()
    assert fee_action(client, registration, 'cancel', notice='yes').status_code == 302
    calls = site.AttivitaAdmin.query.filter_by(entita_tipo='IscrizioneCorso', stato='Aperta')
    assert calls.filter_by(entita_id=single.id).count() == 1
    assert calls.filter_by(entita_id=group.id).count() == 0
    assert single.stato == group.stato == 'Lista attesa'
    assert site.EmailOperativa.query.count() == before
