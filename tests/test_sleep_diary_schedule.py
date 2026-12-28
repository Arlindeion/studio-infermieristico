from datetime import date, timedelta

import pytest

from sleep_diary_schedule import DiaryRetention, DiarySchedule


def test_standard_dates_count_from_submission_across_year_end():
    schedule = DiarySchedule.from_questionnaire(date(2026, 12, 1))
    assert schedule.reminders == (date(2027, 1, 30), date(2027, 2, 9))
    assert schedule.suspend_on == date(2027, 2, 14)
    assert schedule.closure_notice(days_before=7) == date(2027, 3, 9)
    assert schedule.close_on == date(2027, 3, 16)


def test_custom_deadline_does_not_invent_questionnaire_or_standard_reminders():
    schedule = DiarySchedule.with_deadline(date(2028, 2, 29))
    assert schedule.reminders == ()
    assert schedule.close_on == date(2028, 3, 30)


@pytest.mark.parametrize('days', [-1, 0, 30, 31])
def test_closure_notice_must_precede_closure_during_suspension(days):
    with pytest.raises(ValueError):
        DiarySchedule.with_deadline(date(2027, 1, 1)).closure_notice(days_before=days)


@pytest.mark.parametrize('days,allowed', [(-1, False), (0, True), (30, True), (31, False)])
def test_reopening_window(days, allowed):
    archive = DiaryRetention(date(2027, 3, 15))
    assert archive.can_reopen(archive.closed_on + timedelta(days=days)) is allowed


@pytest.mark.parametrize('closed,expected', [
    (date(2026, 8, 31), date(2027, 2, 28)),
    (date(2027, 8, 31), date(2028, 2, 29)),
    (date(2028, 2, 29), date(2028, 8, 29)),
    (date(2027, 3, 31), date(2027, 9, 30)),
])
def test_retention_uses_six_calendar_months(closed, expected):
    archive = DiaryRetention(closed)
    assert archive.delete_on == expected
    assert archive.deletion_notice_on == expected - timedelta(days=15)


def test_new_closure_changes_only_one_childs_schedule():
    sibling = DiaryRetention(date(2027, 1, 1))
    reclosed = DiaryRetention(date(2027, 2, 20))
    assert reclosed.delete_on == date(2027, 8, 20)
    assert sibling.delete_on == date(2027, 7, 1)
