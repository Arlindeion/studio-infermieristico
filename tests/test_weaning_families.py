"""D-151 family prices, child capacity, immutable orders and credit lifecycle."""
import copy
import json
from datetime import datetime

import pytest

import app as site
import course_catalog as catalog
from course_workshops import weaning_details
from tests.billing_samples import BILLING_FORM
from tests.test_app import _login_admin, _csrf_admin
from tests.test_nexi_checkout import client, gateway, csrf, attempt, operation, notify


FAMILY_FORM = dict(weaning_adults='2', weaning_children='2', age_months='9',
    weaning_started='No', known_allergies='No', allergy_consent='on', weaning_declaration='on',
    child_2_age_months='14', child_2_weaning_started='Sì', child_2_weaning_method='Misto',
    child_2_known_allergies='Sì', child_2_allergy_foods='Alimento sintetico')


def edition(day='2099-05-10'):
    course = site.Corso(tipo='laboratorio-infanzia', weaning=True, titolo='Laboratorio sintetico',
        data=day, ora='10:00', stato='Aperto', capienza_massima=8)
    site.db.session.add(course)
    site.db.session.commit()
    return course


def form(client, course, **changes):
    path = '/iscrizione-corsi/svezzamento'
    values = dict(BILLING_FORM, **FAMILY_FORM, _csrf_token=csrf(client, path),
        nome='Persona sintetica', telefono='3330000000', email='family@example.invalid',
        codice_fiscale='SYNTHETIC0000', condizioni_corso='on', consenso_privacy='on',
        data_corso=str(course.id), partecipazione='Iscrizione individuale')
    values.update(changes)
    return values


def paid_family(client, gateway, course, **changes):
    assert client.post('/iscrizione-corsi/svezzamento', data=form(client, course, **changes)).status_code == 303
    payment = attempt()
    gateway[1].return_value = {'operations': [operation(payment)]}
    assert notify(client, payment).status_code == 200
    return site.db.session.get(site.IscrizioneCorso, payment.registration_id)


def action(client, item, name, **values):
    return client.post(f'/admin/iscrizione-corso/{item.id}/gestione-quota', data=dict(
        _csrf_token=_csrf_admin(client), action=name, **values))


@pytest.mark.parametrize('adults,children,total,due', [(1,1,2500,1200),(2,1,3500,1700),(1,2,4000,2000),(2,2,5000,2500)])
def test_family_prices(adults, children, total, due):
    quote = catalog.catalog_quote('svezzamento', adults, children=children)
    assert (quote['total_cents'], quote['due_cents'], quote['balance_cents']) == (total, due, total-due)


def test_second_child_has_separate_declarations():
    details = weaning_details(FAMILY_FORM, datetime(2026,12,13))
    assert details['child_count'] == 2 and details['adult_count'] == 2
    first, second = details['children']
    assert first['age_months'] == 9 and first['allergies'] == 'No'
    assert second['age_months'] == 14 and second['foods'] == 'Alimento sintetico'
    assert details['foods'] is None  # First-child compatibility snapshot.


@pytest.mark.parametrize('key,value', [('weaning_children','0'),('weaning_children','3'),
    ('weaning_children','x'),('weaning_adults','0'),('weaning_adults','3'),
    ('child_2_age_months',''),('child_2_known_allergies',''),('child_2_allergy_foods','')])
def test_invalid_family_is_rejected(client, key, value):
    course = edition()
    response = client.post('/iscrizione-corsi/svezzamento', data=form(client, course, **{key:value}))
    assert response.status_code == 200
    assert site.IscrizioneCorso.query.count() == 0
    assert site.NexiPaymentAttempt.query.count() == 0


@pytest.mark.parametrize('adults,children,due', [('1','1',1200),('2','1',1700),('1','2',2000),('2','2',2500)])
def test_checkout_counts_children_and_preserves_quote(client, gateway, adults, children, due):
    course = edition()
    item = paid_family(client, gateway, course, weaning_adults=adults, weaning_children=children)
    assert attempt().amount_cents == due
    assert item.posti == item.posti_richiesti == int(children)
    assert site._posti_attivi_corso(course.id) == int(children)
    extra = item.extra_dict()
    assert extra['weaning_family']['child_ids'] == list(range(1,int(children)+1))
    assert extra['weaning_family']['adults'] == int(adults)
    assert extra['nexi_quote']['due_cents'] == due
    assert notify(client, attempt()).status_code == 200
    assert site._posti_attivi_corso(course.id) == int(children)


def test_two_children_cannot_use_the_last_place(client):
    course = edition()
    site.db.session.add(site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
        nome='Occupazione sintetica', telefono='', codice_fiscale='', stato='Confermato', posti=7))
    site.db.session.commit()
    response = client.post('/iscrizione-corsi/svezzamento', data=form(client, course))
    assert response.status_code == 302 and 'lista_attesa=1' in response.location
    waiting = site.IscrizioneCorso.query.filter_by(stato='Lista attesa').one()
    assert waiting.posti == 0 and waiting.posti_richiesti == 2
    assert site.NexiPaymentAttempt.query.count() == 0


def test_manual_booking_ignores_forged_seat_count(client, monkeypatch):
    course = edition()
    values = form(client, course, _csrf_token=_login_admin(client), corso_id=str(course.id),
        manual_payment='Acconto saldato', posti='1')
    monkeypatch.setattr(site, 'invia_email_conferma_iscrizione_corso', lambda item: True)
    assert client.post('/admin/iscrizione-corso/aggiungi', data=values).status_code == 302
    item = site.IscrizioneCorso.query.one()
    assert item.posti == item.posti_richiesti == 2
    assert item.extra_dict()['offer_quote']['due_cents'] == 2500


@pytest.mark.parametrize('notice,credit,forfeited', [('yes',800,0),('no',0,800)])
def test_reduction_preserves_original_and_tracks_credit(client, gateway, notice, credit, forfeited):
    course = edition()
    item = paid_family(client, gateway, course)
    before = copy.deepcopy(item.extra_dict())
    _login_admin(client)
    response = action(client, item, 'reduce_weaning', adults='2', children=['1'], notice=notice)
    assert response.status_code == 302
    extra = item.extra_dict()
    assert item.posti == item.posti_richiesti == 1
    assert extra['balance_cents'] == 1800
    assert extra['weaning_family']['quote']['due_cents'] == 1700
    for key in ['weaning', 'offer_quote', 'nexi_quote', 'nexi_payment', 'condizioni_corso_testo']:
        assert extra[key] == before[key]
    record = extra['weaning_reductions'][0]
    assert record['credit_cents'] == credit and record['forfeited_cents'] == forfeited
    assert client.get(f'/admin/pratica/IscrizioneCorso/{item.id}').status_code == 200
    assert action(client,item,'reduce_weaning',adults='2',children=['1'],notice=notice).status_code == 409


def test_reduction_can_keep_second_child_and_reduce_again(client, gateway):
    course = edition()
    item = paid_family(client,gateway,course)
    _login_admin(client)
    assert action(client,item,'reduce_weaning',adults='2',children=['2'],notice='yes').status_code == 302
    assert action(client,item,'reduce_weaning',adults='1',children=['2'],notice='yes').status_code == 302
    extra = item.extra_dict()
    assert extra['weaning_family']['child_ids'] == [2]
    assert extra['balance_cents'] == 1300
    assert sum(r['credit_cents'] for r in extra['weaning_reductions']) == 1300
    assert action(client,item,'reduce_weaning',adults='1',children=['1'],notice='yes').status_code == 409
    assert action(client,item,'reduce_weaning',adults='2',children=['1','2'],notice='yes').status_code == 409
    assert action(client,item,'reduce_weaning',adults='0',children=[],notice='yes').status_code == 409


def test_credit_only_applies_once_to_same_patient_in_next_edition(client,gateway):
    origin = edition()
    following = edition('2099-05-17')
    later = edition('2099-05-24')
    item = paid_family(client,gateway,origin)
    next_item = paid_family(client,gateway,following,weaning_children='1',weaning_adults='1')
    later_item = paid_family(client,gateway,later,weaning_children='1',weaning_adults='1')
    _login_admin(client)
    assert action(client,item,'reduce_weaning',adults='2',children=['1'],notice='yes').status_code == 302
    assert action(client,item,'apply_weaning_credit',credit_index='0',target_id=str(later_item.id)).status_code == 409
    original_payment = copy.deepcopy(next_item.extra_dict()['nexi_payment'])
    assert action(client,item,'apply_weaning_credit',credit_index='0',target_id=str(next_item.id)).status_code == 302
    assert next_item.extra_dict()['balance_cents'] == 500
    assert next_item.extra_dict()['nexi_payment'] == original_payment
    assert action(client,item,'apply_weaning_credit',credit_index='0',target_id=str(next_item.id)).status_code == 409


def test_legacy_registration_cannot_be_repriced(client):
    course=edition()
    original={'weaning':{'age_months':9},'offer_quote':catalog.catalog_quote('svezzamento',2),
        'condizioni_corso_versione':'2026-12-12'}
    item=site.IscrizioneCorso(corso=course,corso_tipo=course.tipo,corso_titolo=course.titolo,
        nome='Persona sintetica',telefono='',codice_fiscale='',stato='Confermato',posti=1,
        dati_extra=json.dumps(original))
    site.db.session.add(item);site.db.session.commit()
    _login_admin(client)
    assert action(client,item,'reduce_weaning',adults='1',children=['1'],notice='yes').status_code==409
    assert item.extra_dict()==original and item.posti==1


def test_form_exposes_composition_and_second_child_fields(client):
    edition()
    page = client.get('/iscrizione-corsi/svezzamento').text
    assert 'name="weaning_children"' in page
    assert 'name="child_2_age_months"' in page and 'name="child_2_allergy_foods"' in page
    assert 'data-weaning-total' in page and 'data-weaning-quotes' in page


def test_allergy_update_is_per_child_and_does_not_change_original(client,gateway):
    item=paid_family(client,gateway,edition())
    original=copy.deepcopy(item.extra_dict()['weaning'])
    token=_login_admin(client)
    response=client.post(f'/admin/iscrizione/{item.id}/allergie',data=dict(
        _csrf_token=token,child_id='2',allergies='No',foods=''))
    assert response.status_code==302
    extra=item.extra_dict()
    assert extra['weaning']==original
    assert extra['current_child_allergies']['2']['allergies']=='No'
    assert '1' not in extra['current_child_allergies']
    detail=client.get(f'/admin/pratica/IscrizioneCorso/{item.id}')
    assert 'Riduci la composizione familiare' in detail.text


def test_credit_cannot_be_applied_to_another_patient(client,gateway):
    origin=edition();following=edition('2099-05-17')
    source=paid_family(client,gateway,origin)
    target=paid_family(client,gateway,following,codice_fiscale='SYNTHETIC2000',weaning_children='1')
    _login_admin(client)
    action(client,source,'reduce_weaning',adults='2',children=['1'],notice='yes')
    before=copy.deepcopy(target.extra_dict())
    assert action(client,source,'apply_weaning_credit',credit_index='0',target_id=str(target.id)).status_code==409
    assert target.extra_dict()==before
    assert action(client,source,'decline_weaning_credit',credit_index='0').status_code==302
    assert source.extra_dict()['weaning_reductions'][0]['credit_status']=='forfeited'


def test_manual_day_payment_creates_no_unpaid_deposit_credit(client,monkeypatch):
    course=edition()
    values=form(client,course,_csrf_token=_login_admin(client),corso_id=str(course.id),
        manual_payment='Pagamento il giorno del corso',posti='1')
    monkeypatch.setattr(site,'invia_email_conferma_iscrizione_corso',lambda item:True)
    client.post('/admin/iscrizione-corso/aggiungi',data=values)
    item=site.IscrizioneCorso.query.one()
    assert action(client,item,'reduce_weaning',adults='1',children=['1'],notice='yes').status_code==302
    extra=item.extra_dict()
    assert extra['balance_cents']==2500
    assert extra['weaning_reductions'][0]['credit_cents']==0


def test_manual_full_payment_surplus_is_flagged_for_review(client,monkeypatch):
    course=edition()
    values=form(client,course,_csrf_token=_login_admin(client),corso_id=str(course.id),
        manual_payment='Pagamento già effettuato',posti='2')
    monkeypatch.setattr(site,'invia_email_conferma_iscrizione_corso',lambda item:True)
    client.post('/admin/iscrizione-corso/aggiungi',data=values)
    item=site.IscrizioneCorso.query.one()
    assert action(client,item,'reduce_weaning',adults='2',children=['1'],notice='yes').status_code==302
    extra=item.extra_dict()
    assert extra['balance_cents']==0 and extra['settlement_review_cents']==700
    assert extra['weaning_reductions'][0]['credit_cents']==800


def test_original_payment_snapshot_detects_second_child_changes(client,gateway):
    course=edition()
    client.post('/iscrizione-corsi/svezzamento',data=form(client,course))
    item=site.db.session.get(site.IscrizioneCorso,attempt().registration_id)
    from nexi_checkout import purchase_snapshot
    before=purchase_snapshot(item,'course')
    extra=item.extra_dict()
    extra['weaning']['children'][1]['foods']='Altro alimento sintetico'
    item.dati_extra=json.dumps(extra)
    assert purchase_snapshot(item,'course')!=before


def test_child_capacity_stays_at_eight_with_custom_edition_capacity(client):
    course=edition();course.capienza_massima=20;site.db.session.commit()
    assert site.online_seat_limit(course)==8


def test_manual_cannot_override_eight_children(client,monkeypatch):
    course=edition()
    site.db.session.add(site.IscrizioneCorso(corso=course,corso_tipo=course.tipo,corso_titolo=course.titolo,
        nome='Occupazione sintetica',telefono='',codice_fiscale='',stato='Confermato',posti=7))
    site.db.session.commit()
    values=form(client,course,_csrf_token=_login_admin(client),corso_id=str(course.id),
        manual_payment='Acconto saldato',posti='1',confirm_capacity='1')
    client.post('/admin/iscrizione-corso/aggiungi',data=values)
    assert site.IscrizioneCorso.query.count()==1 and site._posti_attivi_corso(course.id)==7


def test_credit_expired_at_next_edition_cannot_move_to_later(client,gateway,monkeypatch):
    origin=edition();following=edition('2099-05-17');later=edition('2099-05-24')
    source=paid_family(client,gateway,origin)
    target=paid_family(client,gateway,following,weaning_children='1')
    _login_admin(client)
    action(client,source,'reduce_weaning',adults='2',children=['1'],notice='yes')
    from datetime import date
    monkeypatch.setattr(site,'local_today',lambda:date(2099,5,18))
    assert action(client,source,'apply_weaning_credit',credit_index='0',target_id=str(target.id)).status_code==409


def test_reduction_and_credit_require_login_and_csrf(client,gateway):
    item=paid_family(client,gateway,edition())
    path=f'/admin/iscrizione-corso/{item.id}/gestione-quota'
    assert client.post(path,data=dict(action='reduce_weaning',adults='1',children=['1'],notice='yes')).status_code==302
    _login_admin(client)
    assert client.post(path,data=dict(action='reduce_weaning',adults='1',children=['1'],notice='yes')).status_code==400
    assert item.posti==2 and not item.extra_dict().get('weaning_reductions')


def test_waitlist_confirmation_does_not_invent_a_paid_deposit(client):
    course=edition()
    occupied=site.IscrizioneCorso(corso=course,corso_tipo=course.tipo,corso_titolo=course.titolo,
        nome='Occupazione sintetica',telefono='',codice_fiscale='',stato='Confermato',posti=7)
    site.db.session.add(occupied);site.db.session.commit()
    response=client.post('/iscrizione-corsi/svezzamento',data=form(client,course))
    assert response.status_code==302 and 'lista_attesa=1' in response.location
    waiting=site.IscrizioneCorso.query.filter_by(stato='Lista attesa').one()
    occupied.stato='Annullato';occupied.posti=0;site.db.session.commit()
    token=_login_admin(client)
    assert client.post(f'/admin/iscrizione-corso/{waiting.id}/Confermato',data={'_csrf_token':token}).status_code==302
    assert action(client,waiting,'reduce_weaning',adults='2',children=['1'],notice='yes').status_code==302
    extra=waiting.extra_dict()
    assert extra['weaning_reductions'][0]['credit_cents']==0
    assert extra['balance_cents']==3500


def test_balance_credit_does_not_turn_into_a_deposit_for_a_third_edition(client,gateway,monkeypatch):
    origin=edition();following=edition('2099-05-17')
    source=paid_family(client,gateway,origin)
    values=form(client,following,_csrf_token=_login_admin(client),corso_id=str(following.id),
        manual_payment='Pagamento il giorno del corso',weaning_children='1',weaning_adults='2')
    monkeypatch.setattr(site,'invia_email_conferma_iscrizione_corso',lambda item:True)
    client.post('/admin/iscrizione-corso/aggiungi',data=values)
    target=site.IscrizioneCorso.query.filter_by(corso_id=following.id).one()
    assert action(client,source,'reduce_weaning',adults='1',children=['1'],notice='yes').status_code==302
    assert source.extra_dict()['weaning_reductions'][0]['credit_cents']==1300
    assert action(client,source,'apply_weaning_credit',credit_index='0',target_id=str(target.id)).status_code==302
    assert action(client,target,'reduce_weaning',adults='1',children=['1'],notice='yes').status_code==302
    extra=target.extra_dict()
    assert extra['weaning_reductions'][0]['credit_cents']==0
    assert extra['balance_cents']==1200


def test_consumed_credit_does_not_travel_to_third_edition(client, gateway, monkeypatch):
    origin = edition('2099-05-10')
    following = edition('2099-05-17')
    third = edition('2099-05-24')
    source = paid_family(client, gateway, origin)
    target = paid_family(client, gateway, following, weaning_children='1', weaning_adults='1')
    _login_admin(client)
    action(client, source, 'reduce_weaning', adults='2', children=['1'], notice='yes')
    assert action(client, source, 'apply_weaning_credit', credit_index='0', target_id=str(target.id)).status_code == 302
    assert target.extra_dict()['balance_cents'] == 500
    action(client, target, 'cancel', notice='yes')
    original = target.dati_extra
    monkeypatch.setattr(site.mail, 'send', lambda message: None)
    client.post('/admin/recuperi', data=dict(_csrf_token=_csrf_admin(client), action='send', registration_id=target.id))
    invitation = site.CourseRecoveryInvitation.query.one()
    path = '/recupero-corso/' + invitation.token
    assert 'Saldo: 13.00 €' in client.get(path).text
    assert target.dati_extra == original
    response = client.post(path, data=dict(FAMILY_FORM, _csrf_token=csrf(client,path), conditions='on', privacy='on',
        telefono='3330000000', email='new@example.invalid', age_months='12'))
    assert response.status_code == 200
    recovered = site.db.session.get(site.IscrizioneCorso, invitation.completed_registration_id)
    assert target.dati_extra == original
    assert recovered.extra_dict()['balance_cents'] == 1300
    assert recovered.extra_dict()['weaning_family']['paid_cents'] == 1200
    assert recovered.extra_dict()['weaning']['children'][0]['age_months'] == 12
    assert recovered.posti == 1 and recovered.corso_id == third.id


def test_legacy_consumed_credit_not_transferred_by_admin_move(client, gateway):
    origin = edition('2099-05-10'); following = edition('2099-05-17'); third = edition('2099-05-24')
    source = paid_family(client, gateway, origin)
    target = paid_family(client, gateway, following, weaning_children='1', weaning_adults='1')
    extra = target.extra_dict(); extra['condizioni_corso_versione'] = catalog.WEANING_VERSION
    target.dati_extra = json.dumps(extra); site.db.session.commit()
    _login_admin(client)
    action(client, source, 'reduce_weaning', adults='2', children=['1'], notice='yes')
    action(client, source, 'apply_weaning_credit', credit_index='0', target_id=str(target.id))
    action(client, target, 'cancel', notice='yes')
    assert client.post(f'/admin/iscrizione-corso/{target.id}/sposta', data=dict(_csrf_token=_csrf_admin(client),
        corso_destinazione_id=third.id, send_email='no')).status_code == 302
    assert target.extra_dict()['balance_cents'] == 1300
    assert target.extra_dict()['weaning_family']['paid_cents'] == 1200
