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


def receipt_action(client, item, action, **fields):
    return client.post(f'/admin/iscrizione-corso/{item.id}/incasso', data=dict(
        action=action, _csrf_token=_csrf_admin(client), **fields))


@pytest.mark.parametrize('kind,count', [('incontro-sonno', 2), ('disostruzione-pediatrica', 2), ('baby-first-aid', 1)])
def test_receipt_complete_audit_and_correction(client, gateway, kind, count):
    course = edition(kind)
    payment = enroll(client, gateway, course, count, dict(partecipazione='Coppia 60 euro', nome_secondo_partecipante='Seconda persona', second_email='due@example.invalid'))
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    member = 'first' if kind == 'disostruzione-pediatrica' else 'all'
    amount = site.course_receipts.positions(item)[0]['balance']
    assert receipt_action(client, item, 'settle', member=member, method='POS', amount='1').status_code == 400
    assert receipt_action(client, item, 'settle', member=member, method='Carta').status_code == 409
    assert receipt_action(client, item, 'settle', member=member, method='POS').status_code == 302
    with site.app.test_request_context():
        detail_url = site.url_for('dettaglio_admin', tipo='IscrizioneCorso', entita_id=item.id)
        course_url = site.url_for('dettaglio_admin', tipo='Corso', entita_id=course.id)
    assert 'Storico incassi'.encode() in client.get(detail_url).data
    assert client.get(course_url).status_code == 200
    record = site.CourseReceipt.query.filter_by(registration_id=item.id).one()
    assert record.amount_cents == amount and record.method == 'POS' and record.actor
    assert receipt_action(client, item, 'settle', member=member, method='POS').status_code == 409
    assert receipt_action(client, item, 'correct', operation_id=record.id).status_code == 409
    extra = item.extra_dict()
    extra['questionnaire_received'] = '2099-01-01'
    item.dati_extra = site.json.dumps(extra)
    site.db.session.commit()
    assert receipt_action(client, item, 'correct', operation_id=record.id, reason='Registrato per errore').status_code == 302
    assert item.extra_dict()['questionnaire_received'] == '2099-01-01'
    assert receipt_action(client, item, 'correct', operation_id=record.id, reason='Doppio invio').status_code == 409
    assert site.CourseReceipt.query.filter_by(registration_id=item.id).count() == 2
    assert site.db.session.get(site.CourseReceipt, record.id).amount_cents == amount


def test_receipt_choking_pair_no_show_and_present_balance(client, gateway):
    course = edition('disostruzione-pediatrica')
    payment = enroll(client, gateway, course, 2, dict(partecipazione='Coppia 60 euro', nome_secondo_partecipante='Seconda persona', second_email='due@example.invalid'))
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    assert receipt_action(client, item, 'no_show', member='second').status_code == 302
    assert item.extra_dict()['balance_cents'] == 1500
    assert fee_action(client, item, 'cancel', notice='yes', member='first').status_code == 409
    assert not item.extra_dict().get('recovery_pending')
    assert receipt_action(client, item, 'settle', member='first', method='Contanti').status_code == 302
    assert item.extra_dict()['balance_cents'] == 0
    original = site.CourseReceipt.query.filter_by(action='no_show', registration_id=item.id).one()
    assert receipt_action(client, item, 'correct', operation_id=original.id, reason='Errore').status_code == 409


def test_receipt_correction_does_not_restore_later_credit(client, gateway):
    course = edition('incontro-sonno')
    payment = enroll(client, gateway, course, 1)
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    assert receipt_action(client, item, 'no_show').status_code == 302
    record = site.CourseReceipt.query.filter_by(registration_id=item.id).one()
    extra = item.extra_dict()
    extra.update(recovery_used=True)
    item.dati_extra = site.json.dumps(extra)
    site.db.session.commit()
    assert receipt_action(client, item, 'correct', operation_id=record.id, reason='Errore').status_code == 409
    assert item.extra_dict()['recovery_used'] is True


@pytest.mark.parametrize('action', ['settle', 'no_show'])
def test_receipt_weaning_whole_family(client, gateway, action):
    from tests.test_weaning_families import edition as family_edition, paid_family
    item = paid_family(client, gateway, family_edition())
    initial = item.extra_dict()['weaning_family']['paid_cents']
    due = site.course_receipts.balance(item)
    _login_admin(client)
    assert receipt_action(client, item, action, member='first', method='Bonifico').status_code == 409
    assert receipt_action(client, item, action, method='Bonifico').status_code == 302
    assert item.extra_dict()['balance_cents'] == 0
    assert item.extra_dict()['weaning_family']['paid_cents'] == initial + (due if action == 'settle' else 0)
    record = site.CourseReceipt.query.filter_by(registration_id=item.id).one()
    assert receipt_action(client, item, 'correct', operation_id=record.id, reason='Errore materiale').status_code == 302
    assert site.course_receipts.balance(item) == due
    assert item.extra_dict()['weaning_family']['paid_cents'] == initial
    assert item.posti == 2 and item.stato == 'Confermato'


@pytest.mark.parametrize('manual,due', [('Pagamento già effettuato', 0), ('Pagamento il giorno del corso', 3500)])
def test_receipt_manual_payment_semantics(client, gateway, manual, due):
    course = edition('incontro-sonno')
    payment = enroll(client, gateway, course, 1)
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    extra = item.extra_dict()
    extra.update(manual_payment=manual, balance_cents=due)
    item.dati_extra = site.json.dumps(extra)
    site.db.session.commit()
    _login_admin(client)
    assert receipt_action(client, item, 'settle', method='Bonifico').status_code == (302 if due else 409)
    if due:
        assert site.CourseReceipt.query.one().amount_cents == due


@pytest.mark.parametrize('state', ['Nuova', 'Lista attesa', 'Annullato'])
def test_receipt_rejects_nonconfirmed_registration(client, gateway, state):
    course = edition('incontro-sonno')
    payment = enroll(client, gateway, course, 1)
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    item.stato = state
    site.db.session.commit()
    _login_admin(client)
    assert receipt_action(client, item, 'settle', method='POS').status_code == 409
    assert site.CourseReceipt.query.count() == 0


def test_receipt_pair_no_show_cannot_restore_forfeited_member_by_recovery(client, gateway):
    course = edition('disostruzione-pediatrica')
    following = edition(course.tipo, '2099-05-10')
    payment = enroll(client, gateway, course, 2, dict(partecipazione='Coppia 60 euro',
        nome_secondo_partecipante='Seconda persona', second_email='due@example.invalid'))
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    assert receipt_action(client, item, 'no_show', member='second').status_code == 302
    assert fee_action(client, item, 'cancel', notice='yes', member='all').status_code == 409
    assert not item.extra_dict().get('recovery_pending')
    assert item.posti == 1 and item.extra_dict()['balance_cents'] == 1500
    assert site._posti_attivi_corso(following.id) == 0


@pytest.mark.parametrize('kind', ['weaning', 'incontro-sonno'])
def test_receipt_no_show_correction_rechecks_reallocated_capacity(client, gateway, kind):
    if kind == 'weaning':
        from tests.test_weaning_families import edition as family_edition, paid_family
        course = family_edition()
        item = paid_family(client, gateway, course)
        capacity = 8
    else:
        course = edition(kind)
        payment = enroll(client, gateway, course, 1)
        item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
        capacity = 6
    _login_admin(client)
    seats = item.posti
    assert receipt_action(client, item, 'no_show').status_code == 302
    record_id = site.CourseReceipt.query.filter_by(registration_id=item.id).one().id
    replacement = site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
        nome='Famiglie sintetiche', telefono='', codice_fiscale='', stato='Confermato', posti=capacity)
    site.db.session.add(replacement)
    site.db.session.commit()
    response = receipt_action(client, item, 'correct', operation_id=record_id, reason='Errore')
    assert response.status_code == (302 if kind == 'weaning' else 200)
    site.db.session.refresh(item)
    assert item.posti == 0 and item.stato == 'Annullato'
    assert site.CourseReceipt.query.filter_by(registration_id=item.id).count() == 1
    assert site._posti_attivi_corso(course.id) == capacity
    if kind != 'weaning':
        assert b'capacity_snapshot' in response.data
        response = receipt_action(client, item, 'correct', operation_id=record_id, reason='Errore',
            confirm_capacity='1', capacity_snapshot=f'{course.id}:{capacity}:{seats}:{capacity}')
        assert response.status_code == 302
        assert site._posti_attivi_corso(course.id) == capacity + seats


@pytest.mark.parametrize('settled', [False, True])
def test_receipt_no_show_fully_paid_preserves_original_payment(client, gateway, settled):
    course = edition('incontro-sonno')
    payment = enroll(client, gateway, course, 1)
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    if settled:
        assert receipt_action(client, item, 'settle', method='POS').status_code == 302
    else:
        extra = item.extra_dict()
        extra.update(manual_payment='Pagamento già effettuato', balance_cents=0)
        item.dati_extra = site.json.dumps(extra)
        site.db.session.commit()
    assert receipt_action(client, item, 'no_show').status_code == 302
    original = site.CourseReceipt.query.filter_by(registration_id=item.id, action='no_show').one()
    assert original.amount_cents == 0 and item.posti == 0
    assert receipt_action(client, item, 'no_show').status_code == 409
    assert receipt_action(client, item, 'correct', operation_id=original.id, reason='Presente').status_code == 302
    assert item.posti == 1 and item.stato == 'Confermato' and site.course_receipts.balance(item) == 0
    if settled:
        assert site.CourseReceipt.query.filter_by(registration_id=item.id, action='settle').one().amount_cents > 0


@pytest.mark.parametrize('manual', [False, True])
@pytest.mark.parametrize('state', ['Confermato', 'Contattato', 'Nuova', 'Lista attesa', 'Invitato'])
def test_receipt_no_show_generic_status_cannot_bypass_correction(client, gateway, manual, state):
    course = edition('incontro-sonno')
    payment = enroll(client, gateway, course, 1)
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    if manual:
        extra = item.extra_dict()
        extra.pop('nexi_payment', None)
        extra.pop('nexi_deposit', None)
        extra.pop('nexi_quote', None)
        extra.update(manual_payment='Acconto da versare allo studio')
        item.dati_extra = site.json.dumps(extra)
        site.db.session.commit()
    _login_admin(client)
    assert receipt_action(client, item, 'no_show').status_code == 302
    record = site.CourseReceipt.query.filter_by(registration_id=item.id).one()
    snapshot = site.course_receipts.financial_guard(item, item.extra_dict())
    with site.app.test_request_context():
        detail = site.url_for('dettaglio_admin', tipo='IscrizioneCorso', entita_id=item.id)
    page = client.get(detail)
    assert b'usa Correggi nello storico incassi' in page.data
    assert f'/admin/iscrizione-corso/{item.id}/Confermato'.encode() not in page.data
    with site.mail.record_messages() as messages:
        response = client.post(f'/admin/iscrizione-corso/{item.id}/{state}',
            data={'_csrf_token': _csrf_admin(client)})
        assert response.status_code == 302
        assert not messages
    site.db.session.refresh(item)
    assert site.course_receipts.financial_guard(item, item.extra_dict()) == snapshot
    assert site._posti_attivi_corso(course.id) == 0
    assert site.CourseReceipt.query.filter_by(registration_id=item.id).count() == 1
    assert receipt_action(client, item, 'correct', operation_id=record.id).status_code == 409
    assert receipt_action(client, item, 'correct', operation_id=record.id, reason='Presenza verificata').status_code == 302
    assert item.stato == 'Confermato' and item.posti == 1
    assert site.CourseReceipt.query.filter_by(registration_id=item.id, action='correct').one().reason == 'Presenza verificata'


def test_receipt_settled_generic_status_preserves_correctable_ledger(client, gateway):
    course = edition('incontro-sonno')
    payment = enroll(client, gateway, course, 1)
    item = site.db.session.get(site.IscrizioneCorso, payment.registration_id)
    _login_admin(client)
    assert receipt_action(client, item, 'settle', method='POS').status_code == 302
    record = site.CourseReceipt.query.filter_by(registration_id=item.id).one()
    for state in ['Contattato', 'Annullato', 'Lista attesa']:
        assert client.post(f'/admin/iscrizione-corso/{item.id}/{state}',
            data={'_csrf_token': _csrf_admin(client)}).status_code == 302
        site.db.session.refresh(item)
        assert site.course_receipts.financial_guard(item, item.extra_dict()) == record.after
    assert receipt_action(client, item, 'correct', operation_id=record.id, reason='Errore materiale').status_code == 302
