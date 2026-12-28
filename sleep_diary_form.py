"""Small parsing helpers shared by the family diary form handlers."""

from datetime import datetime


def parallel_form_rows(form, fields, *, limit=30):
    """Build aligned row dictionaries from repeated HTML form field names.

    Browsers can omit values from some repeated controls, so short lists are
    padded with empty strings. The returned count is uncapped for validation;
    only the materialized rows are limited to keep oversized submissions bounded.
    """
    submitted = [form.getlist(field) for field in fields]
    count = max((len(values) for values in submitted), default=0)
    rows = [
        {
            field: submitted[column][index].strip()
            if index < len(submitted[column]) else ''
            for column, field in enumerate(fields)
        }
        for index in range(min(count, limit))
    ]
    return rows, count


def validate_nap_rows(rows, allowed_experiences):
    validated = []
    for row in rows:
        if not any(row.get(field) for field in (
            'nap_attempt_start', 'nap_start', 'nap_end', 'nap_place', 'nap_caregiver',
            'nap_experience', 'nap_strategy', 'nap_wakes', 'nap_mood', 'nap_notes',
        )):
            continue
        if any(row[field] not in {'', 'exact', 'approximate'} for field in (
            'nap_attempt_precision', 'nap_start_precision', 'nap_end_precision',
        )):
            raise ValueError('Indica se gli orari dei riposini sono precisi o approssimativi.')
        if row['nap_experience'] and row['nap_experience'] not in allowed_experiences:
            raise ValueError('Seleziona un’esperienza del riposino valida.')
        row['attempt_started_at'] = (
            datetime.strptime(row['nap_attempt_start'], '%H:%M').time()
            if row['nap_attempt_start'] else None
        )
        row['started_at'] = datetime.strptime(row['nap_start'], '%H:%M').time() if row['nap_start'] else None
        row['ended_at'] = datetime.strptime(row['nap_end'], '%H:%M').time() if row['nap_end'] else None
        if row['started_at'] and row['ended_at'] and row['ended_at'] <= row['started_at']:
            raise ValueError('Per ogni riposino, l’ora di fine deve essere successiva all’inizio.')
        validated.append(row)
    return validated


def validate_night_rows(rows):
    validated = []
    for row in rows:
        if not any(row.get(field) for field in (
            'night_wake_at', 'night_resettled_at', 'night_caregiver',
            'night_comfort', 'night_feeding', 'night_feeding_minutes', 'night_notes',
        )):
            continue
        if any(row[field] not in {'', 'exact', 'approximate'} for field in (
            'night_wake_precision', 'night_resettled_precision',
        )):
            raise ValueError('Indica se gli orari della notte sono precisi o approssimativi.')
        row['woke_at'] = datetime.strptime(row['night_wake_at'], '%H:%M').time() if row['night_wake_at'] else None
        row['resettled_at'] = datetime.strptime(row['night_resettled_at'], '%H:%M').time() if row['night_resettled_at'] else None
        row['woke_next_day'] = row['night_wake_day'] == 'next'
        row['resettled_next_day'] = row['night_resettled_day'] == 'next'
        if row['night_wake_day'] not in {'same', 'next'} or row['night_resettled_day'] not in {'same', 'next'}:
            raise ValueError('Seleziona un giorno valido per gli orari del risveglio.')
        if row['woke_at'] and row['resettled_at']:
            wake_minute = (1440 if row['woke_next_day'] else 0) + row['woke_at'].hour * 60 + row['woke_at'].minute
            settled_minute = (1440 if row['resettled_next_day'] else 0) + row['resettled_at'].hour * 60 + row['resettled_at'].minute
            if settled_minute <= wake_minute:
                raise ValueError('Il riaddormentamento deve avvenire dopo il risveglio.')
        if row['night_feeding'] not in {'', 'yes', 'no', 'unknown'}:
            raise ValueError('Seleziona un valore valido per la poppata.')
        if row['night_feeding_minutes'] and (
            not row['night_feeding_minutes'].isdigit()
            or int(row['night_feeding_minutes']) > 240
        ):
            raise ValueError('La durata della poppata deve essere compresa tra 0 e 240 minuti.')
        validated.append(row)
    return validated
