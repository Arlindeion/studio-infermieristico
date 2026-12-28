"""Freeze accepted terms and explicit questionnaire choices in their transaction."""

from datetime import timedelta
import json

from sleep_terms import (
    SLEEP_START_DECLARATION, SLEEP_START_OPTIONS, SLEEP_TERMS_VERSION,
    sections_for_version, verify_current_archive,
)
from studio_models import SleepContractRecord, db, utc_now


def early_start_choice_required(call):
    return bool(call.pagamento_confermato_il and utc_now() < call.pagamento_confermato_il + timedelta(days=14))


def purchase_record(call):
    if not call.condizioni_accettate_il:
        return None
    return db.session.execute(db.select(SleepContractRecord).filter_by(
        sleep_call_id=call.id, kind='purchase', recorded_at=call.condizioni_accettate_il,
        terms_version=call.condizioni_versione,
    ).order_by(SleepContractRecord.id.desc())).scalars().first()


def freeze_purchase(call, render_pdf):
    verify_current_archive()
    snapshot = {
        'version': call.condizioni_versione, 'accepted_at': call.condizioni_accettate_il.isoformat(),
        'formula': call.formula_scelta, 'amount_cents': call.prezzo_centesimi,
        'payment_method': call.metodo_pagamento,
        'acceptance': 'Ho letto e accetto i termini e condizioni',
        'start_choice': 'Da esprimere nel questionario',
        'sections': sections_for_version(call.condizioni_versione),
    }
    record = SleepContractRecord(
        sleep_call_id=call.id, kind='purchase', terms_version=call.condizioni_versione,
        recorded_at=call.condizioni_accettate_il,
        snapshot_json=json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
        pdf_content=render_pdf(snapshot),
    )
    db.session.add(record)
    return record


def freeze_start_choice(call, choice, recorded_at):
    declaration = SLEEP_START_DECLARATION if choice == 'early' else (
        'Attendo la scadenza dei 14 giorni dalla conferma del pagamento prima dell’avvio del lavoro.'
        if choice == 'wait' else (
            'Il periodo di quattordici giorni è già trascorso; il lavoro può iniziare con l’invio del questionario.'
            if choice == 'elapsed' else 'Questionario precedente senza data di conferma pagamento: restano valide le autorizzazioni già registrate.'
        )
    )
    snapshot = {
        'terms_version': call.condizioni_versione,
        'choice_version': SLEEP_TERMS_VERSION,
        'choice': choice, 'label': SLEEP_START_OPTIONS.get(
            choice, 'Periodo di attesa già trascorso' if choice == 'elapsed' else 'Autorizzazioni precedenti conservate'),
        'declaration': declaration, 'recorded_at': recorded_at.isoformat(),
        'previous_early_start': call.avvio_anticipato,
        'previous_early_start_at': call.avvio_anticipato_accettato_il.isoformat() if call.avvio_anticipato_accettato_il else None,
    }
    record = SleepContractRecord(
        sleep_call_id=call.id, kind='start_choice', terms_version=call.condizioni_versione,
        recorded_at=recorded_at, snapshot_json=json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
    )
    db.session.add(record)
    return record


def freeze_questionnaire_consent(call, *, health_data, marketing, recorded_at):
    """Store questionnaire consent proof separately from the clinical answers."""
    snapshot = {
        'record_type': 'questionnaire_privacy_consent',
        'source': 'questionnaire_sonno',
        'recorded_at': recorded_at.isoformat(),
        'health_data_consent': bool(health_data),
        'health_data_consent_text': (
            'Ho letto l’informativa privacy e acconsento esplicitamente al trattamento '
            'dei dati personali e sanitari inseriti per contestualizzare la consulenza educativa.'
        ),
        'marketing_consent': bool(marketing),
        'marketing_consent_text': (
            'Desidero ricevere aggiornamenti su corsi e servizi. '
            'Consenso facoltativo e revocabile.'
        ),
        'privacy_notice_url': '/privacy',
    }
    record = SleepContractRecord(
        sleep_call_id=call.id,
        kind='privacy_consent',
        terms_version=None,
        recorded_at=recorded_at,
        snapshot_json=json.dumps(snapshot, ensure_ascii=False, sort_keys=True),
    )
    db.session.add(record)
    return record


def latest_start_record(call):
    return db.session.execute(db.select(SleepContractRecord).filter_by(
        sleep_call_id=call.id, kind='start_choice',
    ).order_by(SleepContractRecord.id.desc())).scalars().first()
