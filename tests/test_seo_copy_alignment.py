"""Approved copy and checkout consistency after the local SEO audit."""
import course_catalog as catalog
import app as site
from tests.billing_samples import BILLING_FORM
from tests.test_nexi_checkout import client, gateway, csrf, attempt


def test_sleep_copy_matches_paypal_scope_without_internal_installments(client):
    page = client.get('/consulenze-online').text
    assert 'per fasi concordate' not in page
    assert 'PayPal' in page and 'approvazione di PayPal' in page
    terms = client.get('/condizioni-consulenza-sonno').text
    assert site.SLEEP_TERMS_UPDATED_LABEL in terms and 'PayPal' in terms
    assert 'PayPal, bonifico e pagamenti rateizzati non sono proposti' not in terms
    assert 'Consulenza mirata' in terms and 'solo Nexi' in terms


def test_weaning_two_adults_quote_and_versioned_terms():
    assert catalog.catalog_quote('svezzamento', 1)['due_cents'] == 1200
    quote = catalog.catalog_quote('svezzamento', 2)
    assert (quote['total_cents'], quote['due_cents'], quote['balance_cents']) == (3500, 1700, 1800)
    terms = catalog.terms_document('svezzamento')
    assert terms['version'] == catalog.RECOVERY_VERSION
    assert '17 €' in str(terms['sections'])
    assert catalog.uses_catalog_fees({'condizioni_corso_versione': '2026-11-28'})
    assert catalog.uses_catalog_fees({'condizioni_corso_versione': '2026-12-12'})
    assert catalog.uses_catalog_fees({'condizioni_corso_versione': terms['version']})


def test_weaning_public_checkout_charges_updated_deposit(client, gateway):
    course = site.Corso(tipo='laboratorio-infanzia', weaning=True, titolo='Laboratorio sintetico',
        data='2028-05-12', ora='10:00', stato='Aperto', capienza_massima=8)
    site.db.session.add(course)
    site.db.session.commit()
    path = '/iscrizione-corsi/svezzamento'
    form = dict(BILLING_FORM, _csrf_token=csrf(client,path), nome='Persona Sintetica',
        telefono='3330000000', email='test@example.invalid', codice_fiscale='SYNTHETIC0000',
        data_corso=str(course.id), partecipazione='Iscrizione individuale', weaning_adults='2',
        age_months='9', weaning_started='No', known_allergies='No', allergy_consent='on',
        weaning_declaration='on', condizioni_corso='on', consenso_privacy='on')
    assert client.post(path,data=form).status_code == 303
    assert attempt().amount_cents == 1700
    registration = site.db.session.get(site.IscrizioneCorso, attempt().registration_id)
    assert registration.extra_dict()['offer_quote']['balance_cents'] == 1800


def test_domiciliary_care_faq_points_to_manual_contact(client):
    page = client.get('/faq').text
    assert 'Per gli interventi a domicilio contatta lo studio' in page
    assert 'zona e fattibilità' in page


def test_previous_sleep_terms_remain_in_regenerated_pdf(monkeypatch):
    from types import SimpleNamespace
    capture = {}
    def capture_pdf(title, lines, **_kwargs):
        capture['text'] = '\n'.join(lines)
        return b'pdf'
    monkeypatch.setattr(site, '_crea_pdf_testuale', capture_pdf)
    monkeypatch.setattr(site, 'purchase_record', lambda _call: None)
    call = SimpleNamespace(condizioni_versione='2026-11-19', formula_scelta='mirata',
        prezzo_centesimi=7500, metodo_pagamento='nexi', avvio_anticipato=False,
        condizioni_accettate_il=None)
    site.crea_pdf_condizioni_sonno(call)
    assert 'Versione: 2026-11-19' in capture['text']
    assert 'PayPal, bonifico e pagamenti rateizzati non sono proposti' in capture['text']


def test_historical_payment_terms_survive_section_reordering_without_changing_current_terms(monkeypatch):
    import sleep_terms
    original = sleep_terms.sections_for_version('2026-11-19')
    sections = list(reversed(sleep_terms.SLEEP_TERMS_SECTIONS))
    monkeypatch.setattr(sleep_terms, 'SLEEP_TERMS_SECTIONS', sections)

    historical = sleep_terms.sections_for_version('2026-11-19')
    payment = next(section for section in historical if section['title'].startswith('3.'))
    assert 'PayPal, bonifico e pagamenti rateizzati non sono proposti' in payment['paragraphs_after'][1]
    assert historical == original
    assert sleep_terms.SLEEP_TERMS_SECTIONS == sections


def test_course_pages_and_terms_match_current_capacity_and_money(client):
    expected = [
        ('disostruzione-pediatrica', 'disostruzione', ['34 €', '17 €', '60 €', '30 €', '19 o 20', 'salda 19 €', 'salda 15 €']),
        ('blsd', 'blsd', ['65 €', '30 €', '35 €', 'sei partecipanti']),
        ('svezzamento', 'svezzamento', ['25 €', '12 €', '35 €', '17 €', '40 €', '20 €', '50 €', 'otto bambini']),
        ('baby-first-aid', 'baby-first-aid', ['20 €', '10 €', 'venti adulti', 'venerdì alle 18:00', '48 ore']),
        ('incontro-sonno', 'incontro-sonno', ['20 €', '10 €', '35 €', '15 €', 'sei prenotazioni', 'mercoledì alle 18:00']),
    ]
    for course, terms, fragments in expected:
        page = client.get('/iscrizione-corsi/' + course)
        conditions = client.get('/condizioni-' + terms)
        assert page.status_code == conditions.status_code == 200
        for fragment in fragments:
            assert fragment in conditions.text, (course, fragment)
            if fragment[0].isdigit() and fragment.endswith(' €'):
                assert fragment in page.text, (course, fragment)
        key = 'bls-d' if course == 'blsd' else course
        price_text = catalog.WEANING_PRICE_TEXT if course == 'svezzamento' else catalog.PRICES[key]
        assert price_text in page.text
        assert 'id="richiesta-ricontatto"' in page.text
        assert f'href="/condizioni-{terms}"' in page.text
        assert catalog.CAPACITY_TEXT[key] not in page.text
        if course == 'svezzamento':
            assert 'Massimo otto bambini' not in page.text
        if course != 'baby-first-aid':
            assert 'primo invio riuscito' in conditions.text
            assert 'seconda disdetta' in conditions.text
            assert 'sette giorni' in conditions.text
        else:
            assert 'sette giorni' not in conditions.text
            assert 'rimborsa 10 €' in conditions.text


def test_course_waitlist_describes_manual_contact_without_deadline(client):
    page = client.get('/iscrizione-corsi/conferma?lista_attesa=1')
    assert page.status_code == 200
    assert 'Selene ti contatterà personalmente' in page.text
    assert '24 ore per accettare' not in page.text
    assert 'riceverai un invito' not in page.text


def test_catalog_describes_group_blsd_and_when_to_pay_for_a_course(client):
    page = client.get('/corsi').text
    assert 'Prenotazione per una o più persone' in page
    assert 'l’acconto da versare online e quanto resta da pagare il giorno del corso' in page
    assert 'ricevi la conferma via email dopo il versamento dell’acconto' in page
    assert 'Per l’open day gratuito la conferma è immediata se c’è posto' in page


def test_manual_confirmation_shows_recorded_balance(client, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    sender = Mock(return_value=True)
    monkeypatch.setattr(site, '_invia_email_partecipante_corso', sender)
    item = SimpleNamespace(tipo_richiesta='iscrizione_effettiva', percorso_accompagnamento=None,
        corso=None, data_corso='Edizione sintetica', corso_tipo='baby-first-aid',
        corso_titolo='Baby First Aid', nome='Persona sintetica', partecipazione='Iscrizione individuale',
        extra_dict=lambda: {'offer_quote': {'total_cents': 2000, 'balance_cents': 1000}, 'balance_cents': 0})
    assert site.invia_email_conferma_iscrizione_corso(item) is True
    body = sender.call_args.args[2]
    assert 'Quota della prenotazione:' in body and '20' in body
    assert 'Saldo residuo: 0' in body
    assert 'Pagamento verificato' not in body
