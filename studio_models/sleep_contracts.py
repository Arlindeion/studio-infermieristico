"""Append-only contract and start-choice records, without questionnaire answers."""

import json

from sqlalchemy import event

from .base import db, utc_now


class SleepContractRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sleep_call_id = db.Column(db.Integer, db.ForeignKey('call_sonno.id', ondelete='CASCADE'), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)
    terms_version = db.Column(db.String(20), nullable=True)
    recorded_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    snapshot_json = db.Column(db.Text, nullable=False)
    pdf_content = db.deferred(db.Column(db.LargeBinary, nullable=True))
    sleep_call = db.relationship('CallSonno', backref=db.backref('contract_records', cascade='all, delete-orphan'))

    def snapshot(self):
        return json.loads(self.snapshot_json)


@event.listens_for(SleepContractRecord, 'before_update')
def prevent_contract_record_updates(_mapper, _connection, _record):
    raise ValueError('Le copie contrattuali sono append-only: creare una nuova registrazione.')
