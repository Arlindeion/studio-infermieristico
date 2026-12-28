"""Conservative three-way merge for concurrent family diary edits."""

import json


SCALAR_FIELDS = (
    'nap_times', 'mood', 'night_wakes', 'helpful_comfort',
    'questions_for_followup', 'self_assessment_answers', 'compiler_role', 'sleep_settler',
    'special_events', 'special_events_note',
    'morning_wake_time', 'morning_wake_precision',
    'out_of_bed_time', 'out_of_bed_precision',
    'last_feeding_time', 'helpful_methods', 'helpful_methods_other',
    'nap_completeness', 'night_completeness', 'feeding_completeness',
    'pre_cry_cue', 'calming_help', 'handoff_notes',
)
NAP_FIELDS = (
    'nap_start', 'nap_end', 'nap_place', 'nap_caregiver', 'nap_attempt_start',
    'nap_start_precision', 'nap_end_precision', 'nap_attempt_precision', 'nap_experience',
    'nap_strategy', 'nap_wakes', 'nap_mood', 'nap_notes',
)
NIGHT_FIELDS = (
    'night_wake_at', 'night_wake_day', 'night_resettled_at', 'night_resettled_day',
    'night_wake_precision', 'night_resettled_precision',
    'night_caregiver', 'night_comfort', 'night_feeding', 'night_feeding_minutes',
    'night_notes',
)


def _clean_rows(rows, fields):
    if not isinstance(rows, (list, tuple)):
        return []
    metadata_only = {
        'nap_start_precision', 'nap_end_precision', 'nap_attempt_precision',
        'night_wake_day', 'night_resettled_day',
        'night_wake_precision', 'night_resettled_precision',
    }
    return [
        {field: str(row.get(field, '') or '').strip() for field in fields}
        for row in (rows or [])
        if isinstance(row, dict)
        if any(
            str(row.get(field, '') or '').strip()
            for field in fields if field not in metadata_only
        )
    ]


def normalize_snapshot(snapshot):
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    fields = snapshot.get('fields')
    fields = fields if isinstance(fields, dict) else {}
    normalized_fields = {field: str(fields.get(field, '') or '').strip() for field in SCALAR_FIELDS}
    try:
        answers = json.loads(normalized_fields['self_assessment_answers'] or '{}')
    except (TypeError, ValueError):
        answers = {}
    if not isinstance(answers, dict):
        answers = {}
    normalized_fields['self_assessment_answers'] = json.dumps(
        {str(key): str(value) for key, value in answers.items() if isinstance(value, str) and value},
        ensure_ascii=False, sort_keys=True, separators=(',', ':'),
    )
    return {
        'fields': normalized_fields,
        'naps': _clean_rows(snapshot.get('naps'), NAP_FIELDS),
        'nights': _clean_rows(snapshot.get('nights'), NIGHT_FIELDS),
    }


def parse_snapshot(value):
    try:
        return normalize_snapshot(json.loads(value))
    except (TypeError, ValueError, json.JSONDecodeError):
        return None


def serialize_snapshot(snapshot):
    return json.dumps(normalize_snapshot(snapshot), ensure_ascii=False, separators=(',', ':'))


def merge_snapshots(baseline, submitted, current):
    """Merge independent scalar fields and whole event lists, reporting collisions."""
    baseline, submitted, current = map(normalize_snapshot, (baseline, submitted, current))
    merged = {'fields': {}, 'naps': [], 'nights': []}
    conflicts = []
    for field in SCALAR_FIELDS:
        before, sent, now = baseline['fields'][field], submitted['fields'][field], current['fields'][field]
        if field == 'self_assessment_answers':
            before_map, sent_map, now_map = (json.loads(value or '{}') for value in (before, sent, now))
            answer_map = {}
            for question_id in set(before_map) | set(sent_map) | set(now_map):
                old = before_map.get(question_id, '')
                proposed = sent_map.get(question_id, '')
                latest = now_map.get(question_id, '')
                if latest == old or latest == proposed:
                    value = proposed
                elif proposed == old:
                    value = latest
                else:
                    conflicts.append(f'assessment:{question_id}')
                    value = proposed
                if value:
                    answer_map[question_id] = value
            merged['fields'][field] = json.dumps(
                answer_map, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
            )
            continue
        if now == before or now == sent:
            merged['fields'][field] = sent
        elif sent == before:
            merged['fields'][field] = now
        else:
            conflicts.append(field)
            merged['fields'][field] = sent
    for group in ('naps', 'nights'):
        before, sent, now = baseline[group], submitted[group], current[group]
        if now == before or now == sent:
            merged[group] = sent
        elif sent == before:
            merged[group] = now
        else:
            conflicts.append(group)
            merged[group] = sent
    return merged, conflicts


def snapshot_from_entry(entry):
    fields = {field: getattr(entry, field, None) or '' for field in SCALAR_FIELDS}
    naps = [{
        'nap_start': nap.started_at.strftime('%H:%M') if nap.started_at else '',
        'nap_end': nap.ended_at.strftime('%H:%M') if nap.ended_at else '',
        'nap_attempt_start': nap.attempt_started_at.strftime('%H:%M') if nap.attempt_started_at else '',
        'nap_attempt_precision': 'approximate' if nap.attempt_time_approximate else 'exact',
        'nap_experience': nap.sleep_experience or '',
        'nap_start_precision': 'approximate' if nap.start_time_approximate else 'exact',
        'nap_end_precision': 'approximate' if nap.end_time_approximate else 'exact',
        'nap_place': nap.place or '', 'nap_caregiver': nap.caregiver_role or '',
        'nap_strategy': nap.helpful_strategy or '', 'nap_wakes': nap.intermediate_wakes or '',
        'nap_mood': nap.mood or '', 'nap_notes': nap.notes or '',
    } for nap in entry.naps]
    nights = [{
        'night_wake_at': event.woke_at.strftime('%H:%M') if event.woke_at else '',
        'night_wake_day': 'next' if event.woke_next_day else 'same',
        'night_wake_precision': 'approximate' if event.woke_time_approximate else 'exact',
        'night_resettled_at': event.resettled_at.strftime('%H:%M') if event.resettled_at else '',
        'night_resettled_day': 'next' if event.resettled_next_day else 'same',
        'night_resettled_precision': 'approximate' if event.resettled_time_approximate else 'exact',
        'night_caregiver': event.caregiver_role or '', 'night_comfort': event.comfort or '',
        'night_feeding': event.feeding or '',
        'night_feeding_minutes': str(event.feeding_minutes) if event.feeding_minutes is not None else '',
        'night_notes': event.notes or '',
    } for event in entry.night_events]
    return normalize_snapshot({'fields': fields, 'naps': naps, 'nights': nights})
