"""Read direct and legacy practice links without importing the web application."""

from .agenda import Appuntamento, CallSonno
from .base import db
from .courses import IscrizioneCorso
from .patients import CollegamentoPersona


def patient_practices(persona):
    """Return v2 links plus the read-only legacy history mapped by PAZ-A2."""
    records = []
    seen = set()

    def add_record(record_type, record):
        key = (record_type, record.id)
        if key not in seen:
            seen.add(key)
            records.append((record_type, record))

    for record_type, items in (
        ('Appuntamento', Appuntamento.query.filter_by(persona_id=persona.id).all()),
        ('CallSonno', CallSonno.query.filter_by(persona_id=persona.id).all()),
        ('IscrizioneCorso', IscrizioneCorso.query.filter_by(persona_v2_id=persona.id).all()),
    ):
        for record in items:
            add_record(record_type, record)

    if persona.legacy_persona_corso_id:
        for record in IscrizioneCorso.query.filter_by(
            persona_id=persona.legacy_persona_corso_id,
        ).all():
            add_record('IscrizioneCorso', record)
        for link in CollegamentoPersona.query.filter_by(
            persona_id=persona.legacy_persona_corso_id,
        ).all():
            if link.entita_tipo not in {'Appuntamento', 'CallSonno'}:
                continue
            model = Appuntamento if link.entita_tipo == 'Appuntamento' else CallSonno
            record = db.session.get(model, link.entita_id)
            if record is not None:
                add_record(link.entita_tipo, record)
    return records
