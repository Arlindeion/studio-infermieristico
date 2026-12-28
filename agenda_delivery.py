"""Transactional intents and conservative recovery for booking notifications."""

from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import logging
from uuid import uuid4
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy import select, update

from post_commit_effects import run_post_commit_effect
from studio_models import (
    AgendaDelivery, Appuntamento, CallSonno, IscrizioneCorso, IncontroAccompagnamento,
    SleepFollowupCall, Corso, RegistroEvento, db, utc_now,
)


MODELS = {'Appuntamento': Appuntamento, 'CallSonno': CallSonno, 'IscrizioneCorso': IscrizioneCorso, 'IncontroAccompagnamento': IncontroAccompagnamento, 'SleepFollowupCall': SleepFollowupCall, 'Corso': Corso}
import scheduled_delivery
import course_calendar

CALENDAR_ACTIONS = ('sync', 'delete')
ACTION_LABELS = {
    'sync': 'Sincronizzazione Calendar', 'delete': 'Rimozione da Calendar',
    'receipt': 'Email di ricezione', 'alert': 'Email allo studio',
    'confirm': 'Email di conferma', 'move': 'Email di spostamento',
    'cancel': 'Email di annullamento',
    'recovery_invite': 'Email di invito al recupero',
    'withdrawal': 'Email di conferma disdetta',
    'edition_cancel': 'Email di annullamento edizione',
    'course_update': 'Email di aggiornamento corso',
    'course_cancel': 'Email di annullamento iscrizione',
    'course_move': 'Email di spostamento iscrizione',
}
ACTION_LABELS.update(scheduled_delivery.LABELS)
RETRY_DELAYS = (1, 5, 15)
CLAIM_LIMIT = timedelta(minutes=10)
logger = logging.getLogger(__name__)
_connect_failure = ContextVar('agenda_connect_failure', default=False)


def mark_not_submitted():
    """Only when the helper knows no external write has started."""
    _connect_failure.set(True)


def mark_connection_rejected():
    """Only for failures known to precede SMTP message submission."""
    mark_not_submitted()


def fingerprint(record):
    # Avoid storing the recipient, booking details or message body in the queue.
    fields = ('creato_il', 'stato', 'data', 'ora', 'duration_minutes', 'email', 'nome',
              'telefono', 'servizio', 'note', 'persona_id', 'dati_anonimizzati_il',
              'archiviato_il', 'archiviata_il')
    values = [getattr(record, field, None) for field in fields]
    if isinstance(record, IscrizioneCorso):
        extra = record.extra_dict()
        if 'nexi_payment' in extra:
            extra['nexi_payment'].pop('email_status', None)
        values.extend([record.corso_id, record.percorso_accompagnamento_id,
                       record.corso_titolo, record.data_corso, record.partecipazione,
                       record.posti, record.tipo_richiesta, extra])
        course = record.corso
        if course:
            values.extend([course.data, course.ora, course.luogo, course.titolo,
                           course.stato, course.archiviato_il])
    if isinstance(record, SleepFollowupCall):
        diary = record.participant.diary
        values.extend([record.scheduled_at, record.duration_minutes, record.status,
                       record.completed_at, record.participant.program.status,
                       diary.status if diary else None,
                       diary.due_on if diary else record.participant.program.diary_due_on])
    if isinstance(record, Corso):
        values.extend([record.titolo, record.tipo, record.descrizione, record.luogo, record.durata_ore])
    elif isinstance(record, IncontroAccompagnamento):
        values.extend([record.percorso_id, record.numero, record.tema, record.professionista,
                       record.end_time, record.luogo, record.percorso.titolo, record.percorso.stato,
                       record.percorso.reminder_emails is not None])
    value = json.dumps(values, default=str, sort_keys=isinstance(record, IscrizioneCorso))
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


class DeliveryBatch:
    """One idempotency key per action in a committed booking change."""

    def __init__(self):
        self.key = uuid4().hex

    def enqueue(self, record, *actions, context=None):
        db.session.flush()
        entity = type(record).__name__
        signature = fingerprint(record)
        # A later booking change supersedes obsolete unsent messages, even
        # when the user eventually moves back to the original time.
        db.session.execute(update(AgendaDelivery).where(
            AgendaDelivery.entity == entity, AgendaDelivery.entity_id == record.id,
            AgendaDelivery.state == 'pending', AgendaDelivery.fingerprint != signature,
            (AgendaDelivery.action.in_(CALENDAR_ACTIONS) if course_calendar.supported(record)
             else AgendaDelivery.action.notin_(scheduled_delivery.ACTIONS)),
        ).values(state='obsolete'))
        for action in actions:
            db.session.add(AgendaDelivery(
                batch=self.key, entity=entity, entity_id=record.id, action=action,
                fingerprint=signature, context=context, available_at=utc_now() + timedelta(minutes=1),
            ))


def _review(row, message):
    row.state = 'review'
    db.session.add(RegistroEvento(
        categoria='agenda_delivery', esito='avviso', messaggio=f'{ACTION_LABELS[row.action]}. {message}',
        entita_tipo=row.entity, entita_id=row.entity_id,
        dettagli=json.dumps({'delivery_id': row.id, 'action': row.action}),
    ))


def _claim(batch, action, now, recovering):
    if not course_calendar.claim_allowed(db.session, batch, action):
        db.session.rollback()
        return None
    criteria = [
        AgendaDelivery.batch == batch, AgendaDelivery.action == action,
        AgendaDelivery.state == 'pending',
    ]
    if recovering:
        criteria.append(AgendaDelivery.available_at <= now)
    elif action in scheduled_delivery.ACTIONS:
        criteria.append((AgendaDelivery.attempts == 0) | (AgendaDelivery.available_at <= now))
    else:
        criteria.append(AgendaDelivery.attempts == 0)
    identity = db.session.scalar(update(AgendaDelivery).where(*criteria).values(
        state='sending', attempts=AgendaDelivery.attempts + 1, available_at=now + CLAIM_LIMIT,
    ).returning(AgendaDelivery.id))
    db.session.commit()
    return identity


def deliver(batch, action, handler, *, recovering=False, now=None):
    """Claim before I/O. A lost acknowledgement must never trigger blind replay."""
    if db.session.new or db.session.dirty or db.session.deleted:
        raise RuntimeError('Delivery requires a clean session.')
    try:
        now = now or utc_now()
        identity = _claim(batch, action, now, recovering)
        if identity is None:
            return False
        row = db.session.get(AgendaDelivery, identity)
        record = db.session.get(MODELS[row.entity], row.entity_id, populate_existing=True)
        inactive_sleep_followup = False
        if isinstance(record, SleepFollowupCall) and action != 'delete':
            delivery_time = now
            if delivery_time.tzinfo is None:
                delivery_time = delivery_time.replace(tzinfo=timezone.utc)
            inactive_sleep_followup = not scheduled_delivery.sleep_followup_is_active(
                record, today=delivery_time.astimezone(ZoneInfo('Europe/Rome')).date(),
            )
        if (record is None or getattr(record, 'dati_anonimizzati_il', None) or
                inactive_sleep_followup or
                (getattr(record, 'archiviato_il', None) and not
                 (course_calendar.supported(record) and action == 'delete')) or
                (course_calendar.invalid(record, action) if course_calendar.supported(record) and action in CALENDAR_ACTIONS else False) or
                (getattr(record, 'archiviata_il', None) and action != 'course_cancel') or
                (scheduled_delivery.invalid(record, action, row.context or {}, now) if action in scheduled_delivery.ACTIONS else False) or
                not hmac.compare_digest(row.fingerprint,
                    scheduled_delivery.signature(record, action, row.context or {})
                    if action in scheduled_delivery.ACTIONS else fingerprint(record))):
            row.state = 'obsolete'
            db.session.commit()
            return False
        if recovering and (((action not in scheduled_delivery.ACTIONS or not (row.context or {}).get('expires_at'))
                           and now - row.created_at > timedelta(days=1)) or
                           (action in CALENDAR_ACTIONS and
                            record.sincronizzazione in {'difforme', 'eliminato_esternamente'} and not (row.context or {}).get('force'))):
            _review(row, 'Notifica sospesa per scadenza o conflitto Calendar. Verifica la pratica.')
            db.session.commit()
            return False

        def report(error_type):
            db.session.add(RegistroEvento(
                categoria='google_calendar' if action in CALENDAR_ACTIONS else 'email',
                esito='errore', messaggio='Operazione salvata. Verificare la notifica prima di ripeterla.',
                entita_tipo=row.entity, entita_id=row.entity_id,
                dettagli=json.dumps({'errore': error_type, 'delivery_id': identity}),
            ))
            db.session.commit()

        token = _connect_failure.set(False)
        try:
            ok = run_post_commit_effect(db.session, lambda: (handler(record, action, row.context or {})
                         if isinstance(record, IscrizioneCorso) or course_calendar.supported(record) or action in scheduled_delivery.ACTIONS else handler(record, action)), report)
            retry = _connect_failure.get()
        finally:
            _connect_failure.reset(token)
        db.session.refresh(row, with_for_update=True)
        if row.state != 'sending':
            db.session.rollback()
            return False
        if ok:
            row.state = 'done'
        elif retry and row.attempts <= len(RETRY_DELAYS):
            row.state = 'pending'
            row.available_at = utc_now() + timedelta(minutes=RETRY_DELAYS[row.attempts - 1])
        else:
            _review(row, 'Verifica l’esito prima di ripetere l’operazione.')
        db.session.commit()
        return ok
    except Exception as error:
        db.session.rollback()
        logger.error('Agenda delivery interrupted (%s)', type(error).__name__)
        return False


def recover(handler, limit=50):
    if db.session.new or db.session.dirty or db.session.deleted:
        raise RuntimeError('Recovery requires a clean session.')
    now = utc_now()
    stale = select(AgendaDelivery.id).where(
        AgendaDelivery.state == 'sending', AgendaDelivery.available_at <= now,
    ).order_by(AgendaDelivery.id).limit(limit).with_for_update(skip_locked=True)
    expired = db.session.scalars(update(AgendaDelivery).where(
        AgendaDelivery.id.in_(stale), AgendaDelivery.state == 'sending',
        AgendaDelivery.available_at <= now,
    ).values(state='review').returning(AgendaDelivery)).all()
    for row in expired:
        _review(row, 'Invio interrotto con esito incerto. Verifica prima di ripetere l’operazione.')
    db.session.execute(db.delete(AgendaDelivery).where(
        AgendaDelivery.created_at < now - timedelta(days=30),
        AgendaDelivery.state.in_(['done', 'obsolete', 'resolved']),
    ))
    db.session.commit()
    due = db.session.execute(select(AgendaDelivery.batch, AgendaDelivery.action).where(
        AgendaDelivery.state == 'pending', AgendaDelivery.available_at <= now,
    ).order_by(AgendaDelivery.available_at, AgendaDelivery.id).limit(limit)).all()
    return sum(deliver(batch, action, handler, recovering=True) for batch, action in due)
