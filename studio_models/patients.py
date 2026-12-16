"""ORM models: patients."""

from sqlalchemy import event, false as sql_false, text as sql_text

from patient_data import (
    normalize_email_address, normalize_patient_name, normalize_phone_number,
    normalize_tax_code, validate_relationship_role, validate_sex_code,
)
from .base import db, utc_now


class PersonaCorso(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    telefono = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(100), nullable=True)
    codice_fiscale = db.Column(db.String(32), nullable=True)
    nome_bambino = db.Column(db.String(100), nullable=True)
    eta_bambino = db.Column(db.String(40), nullable=True)
    note = db.Column(db.Text, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now)
    aggiornato_il = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)


class Persona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=True)
    cognome = db.Column(db.String(100), nullable=True)
    data_nascita = db.Column(db.Date, nullable=True)
    sesso_anagrafico = db.Column(db.String(1), nullable=True)
    codice_fiscale = db.Column(db.String(32), nullable=True, index=True)
    comune_nascita = db.Column(db.String(120), nullable=True)
    provincia_nascita = db.Column(db.String(10), nullable=True)
    stato_nascita = db.Column(db.String(120), nullable=True)
    indirizzo_residenza = db.Column(db.String(200), nullable=True)
    cap_residenza = db.Column(db.String(12), nullable=True)
    comune_residenza = db.Column(db.String(120), nullable=True)
    provincia_residenza = db.Column(db.String(10), nullable=True)
    stato_residenza = db.Column(db.String(120), nullable=True)
    stato = db.Column(db.String(20), nullable=False, default='attiva', server_default='attiva')
    anagrafica_da_verificare = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    legacy_persona_corso_id = db.Column(
        db.Integer,
        db.ForeignKey('persona_corso.id', name='fk_persona_legacy_persona_corso', ondelete='RESTRICT'),
        nullable=True,
    )
    legacy_nome_completo = db.Column(db.String(200), nullable=True)
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    aggiornato_il = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now, server_default=db.func.current_timestamp())
    archiviato_il = db.Column(db.DateTime, nullable=True)
    dati_anonimizzati_il = db.Column(db.DateTime, nullable=True, index=True)

    legacy_persona_corso = db.relationship('PersonaCorso', foreign_keys=[legacy_persona_corso_id])
    recapiti = db.relationship('RecapitoPersona', back_populates='persona', lazy=True)

    @property
    def nome_completo(self):
        parti = [parte for parte in (self.nome, self.cognome) if parte]
        return ' '.join(parti) or self.legacy_nome_completo or f'Paziente #{self.id}'

    def recapito_principale(self, tipo):
        attivi = [
            recapito
            for recapito in self.recapiti
            if recapito.tipo == tipo and recapito.archiviato_il is None
        ]
        if not attivi:
            return None
        return next((recapito for recapito in attivi if recapito.principale), attivi[0])

    @property
    def telefono(self):
        recapito = self.recapito_principale('telefono')
        return recapito.valore if recapito else None

    @property
    def email(self):
        recapito = self.recapito_principale('email')
        return recapito.valore if recapito else None

    @property
    def numero_pratiche(self):
        preloaded = getattr(self, '_numero_pratiche_precaricato', None)
        if preloaded is not None:
            return preloaded
        from .practice_history import patient_practices

        return len(patient_practices(self))

    __table_args__ = (
        db.CheckConstraint(
            "sesso_anagrafico IS NULL OR sesso_anagrafico IN ('F','M')",
            name='ck_persona_sesso_anagrafico',
        ),
        db.CheckConstraint(
            "stato IN ('attiva','archiviata')",
            name='ck_persona_stato',
        ),
        db.CheckConstraint(
            "(stato = 'archiviata' AND archiviato_il IS NOT NULL) OR "
            "(stato = 'attiva' AND archiviato_il IS NULL)",
            name='ck_persona_archiviazione_coerente',
        ),
        db.UniqueConstraint(
            'legacy_persona_corso_id',
            name='uq_persona_legacy_persona_corso_id',
        ),
        db.Index('ix_persona_cognome_nome', 'cognome', 'nome'),
        db.Index('ix_persona_data_nascita', 'data_nascita'),
        db.Index('ix_persona_stato', 'stato'),
    )


class CalendarPatientDecision(db.Model):
    """Manual decision that links or excludes one Calendar event for a patient."""

    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'persona.id',
            name='fk_calendar_patient_decision_persona',
            ondelete='RESTRICT',
        ),
        nullable=False,
    )
    google_event_id = db.Column(db.String(255), nullable=False)
    decision = db.Column(db.String(20), nullable=False)
    decided_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        server_default=db.func.current_timestamp(),
    )
    admin_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'admin.id',
            name='fk_calendar_patient_decision_admin',
            ondelete='SET NULL',
        ),
        nullable=True,
    )

    persona = db.relationship('Persona', foreign_keys=[persona_id])
    admin = db.relationship('Admin', foreign_keys=[admin_id])

    __table_args__ = (
        db.CheckConstraint(
            "decision IN ('linked','rejected')",
            name='ck_calendar_patient_decision_value',
        ),
        db.UniqueConstraint(
            'persona_id',
            'google_event_id',
            name='uq_calendar_patient_decision_patient_event',
        ),
        db.Index(
            'ix_calendar_patient_decision_patient_status',
            'persona_id',
            'decision',
        ),
        db.Index(
            'uq_calendar_patient_decision_linked_event',
            'google_event_id',
            unique=True,
            sqlite_where=sql_text("decision = 'linked'"),
            postgresql_where=sql_text("decision = 'linked'"),
        ),
    )


class RecapitoPersona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona.id', name='fk_recapito_persona_persona', ondelete='RESTRICT'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)
    valore = db.Column(db.String(254), nullable=False)
    valore_normalizzato = db.Column(db.String(254), nullable=False)
    principale = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    etichetta = db.Column(db.String(80), nullable=True)
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    archiviato_il = db.Column(db.DateTime, nullable=True)

    persona = db.relationship('Persona', back_populates='recapiti')

    __table_args__ = (
        db.CheckConstraint("tipo IN ('telefono','email')", name='ck_recapito_persona_tipo'),
        db.CheckConstraint(
            'archiviato_il IS NULL OR principale = false',
            name='ck_recapito_persona_archiviato_non_principale',
        ),
        db.UniqueConstraint(
            'persona_id', 'tipo', 'valore_normalizzato',
            name='uq_recapito_persona_valore',
        ),
        db.Index('ix_recapito_persona_persona_id', 'persona_id'),
        db.Index('ix_recapito_persona_ricerca', 'tipo', 'valore_normalizzato'),
        db.Index(
            'uq_recapito_persona_principale_attivo',
            'persona_id', 'tipo',
            unique=True,
            sqlite_where=sql_text('principale = 1 AND archiviato_il IS NULL'),
            postgresql_where=sql_text('principale IS TRUE AND archiviato_il IS NULL'),
        ),
    )


class RelazionePersona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_assistita_id = db.Column(db.Integer, db.ForeignKey('persona.id', name='fk_relazione_persona_assistita', ondelete='RESTRICT'), nullable=False)
    persona_referente_id = db.Column(db.Integer, db.ForeignKey('persona.id', name='fk_relazione_persona_referente', ondelete='RESTRICT'), nullable=False)
    ruolo = db.Column(db.String(30), nullable=False)
    contatto_principale = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    referente_comunicazioni = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    referente_consensi = db.Column(db.Boolean, nullable=False, default=False, server_default=sql_false())
    note = db.Column(db.Text, nullable=True)
    stato = db.Column(db.String(20), nullable=False, default='attiva', server_default='attiva')
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    aggiornato_il = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now, server_default=db.func.current_timestamp())
    archiviato_il = db.Column(db.DateTime, nullable=True)

    persona_assistita = db.relationship('Persona', foreign_keys=[persona_assistita_id])
    persona_referente = db.relationship('Persona', foreign_keys=[persona_referente_id])

    __table_args__ = (
        db.CheckConstraint('persona_assistita_id <> persona_referente_id', name='ck_relazione_persona_no_self'),
        db.CheckConstraint(
            "ruolo IN ('madre','padre','tutore','affidatario','caregiver','altro')",
            name='ck_relazione_persona_ruolo',
        ),
        db.CheckConstraint("stato IN ('attiva','archiviata')", name='ck_relazione_persona_stato'),
        db.CheckConstraint(
            "(stato = 'attiva' AND archiviato_il IS NULL) OR "
            "(stato = 'archiviata' AND archiviato_il IS NOT NULL)",
            name='ck_relazione_persona_archiviazione_coerente',
        ),
        db.CheckConstraint(
            "archiviato_il IS NULL OR "
            "(contatto_principale = false AND referente_comunicazioni = false AND referente_consensi = false)",
            name='ck_relazione_persona_archiviata_senza_ruoli_attivi',
        ),
        db.UniqueConstraint(
            'persona_assistita_id', 'persona_referente_id', 'ruolo',
            name='uq_relazione_persona',
        ),
        db.Index('ix_relazione_persona_assistita_id', 'persona_assistita_id'),
        db.Index('ix_relazione_persona_referente_id', 'persona_referente_id'),
        db.Index(
            'uq_relazione_persona_contatto_principale_attivo',
            'persona_assistita_id',
            unique=True,
            sqlite_where=sql_text("contatto_principale = 1 AND stato = 'attiva' AND archiviato_il IS NULL"),
            postgresql_where=sql_text("contatto_principale IS TRUE AND stato = 'attiva' AND archiviato_il IS NULL"),
        ),
        db.Index(
            'uq_relazione_persona_comunicazioni_attivo',
            'persona_assistita_id',
            unique=True,
            sqlite_where=sql_text("referente_comunicazioni = 1 AND stato = 'attiva' AND archiviato_il IS NULL"),
            postgresql_where=sql_text("referente_comunicazioni IS TRUE AND stato = 'attiva' AND archiviato_il IS NULL"),
        ),
    )


class SegnalazioneDuplicato(db.Model):
    """Storage minimo per una futura segnalazione di possibile duplicato.

    PAZ-A1 conserva soltanto la coppia e il livello. Decisioni ``non_unire``/
    ``fuso``, motivi e fingerprint vengono introdotti insieme al workflow di
    deduplicazione, perché la loro semantica dipende dai dati confrontati.
    """

    id = db.Column(db.Integer, primary_key=True)
    persona_a_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_segnalazione_duplicato_persona_a', ondelete='RESTRICT'),
        nullable=False,
    )
    persona_b_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_segnalazione_duplicato_persona_b', ondelete='RESTRICT'),
        nullable=False,
    )
    livello = db.Column(db.String(20), nullable=False)
    creato_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())

    __table_args__ = (
        db.CheckConstraint('persona_a_id < persona_b_id', name='ck_segnalazione_duplicato_id_ordinati'),
        db.CheckConstraint("livello IN ('forte','probabile')", name='ck_segnalazione_duplicato_livello'),
        db.UniqueConstraint(
            'persona_a_id', 'persona_b_id',
            name='uq_segnalazione_duplicato_coppia',
        ),
        db.Index('ix_segnalazione_duplicato_persona_a_id', 'persona_a_id'),
        db.Index('ix_segnalazione_duplicato_persona_b_id', 'persona_b_id'),
    )


class FusionePersona(db.Model):
    """Header auditabile di una futura fusione già conclusa con successo.

    PAZ-A1 non conserva snapshot o mappe JSON. Il dettaglio dei record spostati
    sarà progettato insieme alla procedura transazionale di fusione, quando
    potrà essere validato e testato end-to-end.
    """

    id = db.Column(db.Integer, primary_key=True)
    persona_principale_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_fusione_persona_principale', ondelete='RESTRICT'),
        nullable=False,
    )
    persona_secondaria_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', name='fk_fusione_persona_secondaria', ondelete='RESTRICT'),
        nullable=False,
    )
    operazione_id = db.Column(db.String(36), nullable=False)
    stato = db.Column(db.String(20), nullable=False, default='applicata', server_default='applicata')
    applicata_il = db.Column(db.DateTime, nullable=False, default=utc_now, server_default=db.func.current_timestamp())
    annullata_il = db.Column(db.DateTime, nullable=True)
    admin_id = db.Column(
        db.Integer,
        db.ForeignKey('admin.id', name='fk_fusione_persona_admin', ondelete='RESTRICT'),
        nullable=False,
    )

    __table_args__ = (
        db.CheckConstraint('persona_principale_id <> persona_secondaria_id', name='ck_fusione_persona_no_self'),
        db.CheckConstraint("stato IN ('applicata','annullata')", name='ck_fusione_persona_stato'),
        db.CheckConstraint(
            "(stato = 'applicata' AND annullata_il IS NULL) OR "
            "(stato = 'annullata' AND annullata_il IS NOT NULL)",
            name='ck_fusione_persona_stato_temporale',
        ),
        db.UniqueConstraint('operazione_id', name='uq_fusione_persona_operazione_id'),
        db.Index('ix_fusione_persona_principale_id', 'persona_principale_id'),
        db.Index('ix_fusione_persona_secondaria_id', 'persona_secondaria_id'),
    )


class CollegamentoPersona(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona_corso.id'), nullable=False, index=True)
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    persona = db.relationship('PersonaCorso', backref=db.backref('collegamenti_pratiche', lazy=True))
    __table_args__ = (db.UniqueConstraint('entita_tipo', 'entita_id', name='uq_collegamento_persona_pratica'),)


class ConsensoPrivacyPaziente(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    persona_id = db.Column(db.Integer, db.ForeignKey('persona_corso.id'), nullable=True, index=True)
    persona_v2_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'persona.id',
            name='fk_consenso_privacy_paziente_persona_v2',
            ondelete='RESTRICT',
        ),
        nullable=True,
        index=True,
    )
    entita_tipo = db.Column(db.String(40), nullable=False, index=True)
    entita_id = db.Column(db.Integer, nullable=False, index=True)
    accettato = db.Column(db.Boolean, default=False, nullable=False)
    accettato_il = db.Column(db.DateTime, nullable=True)
    creato_il = db.Column(db.DateTime, default=utc_now, nullable=False)
    persona = db.relationship(
        'PersonaCorso',
        backref=db.backref('consensi_privacy', lazy=True, cascade='all, delete-orphan'),
    )
    persona_v2 = db.relationship(
        'Persona',
        foreign_keys=[persona_v2_id],
        backref=db.backref('consensi_privacy_v2', lazy=True),
    )
    __table_args__ = (
        db.CheckConstraint(
            '(persona_id IS NOT NULL AND persona_v2_id IS NULL) OR '
            '(persona_id IS NULL AND persona_v2_id IS NOT NULL)',
            name='ck_consenso_privacy_paziente_un_solo_modello',
        ),
        db.UniqueConstraint(
            'entita_tipo',
            'entita_id',
            name='uq_consenso_privacy_pratica',
        ),
    )


def _prepare_persona_for_storage(mapper, connection, target):
    target.nome = normalize_patient_name(target.nome)
    target.cognome = normalize_patient_name(target.cognome)
    target.codice_fiscale = normalize_tax_code(target.codice_fiscale)
    target.sesso_anagrafico = validate_sex_code(target.sesso_anagrafico)


def _prepare_recapito_for_storage(mapper, connection, target):
    target.tipo = str(target.tipo or '').strip().casefold()
    if target.tipo == 'telefono':
        target.valore = str(target.valore or '').strip()
        target.valore_normalizzato = normalize_phone_number(target.valore)
    elif target.tipo == 'email':
        target.valore = str(target.valore or '').strip()
        target.valore_normalizzato = normalize_email_address(target.valore)
    else:
        raise ValueError('Tipo recapito non ammesso.')
    if target.valore_normalizzato is None:
        raise ValueError('Il recapito non può essere vuoto.')


def _prepare_relazione_for_storage(mapper, connection, target):
    target.ruolo = validate_relationship_role(target.ruolo)


event.listen(Persona, 'before_insert', _prepare_persona_for_storage)
event.listen(Persona, 'before_update', _prepare_persona_for_storage)
event.listen(RecapitoPersona, 'before_insert', _prepare_recapito_for_storage)
event.listen(RecapitoPersona, 'before_update', _prepare_recapito_for_storage)
event.listen(RelazionePersona, 'before_insert', _prepare_relazione_for_storage)
event.listen(RelazionePersona, 'before_update', _prepare_relazione_for_storage)


class PatientContactReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('persona.id', ondelete='RESTRICT'), nullable=False, index=True)
    contact_type = db.Column(db.String(20), nullable=False)
    proposed_value = db.Column(db.String(254), nullable=False)
    normalized_value = db.Column(db.String(254), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='pending', server_default='pending')
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    resolved_at = db.Column(db.DateTime)
    resolved_by_admin_id = db.Column(db.Integer, db.ForeignKey('admin.id', ondelete='SET NULL'))
    __table_args__ = (
        db.CheckConstraint("contact_type IN ('telefono','email')", name='ck_contact_review_type'),
        db.CheckConstraint("status IN ('pending','accepted','added','dismissed')", name='ck_contact_review_status'),
        db.Index('uq_pending_patient_contact_review', 'patient_id', 'contact_type', 'normalized_value',
                 unique=True, sqlite_where=sql_text("status = 'pending'"),
                 postgresql_where=sql_text("status = 'pending'")),
    )
