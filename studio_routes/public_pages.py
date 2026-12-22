"""Public information pages, with explicit content dependencies."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

from flask import Flask, current_app, redirect, render_template, url_for

import course_catalog as catalog
from course_terms import COURSE_TERMS_SECTIONS, COURSE_TERMS_UPDATED_LABEL, COURSE_TERMS_VERSION
from public_showcase import showcase_enabled
from sleep_terms import SLEEP_TERMS_SECTIONS, SLEEP_TERMS_UPDATED_LABEL, SLEEP_TERMS_VERSION
from studio_models import Corso
from .registration import register_read_routes


@dataclass(frozen=True)
class PublicPageData:
    today: Callable[[], date]
    faq_items: Sequence[dict]
    service_categories: Sequence[dict]
    bookable_services: Sequence[str]
    map_embed_src: str
    map_link: str


def _page_data() -> PublicPageData:
    return current_app.extensions['studio_public_pages']


def da_dove_parto():
    """Orientamento non clinico verso i flussi pubblici già approvati."""
    return render_template('da_dove_parto.html')


def homepage():
    if showcase_enabled():
        return render_template('homepage.html', corsi=[])
    oggi = _page_data().today().isoformat()
    corsi = Corso.query.filter(
        Corso.data >= oggi,
        Corso.stato == 'Aperto',
    ).order_by(Corso.data, Corso.ora).all()
    return render_template('homepage.html', corsi=corsi)


def chi_siamo():
    return render_template('chi_siamo.html')


def faq():
    if showcase_enabled():
        shared_topics = {'durata-corsi', 'disostruzione-pediatrica-tagli-sicuri',
                         'consulenze-online-presenza', 'dove-si-trova-studio'}
        items = [
            {'id': 'interesse-online', 'question': 'Posso prenotare dal sito?',
             'answer': 'Per ora puoi chiedere informazioni o farti avvisare sulle prossime date. Con i moduli del sito non prenoti appuntamenti, non ti iscrivi ai corsi e non riservi posti.',
             'link_href': url_for('iscrizione_corsi'), 'link_text': 'Scopri i corsi'},
            {'id': 'ricontatto', 'question': 'Cosa succede dopo l’invio?',
             'answer': 'Ti ricontatteremo per rispondere alle tue domande. Se hai chiesto un avviso per un corso, ti faremo sapere quando ci sarà una nuova data. Il modulo non richiede pagamenti.'},
            {'id': 'informazioni-prestazioni', 'question': 'Come chiedo informazioni sulle prestazioni?',
             'answer': 'Consulta le prestazioni e lascia i tuoi recapiti nel modulo dedicato. Non inviare referti o informazioni sanitarie nel modulo.',
             'link_href': url_for('prestazioni', _anchor='interesse'), 'link_text': 'Chiedi informazioni'},
            *(item for item in _page_data().faq_items if item['id'] in shared_topics),
        ]
        return render_template('faq.html', faq_items=items)
    items = [dict(item, answer=item['answer'].replace('serie di 9 incontri', 'serie di 9+1 incontri') + ' Uno dei nove incontri è con Libreria Origami. Il decimo appuntamento si svolge presso Farmacia Russo.')
             if item['id'] == 'durata-corsi' else item for item in _page_data().faq_items]
    return render_template('faq.html', faq_items=items)


def prestazioni():
    data = _page_data()
    return render_template(
        'prestazioni_infermieristiche.html',
        prestazioni_categorie=data.service_categories,
        prestazioni_totale=len(data.bookable_services),
        studio_map_embed_src=data.map_embed_src,
        studio_map_link=data.map_link,
    )


def prima_della_nascita():
    return render_template('prima_della_nascita.html')


def prima_della_nascita_legacy():
    return redirect(url_for('prima_della_nascita'), code=301)


def consulenze_online():
    return render_template('consulenze_online.html')


def privacy():
    return render_template('privacy.html')


def condizioni_iscrizione_corsi():
    return render_template(
        'condizioni_iscrizione_corsi.html', terms_sections=COURSE_TERMS_SECTIONS,
        terms_version=COURSE_TERMS_VERSION if showcase_enabled() else catalog.VERSION,
        terms_updated_label=COURSE_TERMS_UPDATED_LABEL if showcase_enabled() else catalog.UPDATED_LABEL,
    )


def condizioni_consulenza_sonno():
    return render_template(
        'condizioni_consulenza_sonno.html',
        terms_sections=SLEEP_TERMS_SECTIONS,
        terms_version=SLEEP_TERMS_VERSION,
        terms_updated_label=SLEEP_TERMS_UPDATED_LABEL,
    )


def register_public_pages(app: Flask, data: PublicPageData) -> None:
    register_read_routes(app, 'public_pages', __name__, {
        'da_dove_parto': da_dove_parto,
        'homepage': homepage,
        'chi_siamo': chi_siamo,
        'faq': faq,
        'prestazioni': prestazioni,
        'prima_della_nascita': prima_della_nascita,
        'prima_della_nascita_legacy': prima_della_nascita_legacy,
        'consulenze_online': consulenze_online,
        'privacy': privacy,
        'condizioni_iscrizione_corsi': condizioni_iscrizione_corsi,
        'condizioni_consulenza_sonno': condizioni_consulenza_sonno,
    })
    app.extensions['studio_public_pages'] = data
