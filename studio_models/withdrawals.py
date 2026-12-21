"""Customer declarations kept separately from bookings and payment decisions."""

from .base import db, utc_now


class SleepWithdrawal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    submission_key = db.Column(db.String(64), nullable=False, unique=True)
    access_token = db.Column(db.String(96), nullable=False, unique=True)
    requester_name = db.Column(db.String(180), nullable=False)
    requester_email = db.Column(db.String(255), nullable=False)
    contract_reference = db.Column(db.String(255), nullable=False)
    declaration = db.Column(db.Text, nullable=False)
    submitted_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    receipt_state = db.Column(db.String(20), nullable=False, default='pending')
    alert_state = db.Column(db.String(20), nullable=False, default='pending')
