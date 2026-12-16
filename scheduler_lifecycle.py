"""Scheduler policy, independent of Flask and APScheduler at import time."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class JobSpec:
    id: str
    name: str
    interval_minutes: int | None


JOB_SPECS = (
    JobSpec('recover_agenda_deliveries', 'Recupero notifiche agenda', 1),
    JobSpec('course_questionnaire_reminders', 'Promemoria questionari corsi', None),
    JobSpec('ricordi_24h_job', 'Controllo e invio ricordi 24h', 60),
    JobSpec('promemoria_call_sonno_job', 'Controllo promemoria call sonno 24h e 2h', 15),
    JobSpec('promemoria_richieste_job', 'Promemoria richieste operative scadute', 60),
    JobSpec('riconciliazione_calendar_job', 'Riallineamento e riconciliazione oraria Google Calendar', 60),
    JobSpec('manutenzione_admin_job', 'Conservazione privacy e pulizia email operative', 1440),
    JobSpec('complete_appointments_job', 'Chiusura appuntamenti trascorsi', 5),
)


def scheduler_enabled(*, testing: bool, debug: bool, environ: Mapping[str, str]) -> bool:
    if testing or environ.get('DISABLE_SCHEDULER', '').lower() in {'1', 'true', 'yes'}:
        return False
    return not debug or environ.get('WERKZEUG_RUN_MAIN') == 'true'


def start_scheduler_if_enabled(
    scheduler: Any,
    callbacks: Mapping[str, Callable[[], Any]],
    *,
    testing: bool,
    debug: bool,
    environ: Mapping[str, str],
) -> bool:
    """Register and start all jobs after successful application assembly.

    Idempotent for sequential calls on a running scheduler instance. This is
    not a distributed lock: the existing single-worker deployment is required.
    """
    if not scheduler_enabled(testing=testing, debug=debug, environ=environ):
        return False
    if scheduler.running:
        return False

    expected = {spec.id for spec in JOB_SPECS}
    if set(callbacks) != expected or not all(callable(func) for func in callbacks.values()):
        raise ValueError('Configurazione dei callback scheduler incompleta o non valida.')

    for spec in JOB_SPECS:
        scheduler.add_job(
            func=callbacks[spec.id],
            **({'trigger': 'cron', 'minute': '*'} if spec.interval_minutes is None
               else {'trigger': 'interval', 'minutes': spec.interval_minutes}),
            id=spec.id,
            name=spec.name,
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )
    scheduler.start()
    return True
