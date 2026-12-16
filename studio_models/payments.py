"""ORM models: payments."""

from .base import db, utc_now


class SandboxPaymentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.String(18), unique=True, nullable=False)
    access_token = db.Column(db.String(96), unique=True, nullable=False)
    sleep_call_id = db.Column(
        db.Integer,
        db.ForeignKey('call_sonno.id', name='fk_sandbox_payment_sleep_call', ondelete='CASCADE'),
        nullable=False,
    )
    active_call_id = db.Column(db.Integer, unique=True, nullable=True)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='EUR')
    formula = db.Column(db.String(30), nullable=False)
    terms_version = db.Column(db.String(20), nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=False)
    proposal_digest = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(30), nullable=False, default='creating')
    security_token_hash = db.Column(db.String(64), nullable=True)
    checkout_url = db.Column(db.Text, nullable=True)
    operation_id = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    verified_at = db.Column(db.DateTime, nullable=True)
    sleep_call = db.relationship(
        'CallSonno',
        backref=db.backref('sandbox_payments', cascade='all, delete-orphan'),
    )


class SandboxCoursePaymentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.String(18), unique=True, nullable=False)
    access_token = db.Column(db.String(96), unique=True, nullable=False)
    registration_id = db.Column(db.Integer, db.ForeignKey(
        'iscrizione_corso.id', name='fk_sandbox_course_payment_registration', ondelete='CASCADE',
    ), nullable=False)
    active_registration_id = db.Column(db.Integer, unique=True, nullable=True)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='EUR')
    participation = db.Column(db.String(100), nullable=False)
    purchase_digest = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(30), nullable=False, default='creating')
    security_token_hash = db.Column(db.String(64), nullable=True)
    checkout_url = db.Column(db.Text, nullable=True)
    operation_id = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    verified_at = db.Column(db.DateTime, nullable=True)
    registration = db.relationship('IscrizioneCorso', backref=db.backref(
        'sandbox_payment_attempts', cascade='all, delete-orphan', order_by='SandboxCoursePaymentAttempt.id',
    ))


class NexiPaymentAttempt(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False)
    environment = db.Column(db.String(12), nullable=False)
    sleep_call_id = db.Column(db.Integer, db.ForeignKey('call_sonno.id'), nullable=True)
    registration_id = db.Column(db.Integer, db.ForeignKey('iscrizione_corso.id'), nullable=True)
    active_purchase_key = db.Column(db.String(80), unique=True, nullable=True)
    order_id = db.Column(db.String(18), unique=True, nullable=False)
    access_token = db.Column(db.String(96), unique=True, nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='EUR')
    purchase_digest = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(30), nullable=False, default='creating')
    security_token_hash = db.Column(db.String(64), nullable=True)
    checkout_url = db.Column(db.Text, nullable=True)
    operation_id = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    expires_at = db.Column(db.DateTime, nullable=False)
    verified_at = db.Column(db.DateTime, nullable=True)
