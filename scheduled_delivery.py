"""Durable, recipient-specific reminders and birth-course communications."""
from datetime import datetime, timezone
import hashlib
import hmac
import json
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy import false, select, update
from sqlalchemy.exc import IntegrityError

from studio_models import (
    AgendaDelivery, CourseReminder, IscrizioneCorso, IncontroAccompagnamento,
    SleepFollowupCall, db, utc_now,
)

ACTIONS = {
    'reminder_course', 'reminder_meeting', 'reminder_open_day', 'reminder_questionnaire',
    'reminder_appointment', 'reminder_call_24', 'reminder_call_2',
    'followup_call_24', 'followup_call_2',
    'birth_enrollment', 'birth_calendar', 'birth_meeting_update',
}


def digest(value):
    key = current_app.secret_key
    key = key.encode() if isinstance(key, str) else key
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def recipient(record, action, context):
    """Resolve an opaque recipient selector against current authorized records."""
    if isinstance(record, IncontroAccompagnamento):
        if context.get('registration_id'):
            item = db.session.get(IscrizioneCorso, context['registration_id'], populate_existing=True)
            if (not item or item.archiviata_il or item.dati_anonimizzati_il
                    or item.stato in {'Annullato', 'Lista attesa', 'Invitato'}
                    or item.percorso_accompagnamento_id != record.percorso_id):
                return None
            emails = [item.email]
        else:
            emails = record.percorso.reminder_emails or []
    elif isinstance(record, SleepFollowupCall):
        program = record.participant.program
        email = program.source_call.email if program.source_call else (
            program.family_persona.email if program.family_persona else None
        )
        if program.source_call and program.source_call.dati_anonimizzati_il:
            email = None
        if program.family_persona and program.family_persona.dati_anonimizzati_il:
            email = None
        emails = [email]
    else:
        emails = [record.email]
        if action == 'reminder_course':
            emails.append(record.extra_dict().get('second_email'))
    return next((email for email in emails if email and
                 hmac.compare_digest(digest(email.strip().lower()), context['recipient'])), None)


def signature(record, action, context):
    fields = ('id', 'creato_il', 'stato', 'data', 'ora', 'duration_minutes', 'nome',
              'servizio', 'archiviato_il', 'archiviata_il', 'dati_anonimizzati_il')
    values = [getattr(record, field, None) for field in fields]
    values.append(recipient(record, action, context))
    if isinstance(record, SleepFollowupCall):
        values.extend([record.scheduled_at, record.status, record.duration_minutes,
                       record.completed_at, record.participant.program.status])
    if isinstance(record, IscrizioneCorso):
        values.extend([record.corso_id, record.percorso_accompagnamento_id, record.tipo_richiesta])
        course = record.corso
        if course and not action.startswith('birth_'):
            values.extend([course.data, course.ora, course.luogo, course.titolo, course.stato,
                           course.archiviato_il, course.questionnaire_deadline])
        if action == 'reminder_questionnaire':
            values.append(bool(record.extra_dict().get('questionnaire_received')))
        if action in {'birth_enrollment', 'birth_calendar'}:
            state = record.extra_dict().get('birth_enrollment', {})
            values.extend([state.get('outcome'), state.get('series_id'), state.get('status')])
            if action == 'birth_calendar':
                from studio_models import PercorsoAccompagnamento
                series = db.session.get(PercorsoAccompagnamento, state.get('series_id'))
                values.append(None if not series else [series.titolo, series.stato,
                    bool(record.email and record.email.strip().lower() in [e.strip().lower() for e in series.reminder_emails or []]),
                    [(m.id, m.data, m.ora, m.end_time, m.tema, m.luogo) for m in
                     sorted(series.incontri, key=lambda m: (m.numero, m.id)) if not m.archiviato_il]])
    if isinstance(record, IncontroAccompagnamento):
        values.extend([record.percorso_id, record.numero, record.tema, record.professionista,
                       record.end_time, record.luogo, record.percorso.titolo, record.percorso.stato])
    return digest(json.dumps(values, default=str, sort_keys=True))


def invalid(record, action, context, now):
    if not recipient(record, action, context):
        return True
    if context.get('expires_at') and now >= datetime.fromisoformat(context['expires_at']):
        return True
    if isinstance(record, IscrizioneCorso):
        if record.stato != 'Confermato':
            return True
        if record.corso and (record.corso.archiviato_il or record.corso.stato in {'Annullato', 'Concluso'}):
            # Birth enrollment can follow a completed open day.
            if not action.startswith('birth_'):
                return True
        if action == 'reminder_questionnaire' and record.extra_dict().get('questionnaire_received'):
            return True
        if action == 'birth_calendar':
            from studio_models import PercorsoAccompagnamento
            state = record.extra_dict().get('birth_enrollment', {})
            series = db.session.get(PercorsoAccompagnamento, state.get('series_id'))
            return (not series or series.stato in {'Annullato', 'Concluso', 'Archiviato'} or
                    not any(not m.archiviato_il and m.data >= now.date().isoformat() for m in series.incontri) or
                    record.email.strip().lower() not in [e.strip().lower() for e in series.reminder_emails or []])
    elif isinstance(record, SleepFollowupCall):
        delivery_time = now
        if delivery_time.tzinfo is None:
            delivery_time = delivery_time.replace(tzinfo=timezone.utc)
        today = delivery_time.astimezone(ZoneInfo('Europe/Rome')).date()
        return not sleep_followup_is_active(record, today=today)
    elif isinstance(record, IncontroAccompagnamento):
        return record.percorso.stato in {'Annullato', 'Concluso', 'Archiviato'}
    else:
        return record.stato not in {'Confermato', 'Confermata'}
    return False


def sleep_followup_participant_is_active(participant, *, today=None):
    """The commercial pathway can be active even if it has no family diary."""
    program = participant.program
    diary = participant.diary
    deadline = (diary.due_on or program.diary_due_on) if diary else program.diary_due_on
    today = today or datetime.now(ZoneInfo('Europe/Rome')).date()
    return bool(
        program.status == 'active'
        and (diary.status == 'active' if diary else not program.diary_enabled)
        and deadline is not None and deadline > today
    )


def sleep_followup_is_active(followup, *, today=None):
    """Use one effective-date rule before queueing and immediately before send."""
    return followup.status == 'scheduled' and sleep_followup_participant_is_active(
        followup.participant, today=today,
    )


def enqueue(record, action, email, occurrence, *, expires_at=None, legacy_key=None, event_date=None, **details):
    """Reserve a deterministic key and intent in the caller's transaction."""
    if not email:
        return None
    db.session.flush()
    if db.session.get_bind().dialect.name == 'sqlite':
        db.session.execute(AgendaDelivery.__table__.update().where(false()).values(id=AgendaDelivery.id))
    context = dict(details, recipient=digest(email.strip().lower()))
    if expires_at:
        context['expires_at'] = expires_at.isoformat()
    created_at = getattr(record, 'creato_il', None) or getattr(record, 'created_at', None)
    key = digest(f'{type(record).__name__}|{record.id}|{created_at}|{action}|{occurrence}|{context["recipient"]}')[:32]
    existing = db.session.scalar(select(AgendaDelivery).where(
        AgendaDelivery.batch == key, AgendaDelivery.action == action))
    if existing is not None:
        # Obsolete means the handler was never invoked. Keep uncertain and
        # completed deliveries terminal until an operator explicitly acts.
        identity = db.session.scalar(update(AgendaDelivery).where(
            AgendaDelivery.id == existing.id, AgendaDelivery.state == 'obsolete',
        ).values(state='pending', context=context, fingerprint=signature(record, action, context),
                 available_at=utc_now()).returning(AgendaDelivery.id))
        return key if identity is not None else None
    if legacy_key and db.session.get(CourseReminder, legacy_key):
        return None
    try:
        with db.session.begin_nested():
            if legacy_key:
                db.session.add(CourseReminder(delivery_key=legacy_key, event_date=event_date))
            db.session.add(AgendaDelivery(batch=key, action=action, entity=type(record).__name__, entity_id=record.id,
                fingerprint=signature(record, action, context), context=context,
                available_at=utc_now()))
            db.session.flush()
    except IntegrityError:
        # Only a known duplicate is recoverable. Other constraint failures surface.
        if not db.session.scalar(select(AgendaDelivery.id).where(AgendaDelivery.batch == key, AgendaDelivery.action == action)) and not (legacy_key and db.session.get(CourseReminder, legacy_key)):
            raise
        return None
    return key


def send(key, action, handler, *, now=None):
    if key is None:
        return False
    from agenda_delivery import deliver
    return deliver(key, action, handler, now=now)


def send_action(record, action, context, env):
    email = recipient(record, action, context)
    if not email:
        return False
    if action.startswith('reminder_call_'):
        hours = 24 if action.endswith('24') else 2
        ok = env['invia_email_promemoria_call_sonno'](record, hours)
        if ok:
            setattr(record, f'promemoria_email_{hours}h_il', utc_now())
            db.session.commit()
        return ok
    if action.startswith('followup_call_'):
        hours = 24 if action.endswith('_24') else 2
        ok = env['invia_email_promemoria_followup_sonno'](record, hours)
        if ok:
            setattr(record, f'reminder_{hours}h_sent_at', utc_now())
            db.session.commit()
        return ok
    if action == 'reminder_appointment':
        return env['send_appointment_reminder_message'](record)
    if action in {'birth_enrollment', 'birth_calendar'}:
        body = 'La tua adesione al percorso nascita è confermata. Le date saranno comunicate appena disponibili.'
        kind = 'enrollment_email' if action == 'birth_enrollment' else 'calendar_email'
        if action == 'birth_calendar':
            from studio_models import PercorsoAccompagnamento
            series = db.session.get(PercorsoAccompagnamento, record.extra_dict()['birth_enrollment']['series_id'])
            body = 'La tua adesione al percorso nascita è confermata.\n' + '\n'.join(
                f'{m.numero}. {m.data} {m.ora or ""} · {m.tema} · {m.luogo or ""}' for m in env['_incontri_percorso'](series))
        subject, body = 'Conferma adesione percorso nascita', body + '\n\n' + env['_firma_email_studio']()
    elif action == 'reminder_questionnaire':
        subject = 'Promemoria questionario · Incontro sul sonno infantile'
        body = 'Lo Studio attende ancora il questionario. Il tuo posto resta confermato. Le domande ricevute dopo la scadenza non saranno trattate in questa edizione.'
    elif action == 'reminder_open_day':
        subject = 'Promemoria open day nascita'
        body = f'Ti aspettiamo all’open day.\n{env["_etichetta_data_corso"](record.corso)}\nPer annullare, apri il link e conferma: {env["open_day_cancellation_url"](record)}\n\n{env["_firma_email_studio"]()}'
    elif action == 'birth_meeting_update':
        subject = f'Aggiornamento incontro · {record.percorso.titolo}'
        if context.get('registration_id'):
            item = db.session.get(IscrizioneCorso, context['registration_id'])
            body = (f'Buongiorno {item.nome},\n\nl’incontro {record.numero} è stato aggiornato: '
                    f'{record.data} alle {record.ora or "orario da definire"}, tema “{record.tema}”.\n\nStudio infermieristico')
        else:
            body = f'{record.tema} · {env["_formatta_data_corso"](record.data)} · {record.ora}–{record.end_time} · {record.luogo}'
    else:
        if action == 'reminder_course':
            course = record.corso
            title, details = course.titolo, env['_etichetta_data_corso'](course)
            practical = course.tipo == 'bls-d'
        else:
            title = f'{record.percorso.titolo} · {record.tema}'
            details = f'{env["_formatta_data_corso"](record.data)} · {record.ora or ""}–{record.end_time or ""} · {record.luogo or ""}'
            practical = False
        subject = f'Promemoria · {title}'
        body = f'Ti ricordiamo l’appuntamento per {title}.\n{details}\n'
        if practical:
            body += 'Indossa abiti comodi per le manovre e le esercitazioni pratiche.\n'
        body += '\n' + env['_firma_email_studio']()
    env['_invia_email_tracciata'](env['Message'](subject=subject, recipients=[email], body=body), type(record).__name__, record.id)
    if action in {'birth_enrollment', 'birth_calendar'}:
        from birth_course_operations import evidence, store
        state = evidence(record)
        state[kind] = 'sent'
        store(record, state)
        db.session.commit()
    elif action == 'reminder_questionnaire':
        extra = record.extra_dict()
        extra['questionnaire_reminder'] = utc_now().isoformat()
        record.dati_extra = json.dumps(extra, ensure_ascii=False)
        db.session.commit()
    return True


LABELS = {
    'reminder_course': 'Promemoria corso',
    'reminder_meeting': 'Promemoria incontro del percorso nascita',
    'reminder_open_day': 'Promemoria open day 24 ore',
    'reminder_questionnaire': 'Promemoria questionario sonno',
    'reminder_appointment': 'Promemoria appuntamento 24 ore',
    'reminder_call_24': 'Promemoria call sonno 24 ore',
    'reminder_call_2': 'Promemoria call sonno 2 ore',
    'followup_call_24': 'Promemoria follow-up sonno 24 ore',
    'followup_call_2': 'Promemoria follow-up sonno 2 ore',
    'birth_enrollment': 'Conferma adesione al percorso nascita',
    'birth_calendar': 'Calendario del percorso nascita',
    'birth_meeting_update': 'Aggiornamento incontro del percorso nascita',
}
