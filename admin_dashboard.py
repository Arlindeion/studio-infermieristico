"""Read-only dashboard projections; no Flask globals or database writes."""

import calendar
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta


@dataclass(frozen=True)
class AgendaPeriod:
    view: str
    start: date
    end: date
    previous: date
    following: date


def agenda_period(args, today):
    """Resolve the same day/week/month navigation used by the admin UI."""
    view = args.get('vista', 'settimana')
    if view not in {'giorno', 'settimana', 'mese'}:
        view = 'settimana'
    month = args.get('mese', '').strip()
    try:
        if view == 'mese' and month:
            anchor = datetime.strptime(month, '%Y-%m').date().replace(day=1)
        else:
            anchor = datetime.strptime(args.get('data', today.isoformat()), '%Y-%m-%d').date()
    except ValueError:
        anchor = today
    if view == 'mese':
        start = anchor.replace(day=1)
        end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
        return AgendaPeriod(view, start, end,
                            (start - timedelta(days=1)).replace(day=1),
                            (end + timedelta(days=1)).replace(day=1))
    if view == 'settimana':
        start = anchor - timedelta(days=anchor.weekday())
        return AgendaPeriod(view, start, start + timedelta(days=6),
                            start - timedelta(days=7), start + timedelta(days=7))
    return AgendaPeriod(view, anchor, anchor,
                        anchor - timedelta(days=1), anchor + timedelta(days=1))


def week_layout(event):
    """Return server-side layout for the 07:00–22:00 weekly grid."""
    start = event['inizio']
    start_minute = start.hour * 60 + start.minute
    duration = max(1, int((event['fine'] - start).total_seconds() // 60))
    end_minute = start_minute + duration
    grid_start, grid_end = 7 * 60, 22 * 60
    grid_duration = grid_end - grid_start
    visible_start = max(grid_start, start_minute)
    visible_end = min(grid_end, end_minute)
    return {
        'week_duration_minutes': duration,
        'week_top_percent': (visible_start - grid_start) / grid_duration * 100,
        'week_height_percent': max((visible_end - visible_start) / grid_duration * 100, 1.8),
        'week_hidden': end_minute <= grid_start or start_minute >= grid_end,
    }


def build_agenda_context(args, today, month_labels, load_events):
    """Read the selected period once and build the existing template context."""
    period = agenda_period(args, today)
    by_day = defaultdict(list)
    for event in load_events(period.start, period.end):
        # Never mutate a dictionary returned by the Calendar/cache adapter.
        item = dict(event)
        if period.view == 'settimana':
            item.update(week_layout(item))
        by_day[item['inizio'].date()].append(item)
    days = ([period.start + timedelta(days=i) for i in range(7)]
            if period.view == 'settimana' else [])
    month_grid = []
    if period.view == 'mese':
        for week in calendar.Calendar(firstweekday=0).monthdatescalendar(
            period.start.year, period.start.month,
        ):
            month_grid.append([
                {'data': day, 'nel_mese': day.month == period.start.month,
                 'oggi': day == today, 'eventi': by_day.get(day, [])}
                for day in week
            ])
    return {
        'agenda_per_giorno': dict(by_day),
        'giorni_agenda': days,
        'inizio_agenda': period.start,
        'fine_agenda': period.end,
        'agenda_precedente': period.previous,
        'agenda_successiva': period.following,
        'calendario_mese': month_grid,
        'etichetta_mese': f'{month_labels[period.start.month - 1]} {period.start.year}',
        'vista_agenda': period.view,
        'eventi_oggi_count': len(by_day.get(today, [])),
    }


def patient_metrics(patients, pending_contacts=()):
    """Compute active-patient metrics and distinct owners of shared contacts."""
    active = [patient for patient in patients if patient.stato == 'attiva']
    owners = defaultdict(set)
    for patient in active:
        for contact in patient.recapiti:
            if contact.archiviato_il is None and contact.valore_normalizzato:
                owners[(contact.tipo, contact.valore_normalizzato)].add(patient.id)
    collisions = {patient_id for group in owners.values() if len(group) > 1
                  for patient_id in group}
    return {
        'totali': len(active),
        'da_verificare': sum(1 for patient in active if patient.anagrafica_da_verificare or patient.id in pending_contacts),
        'recapiti_incompleti': sum(1 for patient in active if not patient.telefono or not patient.email),
        'collisioni': len(collisions),
    }, collisions


def active_course_seats(registrations, fallback_seats):
    """Mirror SQL NOT IN: NULL status does not occupy a seat; zero is valid."""
    excluded = {'Annullato', 'Lista attesa', 'Invitato', None}
    return sum(
        item.posti if item.posti is not None else fallback_seats(item.partecipazione)
        for item in registrations
        if item.stato not in excluded and item.archiviata_il is None
    )


def weekly_course_metrics(overviews, today):
    """Reuse the already loaded active course overviews (inclusive 8 dates)."""
    first = today.isoformat()
    last = (today + timedelta(days=7)).isoformat()
    weekly = [item for item in overviews if first <= item['corso'].data <= last]
    return (len(weekly), sum(item['posti_attivi'] for item in weekly),
            sum(item['corso'].capienza_massima or 0 for item in weekly))


def sleep_funnel(calls):
    """Compute counters from the same materialized list shown in the admin."""
    counts = Counter(call.stato for call in calls)
    return {'in_attesa': counts['In attesa'], 'confermate': counts['Confermata'],
            'concluse': counts['Conclusa']}
