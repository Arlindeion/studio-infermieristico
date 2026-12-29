"""Private, per-child administrative sleep diary PDF exports."""

from datetime import datetime
from io import BytesIO
import json
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, KeepTogether
from sleep_diary_questions import (
    NAP_EXPERIENCES, NAP_HELPFUL_METHODS, QUESTION_BY_ID,
    SPECIAL_EVENTS, read_custom_questions, display_assessment_answer,
)


GREEN = colors.HexColor('#304438')
PALE = colors.HexColor('#F3F6F1')
MUTED = colors.HexColor('#647067')


def _safe_text(value):
    text = str(value or '')
    return escape(text.encode('cp1252', 'replace').decode('cp1252')).replace('\n', '<br/>')


def _clock(value):
    return value.strftime('%H:%M') if value else 'ora non indicata'


def _event_line(event):
    wake = _clock(event.woke_at)
    if event.woke_at and event.woke_time_approximate:
        wake += ' (circa)'
    settled = _clock(event.resettled_at) if event.resettled_at else None
    if settled and event.resettled_time_approximate:
        settled += ' (circa)'
    if event.woke_next_day:
        wake += ' (giorno seguente)'
    if settled and event.resettled_next_day:
        settled += ' (giorno seguente)'
    line = f'Risveglio: {wake}'
    if settled:
        line += f' - riaddormentamento: {settled}'
    if event.awake_minutes is not None:
        line += f' - tempo osservato: {event.awake_minutes} min'
    if event.caregiver_role:
        line += f' - intervenuto: {event.caregiver_role}'
    if event.comfort:
        line += f' - conforto: {event.comfort}'
    if event.feeding == 'yes':
        line += ' - poppata'
        if event.feeding_minutes is not None:
            line += f' ({event.feeding_minutes} min)'
    elif event.feeding == 'no':
        line += ' - senza poppata'
    elif event.feeding == 'unknown':
        line += ' - poppata non ricordata'
    if event.notes:
        line += f' - note: {event.notes}'
    return line


def build_sleep_diary_pdf(participant, *, generated_at=None):
    """Return a reportlab PDF containing only one child's diary."""
    diary = participant.diary
    if diary is None:
        raise ValueError('Il bambino non ha un diario da esportare.')
    child_name = participant.child_persona.nome_completo
    program = participant.program
    question_catalog = dict(QUESTION_BY_ID)
    question_catalog.update({
        question['id']: question for question in read_custom_questions(
            participant.self_assessment_custom_questions,
        )
    })
    generated_at = generated_at or datetime.now(ZoneInfo('Europe/Rome'))
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'SleepTitle', parent=styles['Title'], fontName='Helvetica-Bold',
        fontSize=20, leading=24, textColor=GREEN, alignment=TA_CENTER,
        spaceAfter=5 * mm,
    )
    subtitle_style = ParagraphStyle(
        'SleepSubtitle', parent=styles['Normal'], fontSize=10, leading=14,
        textColor=MUTED, alignment=TA_CENTER, spaceAfter=2 * mm,
    )
    day_style = ParagraphStyle(
        'SleepDay', parent=styles['Heading2'], fontName='Helvetica-Bold',
        fontSize=13, leading=16, textColor=GREEN, spaceBefore=5 * mm,
        spaceAfter=2 * mm,
    )
    body_style = ParagraphStyle(
        'SleepBody', parent=styles['BodyText'], fontSize=9.5, leading=13,
        textColor=colors.HexColor('#26342A'), spaceAfter=2 * mm,
    )
    note_style = ParagraphStyle(
        'SleepNote', parent=body_style, backColor=PALE, borderPadding=7,
        spaceBefore=2 * mm, spaceAfter=3 * mm,
    )
    small_style = ParagraphStyle(
        'SleepSmall', parent=body_style, fontSize=8, leading=10,
        textColor=MUTED, spaceAfter=1 * mm,
    )

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title=f'Diario del sonno - {child_name}',
        author='S.C. Studio Infermieristico',
    )
    story = [
        Paragraph('Diario del sonno', title_style),
        Paragraph(_safe_text(child_name), subtitle_style),
        Paragraph(
            f'Percorso {_safe_text(program.formula or "sonno")} - '
            f'stato diario: {_safe_text(diary.status)}', subtitle_style,
        ),
        Paragraph(
            f'Esportato il {generated_at.strftime("%d/%m/%Y alle %H:%M")}',
            subtitle_style,
        ),
        Spacer(1, 4 * mm),
        Paragraph(
            '<b>Nota sugli orari.</b> Gli orari possono essere approssimativi. '
            'Il diario raccoglie quanto annotato dalla famiglia e non formula '
            'valutazioni automatiche.', note_style,
        ),
    ]
    if not diary.days:
        story.append(Paragraph('Non sono state salvate giornate.', body_style))
    for day in sorted(diary.days, key=lambda item: item.observed_on):
        weekday = ('lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato', 'domenica')[day.observed_on.weekday()]
        heading = Paragraph(f'{weekday} {day.observed_on.strftime("%d/%m/%Y")}', day_style)
        metadata = []
        if day.compiler_role:
            metadata.append(f'Compilato da: {_safe_text(day.compiler_role)}')
        if day.sleep_settler:
            metadata.append(f'Addormentamento/conforto: {_safe_text(day.sleep_settler)}')
        if day.updated_at:
            updated = day.updated_at.replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo('Europe/Rome'))
            metadata.append(f'Ultimo aggiornamento: {updated.strftime("%d/%m/%Y %H:%M")}')
        story.append(KeepTogether([heading] + ([Paragraph(' · '.join(metadata), small_style)] if metadata else [])))
        try:
            special_events = json.loads(day.special_events or '[]')
        except (TypeError, ValueError):
            special_events = []
        if isinstance(special_events, list):
            event_labels = [SPECIAL_EVENTS[key] for key in special_events if isinstance(key, str) and key in SPECIAL_EVENTS]
            if event_labels:
                detail = f' · {_safe_text(day.special_events_note)}' if day.special_events_note else ''
                story.append(Paragraph(
                    f'<b>Eventi particolari:</b> {_safe_text(", ".join(event_labels))}{detail}',
                    note_style,
                ))
        morning_parts = []
        if day.morning_wake_time:
            morning_parts.append(
                f"risveglio definitivo {_safe_text(day.morning_wake_time)}"
                f"{' (circa)' if day.morning_wake_precision == 'approximate' else ''}"
            )
        if day.out_of_bed_time:
            morning_parts.append(
                f"uscita dal letto {_safe_text(day.out_of_bed_time)}"
                f"{' (circa)' if day.out_of_bed_precision == 'approximate' else ''}"
            )
        if morning_parts:
            story.append(Paragraph(
                '<b>Mattino:</b> ' + ' · '.join(morning_parts)
                + ' (il risveglio definitivo chiude la notte precedente)',
                body_style,
            ))
        if day.naps or day.nap_times:
            story.append(Paragraph('<b>Riposini</b>', body_style))
            for index, nap in enumerate(day.naps, start=1):
                detail = f'tentativo {_clock(nap.attempt_started_at)}' if nap.attempt_started_at else ''
                if nap.attempt_started_at and nap.attempt_time_approximate:
                    detail += ' (circa)'
                if detail:
                    detail += ' · '
                detail += f'addormentamento {_clock(nap.started_at)}'
                if nap.start_time_approximate and nap.started_at:
                    detail += ' (circa)'
                if nap.ended_at:
                    detail += f' · risveglio {_clock(nap.ended_at)}'
                    if nap.end_time_approximate:
                        detail += ' (circa)'
                    if nap.started_at and nap.ended_at > nap.started_at:
                        detail += f' ({(nap.ended_at.hour * 60 + nap.ended_at.minute) - (nap.started_at.hour * 60 + nap.started_at.minute)} min)'
                parts = [detail]
                if nap.sleep_experience in NAP_EXPERIENCES:
                    parts.append(f'esperienza: {NAP_EXPERIENCES[nap.sleep_experience]}')
                for label, value in (
                    ('luogo', nap.place), ('caregiver', nap.caregiver_role),
                    ('conforto', nap.helpful_strategy), ('risvegli intermedi', nap.intermediate_wakes),
                    ('umore', nap.mood), ('note', nap.notes),
                ):
                    if value:
                        parts.append(f'{label}: {_safe_text(value)}')
                story.append(Paragraph(f'{index}. ' + ' · '.join(parts), body_style))
            if day.nap_times:
                story.append(Paragraph(f'Note sui riposi: {_safe_text(day.nap_times)}', body_style))
        if day.night_events or day.night_wakes:
            story.append(Paragraph('<b>Sera e notte</b>', body_style))
            for index, event in enumerate(day.night_events, start=1):
                story.append(Paragraph(f'{index}. {_safe_text(_event_line(event))}', body_style))
            if day.night_wakes:
                story.append(Paragraph(_safe_text(day.night_wakes), body_style))
        if day.last_feeding_time:
            story.append(Paragraph(f'<b>Ultima poppata:</b> {_safe_text(day.last_feeding_time)}', body_style))
        try:
            helpful_method_ids = json.loads(day.helpful_methods or '[]')
        except (TypeError, ValueError):
            helpful_method_ids = []
        if isinstance(helpful_method_ids, list):
            method_labels = [NAP_HELPFUL_METHODS[key] for key in helpful_method_ids if key in NAP_HELPFUL_METHODS]
            if day.helpful_methods_other:
                method_labels.append(day.helpful_methods_other)
            if method_labels:
                story.append(Paragraph(f'<b>Che cosa ha aiutato:</b> {_safe_text(", ".join(method_labels))}', body_style))
        for label, value in (
            ('Segnali prima del pianto', day.pre_cry_cue),
            ('Che cosa ha aiutato a calmarsi', day.calming_help),
            ('Nota per il passaggio di consegne', day.handoff_notes),
        ):
            if value:
                story.append(Paragraph(f'<b>{label}:</b> {_safe_text(value)}', body_style))
        if day.mood:
            story.append(Paragraph(f'<b>Umore della giornata:</b> {_safe_text(day.mood)}', body_style))
        if day.helpful_comfort:
            story.append(Paragraph(f'<b>Conforto utile e riposo caregiver:</b> {_safe_text(day.helpful_comfort)}', body_style))
        if day.questions_for_followup:
            story.append(Paragraph(f'<b>Domande per la prossima call:</b> {_safe_text(day.questions_for_followup)}', note_style))
        try:
            assessment_answers = json.loads(day.self_assessment_answers or '{}')
        except (TypeError, ValueError):
            assessment_answers = {}
        if isinstance(assessment_answers, dict):
            for question_id, answer in assessment_answers.items():
                question = question_catalog.get(question_id)
                if question and isinstance(answer, str) and answer:
                    story.append(Paragraph(
                        f'<b>{_safe_text(question["label"])}:</b> {_safe_text(display_assessment_answer(answer))}',
                        body_style,
                    ))
    document.build(story, onFirstPage=_draw_page_number, onLaterPages=_draw_page_number)
    return buffer.getvalue()


def _draw_page_number(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor('#D8DED8'))
    canvas.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 8.5 * mm, 'RISERVATO - Uso amministrativo')
    canvas.drawRightString(A4[0] - 18 * mm, 8.5 * mm, f'Pagina {document.page}')
    canvas.restoreState()
