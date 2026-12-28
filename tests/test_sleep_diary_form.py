import pytest

from sleep_diary_form import (
    parallel_form_rows,
    validate_nap_rows,
    validate_night_rows,
)


class RepeatedForm:
    def __init__(self, values):
        self.values = values

    def getlist(self, field):
        return self.values.get(field, [])


def test_parallel_form_rows_aligns_short_repeated_fields():
    form = RepeatedForm({'start': [' 09:00 ', '13:00'], 'notes': ['prima']})

    rows, count = parallel_form_rows(form, ('start', 'notes'))

    assert count == 2
    assert rows == [
        {'start': '09:00', 'notes': 'prima'},
        {'start': '13:00', 'notes': ''},
    ]


def test_parallel_form_rows_caps_materialized_rows_but_returns_raw_count():
    form = RepeatedForm({'event': [str(index) for index in range(5)]})

    rows, count = parallel_form_rows(form, ('event',), limit=3)

    assert count == 5
    assert rows == [{'event': '0'}, {'event': '1'}, {'event': '2'}]


def test_parallel_form_rows_empty_input_returns_no_rows():
    rows, count = parallel_form_rows(RepeatedForm({}), ('start', 'notes'))

    assert rows == []
    assert count == 0


def test_validate_nap_rows_parses_times_and_skips_empty_rows():
    rows = [{
        'nap_attempt_start': '12:50', 'nap_start': '13:00', 'nap_end': '13:40',
        'nap_place': '', 'nap_caregiver': '', 'nap_experience': 'Si è addormentato/a',
        'nap_strategy': '', 'nap_wakes': '', 'nap_mood': '', 'nap_notes': '',
        'nap_attempt_precision': 'approximate', 'nap_start_precision': 'exact',
        'nap_end_precision': 'exact',
    }, {'nap_attempt_start': '', 'nap_start': '', 'nap_end': '', 'nap_place': ''}]

    validated = validate_nap_rows(rows, {'Si è addormentato/a'})

    assert len(validated) == 1
    assert validated[0]['attempt_started_at'].strftime('%H:%M') == '12:50'
    assert validated[0]['started_at'].strftime('%H:%M') == '13:00'
    assert validated[0]['ended_at'].strftime('%H:%M') == '13:40'


def test_validate_nap_rows_rejects_end_before_start():
    row = {
        'nap_attempt_start': '', 'nap_start': '14:00', 'nap_end': '13:50',
        'nap_place': '', 'nap_caregiver': '', 'nap_experience': '',
        'nap_strategy': '', 'nap_wakes': '', 'nap_mood': '', 'nap_notes': '',
        'nap_attempt_precision': 'exact', 'nap_start_precision': 'exact',
        'nap_end_precision': 'exact',
    }
    with pytest.raises(ValueError, match='ora di fine deve essere successiva'):
        validate_nap_rows([row], set())


def test_validate_night_rows_accepts_midnight_crossing_and_rejects_invalid_duration():
    row = {
        'night_wake_at': '23:50', 'night_wake_day': 'same',
        'night_resettled_at': '00:20', 'night_resettled_day': 'next',
        'night_wake_precision': 'exact', 'night_resettled_precision': 'approximate',
        'night_caregiver': 'Nonna', 'night_comfort': 'Carezza',
        'night_feeding': 'yes', 'night_feeding_minutes': '8', 'night_notes': '',
    }
    validated = validate_night_rows([row])
    assert validated[0]['woke_next_day'] is False
    assert validated[0]['resettled_next_day'] is True
    assert validated[0]['resettled_at'].strftime('%H:%M') == '00:20'

    row['night_feeding_minutes'] = '241'
    with pytest.raises(ValueError, match='compresa tra 0 e 240'):
        validate_night_rows([row])
