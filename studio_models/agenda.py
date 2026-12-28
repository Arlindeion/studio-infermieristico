"""ORM models: agenda."""

import json

from .base import DURATA_SLOT_MINUTI, db, utc_now


class Appuntamento(db.Model):
    billing_details = db.Column(db.JSON(none_as_null=True), nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    servizio = db.Column(db.String(100), nullable=False)
    modalita = db.Column(db.String(20), nullable=False, default='studio')
    data = db.Column(db.String(20), nullable=False)
    ora = db.Column(db.String(10), nullable=False)
    duration_minutes = db.Column(
        db.Integer,
        default=DURATA_SLOT_MINUTI,
        nullable=False,
    )
    note = db.Column(db.Text, nullable=True)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    stato = db.Column(db.String(20), default='In attesa')
    creato_il = db.Column(db.DateTime, default=utc_now)
    # ID dell'evento creato su Google Calendar quando l'appuntamento viene
    # confermato (None se non ancora confermato, o se la scrittura su
    # Google Calendar non è configurata/è fallita).
    google_event_id = db.Column(db.String(255), nullable=True)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    difformita_calendario = db.Column(db.Text, nullable=True)
    creato_da_admin = db.Column(db.Boolean, default=False, nullable=False)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    persona_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_appuntamento_persona_v2', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    persona_v2 = db.relationship('Persona', foreign_keys=[persona_id])


class CallSonno(db.Model):
    billing_details = db.Column(db.JSON(none_as_null=True), nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    eta_bambino_mesi = db.Column(db.Integer, nullable=False)
    difficolta_principale = db.Column(db.String(120), nullable=False)
    difficolta_altro = db.Column(db.String(300), nullable=True)
    ruolo_richiedente = db.Column(db.String(60), nullable=True)
    durata_difficolta = db.Column(db.String(60), nullable=True)
    obiettivo_call = db.Column(db.String(300), nullable=True)
    presa_visione_offerta = db.Column(db.Boolean, default=False, nullable=False)
    conferma_ambito = db.Column(db.Boolean, default=False, nullable=False)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    data = db.Column(db.String(20), nullable=False, index=True)
    ora = db.Column(db.String(10), nullable=False)
    stato = db.Column(db.String(20), default='In attesa', nullable=False, index=True)
    google_event_id = db.Column(db.String(255), nullable=True)
    google_meet_url = db.Column(db.String(500), nullable=True)
    google_meet_request_id = db.Column(db.String(100), nullable=True)
    formula_scelta = db.Column(db.String(30), nullable=True)
    proposta_tipo = db.Column(db.String(20), nullable=True)
    proposta_token = db.Column(db.String(96), unique=True, nullable=True, index=True)
    proposta_scade_il = db.Column(db.DateTime, nullable=True)
    proposta_inviata_il = db.Column(db.DateTime, nullable=True)
    proposta_revocata_il = db.Column(db.DateTime, nullable=True)
    prezzo_centesimi = db.Column(db.Integer, nullable=True)
    metodo_pagamento = db.Column(db.String(20), nullable=True)
    stato_pagamento = db.Column(db.String(30), default='Non avviato', nullable=False, index=True)
    riferimento_pagamento = db.Column(db.String(120), nullable=True)
    pagamento_confermato_il = db.Column(db.DateTime, nullable=True)
    condizioni_versione = db.Column(db.String(20), nullable=True)
    condizioni_accettate_il = db.Column(db.DateTime, nullable=True)
    avvio_anticipato = db.Column(db.Boolean, default=False, nullable=False)
    avvio_anticipato_accettato_il = db.Column(db.DateTime, nullable=True)
    fase_percorso = db.Column(db.String(30), default='non_avviato', nullable=False)
    supporto_whatsapp_attivato_il = db.Column(db.DateTime, nullable=True)
    token_questionario = db.Column(db.String(96), unique=True, nullable=True, index=True)
    questionario_inviato_il = db.Column(db.DateTime, nullable=True)
    promemoria_email_24h_il = db.Column(db.DateTime, nullable=True)
    promemoria_email_2h_il = db.Column(db.DateTime, nullable=True)
    utm_source = db.Column(db.String(100), nullable=True)
    utm_medium = db.Column(db.String(100), nullable=True)
    utm_campaign = db.Column(db.String(100), nullable=True)
    utm_content = db.Column(db.String(100), nullable=True)
    fonte_dichiarata = db.Column(db.String(80), nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    aggiornato_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    difformita_calendario = db.Column(db.Text, nullable=True)
    archiviata_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    persona_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_call_sonno_persona_v2', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    persona_v2 = db.relationship('Persona', foreign_keys=[persona_id])


class QuestionarioSonno(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    call_sonno_id = db.Column(db.Integer, db.ForeignKey('call_sonno.id'), unique=True, nullable=False)
    risposte = db.Column(db.Text, nullable=False)
    sleep_program_child_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program_child.id', ondelete='SET NULL'),
        nullable=True, index=True,
    )
    delete_after = db.Column(db.Date, nullable=True, index=True)
    sleep_program_child = db.relationship('SleepProgramChild', foreign_keys=[sleep_program_child_id])
    compilato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    call_sonno = db.relationship(
        'CallSonno',
        backref=db.backref('questionario', uselist=False, cascade='all, delete-orphan'),
    )

    def risposte_dict(self):
        try:
            return json.loads(self.risposte)
        except (TypeError, json.JSONDecodeError):
            return {}


class PropostaSlot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(96), unique=True, nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    data_proposta = db.Column(db.String(20), nullable=False)
    ora_proposta = db.Column(db.String(10), nullable=False)
    durata_minuti = db.Column(db.Integer, nullable=False, default=30)
    stato = db.Column(db.String(20), nullable=False, default='Inviata', index=True)
    scade_il = db.Column(db.DateTime, nullable=False, index=True)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    accettata_il = db.Column(db.DateTime, nullable=True)


class BloccoAgenda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(160), nullable=False)
    data = db.Column(db.String(20), nullable=False, index=True)
    ora = db.Column(db.String(10), nullable=False)
    durata_minuti = db.Column(db.Integer, nullable=False, default=30)
    note = db.Column(db.Text, nullable=True)
    google_event_id = db.Column(db.String(255), nullable=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)
