"""Application operations for manually managed sleep programs."""

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import logging
import secrets
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError

from studio_models import (
    AgendaDelivery, EmailOperativa, Persona, SleepDiary, SleepDiaryArchive,
    SleepFamilyAccess, SleepFollowupCall, SleepFollowupGoal, SleepProgram,
    SleepProgramChild, SleepProgramDocument, SleepDiaryPhase,
)
from studio_models.base import db, utc_now
from sleep_diary_schedule import DiaryRetention, DiarySchedule
from sleep_diary_pdf import build_sleep_diary_pdf
from sleep_diary_questions import QUESTION_BY_ID, build_custom_questions, build_creation_questions


class SleepProgramValidationError(ValueError):
    """Raised when a sleep program cannot be created from the supplied data."""


logger = logging.getLogger(__name__)


def _rome_date(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ZoneInfo('Europe/Rome')).date()


def _create_diary_archive(diary):
    pdf_content = build_sleep_diary_pdf(diary.participant)
    archive = diary.archive
    if archive is None:
        archive = SleepDiaryArchive(diary=diary)
        db.session.add(archive)
    archive.pdf_content = pdf_content
    archive.sha256 = hashlib.sha256(pdf_content).hexdigest()
    archive.generated_at = utc_now()
    return archive


def _lock_program_family_access(program_id):
    """Use the family access row as the first lock for diary lifecycle writes.

    Family diary submissions claim this row before claiming a diary. Closing or
    expiring a diary must use the same order, otherwise PostgreSQL can deadlock
    when a save and an admin/lifecycle transition overlap.
    """
    return SleepFamilyAccess.query.filter_by(
        sleep_program_id=program_id,
    ).with_for_update().one_or_none()


def _purge_participant_content(participant):
    document_ids = [document.id for document in participant.plan_documents]
    followup_ids = [followup.id for followup in participant.followup_calls]
    for entity_type, entity_ids in (
        ('SleepProgramDocument', document_ids),
        ('SleepFollowupCall', followup_ids),
    ):
        if not entity_ids:
            continue
        EmailOperativa.query.filter(
            EmailOperativa.entita_tipo == entity_type,
            EmailOperativa.entita_id.in_(entity_ids),
        ).delete(synchronize_session=False)
        AgendaDelivery.query.filter(
            AgendaDelivery.entity == entity_type,
            AgendaDelivery.entity_id.in_(entity_ids),
        ).delete(synchronize_session=False)
    SleepProgramDocument.query.filter_by(program_child_id=participant.id).delete(
        synchronize_session=False,
    )
    SleepFollowupCall.query.filter_by(program_child_id=participant.id).delete(
        synchronize_session='fetch',
    )
    SleepFollowupGoal.query.filter_by(program_child_id=participant.id).delete(
        synchronize_session=False,
    )
    SleepDiaryPhase.query.filter_by(program_child_id=participant.id).delete(
        synchronize_session=False,
    )
    participant.admin_followup_note = None
    participant.admin_followup_note_updated_at = None
    participant.family_guidance_draft = None
    participant.family_guidance_published = None
    participant.family_guidance_updated_at = None
    participant.family_guidance_published_at = None
    participant.self_assessment_question_ids = None
    participant.self_assessment_custom_questions = None
    participant.published_sleep_indicator_ids = None
    participant.published_sleep_indicator_period_days = None
    participant.content_purged_at = utc_now()


def participant_content_expired(participant, *, today=None):
    """Keep the terminal deletion state even after the diary row is removed."""
    today = today or datetime.now(ZoneInfo('Europe/Rome')).date()
    if participant.content_purged_at is not None or participant.program.status == 'archived':
        return True
    deadline = (participant.diary.delete_after if participant.diary is not None
                else participant.program.delete_after)
    return deadline is not None and deadline <= today


def _active_person(person_id, *, label):
    if not isinstance(person_id, int) or isinstance(person_id, bool):
        raise SleepProgramValidationError(f'{label} must identify a person.')
    person = db.session.get(Persona, person_id)
    if person is None or person.dati_anonimizzati_il is not None:
        raise SleepProgramValidationError(f'{label} was not found or is unavailable.')
    return person


def create_manual_program(
    *, family_persona_id, child_persona_ids, formula=None, started_on=None, diary_due_on=None,
    agreed_amount_cents=None, diary_enabled=False, self_assessment_question_ids=(),
    custom_question_text='', fonte_dichiarata=None, question_form=None,
):
    """Create a manual program and its child-specific draft diaries atomically."""
    _active_person(family_persona_id, label='Family contact')
    child_ids = tuple(child_persona_ids)
    if not child_ids or len(set(child_ids)) != len(child_ids):
        raise SleepProgramValidationError('Select one or more distinct children.')
    for child_id in child_ids:
        _active_person(child_id, label='Child')
    question_ids = tuple(self_assessment_question_ids or ())
    if len(set(question_ids)) != len(question_ids) or any(
        not isinstance(item, str) or item not in QUESTION_BY_ID for item in question_ids
    ):
        raise SleepProgramValidationError('One or more selected diary questions are unavailable.')
    if started_on is not None and not isinstance(started_on, date):
        raise SleepProgramValidationError('Start date must be a calendar date.')
    if diary_due_on is not None and not isinstance(diary_due_on, date):
        raise SleepProgramValidationError('Diary deadline must be a calendar date.')
    if diary_enabled and (
        diary_due_on is None
        or diary_due_on <= datetime.now(ZoneInfo('Europe/Rome')).date()
    ):
        raise SleepProgramValidationError('An active family diary needs a future deadline.')
    if agreed_amount_cents is not None and (
        not isinstance(agreed_amount_cents, int) or isinstance(agreed_amount_cents, bool)
        or agreed_amount_cents < 0
    ):
        raise SleepProgramValidationError('Agreed amount must be a non-negative integer in cents.')
    if fonte_dichiarata not in {None, '', 'non_indicata'} and fonte_dichiarata not in {
        'instagram', 'facebook', 'tiktok', 'google', 'passaparola', 'professionista',
        'percorso_nascita', 'altra_attivita_studio', 'cliente_studio', 'altro',
    }:
        raise SleepProgramValidationError('Indica una provenienza disponibile.')

    program = SleepProgram(
        family_persona_id=family_persona_id,
        origin='manual',
        formula=formula,
        status='active' if diary_enabled else 'draft',
        diary_enabled=diary_enabled,
        started_on=started_on,
        diary_due_on=diary_due_on,
        agreed_amount_cents=agreed_amount_cents,
        fonte_dichiarata=None if fonte_dichiarata in {'', 'non_indicata'} else fonte_dichiarata,
    )
    db.session.add(program)
    try:
        db.session.flush()
        for child_id in child_ids:
            participant = SleepProgramChild(
                program=program,
                child_persona_id=child_id,
                self_assessment_question_ids=json.dumps(sorted(question_ids)) if question_ids else None,
            )
            db.session.add(participant)
            db.session.flush()
            custom_questions = (
                build_creation_questions(question_form, participant.id)
                if question_form is not None else build_custom_questions(custom_question_text, participant.id)
            )
            if custom_questions:
                participant.self_assessment_custom_questions = json.dumps(
                    custom_questions, ensure_ascii=False,
                )
            if diary_enabled:
                db.session.add(SleepDiary(
                    participant=participant,
                    status='active',
                    activated_at=utc_now(),
                ))
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return program


def get_or_create_program_for_call(
    call, *, child_persona_ids, diary_enabled=False, self_assessment_question_ids=(),
    custom_question_text='', questionnaire_child_persona_id=None, question_form=None,
    allow_manual=False, manual_formula=None, started_on=None, diary_due_on=None,
    agreed_amount_cents=None, fonte_dichiarata=None,
):
    """Link a completed site call to one program without duplicating it on retry."""
    existing = db.session.query(SleepProgram).filter_by(source_call_id=call.id).one_or_none()
    if existing is not None:
        return existing, False
    paid = bool(call.pagamento_confermato_il and call.formula_scelta)
    if not paid and not (allow_manual and call.stato == 'Conclusa'):
        raise SleepProgramValidationError('La call deve essere conclusa oppure avere un pagamento confermato.')
    if not call.persona_id:
        raise SleepProgramValidationError('Link the verified family contact first.')
    _active_person(call.persona_id, label='Family contact')
    child_ids = tuple(child_persona_ids)
    if not child_ids or len(set(child_ids)) != len(child_ids):
        raise SleepProgramValidationError('Select one or more distinct children.')
    for child_id in child_ids:
        _active_person(child_id, label='Child')
    if call.questionario:
        if questionnaire_child_persona_id is None and len(child_ids) == 1:
            questionnaire_child_persona_id = child_ids[0]
        if questionnaire_child_persona_id not in child_ids:
            raise SleepProgramValidationError(
                'Select which child the completed questionnaire describes.'
            )
    question_ids = tuple(self_assessment_question_ids or ())
    if len(set(question_ids)) != len(question_ids) or any(
        not isinstance(item, str) or item not in QUESTION_BY_ID for item in question_ids
    ):
        raise SleepProgramValidationError('One or more selected diary questions are unavailable.')
    if not paid and diary_enabled and (diary_due_on is None or diary_due_on <= datetime.now(ZoneInfo('Europe/Rome')).date()):
        raise SleepProgramValidationError('Per attivare il diario indica una scadenza futura.')

    submitted_on = _rome_date(call.questionario.compilato_il) if call.questionario else None
    program = SleepProgram(
        family_persona_id=call.persona_id,
        source_call=call,
        origin='online' if paid else 'manual',
        formula=call.formula_scelta if paid else manual_formula,
        status='active' if diary_enabled else 'draft',
        diary_enabled=diary_enabled,
        questionnaire_submitted_on=submitted_on,
        started_on=started_on,
        diary_due_on=(DiarySchedule.from_questionnaire(submitted_on).suspend_on
                      if paid and submitted_on and call.formula_scelta in {'percorso', 'affiancamento'}
                      else diary_due_on),
        agreed_amount_cents=call.prezzo_centesimi if paid else agreed_amount_cents,
        fonte_dichiarata=fonte_dichiarata,
    )
    db.session.add(program)
    try:
        db.session.flush()
        for child_id in child_ids:
            participant = SleepProgramChild(
                program=program, child_persona_id=child_id,
                self_assessment_question_ids=json.dumps(sorted(question_ids)) if question_ids else None,
            )
            db.session.add(participant)
            db.session.flush()
            if (call.questionario
                    and child_id == questionnaire_child_persona_id):
                call.questionario.sleep_program_child_id = participant.id
            custom_questions = (
                build_creation_questions(question_form, participant.id)
                if question_form is not None else build_custom_questions(custom_question_text, participant.id)
            )
            if custom_questions:
                participant.self_assessment_custom_questions = json.dumps(
                    custom_questions, ensure_ascii=False,
                )
            if diary_enabled:
                db.session.add(SleepDiary(
                    participant=participant,
                    status='active',
                    activated_at=utc_now(),
                ))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        existing = db.session.query(SleepProgram).filter_by(source_call_id=call.id).one_or_none()
        if existing is not None:
            return existing, False
        raise
    except Exception:
        db.session.rollback()
        raise
    return program, True


def record_questionnaire_submission(call, submitted_at, questionnaire=None):
    """Set the ordinary pathway deadline when its source questionnaire arrives."""
    program = SleepProgram.query.filter_by(source_call_id=call.id).one_or_none()
    if program is None:
        return None
    submitted_on = _rome_date(submitted_at)
    if program.questionnaire_submitted_on is None:
        program.questionnaire_submitted_on = submitted_on
    if (program.diary_due_on is None
            and program.formula in {'percorso', 'affiancamento'}):
        program.diary_due_on = DiarySchedule.from_questionnaire(submitted_on).suspend_on
    questionnaire = questionnaire or call.questionario
    if questionnaire is not None and questionnaire.sleep_program_child_id is None:
        child_name = questionnaire.risposte_dict().get('nome_bambino', '').strip().casefold()
        matches = [
            participant for participant in program.children
            if child_name and participant.child_persona.nome_completo.strip().casefold() == child_name
        ]
        if len(matches) == 1:
            questionnaire.sleep_program_child_id = matches[0].id
        elif len(program.children) == 1:
            questionnaire.sleep_program_child_id = program.children[0].id
    return program


def assign_questionnaire_to_participant(program, participant):
    """Assign a call questionnaire to its child and mirror that child's retention date."""
    if participant.program is not program or program.source_call is None:
        raise SleepProgramValidationError('The child does not belong to this questionnaire pathway.')
    if participant_content_expired(participant):
        raise SleepProgramValidationError('The retention period of this child has ended.')
    questionnaire = program.source_call.questionario
    if questionnaire is None:
        raise SleepProgramValidationError('There is no completed questionnaire to assign.')
    if questionnaire.sleep_program_child_id not in (None, participant.id):
        raise SleepProgramValidationError('The questionnaire is already assigned to another child.')
    questionnaire.sleep_program_child_id = participant.id
    questionnaire.delete_after = (
        participant.diary.delete_after if participant.diary else program.delete_after
    )
    return questionnaire


def manage_program_diaries(program, action, *, today=None, extension_days=None, new_deadline=None):
    """Apply an explicit admin transition to all child diaries in a program."""
    today = today or datetime.now(ZoneInfo('Europe/Rome')).date()
    diaries = [child.diary for child in program.children if child.diary is not None]
    if action == 'activate' and program.formula == 'mirata' and not program.diary_enabled and not diaries:
        if program.status == 'archived':
            raise SleepProgramValidationError('Archived programs cannot be reactivated.')
        if program.status == 'closed' and (
            program.closed_at is None or not DiaryRetention(program.closed_at.date()).can_reopen(today)
            or (program.delete_after is not None and today >= program.delete_after)
        ):
            raise SleepProgramValidationError('Closed programs can be reopened only within 30 days.')
        if program.status == 'suspended' and (
            program.diary_due_on is None or today > program.diary_due_on + timedelta(days=30)
        ):
            raise SleepProgramValidationError('Suspended programs can be reactivated only within 30 days.')
        deadline = new_deadline if new_deadline is not None else program.diary_due_on
        if not isinstance(deadline, date) or deadline <= today:
            raise SleepProgramValidationError('Set an explicit future pathway deadline before activation.')
        program.diary_due_on = deadline
        program.status = 'active'
        program.closed_at = None
        program.delete_after = None
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None:
            questionnaire.delete_after = None
        db.session.commit()
        return program
    if action == 'activate':
        if program.status == 'archived':
            raise SleepProgramValidationError('Archived programs cannot be reactivated.')
        if program.status == 'closed' and (
            program.closed_at is None
            or not DiaryRetention(program.closed_at.date()).can_reopen(today)
            or (program.delete_after is not None and today >= program.delete_after)
        ):
            raise SleepProgramValidationError('Closed programs can be reopened only within 30 days.')
        if any(
            diary.status == 'closed'
            and (
                diary.closed_at is None
                or not DiaryRetention(diary.closed_at.date()).can_reopen(today)
                or (diary.delete_after is not None and today >= diary.delete_after)
            )
            for diary in diaries
        ):
            raise SleepProgramValidationError('Closed diaries can be reopened only within 30 days.')
        if program.status == 'suspended' and (
            program.diary_due_on is None or today > program.diary_due_on + timedelta(days=30)
        ):
            raise SleepProgramValidationError('Suspended diaries can be reactivated only within 30 days.')
        needs_new_deadline = any(
            diary.status in {'suspended', 'closed'}
            or (diary.status == 'draft' and diary.due_on is None and program.diary_due_on is None)
            for diary in diaries
        )
        needs_new_deadline = needs_new_deadline or (
            program.diary_due_on is not None and program.diary_due_on <= today
        )
        if new_deadline is not None and (
            not isinstance(new_deadline, date) or new_deadline <= today
        ):
            raise SleepProgramValidationError('A reactivation deadline must be a future date.')
        if needs_new_deadline and new_deadline is None:
            raise SleepProgramValidationError('Set a new future diary deadline before reactivation.')
        _lock_program_family_access(program.id)
        existing_diary_ids = {diary.program_child_id for diary in diaries}
        for child in program.children:
            if child.content_purged_at is None and child.id not in existing_diary_ids:
                db.session.add(SleepDiary(participant=child, status='draft'))
        if program.children and not diaries:
            program.diary_enabled = True
        db.session.flush()
        diaries = [child.diary for child in program.children if child.diary is not None]
        for diary in diaries:
            if diary.status not in {'draft', 'suspended', 'closed'}:
                raise SleepProgramValidationError('Only draft or suspended diaries can be activated.')
            diary.status = 'active'
            diary.activated_at = diary.activated_at or utc_now()
            if new_deadline is not None:
                diary.due_on = new_deadline
            elif diary.due_on is None:
                diary.due_on = program.diary_due_on
            diary.suspended_at = None
            diary.closed_at = None
            diary.delete_after = None
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None:
            questionnaire.delete_after = None
        if new_deadline is not None:
            program.diary_due_on = new_deadline
        program.status = 'active'
        program.closed_at = None
        program.delete_after = None
    elif action == 'close':
        if program.status not in {'active', 'suspended'} or any(
            diary.status not in {'active', 'suspended'} for diary in diaries
        ):
            raise SleepProgramValidationError('Only an active or suspended program can be closed.')
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None and questionnaire.sleep_program_child_id is None:
            if len(program.children) == 1:
                questionnaire.sleep_program_child_id = program.children[0].id
            else:
                raise SleepProgramValidationError(
                    'Assign the questionnaire to the child it describes before closing this pathway.'
                )
        _lock_program_family_access(program.id)
        closed_at = datetime.combine(today, utc_now().time())
        program.closed_at = closed_at
        program.delete_after = DiaryRetention(today).delete_on
        for diary in diaries:
            diary.status = 'closed'
            diary.closed_at = closed_at
            diary.delete_after = DiaryRetention(today).delete_on
        db.session.flush()
        for diary in diaries:
            try:
                diary.archive = _create_diary_archive(diary)
            except Exception:
                logger.exception('Could not create administrative sleep diary archive for diary %s.', diary.id)
        program.status = 'closed'
        if questionnaire is not None:
            participant = next((
                child for child in program.children
                if child.id == questionnaire.sleep_program_child_id
            ), None)
            questionnaire.delete_after = (
                participant.diary.delete_after
                if participant and participant.diary else program.delete_after
            )
    elif action == 'extend':
        if not extension_days or extension_days < 1 or extension_days > 365:
            raise SleepProgramValidationError('Extension must be between 1 and 365 days.')
        if not program.diary_due_on:
            raise SleepProgramValidationError('Set an explicit diary deadline before extending it.')
        for diary in diaries:
            if diary.status != 'active':
                raise SleepProgramValidationError('Only active diaries can be extended.')
        program.diary_due_on += timedelta(days=extension_days)
        for diary in diaries:
            effective_deadline = diary.due_on or program.diary_due_on - timedelta(days=extension_days)
            diary.due_on = effective_deadline + timedelta(days=extension_days)
    elif action == 'extend_retention':
        if not extension_days or extension_days < 1 or extension_days > 365:
            raise SleepProgramValidationError('Retention extension must be between 1 and 365 days.')
        if not diaries and (
            program.status != 'closed' or program.closed_at is None
            or today > program.closed_at.date() + timedelta(days=30)
            or (program.delete_after is not None and today >= program.delete_after)
        ):
            raise SleepProgramValidationError(
                'Closed program retention can be extended only within 30 days of closure.'
            )
        if diaries and any(
            diary.status != 'closed' or diary.closed_at is None
            or today > diary.closed_at.date() + timedelta(days=30)
            or (diary.delete_after is not None and today >= diary.delete_after)
            for diary in diaries
        ):
            raise SleepProgramValidationError(
                'Closed diary retention can be extended only within 30 days of closure.'
            )
        if not diaries:
            if program.delete_after is None:
                raise SleepProgramValidationError('A retention deadline is required before extending it.')
            program.delete_after += timedelta(days=extension_days)
        else:
            for diary in diaries:
                if diary.delete_after is None:
                    raise SleepProgramValidationError('A retention deadline is required before extending it.')
                diary.delete_after += timedelta(days=extension_days)
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None:
            participant = next((
                child for child in program.children
                if child.id == questionnaire.sleep_program_child_id
            ), None)
            questionnaire.delete_after = (
                participant.diary.delete_after
                if participant and participant.diary else program.delete_after
            )
    else:
        raise SleepProgramValidationError('Unknown program action.')
    db.session.commit()


def manage_participant_diary(participant, action, *, today=None, extension_days=None, new_deadline=None):
    """Apply a lifecycle transition to one child's diary in a shared program."""
    today = today or datetime.now(ZoneInfo('Europe/Rome')).date()
    program = participant.program
    if participant_content_expired(participant, today=today):
        raise SleepProgramValidationError('The retention period of this child has ended.')
    diary = participant.diary
    if diary is None:
        if action != 'activate':
            raise SleepProgramValidationError('This child does not have a diary to update.')
        diary = SleepDiary(participant=participant, status='draft')
        db.session.add(diary)
        db.session.flush()

    if action == 'activate':
        if program.status == 'archived':
            raise SleepProgramValidationError('Archived programs cannot be reactivated.')
        if diary.status == 'closed' and (
            diary.closed_at is None
            or not DiaryRetention(diary.closed_at.date()).can_reopen(today)
            or (diary.delete_after is not None and today >= diary.delete_after)
        ):
            raise SleepProgramValidationError('Closed diaries can be reopened only within 30 days.')
        if diary.status == 'suspended' and (
            diary.due_on is None and program.diary_due_on is None
            or today > (diary.due_on or program.diary_due_on) + timedelta(days=30)
        ):
            raise SleepProgramValidationError('Suspended diaries can be reactivated only within 30 days.')
        if diary.status not in {'draft', 'suspended', 'closed'}:
            raise SleepProgramValidationError('Only a draft, suspended or closed diary can be activated.')
        if new_deadline is not None and (not isinstance(new_deadline, date) or new_deadline <= today):
            raise SleepProgramValidationError('A reactivation deadline must be a future date.')
        if (diary.status in {'suspended', 'closed'} or (diary.due_on or program.diary_due_on) is None
                or (diary.due_on or program.diary_due_on) <= today) and new_deadline is None:
            raise SleepProgramValidationError('Set a new future diary deadline before reactivation.')
        _lock_program_family_access(program.id)
        diary.status = 'active'
        diary.activated_at = diary.activated_at or utc_now()
        diary.due_on = new_deadline or diary.due_on or program.diary_due_on
        diary.suspended_at = None
        diary.closed_at = None
        diary.delete_after = None
        program.status = 'active'
        program.closed_at = None
        program.delete_after = None
        program.diary_enabled = True
        if new_deadline is not None and len(program.children) == 1:
            program.diary_due_on = new_deadline
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None and questionnaire.sleep_program_child_id == participant.id:
            questionnaire.delete_after = None
    elif action == 'close':
        if diary.status not in {'active', 'suspended'}:
            raise SleepProgramValidationError('Only an active or suspended diary can be closed.')
        _lock_program_family_access(program.id)
        closed_at = datetime.combine(today, utc_now().time())
        diary.status = 'closed'
        diary.closed_at = closed_at
        diary.delete_after = DiaryRetention(today).delete_on
        db.session.flush()
        try:
            diary.archive = _create_diary_archive(diary)
        except Exception:
            logger.exception('Could not create administrative sleep diary archive for diary %s.', diary.id)
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None and questionnaire.sleep_program_child_id == participant.id:
            questionnaire.delete_after = diary.delete_after
    elif action == 'extend':
        if not extension_days or not 1 <= extension_days <= 365:
            raise SleepProgramValidationError('Extension must be between 1 and 365 days.')
        if diary.status != 'active':
            raise SleepProgramValidationError('Only an active diary can be extended.')
        deadline = diary.due_on or program.diary_due_on
        if deadline is None:
            raise SleepProgramValidationError('Set an explicit diary deadline before extending it.')
        diary.due_on = deadline + timedelta(days=extension_days)
        if len(program.children) == 1:
            program.diary_due_on = diary.due_on
    elif action == 'extend_retention':
        if not extension_days or not 1 <= extension_days <= 365:
            raise SleepProgramValidationError('Retention extension must be between 1 and 365 days.')
        if (diary.status != 'closed' or diary.closed_at is None
                or today > diary.closed_at.date() + timedelta(days=30)
                or diary.delete_after is None or today >= diary.delete_after):
            raise SleepProgramValidationError('Closed diary retention can be extended only within 30 days of closure.')
        diary.delete_after += timedelta(days=extension_days)
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None and questionnaire.sleep_program_child_id == participant.id:
            questionnaire.delete_after = diary.delete_after
    else:
        raise SleepProgramValidationError('Unknown child diary action.')

    diaries = [child.diary for child in program.children if child.diary is not None]
    if any(item.status == 'active' for item in diaries):
        program.status = 'active'
    elif all(item.status == 'closed' for item in diaries):
        program.status = 'closed'
        if program.closed_at is None:
            program.closed_at = max((item.closed_at for item in diaries if item.closed_at), default=utc_now())
        program.delete_after = max((item.delete_after for item in diaries if item.delete_after), default=None)
    elif any(item.status == 'suspended' for item in diaries):
        program.status = 'suspended'
    elif any(item.status in {'active', 'draft'} for item in diaries):
        program.status = 'draft'
    db.session.commit()
    return program


def purge_expired_sleep_diaries(*, today=None):
    """Delete closed diary content and linked sensitive material after retention."""
    today = today or datetime.now(ZoneInfo('Europe/Rome')).date()
    expired = SleepDiary.query.filter(
        SleepDiary.status == 'closed',
        SleepDiary.delete_after.isnot(None),
        SleepDiary.delete_after <= today,
    ).all()
    count = len(expired)
    expired_programs = SleepProgram.query.filter(
        SleepProgram.status.in_({'closed', 'archived'}),
        SleepProgram.diary_enabled.is_(False),
        SleepProgram.delete_after.isnot(None),
        SleepProgram.delete_after <= today,
        SleepProgram.children.any(SleepProgramChild.content_purged_at.is_(None)),
    ).all()
    for program in expired_programs:
        for participant in program.children:
            if participant.content_purged_at is None:
                _purge_participant_content(participant)
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None and questionnaire.delete_after is not None:
            questionnaire.risposte = '{}'
            questionnaire.sleep_program_child_id = None
            questionnaire.delete_after = None
        program.status = 'archived'
    recovered_archives = 0
    retryable = SleepDiary.query.filter(
        SleepDiary.status == 'closed',
        SleepDiary.delete_after.isnot(None),
        SleepDiary.delete_after > today,
    ).all()
    for diary in retryable:
        if diary.archive is not None and diary.archive.generated_at >= diary.closed_at:
            continue
        try:
            diary.archive = _create_diary_archive(diary)
            recovered_archives += 1
        except Exception:
            logger.exception('Could not retry administrative sleep diary archive for diary %s.', diary.id)
    for diary in expired:
        participant = diary.participant
        _purge_participant_content(participant)
        questionnaire = (
            participant.program.source_call.questionario
            if participant.program.source_call else None
        )
        if (questionnaire is not None
                and questionnaire.sleep_program_child_id == participant.id
                and questionnaire.delete_after is not None
                and questionnaire.delete_after <= today):
            questionnaire.risposte = '{}'
            questionnaire.sleep_program_child_id = None
            questionnaire.delete_after = None
        db.session.delete(diary)
    # A questionnaire not assigned to a child follows the pathway deadline.
    # Clear it only once every retained child diary has reached its own deadline.
    for program in SleepProgram.query.filter(
        SleepProgram.status.in_({'closed', 'archived'}),
        SleepProgram.delete_after.isnot(None),
        SleepProgram.delete_after <= today,
    ).all():
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is None or questionnaire.sleep_program_child_id is not None:
            continue
        outstanding_deadlines = [
            child.diary.delete_after for child in program.children
            if child.diary is not None and child.diary.delete_after is not None
            and child.diary.delete_after > today
        ]
        if not outstanding_deadlines:
            questionnaire.risposte = '{}'
            questionnaire.delete_after = None

    # Keep the economic practice, but archive it after all child diaries expire.
    archived_programs = 0
    for program in SleepProgram.query.filter(SleepProgram.status.in_({'closed', 'archived'})).all():
        if program.children and all(child.content_purged_at is not None for child in program.children):
            if program.status != 'archived':
                program.status = 'archived'
                archived_programs += 1
            EmailOperativa.query.filter_by(entita_tipo='SleepProgram', entita_id=program.id).delete(
                synchronize_session=False,
            )

    if count or recovered_archives or expired_programs or archived_programs:
        db.session.commit()
    return count


def advance_sleep_program_lifecycle(*, today=None):
    """Advance each child diary independently and derive pathway status."""
    today = today or datetime.now(ZoneInfo('Europe/Rome')).date()
    suspended = closed = programs_suspended = programs_closed = 0
    for program in SleepProgram.query.filter(
        SleepProgram.status.in_({'active', 'suspended'}),
    ).all():
        # A mirata can have a contractual deadline without a family diary.
        if not program.diary_enabled and all(child.diary is None for child in program.children):
            due_on = program.diary_due_on
            if due_on is not None and today >= due_on:
                if program.status == 'active':
                    program.status = 'suspended'
                    programs_suspended += 1
                if today >= due_on + timedelta(days=30):
                    closed_on = due_on + timedelta(days=30)
                    program.status = 'closed'
                    program.closed_at = datetime.combine(closed_on, utc_now().time())
                    program.delete_after = DiaryRetention(closed_on).delete_on
                    programs_closed += 1
                    questionnaire = program.source_call.questionario if program.source_call else None
                    if questionnaire is not None:
                        questionnaire.delete_after = program.delete_after
            continue
        expiring_diary_exists = any(
            child.diary is not None
            and child.diary.status == 'active'
            and (child.diary.due_on or program.diary_due_on) is not None
            and today >= (child.diary.due_on or program.diary_due_on)
            for child in program.children
        )
        if expiring_diary_exists:
            _lock_program_family_access(program.id)
        for child in program.children:
            diary = child.diary
            due_on = diary.due_on if diary and diary.due_on else program.diary_due_on
            if diary is None or due_on is None:
                continue
            if today >= due_on and diary.status == 'active':
                diary.status = 'suspended'
                diary.suspended_at = utc_now()
                suspended += 1
            if today >= due_on + timedelta(days=30) and diary.status in {'active', 'suspended'}:
                closed_on = due_on + timedelta(days=30)
                diary.status = 'closed'
                diary.closed_at = datetime.combine(closed_on, utc_now().time())
                diary.delete_after = DiaryRetention(closed_on).delete_on
                try:
                    diary.archive = _create_diary_archive(diary)
                except Exception:
                    logger.exception('Could not create administrative sleep diary archive for diary %s.', diary.id)
                closed += 1
        diaries = [child.diary for child in program.children if child.diary is not None]
        if diaries and all(item.status == 'closed' for item in diaries):
            if program.status != 'closed':
                programs_closed += 1
            program.status = 'closed'
            closed_dates = [item.closed_at for item in diaries if item.closed_at]
            program.closed_at = max(closed_dates) if closed_dates else utc_now()
            program.delete_after = max(
                (item.delete_after for item in diaries if item.delete_after), default=None,
            )
        elif diaries and all(item.status in {'suspended', 'closed'} for item in diaries):
            if program.status != 'suspended':
                programs_suspended += 1
            program.status = 'suspended'
        else:
            program.status = 'active'
        if program.status in {'suspended', 'closed'} and program.family_access and program.family_access.revoked_at is None:
            program.family_access.revoked_at = utc_now()
        questionnaire = program.source_call.questionario if program.source_call else None
        if questionnaire is not None and questionnaire.sleep_program_child_id:
            owner = next((child for child in program.children if child.id == questionnaire.sleep_program_child_id), None)
            if owner and owner.diary:
                questionnaire.delete_after = owner.diary.delete_after
        elif questionnaire is not None and program.delete_after is not None:
            questionnaire.delete_after = program.delete_after
    if suspended or closed or programs_suspended or programs_closed:
        db.session.commit()
    return {
        'suspended': suspended, 'closed': closed,
        'programs_suspended': programs_suspended, 'programs_closed': programs_closed,
    }


def issue_family_access(program):
    """Rotate the one shared bearer link and return its secret exactly once."""
    if not any(
        child.diary is not None and child.diary.status == 'active'
        and program.status == 'active'
        and (child.diary.due_on or program.diary_due_on) is not None
        and datetime.now(ZoneInfo('Europe/Rome')).date() < (child.diary.due_on or program.diary_due_on)
        for child in program.children
    ):
        raise SleepProgramValidationError('Activate at least one child diary before issuing a family link.')
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
    access = program.family_access
    if access is None:
        access = SleepFamilyAccess(program=program, token_hash=token_hash)
        db.session.add(access)
    else:
        access.token_hash = token_hash
        access.issued_at = utc_now()
        access.revoked_at = None
        access.last_used_at = None
    db.session.commit()
    return token


def revoke_family_access(program):
    access = program.family_access
    if access is None or access.revoked_at is not None:
        return False
    access.revoked_at = utc_now()
    db.session.commit()
    return True


def _diary_is_effectively_active(program, diary, today=None):
    """An overdue diary is inaccessible even before the lifecycle job runs."""
    today = today or datetime.now(ZoneInfo('Europe/Rome')).date()
    deadline = (diary.due_on or program.diary_due_on) if diary is not None else None
    return bool(
        diary is not None and diary.status == 'active'
        and program.status == 'active' and deadline is not None and today < deadline
    )


def get_active_family_access(token, *, today=None):
    """Resolve a shared link only while at least one child diary is in date."""
    if not isinstance(token, str) or not 30 <= len(token) <= 100:
        return None
    token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
    access = SleepFamilyAccess.query.filter_by(token_hash=token_hash, revoked_at=None).one_or_none()
    if access is None or not any(
        _diary_is_effectively_active(access.program, child.diary, today)
        for child in access.program.children
    ):
        return None
    access.last_used_at = utc_now()
    db.session.commit()
    return access
