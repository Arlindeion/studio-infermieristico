"""ORM models: courses."""

import json
from datetime import datetime
from sqlalchemy import false as sql_false

from .base import DURATA_CORSO_DEFAULT_ORE, db, utc_now


class Corso(db.Model):
    questionnaire_deadline = db.Column(db.DateTime, nullable=True)
    academy_type = db.Column(db.String(100))
    weaning = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    payment_price_cents = db.Column(db.Integer, nullable=True)
    payment_due_percent = db.Column(db.Integer, nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(200), nullable=False)
    tipo = db.Column(db.String(100), nullable=True)
    descrizione = db.Column(db.Text, nullable=True)
    data = db.Column(db.String(20), nullable=False)
    ora = db.Column(db.String(10), nullable=True)
    luogo = db.Column(db.String(200), nullable=True)
    durata_ore = db.Column(db.Float, default=DURATA_CORSO_DEFAULT_ORE, nullable=False)
    capienza_massima = db.Column(db.Integer, nullable=True)
    stato = db.Column(db.String(20), default='Aperto', nullable=False)
    creato_il = db.Column(db.DateTime, default=utc_now)
    google_event_id = db.Column(db.String(255), nullable=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)


class PercorsoAccompagnamento(db.Model):
    reminder_emails = db.Column(db.JSON(none_as_null=True))
    payment_price_cents = db.Column(db.Integer, nullable=True)
    payment_due_percent = db.Column(db.Integer, nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False)
    descrizione = db.Column(db.Text, nullable=True)
    capienza_coppie = db.Column(db.Integer, nullable=True)
    luogo = db.Column(db.String(200), nullable=True)
    contatti = db.Column(db.String(200), default='3806317175', nullable=True)
    stato = db.Column(db.String(20), default='Aperto', nullable=False)
    creato_il = db.Column(db.DateTime, default=utc_now)


class IncontroAccompagnamento(db.Model):
    end_time = db.Column(db.String(5))

    @property
    def duration_minutes(self):
        if not self.end_time or not self.ora:
            return 120
        return int((datetime.strptime(self.end_time, '%H:%M') - datetime.strptime(self.ora, '%H:%M')).total_seconds() / 60)

    id = db.Column(db.Integer, primary_key=True)
    percorso_id = db.Column(db.Integer, db.ForeignKey('percorso_accompagnamento.id'), nullable=False)
    numero = db.Column(db.Integer, nullable=False)
    data = db.Column(db.String(20), nullable=False)
    ora = db.Column(db.String(10), nullable=True)
    professionista = db.Column(db.String(100), nullable=False)
    tema = db.Column(db.String(200), nullable=False)
    luogo = db.Column(db.String(200), nullable=True)
    note = db.Column(db.Text, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now)
    google_event_id = db.Column(db.String(255), nullable=True)
    sincronizzazione = db.Column(db.String(30), default='da_sincronizzare', nullable=False, index=True)
    archiviato_il = db.Column(db.DateTime, nullable=True, index=True)
    percorso = db.relationship('PercorsoAccompagnamento', backref=db.backref('incontri', lazy=True, cascade='all, delete-orphan'))


class IscrizioneCorso(db.Model):
    academy_photo = db.deferred(db.Column(db.LargeBinary))
    billing_details = db.Column(db.JSON(none_as_null=True), nullable=True)
    id = db.Column(db.Integer, primary_key=True)
    corso_id = db.Column(db.Integer, db.ForeignKey('corso.id'), nullable=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona_corso.id'), nullable=True)
    persona_v2_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_iscrizione_corso_persona_v2', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    percorso_accompagnamento_id = db.Column(db.Integer, db.ForeignKey('percorso_accompagnamento.id'), nullable=True)
    corso_tipo = db.Column(db.String(80), nullable=False)
    corso_titolo = db.Column(db.String(200), nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=True)
    codice_fiscale = db.Column(db.String(32), nullable=False)
    data_corso = db.Column(db.String(255), nullable=True)
    partecipazione = db.Column(db.String(100), nullable=True)
    note = db.Column(db.Text, nullable=True)
    dati_extra = db.Column(db.Text, nullable=True)
    tipo_richiesta = db.Column(db.String(40), default='richiesta_iscrizione', nullable=False)
    posti = db.Column(db.Integer, default=1, nullable=False)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    consenso_immagini = db.Column(db.Boolean, default=False, nullable=False)
    consenso_dati_gravidanza = db.Column(db.Boolean, default=False, nullable=False)
    consenso_dati_gravidanza_il = db.Column(db.DateTime, nullable=True)
    informativa_terzi_consegnata_il = db.Column(db.DateTime, nullable=True)
    informativa_terzi_destinatario = db.Column(db.String(160), nullable=True)
    stato = db.Column(db.String(20), default='Nuova', nullable=False)
    creato_il = db.Column(db.DateTime, default=utc_now)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    posti_richiesti = db.Column(db.Integer, default=1, nullable=False)
    token_lista_attesa = db.Column(db.String(96), unique=True, nullable=True, index=True)
    invito_lista_attesa_il = db.Column(db.DateTime, nullable=True)
    scadenza_invito_lista_attesa = db.Column(db.DateTime, nullable=True, index=True)
    superamento_capienza_motivo = db.Column(db.Text, nullable=True)
    archiviata_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    corso = db.relationship('Corso', backref=db.backref('iscrizioni', lazy=True))
    persona = db.relationship('PersonaCorso', backref=db.backref('iscrizioni', lazy=True))
    persona_v2 = db.relationship('Persona', foreign_keys=[persona_v2_id])
    percorso_accompagnamento = db.relationship(
        'PercorsoAccompagnamento',
        backref=db.backref('iscrizioni', lazy=True)
    )

    def extra_dict(self):
        if not self.dati_extra:
            return {}
        try:
            return json.loads(self.dati_extra)
        except json.JSONDecodeError:
            return {}

    @property
    def autorizzazioni_immagini_attive(self):
        return [
            autorizzazione
            for autorizzazione in self.autorizzazioni_immagini
            if autorizzazione.revocato_il is None
        ]


class RichiestaAzienda(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    organizzazione = db.Column(db.String(160), nullable=False, index=True)
    referente = db.Column(db.String(100), nullable=False, index=True)
    telefono = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False, index=True)
    tipo_organizzazione = db.Column(db.String(60), nullable=False)
    corso_tipo = db.Column(db.String(80), nullable=False, index=True)
    partecipanti_stimati = db.Column(db.Integer, nullable=True)
    sede_preferita = db.Column(db.String(60), nullable=False)
    periodo_preferito = db.Column(db.String(160), nullable=True)
    note = db.Column(db.Text, nullable=True)
    consenso_privacy = db.Column(db.Boolean, default=False, nullable=False)
    stato = db.Column(db.String(30), default='Nuova', nullable=False, index=True)
    scadenza_gestione = db.Column(db.DateTime, nullable=True, index=True)
    corso_generato_id = db.Column(db.Integer, db.ForeignKey('corso.id'), nullable=True, index=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    aggiornato_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    archiviata_il = db.Column(db.DateTime, nullable=True, index=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)
    corso_generato = db.relationship(
        'Corso',
        foreign_keys=[corso_generato_id],
        backref=db.backref('richiesta_azienda_origine', uselist=False),
    )


class AutorizzazioneImmagini(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    iscrizione_id = db.Column(
        db.Integer,
        db.ForeignKey('iscrizione_corso.id'),
        nullable=False,
        index=True,
    )
    soggetto_nome = db.Column(db.String(160), nullable=False)
    soggetto_tipo = db.Column(db.String(20), nullable=False)
    finalita_didattica = db.Column(db.Boolean, default=False, nullable=False)
    finalita_informativa = db.Column(db.Boolean, default=False, nullable=False)
    finalita_promozionale = db.Column(db.Boolean, default=False, nullable=False)
    canale_sito = db.Column(db.Boolean, default=False, nullable=False)
    canale_social = db.Column(db.Boolean, default=False, nullable=False)
    canale_materiali = db.Column(db.Boolean, default=False, nullable=False)
    primo_genitore_nome = db.Column(db.String(160), nullable=True)
    secondo_genitore_nome = db.Column(db.String(160), nullable=True)
    responsabilita_esclusiva = db.Column(db.Boolean, default=False, nullable=False)
    versione_informativa = db.Column(db.String(20), nullable=False)
    prestato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    revocato_il = db.Column(db.DateTime, nullable=True, index=True)
    note = db.Column(db.Text, nullable=True)
    iscrizione = db.relationship(
        'IscrizioneCorso',
        backref=db.backref(
            'autorizzazioni_immagini',
            lazy=True,
            cascade='all, delete-orphan',
        ),
    )


class PresenzaAccompagnamento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    iscrizione_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=False)
    incontro_id = db.Column(db.Integer, db.ForeignKey('incontro_accompagnamento.id'), nullable=False)
    presente = db.Column(db.Boolean, nullable=True)
    note = db.Column(db.Text, nullable=True)
    aggiornata_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    iscrizione = db.relationship('IscrizioneCorso', backref=db.backref('presenze_accompagnamento', lazy=True))
    incontro = db.relationship('IncontroAccompagnamento', backref=db.backref('presenze', lazy=True))


class CourseReminder(db.Model):
    delivery_key = db.Column(db.String(64), primary_key=True)
    event_date = db.Column(db.Date, nullable=False)


class CourseReceipt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=False, index=True)
    action = db.Column(db.String(20), nullable=False)
    member = db.Column(db.String(10), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    method = db.Column(db.String(20))
    actor = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    corrects_id = db.Column(db.Integer, db.ForeignKey('course_receipt.id'), unique=True)
    reason = db.Column(db.Text)
    before = db.Column(db.JSON, nullable=False)
    after = db.Column(db.JSON, nullable=False)


class CourseRecoveryInvitation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    source_registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=False, unique=True)
    edition_id = db.Column(db.Integer, db.ForeignKey('corso.id'), nullable=False, index=True)
    token = db.Column(db.String(96), nullable=False, unique=True)
    seats = db.Column(db.Integer, nullable=False)
    reserved_at = db.Column(db.DateTime)
    sent_at = db.Column(db.DateTime)
    hold_until = db.Column(db.DateTime, index=True)
    send_status = db.Column(db.String(30), nullable=False, default='Da contattare')
    completed_registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), unique=True)
