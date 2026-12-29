"""Family sleep programs and child-specific diaries."""

from datetime import timedelta

from .base import db, utc_now


class SleepProgram(db.Model):
    __tablename__ = 'sleep_program'

    id = db.Column(db.Integer, primary_key=True)
    family_persona_id = db.Column(
        db.Integer,
        db.ForeignKey('persona.id', ondelete='RESTRICT'),
        nullable=True,
        index=True,
    )
    source_call_id = db.Column(
        db.Integer,
        db.ForeignKey('call_sonno.id', ondelete='RESTRICT'),
        nullable=True,
    )
    origin = db.Column(db.String(20), nullable=False, default='manual')
    formula = db.Column(db.String(30), nullable=True)
    status = db.Column(db.String(30), nullable=False, default='draft', index=True)
    diary_enabled = db.Column(db.Boolean, nullable=False, default=False)
    started_on = db.Column(db.Date, nullable=True)
    questionnaire_submitted_on = db.Column(db.Date, nullable=True)
    diary_due_on = db.Column(db.Date, nullable=True, index=True)
    closed_at = db.Column(db.DateTime, nullable=True)
    delete_after = db.Column(db.Date, nullable=True, index=True)
    whatsapp_started_on = db.Column(db.Date, nullable=True)
    whatsapp_ends_on = db.Column(db.Date, nullable=True)
    agreed_amount_cents = db.Column(db.Integer, nullable=True)
    fonte_dichiarata = db.Column(db.String(80), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        db.UniqueConstraint('source_call_id', name='uq_sleep_program_source_call'),
    )

    family_persona = db.relationship('Persona', foreign_keys=[family_persona_id])
    source_call = db.relationship('CallSonno', foreign_keys=[source_call_id])
    children = db.relationship(
        'SleepProgramChild', back_populates='program', cascade='all, delete-orphan',
    )
    family_access = db.relationship(
        'SleepFamilyAccess', back_populates='program', uselist=False,
        cascade='all, delete-orphan',
    )
    transactions = db.relationship(
        'SleepProgramTransaction', back_populates='program',
        order_by='SleepProgramTransaction.occurred_on.desc()',
    )
    changes = db.relationship(
        'SleepProgramChange', back_populates='program',
        order_by='SleepProgramChange.effective_on.desc()',
    )


class SleepProgramTransaction(db.Model):
    __tablename__ = 'sleep_program_transaction'

    id = db.Column(db.Integer, primary_key=True)
    sleep_program_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program.id', ondelete='RESTRICT'),
        nullable=True,
    )
    call_sonno_id = db.Column(
        db.Integer, db.ForeignKey('call_sonno.id', ondelete='RESTRICT'),
        nullable=True,
    )
    kind = db.Column(db.String(16), nullable=False)
    category = db.Column(db.String(20), nullable=False, default='acconto')
    amount_cents = db.Column(db.Integer, nullable=False)
    occurred_on = db.Column(db.Date, nullable=False)
    method = db.Column(db.String(20), nullable=False)
    reference = db.Column(db.String(120), nullable=True)
    note = db.Column(db.String(300), nullable=True)
    idempotency_key = db.Column(db.String(80), nullable=True, unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        db.CheckConstraint("kind IN ('incasso', 'rimborso')", name='ck_sleep_program_transaction_kind'),
        db.CheckConstraint('amount_cents > 0', name='ck_sleep_program_transaction_positive_amount'),
        db.CheckConstraint(
            '(sleep_program_id IS NOT NULL AND call_sonno_id IS NULL) OR '
            '(sleep_program_id IS NULL AND call_sonno_id IS NOT NULL)',
            name='ck_sleep_program_transaction_one_owner',
        ),
        db.Index('ix_sleep_program_transaction_program_date', 'sleep_program_id', 'occurred_on'),
        db.Index('ix_sleep_program_transaction_call_date', 'call_sonno_id', 'occurred_on'),
    )

    program = db.relationship('SleepProgram', back_populates='transactions')
    call_sonno = db.relationship('CallSonno')


class SleepProgramChange(db.Model):
    __tablename__ = 'sleep_program_change'

    id = db.Column(db.Integer, primary_key=True)
    sleep_program_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program.id', ondelete='RESTRICT'),
        nullable=False,
    )
    previous_formula = db.Column(db.String(30), nullable=True)
    formula = db.Column(db.String(30), nullable=False)
    previous_amount_cents = db.Column(db.Integer, nullable=True)
    amount_cents = db.Column(db.Integer, nullable=False)
    effective_on = db.Column(db.Date, nullable=False)
    note = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        db.Index('ix_sleep_program_change_program_date', 'sleep_program_id', 'effective_on'),
    )

    program = db.relationship('SleepProgram', back_populates='changes')


class SleepFamilyAccess(db.Model):
    __tablename__ = 'sleep_family_access'

    id = db.Column(db.Integer, primary_key=True)
    sleep_program_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program.id', ondelete='CASCADE'),
        nullable=False, unique=True,
    )
    token_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    issued_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    revoked_at = db.Column(db.DateTime, nullable=True, index=True)
    last_used_at = db.Column(db.DateTime, nullable=True)

    program = db.relationship('SleepProgram', back_populates='family_access')


class SleepProgramChild(db.Model):
    __tablename__ = 'sleep_program_child'

    id = db.Column(db.Integer, primary_key=True)
    sleep_program_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    child_persona_id = db.Column(
        db.Integer, db.ForeignKey('persona.id', ondelete='RESTRICT'),
        nullable=False, index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    content_purged_at = db.Column(db.DateTime, nullable=True)
    admin_followup_note = db.Column(db.Text, nullable=True)
    admin_followup_note_updated_at = db.Column(db.DateTime, nullable=True)
    family_guidance_draft = db.Column(db.Text, nullable=True)
    family_guidance_published = db.Column(db.Text, nullable=True)
    family_guidance_updated_at = db.Column(db.DateTime, nullable=True)
    family_guidance_published_at = db.Column(db.DateTime, nullable=True)
    self_assessment_question_ids = db.Column(db.Text, nullable=True)
    self_assessment_custom_questions = db.Column(db.Text, nullable=True)
    published_sleep_indicator_ids = db.Column(db.Text, nullable=True)
    published_sleep_indicator_period_days = db.Column(db.Integer, nullable=True)

    __table_args__ = (
        db.UniqueConstraint('sleep_program_id', 'child_persona_id', name='uq_sleep_program_child'),
    )

    program = db.relationship('SleepProgram', back_populates='children')
    child_persona = db.relationship('Persona', foreign_keys=[child_persona_id])
    diary = db.relationship(
        'SleepDiary', back_populates='participant', uselist=False, cascade='all, delete-orphan',
    )
    followup_goals = db.relationship(
        'SleepFollowupGoal', back_populates='participant',
        cascade='all, delete-orphan', order_by='SleepFollowupGoal.created_at.desc()',
    )
    followup_calls = db.relationship(
        'SleepFollowupCall', back_populates='participant',
        cascade='all, delete-orphan', order_by='SleepFollowupCall.scheduled_at.desc()',
    )
    plan_documents = db.relationship(
        'SleepProgramDocument', back_populates='participant',
        cascade='all, delete-orphan', order_by='SleepProgramDocument.version.desc()',
    )


class SleepProgramDocument(db.Model):
    """Versioned child-specific plan PDF, available only to authenticated admins."""

    __tablename__ = 'sleep_program_document'

    id = db.Column(db.Integer, primary_key=True)
    program_child_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program_child.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    version = db.Column(db.Integer, nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    content_type = db.Column(db.String(80), nullable=False, default='application/pdf')
    sha256 = db.Column(db.String(64), nullable=False)
    pdf_content = db.deferred(db.Column(db.LargeBinary, nullable=False))
    recipient = db.Column(db.String(255), nullable=True)
    email_subject = db.Column(db.String(255), nullable=True)
    email_body = db.Column(db.Text, nullable=True)
    email_status = db.Column(db.String(20), nullable=False, default='draft')
    email_error = db.Column(db.Text, nullable=True)
    email_started_at = db.Column(db.DateTime, nullable=True)
    sent_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        db.UniqueConstraint('program_child_id', 'version', name='uq_sleep_program_document_version'),
    )

    participant = db.relationship('SleepProgramChild', back_populates='plan_documents')


class SleepFollowupGoal(db.Model):
    __tablename__ = 'sleep_followup_goal'

    id = db.Column(db.Integer, primary_key=True)
    program_child_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program_child.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    description = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    completed_at = db.Column(db.DateTime, nullable=True)

    participant = db.relationship('SleepProgramChild', back_populates='followup_goals')


class SleepFollowupCall(db.Model):
    __tablename__ = 'sleep_followup_call'

    id = db.Column(db.Integer, primary_key=True)
    program_child_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program_child.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    scheduled_at = db.Column(db.DateTime, nullable=False, index=True)
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)
    status = db.Column(db.String(20), nullable=False, default='scheduled', index=True)
    google_event_id = db.Column(db.String(255), nullable=True)
    google_meet_url = db.Column(db.String(500), nullable=True)
    google_meet_request_id = db.Column(db.String(100), nullable=True)
    sincronizzazione = db.Column(db.String(30), nullable=False, default='da_sincronizzare', index=True)
    difformita_calendario = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)
    completed_at = db.Column(db.DateTime, nullable=True)
    reminder_24h_sent_at = db.Column(db.DateTime, nullable=True)
    reminder_2h_sent_at = db.Column(db.DateTime, nullable=True)
    note = db.Column(db.Text, nullable=True)
    quota_kind = db.Column(db.String(16), nullable=False, default='included')
    payment_link = db.Column(db.String(1000), nullable=True)
    replaces_call_id = db.Column(db.Integer, db.ForeignKey('sleep_followup_call.id', ondelete='SET NULL'), nullable=True)

    participant = db.relationship('SleepProgramChild', back_populates='followup_calls')
    replaces_call = db.relationship('SleepFollowupCall', remote_side=[id], uselist=False)

    @property
    def data(self):
        return self.scheduled_at.date().isoformat()

    @property
    def ora(self):
        return self.scheduled_at.strftime('%H:%M')

    @property
    def durata_minuti(self):
        return self.duration_minutes


class SleepDiaryPreset(db.Model):
    __tablename__ = 'sleep_diary_preset'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    question_ids = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    __table_args__ = (db.UniqueConstraint('name', name='uq_sleep_diary_preset_name'),)


class SleepDiaryPhase(db.Model):
    """Versioned per-child diary configuration with an explicit effective date."""

    __tablename__ = 'sleep_diary_phase'

    id = db.Column(db.Integer, primary_key=True)
    program_child_id = db.Column(
        db.Integer, db.ForeignKey('sleep_program_child.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    effective_from = db.Column(db.Date, nullable=False, index=True)
    period_start = db.Column(db.Date, nullable=True)
    period_end = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(16), nullable=False, default='draft', index=True)
    question_ids = db.Column(db.Text, nullable=False, default='[]')
    custom_questions = db.Column(db.Text, nullable=False, default='[]')
    night_detail_mode = db.Column(db.String(16), nullable=False, default='detailed')
    nap_end_enabled = db.Column(db.Boolean, nullable=False, default=True)
    family_guidance = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    activated_at = db.Column(db.DateTime, nullable=True)

    participant = db.relationship('SleepProgramChild')


class SleepDiary(db.Model):
    __tablename__ = 'sleep_diary'

    id = db.Column(db.Integer, primary_key=True)
    program_child_id = db.Column(
        db.Integer,
        db.ForeignKey('sleep_program_child.id', ondelete='CASCADE'),
        nullable=False,
    )
    status = db.Column(db.String(20), nullable=False, default='draft', index=True)
    activated_at = db.Column(db.DateTime, nullable=True)
    suspended_at = db.Column(db.DateTime, nullable=True)
    due_on = db.Column(db.Date, nullable=True, index=True)
    closed_at = db.Column(db.DateTime, nullable=True, index=True)
    delete_after = db.Column(db.Date, nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        db.UniqueConstraint('program_child_id', name='uq_sleep_diary_program_child'),
    )

    participant = db.relationship('SleepProgramChild', back_populates='diary')
    days = db.relationship('SleepDiaryDay', back_populates='diary', cascade='all, delete-orphan')
    archive = db.relationship(
        'SleepDiaryArchive', back_populates='diary', uselist=False,
        cascade='all, delete-orphan',
    )


class SleepDiaryArchive(db.Model):
    __tablename__ = 'sleep_diary_archive'

    id = db.Column(db.Integer, primary_key=True)
    sleep_diary_id = db.Column(
        db.Integer, db.ForeignKey('sleep_diary.id', ondelete='CASCADE'),
        nullable=False, unique=True, index=True,
    )
    pdf_content = db.deferred(db.Column(db.LargeBinary, nullable=False))
    sha256 = db.Column(db.String(64), nullable=False)
    generated_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    diary = db.relationship('SleepDiary', back_populates='archive')


class SleepDiaryDay(db.Model):
    __tablename__ = 'sleep_diary_day'

    id = db.Column(db.Integer, primary_key=True)
    sleep_diary_id = db.Column(
        db.Integer, db.ForeignKey('sleep_diary.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    observed_on = db.Column(db.Date, nullable=False)
    phase_id = db.Column(
        db.Integer, db.ForeignKey('sleep_diary_phase.id', ondelete='SET NULL'),
        nullable=True, index=True,
    )
    nap_times = db.Column(db.Text, nullable=True)
    mood = db.Column(db.String(200), nullable=True)
    night_wakes = db.Column(db.Text, nullable=True)
    helpful_comfort = db.Column(db.Text, nullable=True)
    questions_for_followup = db.Column(db.Text, nullable=True)
    self_assessment_answers = db.Column(db.Text, nullable=True)
    nap_completeness = db.Column(db.String(16), nullable=True)
    night_completeness = db.Column(db.String(16), nullable=True)
    feeding_completeness = db.Column(db.String(16), nullable=True)
    special_events = db.Column(db.Text, nullable=True)
    special_events_note = db.Column(db.String(500), nullable=True)
    morning_wake_time = db.Column(db.String(5), nullable=True)
    morning_wake_precision = db.Column(db.String(16), nullable=True)
    out_of_bed_time = db.Column(db.String(5), nullable=True)
    out_of_bed_precision = db.Column(db.String(16), nullable=True)
    last_feeding_time = db.Column(db.String(5), nullable=True)
    helpful_methods = db.Column(db.Text, nullable=True)
    helpful_methods_other = db.Column(db.String(300), nullable=True)
    pre_cry_cue = db.Column(db.Text, nullable=True)
    calming_help = db.Column(db.Text, nullable=True)
    handoff_notes = db.Column(db.Text, nullable=True)
    compiler_role = db.Column(db.String(40), nullable=True)
    sleep_settler = db.Column(db.String(40), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        db.UniqueConstraint('sleep_diary_id', 'observed_on', name='uq_sleep_diary_day_date'),
    )

    diary = db.relationship('SleepDiary', back_populates='days')
    phase = db.relationship('SleepDiaryPhase')
    naps = db.relationship('SleepDiaryNap', back_populates='day', cascade='all, delete-orphan', order_by='SleepDiaryNap.id')
    night_events = db.relationship('SleepDiaryNightEvent', back_populates='day', cascade='all, delete-orphan', order_by='SleepDiaryNightEvent.id')
    revisions = db.relationship(
        'SleepDiaryRevision', back_populates='day', cascade='all, delete-orphan',
        order_by='SleepDiaryRevision.created_at.desc()',
    )


class SleepDiaryDraft(db.Model):
    """Server-side resumable form draft; contains no browser-local answer data."""

    __tablename__ = 'sleep_diary_draft'

    id = db.Column(db.Integer, primary_key=True)
    sleep_diary_id = db.Column(
        db.Integer, db.ForeignKey('sleep_diary.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    observed_on = db.Column(db.Date, nullable=False)
    editor_key = db.Column(db.String(64), nullable=False, default='', server_default='')
    payload = db.Column(db.Text, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        db.UniqueConstraint(
            'sleep_diary_id', 'observed_on', 'editor_key',
            name='uq_sleep_diary_draft_editor',
        ),
    )

    diary = db.relationship('SleepDiary')


class SleepDiaryRevision(db.Model):
    __tablename__ = 'sleep_diary_revision'

    id = db.Column(db.Integer, primary_key=True)
    sleep_diary_day_id = db.Column(
        db.Integer, db.ForeignKey('sleep_diary_day.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    compiler_role = db.Column(db.String(40), nullable=True)
    changed_sections = db.Column(db.Text, nullable=False)
    snapshot = db.Column(db.Text, nullable=False)

    day = db.relationship('SleepDiaryDay', back_populates='revisions')


class SleepDiaryNap(db.Model):
    __tablename__ = 'sleep_diary_nap'

    id = db.Column(db.Integer, primary_key=True)
    sleep_diary_day_id = db.Column(
        db.Integer, db.ForeignKey('sleep_diary_day.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    started_at = db.Column(db.Time, nullable=True)
    attempt_started_at = db.Column(db.Time, nullable=True)
    ended_at = db.Column(db.Time, nullable=True)
    attempt_time_approximate = db.Column(db.Boolean, nullable=False, default=False)
    start_time_approximate = db.Column(db.Boolean, nullable=False, default=False)
    end_time_approximate = db.Column(db.Boolean, nullable=False, default=False)
    sleep_experience = db.Column(db.String(40), nullable=True)
    place = db.Column(db.String(80), nullable=True)
    caregiver_role = db.Column(db.String(40), nullable=True)
    helpful_strategy = db.Column(db.Text, nullable=True)
    intermediate_wakes = db.Column(db.Text, nullable=True)
    mood = db.Column(db.String(200), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    day = db.relationship('SleepDiaryDay', back_populates='naps')

    @property
    def duration_minutes(self):
        if self.day is None or self.started_at is None or self.ended_at is None:
            return None
        from sleep_diary_metrics import elapsed_local_minutes
        return elapsed_local_minutes(
            self.day.observed_on, self.started_at,
            self.day.observed_on, self.ended_at,
        )


class SleepDiaryNightEvent(db.Model):
    __tablename__ = 'sleep_diary_night_event'

    id = db.Column(db.Integer, primary_key=True)
    sleep_diary_day_id = db.Column(
        db.Integer, db.ForeignKey('sleep_diary_day.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    woke_at = db.Column(db.Time, nullable=True)
    woke_next_day = db.Column(db.Boolean, nullable=False, default=False)
    woke_time_approximate = db.Column(db.Boolean, nullable=False, default=False)
    resettled_at = db.Column(db.Time, nullable=True)
    resettled_next_day = db.Column(db.Boolean, nullable=False, default=False)
    resettled_time_approximate = db.Column(db.Boolean, nullable=False, default=False)
    caregiver_role = db.Column(db.String(40), nullable=True)
    comfort = db.Column(db.String(200), nullable=True)
    feeding = db.Column(db.String(20), nullable=True)
    feeding_minutes = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.Text, nullable=True)

    day = db.relationship('SleepDiaryDay', back_populates='night_events')

    @property
    def awake_minutes(self):
        """Elapsed minutes from waking until resettling, when both times exist."""
        if self.day is None or self.woke_at is None or self.resettled_at is None:
            return None
        from sleep_diary_metrics import elapsed_local_minutes
        start_day = self.day.observed_on + timedelta(days=1 if self.woke_next_day else 0)
        end_day = self.day.observed_on + timedelta(days=1 if self.resettled_next_day else 0)
        return elapsed_local_minutes(start_day, self.woke_at, end_day, self.resettled_at)


class SleepSetupDraft(db.Model):
    __tablename__ = 'sleep_setup_draft'
    id = db.Column(db.String(48), primary_key=True)
    fields = db.Column(db.JSON, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)
