from datetime import date, time
from types import SimpleNamespace

from sleep_diary_metrics import elapsed_local_minutes, summarize_sleep_days, union_minutes


def _nap(start, end):
    return SimpleNamespace(started_at=start, ended_at=end)


def _event(wake, resettled=None, *, woke_next=False, resettled_next=False, feeding='no'):
    return SimpleNamespace(
        woke_at=wake, resettled_at=resettled,
        woke_next_day=woke_next, resettled_next_day=resettled_next,
        feeding=feeding,
    )


def _day(day, *, nap_status=None, night_status=None, feeding_status=None, naps=(), events=()):
    return SimpleNamespace(
        observed_on=day, nap_completeness=nap_status,
        night_completeness=night_status, feeding_completeness=feeding_status,
        naps=list(naps), night_events=list(events),
    )


def test_average_uses_only_two_complete_nights_and_keeps_zero_distinct_from_missing():
    days = [
        _day(date(2026, 12, 1), night_status='complete', events=[
            _event(time(1, 0), time(1, 10)), _event(time(2, 0), time(2, 10)),
        ]),
        _day(date(2026, 12, 2), night_status='complete', events=[
            _event(time(3, 0), time(3, 10)),
        ]),
        _day(date(2026, 12, 3), night_status='partial', events=[_event(time(1, 0))]),
        _day(date(2026, 12, 4), night_status='unknown'),
    ]
    summary = summarize_sleep_days(days)

    assert summary['average_wakes_per_complete_night'] == 1.5
    assert summary['night_wake_count_nights'] == 2
    assert summary['night_wake_count_total'] == 3
    assert summary['partial_nights'] == 1
    assert summary['unknown_nights'] == 1
    assert summary['missing_nights'] == 0

    zero = summarize_sleep_days([_day(date(2026, 12, 5), night_status='none')])
    missing = summarize_sleep_days([_day(date(2026, 12, 5))])
    assert zero['average_wakes_per_complete_night'] == 0
    assert zero['night_wake_count_nights'] == 1
    assert missing['average_wakes_per_complete_night'] is None
    assert missing['night_wake_count_nights'] == 0
    assert missing['missing_nights'] == 1


def test_union_of_intervals_crossing_midnight_does_not_double_count_overlap():
    from datetime import datetime, timezone

    start = datetime(2026, 12, 1, 23, 30, tzinfo=timezone.utc)
    middle = datetime(2026, 12, 2, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc)
    finish = datetime(2026, 12, 2, 1, 0, tzinfo=timezone.utc)
    assert union_minutes([(start, middle), (end, finish)]) == 60
    assert union_minutes([(start, finish), (middle, finish)]) == 90


def test_dst_spring_gap_is_rejected_and_fall_ambiguous_wall_time_is_rejected():
    assert elapsed_local_minutes(date(2026, 3, 29), time(1, 50), date(2026, 3, 29), time(3, 10)) == 20
    assert elapsed_local_minutes(date(2026, 10, 25), time(2, 10), date(2026, 10, 25), time(2, 40)) is None


def test_nap_duration_zero_and_missing_coverage_are_not_conflated():
    complete_zero = _day(date(2026, 12, 1), nap_status='none')
    complete_nap = _day(date(2026, 12, 2), nap_status='complete', naps=[_nap(time(12), time(12, 30))])
    unknown = _day(date(2026, 12, 3), nap_status='unknown', naps=[_nap(time(13), time(13, 30))])
    summary = summarize_sleep_days([complete_zero, complete_nap, unknown])
    assert summary['average_naps_per_complete_day'] == 0.5
    assert summary['average_nap_minutes_per_complete_day'] == 15
    assert summary['nap_minutes_days'] == 2
    assert summary['unknown_nap_days'] == 1


def test_missing_night_endpoint_excludes_duration_but_not_complete_wake_count():
    day = _day(date(2026, 12, 1), night_status='complete', events=[_event(time(1, 0))])
    summary = summarize_sleep_days([day])
    assert summary['average_wakes_per_complete_night'] == 1
    assert summary['awake_minutes_nights'] == 0
    assert summary['awake_duration_incomplete_nights'] == 1


def test_complete_feeding_count_includes_zero_and_separates_partial_unknown_and_missing():
    days = [
        _day(date(2026, 12, 1), feeding_status='complete', events=[
            _event(time(1), feeding='yes'), _event(time(3), feeding='no'),
        ]),
        _day(date(2026, 12, 2), feeding_status='none'),
        _day(date(2026, 12, 3), feeding_status='partial'),
        _day(date(2026, 12, 4), feeding_status='unknown'),
        _day(date(2026, 12, 5)),
    ]
    summary = summarize_sleep_days(days)
    assert summary['average_feedings_per_complete_night'] == 0.5
    assert summary['feeding_count_nights'] == 2
    assert summary['partial_feeding_nights'] == 1
    assert summary['unknown_feeding_nights'] == 1
    assert summary['missing_feeding_nights'] == 1
