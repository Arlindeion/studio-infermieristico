"""ORM models: operations."""

import json

from .base import db, utc_now


class RegistroEvento(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    categoria = db.Column(db.String(40), nullable=False, index=True)
    esito = db.Column(db.String(20), nullable=False, default='info', index=True)
    messaggio = db.Column(db.Text, nullable=False)
    entita_tipo = db.Column(db.String(80), nullable=True, index=True)
    entita_id = db.Column(db.Integer, nullable=True, index=True)
    dettagli = db.Column(db.Text, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, index=True)
    risolto_il = db.Column(db.DateTime, nullable=True, index=True)
    nota_risoluzione = db.Column(db.Text, nullable=True)

    def dettagli_dict(self):
        if not self.dettagli:
            return {}
        try:
            return json.loads(self.dettagli)
        except json.JSONDecodeError:
            return {}


class AttivitaAdmin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titolo = db.Column(db.String(180), nullable=False)
    stato = db.Column(db.String(20), default='Aperta', nullable=False, index=True)
    scadenza = db.Column(db.DateTime, nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=True, index=True)
    entita_id = db.Column(db.Integer, nullable=True, index=True)
    note = db.Column(db.Text, nullable=True)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    aggiornata_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class NotaAdmin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    testo = db.Column(db.Text, nullable=False)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
    aggiornata_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class EmailOperativa(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    entita_tipo = db.Column(db.String(40), nullable=True, index=True)
    entita_id = db.Column(db.Integer, nullable=True, index=True)
    destinatario = db.Column(db.String(255), nullable=False)
    oggetto = db.Column(db.String(255), nullable=False)
    corpo = db.Column(db.Text, nullable=False)
    stato = db.Column(db.String(20), nullable=False, index=True)
    errore = db.Column(db.Text, nullable=True)
    inviata_il = db.Column(db.DateTime, nullable=True, index=True)
    creata_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    scade_il = db.Column(db.DateTime, nullable=False, index=True)


class RegistroModifica(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    azione = db.Column(db.String(80), nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    dettagli = db.Column(db.Text, nullable=True)
    admin_id = db.Column(db.Integer, db.ForeignKey('admin.id'), nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)


class AgendaDelivery(db.Model):
    """One external action for a committed booking revision, without message content."""

    id = db.Column(db.Integer, primary_key=True)
    context = db.Column(db.JSON(none_as_null=True), nullable=True)
    batch = db.Column(db.String(32), nullable=False)
    entity = db.Column(db.String(32), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)
    action = db.Column(db.String(24), nullable=False)
    fingerprint = db.Column(db.String(64), nullable=False)
    state = db.Column(db.String(16), nullable=False, default='pending')
    attempts = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    available_at = db.Column(db.DateTime, nullable=False)
    __table_args__ = (
        db.UniqueConstraint('batch', 'action', name='uq_agenda_delivery_action'),
        db.Index('ix_agenda_delivery_due', 'state', 'available_at'),
        db.Index('ix_agenda_delivery_entity', 'entity', 'entity_id'),
    )
