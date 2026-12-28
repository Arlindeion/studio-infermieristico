"""Descriptive, denominator-aware sleep diary calculations.

Only recorded local times and explicit completeness declarations contribute to
night/day averages. Ambiguous or nonexistent Europe/Rome wall times and
negative intervals are excluded instead of being guessed.
"""

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

ROME = ZoneInfo('Europe/Rome')
COMPLETE_COVERAGE = {'none', 'complete'}


def _utc_instant(day, clock_time):
    if day is None or not isinstance(clock_time, time):
        return None
    wall = datetime.combine(day, clock_time.replace(tzinfo=None))
    first = wall.replace(tzinfo=ROME, fold=0)
    second = wall.replace(tzinfo=ROME, fold=1)
    first_utc = first.astimezone(timezone.utc)
    round_trip = first_utc.astimezone(ROME).replace(tzinfo=None)
    if round_trip != wall:
        return None  # nonexistent local time during the spring transition
    if first.utcoffset() != second.utcoffset():
        return None  # repeated local hour; the diary does not record the fold
    return first_utc


def interval_instants(start_day, start_time, end_day, end_time):
    start = _utc_instant(start_day, start_time)
    end = _utc_instant(end_day, end_time)
    if start is None or end is None or end <= start:
        return None
    return start, end


def elapsed_local_minutes(start_day, start_time, end_day, end_time):
    interval = interval_instants(start_day, start_time, end_day, end_time)
    if interval is None:
        return None
    return int((interval[1] - interval[0]).total_seconds() // 60)


def union_minutes(intervals):
    """Return elapsed minutes for a union of UTC intervals (no double count)."""
    ordered = sorted((start, end) for start, end in intervals if end > start)
    if not ordered:
        return 0
    total = timedelta(0)
    current_start, current_end = ordered[0]
    for start, end in ordered[1:]:
        if start <= current_end:
            current_end = max(current_end, end)
        else:
            total += current_end - current_start
            current_start, current_end = start, end
    total += current_end - current_start
    return int(total.total_seconds() // 60)


def summarize_sleep_days(days):
    """Summarize explicitly complete/zero nap, wake and feeding counts."""
    result = {
        'nap_count_total': 0, 'nap_count_nights': 0,
        'night_wake_count_total': 0, 'night_wake_count_nights': 0,
        'feeding_count_total': 0, 'feeding_count_nights': 0,
        'nap_minutes_total': 0, 'nap_minutes_days': 0,
        'nap_duration_samples': 0, 'nap_duration_excluded_overlaps': 0,
        'awake_minutes_total': 0, 'awake_minutes_nights': 0,
        'awake_duration_samples': 0, 'awake_duration_incomplete_nights': 0,
        'partial_nap_days': 0, 'unknown_nap_days': 0,
        'partial_nights': 0, 'unknown_nights': 0,
        'partial_feeding_nights': 0, 'unknown_feeding_nights': 0,
        'missing_nap_days': 0, 'missing_nights': 0, 'missing_feeding_nights': 0,
        'wake_windows_total': 0, 'wake_window_samples': 0,
    }
    for day in days:
        nap_status = day.nap_completeness
        night_status = day.night_completeness
        feeding_status = day.feeding_completeness
        if nap_status in COMPLETE_COVERAGE:
            naps = sorted(
                (nap for nap in day.naps if nap.started_at and nap.ended_at),
                key=lambda nap: nap.started_at,
            )
            result['nap_count_total'] += 0 if nap_status == 'none' else len(day.naps)
            result['nap_count_nights'] += 1
            intervals = []
            accepted_naps = []
            previous_end = None
            for nap in naps:
                interval = interval_instants(day.observed_on, nap.started_at, day.observed_on, nap.ended_at)
                if interval is None:
                    continue
                if previous_end is not None and interval[0] < previous_end:
                    result['nap_duration_excluded_overlaps'] += 1
                    continue
                intervals.append(interval)
                accepted_naps.append(nap)
                previous_end = interval[1]
            if nap_status == 'none' or all(nap.started_at and nap.ended_at for nap in day.naps):
                result['nap_minutes_total'] += union_minutes(intervals)
                result['nap_minutes_days'] += 1
            result['nap_duration_samples'] += len(accepted_naps)
            for previous, following in zip(accepted_naps, accepted_naps[1:]):
                if previous.ended_at and following.started_at:
                    gap = elapsed_local_minutes(
                        day.observed_on, previous.ended_at,
                        day.observed_on, following.started_at,
                    )
                    if gap is not None:
                        result['wake_windows_total'] += gap
                        result['wake_window_samples'] += 1
        elif nap_status == 'partial':
            result['partial_nap_days'] += 1
        elif nap_status == 'unknown':
            result['unknown_nap_days'] += 1
        else:
            result['missing_nap_days'] += 1

        if night_status in COMPLETE_COVERAGE:
            events = day.night_events
            result['night_wake_count_total'] += 0 if night_status == 'none' else len(events)
            result['night_wake_count_nights'] += 1
            intervals = []
            durations_complete = True
            for event in events:
                start_day = day.observed_on + timedelta(days=1 if event.woke_next_day else 0)
                end_day = day.observed_on + timedelta(days=1 if event.resettled_next_day else 0)
                interval = interval_instants(start_day, event.woke_at, end_day, event.resettled_at)
                if interval is None:
                    durations_complete = False
                else:
                    intervals.append(interval)
            if night_status == 'none' or durations_complete:
                result['awake_minutes_total'] += union_minutes(intervals)
                result['awake_minutes_nights'] += 1
                result['awake_duration_samples'] += len(intervals)
            elif events:
                result['awake_duration_incomplete_nights'] += 1
        elif night_status == 'partial':
            result['partial_nights'] += 1
        elif night_status == 'unknown':
            result['unknown_nights'] += 1
        else:
            result['missing_nights'] += 1

        if feeding_status in COMPLETE_COVERAGE:
            result['feeding_count_total'] += (
                0 if feeding_status == 'none'
                else sum(event.feeding == 'yes' for event in day.night_events)
            )
            result['feeding_count_nights'] += 1
        elif feeding_status == 'partial':
            result['partial_feeding_nights'] += 1
        elif feeding_status == 'unknown':
            result['unknown_feeding_nights'] += 1
        else:
            result['missing_feeding_nights'] += 1

    result['average_naps_per_complete_day'] = (
        result['nap_count_total'] / result['nap_count_nights']
        if result['nap_count_nights'] else None
    )
    result['average_nap_minutes_per_complete_day'] = (
        result['nap_minutes_total'] / result['nap_minutes_days']
        if result['nap_minutes_days'] else None
    )
    result['average_wakes_per_complete_night'] = (
        result['night_wake_count_total'] / result['night_wake_count_nights']
        if result['night_wake_count_nights'] else None
    )
    result['average_feedings_per_complete_night'] = (
        result['feeding_count_total'] / result['feeding_count_nights']
        if result['feeding_count_nights'] else None
    )
    result['average_awake_minutes_per_complete_night'] = (
        result['awake_minutes_total'] / result['awake_minutes_nights']
        if result['awake_minutes_nights'] else None
    )
    result['average_wake_window_minutes'] = (
        result['wake_windows_total'] / result['wake_window_samples']
        if result['wake_window_samples'] else None
    )
    return result
