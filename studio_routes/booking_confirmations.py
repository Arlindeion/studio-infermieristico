"""Read-only confirmation pages; booking mutations stay in existing handlers."""

from flask import Flask, render_template, request, session

from studio_models import CallSonno, db
from .registration import register_read_routes


def richiesta_azienda_conferma():
    return render_template('conferma_richiesta_azienda.html')


def course_interest_confirmation():
    return render_template('conferma_interesse_corsi.html')


def conferma_iscrizione_corso():
    return render_template(
        'conferma_iscrizione_corso.html',
        lista_attesa=request.args.get('lista_attesa') == '1',
    )


def conferma_iscrizione_accompagnamento():
    return render_template('conferma_iscrizione_accompagnamento.html')


def conferma_call_sonno():
    call_id = session.get('ultima_call_sonno')
    call = db.session.get(CallSonno, call_id) if call_id else None
    return render_template('conferma_call_sonno.html', call=call)


def conferma():
    return render_template('conferma.html')


def register_booking_confirmations(app: Flask) -> None:
    register_read_routes(app, 'booking_confirmations', __name__, {
        'richiesta_azienda_conferma': richiesta_azienda_conferma,
        'course_interest_confirmation': course_interest_confirmation,
        'conferma_iscrizione_corso': conferma_iscrizione_corso,
        'conferma_iscrizione_accompagnamento': conferma_iscrizione_accompagnamento,
        'conferma_call_sonno': conferma_call_sonno,
        'conferma': conferma,
    })
