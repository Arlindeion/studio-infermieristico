"""Cross-flow regressions for the full-site course administration."""
from datetime import date, timedelta
from io import BytesIO
from unittest.mock import patch

from PIL import Image
from pypdf import PdfReader
import pytest

import app as site
from tests.delivery_samples import verify_and_retry
from tests.billing_samples import ACADEMY_FORM, BILLING_FORM
from tests.test_app import app, client, _csrf_admin, _login_admin


def edition(kind, **values):
    course = site.Corso(tipo=kind, titolo='Edizione di prova', data='2099-05-03', ora='10:00', **values)
    site.db.session.add(course)
    site.db.session.commit()
    return course


def registration(course, name='Persona Test', status='Confermato'):
    person = site.IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
        nome=name, telefono='3330000000', email='prova@example.invalid', codice_fiscale='', stato=status)
    site.db.session.add(person)
    site.db.session.commit()
    return person


def test_ten_meetings_are_atomic_and_remind_each_recipient(client, monkeypatch):
    syncs = []
    monkeypatch.setattr(site, 'crea_o_aggiorna_evento_calendario_incontro',
                        lambda m: syncs.append(site._corpo_evento_da_incontro(m)) or True)
    days = [(date(2099, 5, 1) + timedelta(days=i)).isoformat() for i in range(10)]
    form = dict(tipo='birth-series', titolo='Percorso prova', meeting_date=days,
                meeting_start=['17:00'] * 10, meeting_end=['18:15'] * 10,
                meeting_topic=['Tema'] * 8 + ['Libreria', 'Farmacia'], meeting_place=['Studio'] * 9 + ['Farmacia'],
                reminder_emails='uno@example.invalid, Due@example.invalid\nUNO@example.invalid',
                _csrf_token=_login_admin(client))
    invalid = dict(form, meeting_end=['18:15'] * 9 + ['16:00'])
    client.post('/admin/corso/aggiungi', data=invalid)
    assert not site.PercorsoAccompagnamento.query.count() and not syncs
    form['_csrf_token'] = _csrf_admin(client)
    client.post('/admin/corso/aggiungi', data=form)
    series = site.PercorsoAccompagnamento.query.one()
    assert len(series.incontri) == len(syncs) == 10
    assert syncs[-1]['location'] == 'Farmacia' and '18:15' in syncs[-1]['end']['dateTime']
    assert 'example.invalid' not in str(syncs)
    assert site.slot_occupato_db(days[-1], '18:10', 5)
    assert not site.slot_occupato_db(days[-1], '18:15', 5)
    assert site.IscrizioneCorso.query.count() == 0
    with patch.object(site.mail, 'send') as send:
        for day in days:
            due = date.fromisoformat(day) - timedelta(days=2)
            site.send_course_reminders(due)
            site.send_course_reminders(due)
        assert send.call_count == 20
        assert 'Farmacia' in send.call_args.args[0].body
        assert len(send.call_args.args[0].recipients) == 1
    client.post(f'/admin/percorso-accompagnamento/{series.id}/destinatari', data={
        '_csrf_token': _csrf_admin(client), 'recipients_snapshot': site.json.dumps(series.reminder_emails), 'reminder_emails': 'nuova@example.invalid'})
    assert series.reminder_emails == ['nuova@example.invalid']


def test_retry_confirmed_course_only_and_showcase_isolation(client, monkeypatch):
    course = edition('bls-d', luogo='Sede di prova')
    person = registration(course)
    registration(course, 'Persona in attesa', 'Lista attesa')
    registration(course, 'Persona annullata', 'Annullato')
    today = date(2099, 5, 1)
    with patch.object(site.mail, 'send', side_effect=RuntimeError('SMTP di prova')):
        site.send_course_reminders(today)
    assert site.CourseReminder.query.count() == 1
    assert site.AgendaDelivery.query.filter_by(state='review', action='reminder_course').count() == 1
    assert site.RegistroEvento.query.filter_by(entita_id=person.id, categoria='email', esito='errore').count() == 1
    with patch.object(site.mail, 'send') as send:
        with monkeypatch.context() as context:
            context.setitem(site.app.config, 'PUBLIC_SITE_MODE', 'showcase')
            site.send_course_reminders(today)
            send.assert_not_called()
        site.send_course_reminders(today)
        send.assert_not_called()
        verify_and_retry(site, client)
        site.send_course_reminders(today)
        send.assert_called_once()
        assert 'abiti comodi' in send.call_args.args[0].body
        assert 'Sede di prova' in send.call_args.args[0].body


def test_academy_photo_and_individual_and_combined_pdfs(client):
    course = edition('bls-d', academy_type='BLS-D Sanitario')
    person = registration(course)
    other = registration(course, 'Seconda Persona')
    registration(course, 'In lista', 'Lista attesa')
    path = f'/admin/corso/{course.id}/academy.pdf'
    assert client.get(path).status_code != 200
    token = _login_admin(client)
    details = f'/admin/iscrizione/{person.id}/dati-academy'
    client.post(details, data={**ACADEMY_FORM, '_csrf_token': token})
    image = BytesIO()
    Image.new('RGB', (200, 200), '#b1bba5').save(image, format='PNG')
    image.seek(0)
    upload = f'/admin/iscrizione/{person.id}/fototessera'
    assert client.post(upload, data={'_csrf_token': token, 'portrait': (image, 'prova.png')}).status_code == 302
    assert person.academy_photo.startswith(b'\xff\xd8')
    client.post(upload, data={'_csrf_token': token, 'portrait': (BytesIO(b'non una foto'), 'finta.jpg')})
    assert person.academy_photo.startswith(b'\xff\xd8')
    pages = PdfReader(BytesIO(client.get(path).data)).pages
    assert len(pages) == 2
    assert 'Selene Campetta' in pages[0].extract_text()
    assert 'Giulia Bianchi' in pages[0].extract_text()
    assert 'Seconda Persona' not in pages[0].extract_text()
    assert 'Seconda Persona' in pages[1].extract_text()
    assert len(pages[0].images) == len(pages[1].images) + 1
    single = client.get(f'/admin/corso/{course.id}/iscritto/{other.id}/academy.pdf')
    assert 'no-store' in single.headers['Cache-Control']
    assert len(PdfReader(BytesIO(single.data)).pages) == 1


@pytest.mark.parametrize('payment,balance', [('Acconto saldato', 1700), ('Pagamento già effettuato', 0),
                                            ('Pagamento il giorno del corso', 3400)])
def test_manual_payment_reserves_seat_without_gateway(client, payment, balance):
    course = edition('disostruzione-pediatrica')
    token = _login_admin(client)
    with patch.object(site.mail, 'send') as send:
        client.post('/admin/iscrizione-corso/aggiungi', data={**BILLING_FORM, '_csrf_token': token,
            'corso_id': course.id, 'nome': 'Persona Test', 'telefono': '3330000000', 'email': 'test@example.invalid',
            'manual_payment': payment, 'partecipazione': 'Singolo 34 euro'})
        send.assert_called_once()
    item = site.IscrizioneCorso.query.one()
    assert item.stato == 'Confermato' and item.posti == 1
    assert item.extra_dict()['manual_payment'] == payment and item.extra_dict()['balance_cents'] == balance
    assert not site.NexiPaymentAttempt.query.count()


@pytest.mark.parametrize('kind,total', [('bls-d', 6500), ('baby-first-aid', 2000)])
def test_manual_group_course_requires_one_adult_per_record(client, kind, total):
    course = edition(kind)
    form = {**BILLING_FORM, **ACADEMY_FORM, '_csrf_token': _login_admin(client),
            'corso_id': course.id, 'nome': 'Persona Test', 'telefono': '3330000000',
            'email': 'test@example.invalid', 'manual_payment': 'Pagamento il giorno del corso',
            'partecipazione': 'Coppia 60 euro'}
    path = '/admin/iscrizione-corso/aggiungi'
    with patch.object(site.mail, 'send') as send:
        client.post(path, data={**form, 'posti': '3'})
        assert not site.IscrizioneCorso.query.count()
        send.assert_not_called()
        client.post(path, data={**form, '_csrf_token': _csrf_admin(client), 'posti': '1'})
        send.assert_called_once()
    item = site.IscrizioneCorso.query.one()
    assert item.posti == 1 and item.partecipazione == 'Iscrizione individuale'
    assert item.extra_dict()['balance_cents'] == total


def test_declared_allergy_uses_normal_confirmation_and_is_scoped_to_edition(client):
    course = edition('laboratorio-infanzia', weaning=True)
    path = '/iscrizione-corsi/laboratorio-infanzia'
    form = {**BILLING_FORM, 'nome': 'Persona Test', 'telefono': '3330000000', 'email': 'test@example.invalid',
            'codice_fiscale': 'TESTONLY00000000', 'partecipazione': 'Iscrizione individuale',
            'data_corso': course.id, 'consenso_privacy': 'on', 'condizioni_corso': 'on', 'conferma_finale': 'on',
            'age_months': '9', 'weaning_started': 'Sì', 'weaning_method': 'Altro', 'other_method': 'Descrizione',
            'known_allergies': 'Sì', 'allergy_foods': 'Alimento di prova', 'allergy_consent': 'on',
            'weaning_declaration': 'on'}
    client.get(path)
    with client.session_transaction() as session:
        form['_csrf_token'] = session['_csrf_token']
    with patch.object(site.mail, 'send'):
        assert client.post(path, data=form).status_code == 302
        item = site.IscrizioneCorso.query.one()
        assert item.extra_dict()['weaning']['foods'] == 'Alimento di prova'
        client.post(f'/admin/iscrizione-corso/{item.id}/Confermato', data={'_csrf_token': _login_admin(client)})
        assert item.stato == 'Confermato'
    assert 'Alimento di prova' not in ' '.join(mail.corpo for mail in site.EmailOperativa.query.all())


def callback_request(kind='laboratorio-infanzia'):
    item = site.IscrizioneCorso(corso_tipo=kind, corso_titolo='Interesse', nome='Persona Test',
        telefono='3330000000', email='prova@example.invalid', codice_fiscale='', tipo_richiesta='ricontatto', posti=0)
    site.db.session.add(item)
    site.db.session.commit()
    return item


def test_workshop_page_scopes_dates_and_interest(client):
    edition('laboratorio-infanzia')
    path = '/iscrizione-corsi/svezzamento'
    page = client.get(path)
    assert '<h1>Laboratorio di svezzamento</h1>' in page.text
    assert 'name="age_months"' not in page.text and 'value="svezzamento" selected' in page.text
    course = edition('laboratorio-infanzia', weaning=True)
    page = client.get(path)
    assert f'<option value="{course.id}" data-course-location' in page.text
    assert '<option value="1" data-course-location' not in page.text
    assert 'action="/iscrizione-corsi/svezzamento"' in page.text
    course.capienza_massima = 1
    registration(course)
    full_page = client.get(path)
    assert 'value="svezzamento" selected' in full_page.text
    assert 'name="age_months"' not in full_page.text


def test_manual_callback_history_and_link(client):
    item = callback_request()
    course = edition('laboratorio-infanzia', weaning=True)
    registration_record = registration(course)
    token = _login_admin(client)
    path = f'/admin/ricontatto/{item.id}'
    with patch.object(site.mail, 'send') as send:
        for action in ('Laboratorio di svezzamento', 'Conferma interesse per altra data', 'Tentativo senza risposta'):
            assert client.post(path, data={'action': action, '_csrf_token': token}).status_code == 302
        assert item.stato == 'Altra data'
        assert len(item.extra_dict()['callback_history']) == 3
        assert 'Ultimo tentativo' in client.get('/admin?iscrizioni=altra-data&tema=svezzamento').text
        assert client.post(path, data={'action':'Iscritto','registration_id':registration_record.id,
                                       '_csrf_token':token}).status_code == 302
        assert item.stato == 'Gestito' and item.extra_dict()['callback_history'][-1]['registration_id'] == registration_record.id
        assert item.posti == 0 and course.iscrizioni == [registration_record]
        send.assert_not_called()


def test_callback_creates_confirmed_seat_once(client):
    item = callback_request('disostruzione-pediatrica')
    course = edition('disostruzione-pediatrica')
    token = _login_admin(client)
    assert 'value="prova@example.invalid"' in client.get(f'/admin/pratica/IscrizioneCorso/{item.id}').text
    form = dict(BILLING_FORM, callback_id=item.id, corso_id=course.id, nome=item.nome, telefono=item.telefono,
                email=item.email, manual_payment='Pagamento il giorno del corso', _csrf_token=token)
    with patch.object(site.mail, 'send') as send:
        assert client.post('/admin/iscrizione-corso/aggiungi', data=form).status_code == 302
        assert course.iscrizioni[0].id == item.extra_dict()['callback_history'][-1]['registration_id']
        form['_csrf_token'] = _csrf_admin(client)
        assert client.post('/admin/iscrizione-corso/aggiungi', data=form).status_code >= 400
        assert len(course.iscrizioni) == send.call_count == 1


def test_callback_series_and_optional_change_email(client):
    item = callback_request('accompagnamento-nascita')
    token = _login_admin(client)
    series = site.PercorsoAccompagnamento(titolo='Prova', slug='prova', reminder_emails=[item.email])
    meeting = site.IncontroAccompagnamento(percorso=series, numero=1, data='2099-05-03', ora='10:00',
                                            end_time='11:00', tema='Libreria', luogo='Sede', professionista='')
    site.db.session.add(meeting)
    site.db.session.commit()
    form = dict(_csrf_token=token, data=meeting.data, ora='12:00', end_time='13:00', luogo='Sede aggiornata', tema='Libreria')
    with patch.object(site.mail, 'send') as send, patch.object(site, 'crea_o_aggiorna_evento_calendario_incontro'):
        client.post(f'/admin/ricontatto/{item.id}', data=dict(action='Iscritto', series_id=series.id, _csrf_token=token))
        assert item.stato == 'Gestito' and series.reminder_emails == [item.email]
        path = f'/admin/incontro-accompagnamento/{meeting.id}/modifica'
        client.post(path, data=dict(form, notify='no'))
        send.assert_not_called()
        client.post(path, data=dict(form, luogo='Farmacia', notify='yes'))
        send.assert_called_once()
        assert 'Farmacia' in send.call_args.args[0].body and '12:00–13:00' in send.call_args.args[0].body


def test_allergy_update_preserves_original_and_confirmation(client):
    course = edition('laboratorio-infanzia', weaning=True)
    item = registration(course)
    item.dati_extra = '{"weaning":{"allergies":"No","foods":"","accepted_at":"2026-11-27T09:00:00","declaration":"Test"}}'
    site.db.session.commit()
    token = _login_admin(client)
    client.post(f'/admin/iscrizione/{item.id}/allergie', data=dict(_csrf_token=token, allergies='Sì', foods='Alimento di prova'))
    assert item.extra_dict()['weaning']['allergies'] == 'No'
    assert item.stato == 'Confermato'
    assert 'Alimento di prova' in client.get(f'/admin/pratica/Corso/{course.id}').text


@pytest.mark.parametrize('smtp_failure', [False, True])
def test_open_day_confirmation_persists_after_public_request(client, monkeypatch, smtp_failure):
    monkeypatch.setitem(site.app.config, 'NEXI_ONLY', True)
    course = edition('accompagnamento-nascita', luogo='Studio prova', capienza_massima=2)
    course.data = '2028-04-18'
    site.db.session.commit()
    client.get('/iscrizione-corsi/accompagnamento-nascita')
    with client.session_transaction() as session:
        token = session['_csrf_token']
    with patch.object(site.mail, 'send', side_effect=RuntimeError('SMTP test') if smtp_failure else None):
        response = client.post('/iscrizione-corsi/accompagnamento-nascita', data={
            'nome': 'Persona Open Day Prova', 'codice_fiscale': 'VRDLSU90A41G482Y',
            'telefono': '3330000000', 'email': 'test@example.invalid',
            'data_nascita': '1990-01-01', 'luogo_nascita': 'Comune prova',
            'indirizzo': 'Via Prova 1', 'citta': 'Comune prova', 'provincia': 'PE', 'cap': '65015',
            'data_presunta_parto': '2028-08-01', 'settimana_gravidanza': '20',
            'partner_presente': 'Si', 'data_corso': str(course.id),
            'consenso_privacy': 'on', 'condizioni_corso': 'on',
            'consenso_dati_gravidanza': 'on', 'conferma_finale': 'on', '_csrf_token': token,
        })
    assert response.status_code == 302
    item = site.IscrizioneCorso.query.one()
    assert item.tipo_richiesta == 'open_day' and item.stato == 'Confermato'
    assert item.posti == 1 and item.persona_v2_id is not None
    assert item.codice_fiscale == ''
    assert 'indirizzo' not in item.extra_dict()
    record_id = item.id
    token = _login_admin(client)
    with patch.object(site.mail, 'send', side_effect=RuntimeError('SMTP test') if smtp_failure else None) as send:
        response = client.post(f'/admin/iscrizione-corso/{record_id}/Confermato',
                               data={'_csrf_token': token}, follow_redirects=True)
        assert response.status_code == 200
        site.db.session.expire_all()
        confirmed = site.db.session.get(site.IscrizioneCorso, record_id)
        assert confirmed.stato == 'Confermato'
        assert confirmed.persona_v2_id is not None
        assert send.call_count == 0
        client.post(f'/admin/iscrizione-corso/{record_id}/Confermato',
                    data={'_csrf_token': _csrf_admin(client)})
        assert send.call_count == 0


def open_day_form(client, course, **changes):
    client.get('/iscrizione-corsi/accompagnamento-nascita')
    with client.session_transaction() as session:
        token = session['_csrf_token']
    return dict(nome='Famiglia sintetica', telefono='3330000000', email='famiglia@example.invalid',
        data_presunta_parto='2099-08-01', partner_presente='Si', nome_partner='Accompagnatore prova',
        consenso_privacy='on', condizioni_corso='on', consenso_dati_gravidanza='on',
        data_corso=str(course.id), _csrf_token=token, **changes)


def test_open_day_minimal_fields_waitlist_and_manual_capacity(client):
    first = edition('accompagnamento-nascita', capienza_massima=1)
    other = edition('accompagnamento-nascita', capienza_massima=1)
    html = client.get('/iscrizione-corsi/accompagnamento-nascita').text
    for field in ('codice_fiscale', 'data_nascita', 'indirizzo', 'settimana_gravidanza', 'telefono_partner'):
        assert f'name="{field}"' not in html
    with patch.object(site.mail, 'send') as send:
        for course in (first, first, other):
            assert client.post('/iscrizione-corsi/accompagnamento-nascita', data=open_day_form(client, course)).status_code == 302
        assert send.call_count == 5  # three admin alerts and two family confirmations
    items = site.IscrizioneCorso.query.order_by(site.IscrizioneCorso.id).all()
    assert [(i.stato, i.posti) for i in items] == [('Confermato', 1), ('Lista attesa', 0), ('Confermato', 1)]
    assert items[1].corso_id == first.id
    assert len({i.persona_v2_id for i in items}) == 3  # shared contacts cannot merge identities
    token = _login_admin(client)
    with patch.object(site.mail, 'send') as send:
        assert client.post(f'/admin/iscrizione-corso/{items[1].id}/Confermato', data={
            '_csrf_token': token, 'confirm_capacity': '1'}).status_code == 409
        send.assert_not_called()
        items[0].stato = 'Annullato'
        site.db.session.commit()
        client.post(f'/admin/iscrizione-corso/{items[1].id}/Confermato', data={'_csrf_token': _csrf_admin(client)})
        assert items[1].stato == 'Confermato' and items[1].posti == 1
        send.assert_called_once()
        assert '/open-day/cancel/' in send.call_args.args[0].body


def test_open_day_cancellation_and_time_based_retryable_reminders(client):
    from datetime import datetime
    course = edition('accompagnamento-nascita', capienza_massima=2)
    with patch.object(site.mail, 'send'):
        client.post('/iscrizione-corsi/accompagnamento-nascita', data=open_day_form(client, course))
    item = site.IscrizioneCorso.query.one()
    url = f'/open-day/cancel/{item.token_lista_attesa}'
    start = datetime(2099, 5, 3, 10, tzinfo=site.FUSO_ORARIO)
    with patch.object(site.mail, 'send') as send:
        site.send_course_reminders(date(2099, 5, 1))
        site.send_open_day_reminders(start - timedelta(hours=24, seconds=1))
        send.assert_not_called()
    with patch.object(site.mail, 'send', side_effect=RuntimeError('synthetic SMTP failure')):
        site.send_open_day_reminders(start - timedelta(hours=24))
    assert site.CourseReminder.query.count() == 1
    assert site.AgendaDelivery.query.filter_by(action='reminder_open_day', state='review').count() == 1
    with patch.object(site.mail, 'send') as send:
        site.send_open_day_reminders(start - timedelta(hours=24))
        send.assert_not_called()
        verify_and_retry(site, client)
        site.send_open_day_reminders(start - timedelta(hours=23))
        send.assert_called_once()
        assert url in send.call_args.args[0].body
        assert '380' in send.call_args.args[0].body
    response = client.get(url)
    assert response.status_code == 200 and 'noindex' in response.headers['X-Robots-Tag']
    assert item.stato == 'Confermato'
    assert client.post(url).status_code == 400
    with client.session_transaction() as session:
        csrf = session['_csrf_token']
    for _ in range(2):
        assert client.post(url, data={'_csrf_token': csrf}).status_code == 200
    assert item.stato == 'Annullato' and item.posti == 0
    with patch.object(site.mail, 'send') as send:
        site.send_open_day_reminders(start - timedelta(hours=22))
        send.assert_not_called()


@pytest.mark.parametrize('missing', ['consenso_dati_gravidanza', 'consenso_privacy', 'condizioni_corso', 'partner_presente', 'data_presunta_parto'])
def test_open_day_required_fields_server_side(client, missing):
    course = edition('accompagnamento-nascita', capienza_massima=2)
    form = open_day_form(client, course)
    form.pop(missing)
    with patch.object(site.mail, 'send') as send:
        assert client.post('/iscrizione-corsi/accompagnamento-nascita', data=form).status_code == 200
        send.assert_not_called()
    assert not site.IscrizioneCorso.query.count()


@pytest.mark.parametrize('count', ['0', '2', '-1', 'invalid', '999'])
@pytest.mark.parametrize('status', ['Confermato', 'Lista attesa', 'Annullato'])
def test_manual_open_day_normalizes_family_counts(client, count, status):
    course = edition('accompagnamento-nascita', capienza_massima=1)
    with patch.object(site.mail, 'send'):
        response = client.post('/admin/iscrizione-corso/aggiungi', data={
            '_csrf_token': _login_admin(client), 'corso_id': course.id,
            'nome': 'Famiglia sintetica', 'telefono': '3330000000', 'email': 'test@example.invalid',
            'tipo_richiesta': 'open_day', 'stato': status, 'posti': count,
            'partecipazione': 'Coppia 60 euro'})
    assert response.status_code == 302
    item = site.IscrizioneCorso.query.one()
    assert item.posti_richiesti == 1
    assert item.posti == (1 if status == 'Confermato' else 0)
    assert item.partecipazione == 'Un posto famiglia'


def test_manual_open_day_last_seat_cannot_be_overridden(client):
    course = edition('accompagnamento-nascita', capienza_massima=1)
    token = _login_admin(client)
    form = {'_csrf_token': token, 'corso_id': course.id,
        'nome': 'Famiglia sintetica', 'telefono': '3330000000', 'email': 'test@example.invalid',
        'tipo_richiesta': 'open_day', 'stato': 'Confermato', 'posti': '0', 'confirm_capacity': '1'}
    with patch.object(site.mail, 'send') as send:
        assert client.post('/admin/iscrizione-corso/aggiungi', data=form).status_code == 302
        assert site._posti_attivi_corso(course.id) == 1
        assert client.post('/admin/iscrizione-corso/aggiungi', data=dict(form, _csrf_token=_csrf_admin(client))).status_code == 409
        assert site.IscrizioneCorso.query.count() == 1
        send.assert_called_once()


def test_birth_outcome_waiting_retry_and_association(client):
    course = edition('accompagnamento-nascita')
    person = registration(course)
    person.tipo_richiesta = 'open_day'
    site.db.session.commit()
    endpoint = f'/admin/open-day/{person.id}/esito'
    token = _login_admin(client)
    form = dict(attendance='assente', outcome='iscritta', _csrf_token=token)
    with patch.object(site.mail, 'send', side_effect=RuntimeError('SMTP sintetico')):
        assert client.post(endpoint, data=form).status_code == 302
    state = person.extra_dict()['birth_enrollment']
    assert state['attendance'] == 'assente' and state['status'] == 'waiting_calendar'
    assert state['enrollment_email'] == 'pending'
    with patch.object(site.mail, 'send') as send:
        for _ in range(2):
            form['_csrf_token'] = _csrf_admin(client)
            client.post(endpoint, data=form)
        send.assert_not_called()
        verify_and_retry(site, client)
        assert send.call_count == 1
    series = site.PercorsoAccompagnamento(titolo='Serie sintetica', slug='serie-sintetica', reminder_emails=[])
    site.db.session.add(series)
    site.db.session.flush()
    site.db.session.add(site.IncontroAccompagnamento(percorso=series, numero=1, data='2099-05-04',
        ora='10:00', professionista='Infermiera', tema='Tema', luogo='Libreria'))
    site.db.session.commit()
    form.update(series_id=series.id, delivery='calendar')
    with patch.object(site.mail, 'send') as send:
        for _ in range(2):
            form['_csrf_token'] = _csrf_admin(client)
            assert client.post(endpoint, data=form).status_code == 302
        assert send.call_count == 1
        assert 'Libreria' in send.call_args.args[0].body
    assert series.reminder_emails == [person.email]
    assert person.extra_dict()['birth_enrollment']['status'] == 'associated'
    assert not person.extra_dict().get('offer_quote')
    series.stato = 'Annullato'
    site.db.session.commit()
    form['_csrf_token'] = _csrf_admin(client)
    assert client.post(endpoint, data=form).status_code == 409
    series.stato = 'Aperto'
    series.incontri[0].archiviato_il = site.utc_now()
    site.db.session.commit()
    form['_csrf_token'] = _csrf_admin(client)
    assert client.post(endpoint, data=form).status_code == 409


def test_birth_associate_only_preserves_independent_attendance(client):
    course = edition('accompagnamento-nascita')
    person = registration(course)
    person.tipo_richiesta = 'open_day'
    series = site.PercorsoAccompagnamento(titolo='Serie', slug='serie-only', reminder_emails=[])
    site.db.session.add(series)
    site.db.session.flush()
    for number in range(1, 11):
        site.db.session.add(site.IncontroAccompagnamento(percorso=series, numero=number,
            data=f'2099-05-{number:02}', ora='10:00', professionista='Infermiera', tema='Tema'))
    site.db.session.commit()
    form = dict(attendance='presente', outcome='iscritta', series_id=series.id, delivery='associate',
                _csrf_token=_login_admin(client))
    with patch.object(site.mail, 'send') as send:
        assert client.post(f'/admin/open-day/{person.id}/esito', data=form).status_code == 302
        send.assert_not_called()
        for number in range(1, 11):
            site.send_course_reminders(date(2099, 5, number) - timedelta(days=2))
        assert send.call_count == 10
    state = person.extra_dict()['birth_enrollment']
    assert state['attendance'] == 'presente' and state['status'] == 'associated'
    assert site.IscrizioneCorso.query.count() == 1
    assert client.get('/admin?course_section=birth-series').status_code == 200
    assert client.get('/admin?course_section=open-days').status_code == 200


@pytest.mark.parametrize('invalidate', ['Annullato', 'Concluso', 'meetings_archived'])
def test_calendar_retry_revalidates_persisted_series_without_posted_id(client, invalidate):
    course = edition('accompagnamento-nascita')
    person = registration(course)
    person.tipo_richiesta = 'open_day'
    series = site.PercorsoAccompagnamento(titolo='Serie', slug='retry-invalid', reminder_emails=[])
    site.db.session.add(series)
    site.db.session.flush()
    meeting = site.IncontroAccompagnamento(percorso=series, numero=1, data='2099-05-04',
        ora='10:00', professionista='Infermiera', tema='Tema')
    site.db.session.add(meeting)
    site.db.session.commit()
    endpoint = f'/admin/open-day/{person.id}/esito'
    form = dict(outcome='iscritta', series_id=series.id, delivery='calendar', _csrf_token=_login_admin(client))
    with patch.object(site.mail, 'send', side_effect=RuntimeError('SMTP sintetico')):
        client.post(endpoint, data=form)
    if invalidate == 'meetings_archived':
        meeting.archiviato_il = site.utc_now()
    else:
        series.stato = invalidate
    site.db.session.commit()
    form.update(series_id='', _csrf_token=_csrf_admin(client))
    with patch.object(site.mail, 'send') as send:
        assert client.post(endpoint, data=form).status_code == 302
        send.assert_not_called()
    state = person.extra_dict()['birth_enrollment']
    assert state['calendar_email'] == 'pending' and state['status'] == 'associated'
    assert state['series_id'] == series.id


def test_recipient_edit_rejects_stale_snapshot_and_permits_deliberate_removal(client):
    course = edition('accompagnamento-nascita')
    person = registration(course)
    person.tipo_richiesta = 'open_day'
    series = site.PercorsoAccompagnamento(titolo='Serie', slug='recipients-edit', reminder_emails=[])
    site.db.session.add(series)
    site.db.session.flush()
    site.db.session.add(site.IncontroAccompagnamento(percorso=series, numero=1, data='2099-05-04',
        ora='10:00', professionista='Infermiera', tema='Tema'))
    site.db.session.commit()
    endpoint = f'/admin/open-day/{person.id}/esito'
    client.post(endpoint, data=dict(outcome='iscritta', series_id=series.id, delivery='associate',
                                  _csrf_token=_login_admin(client)))
    edit = f'/admin/percorso-accompagnamento/{series.id}/destinatari'
    assert client.post(edit, data=dict(recipients_snapshot='[]', reminder_emails='',
                                      _csrf_token=_csrf_admin(client))).status_code == 409
    assert series.reminder_emails == [person.email]
    assert client.post(edit, data=dict(recipients_snapshot=site.json.dumps(series.reminder_emails),
        reminder_emails='', _csrf_token=_csrf_admin(client))).status_code == 302
    assert series.reminder_emails == []
    state = person.extra_dict()['birth_enrollment']
    assert state['status'] == 'associated'
    response = client.get('/admin?course_section=open-days')
    assert 'Destinatario rimosso manualmente'.encode() in response.data
    with patch.object(site.mail, 'send') as send:
        site.send_course_reminders(date(2099, 5, 2))
        send.assert_not_called()
