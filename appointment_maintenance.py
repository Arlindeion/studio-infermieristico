"""Local appointment maintenance, independent of HTTP and external services."""

import json
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select

from agenda_reservation import commit_agenda_change


def complete_elapsed_appointments(
    session, appointment_model, audit_model, *, now: datetime,
    interval_end: Callable[[object], datetime],
) -> int:
    """Complete elapsed active appointments and audit them in one transaction.

    The caller supplies the studio's timezone-aware clock and interval policy.
    Reuse the agenda writer lock so a concurrent reschedule cannot be silently
    overwritten. No request context, network call, or user attribution.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('Appointment maintenance requires an aware clock.')

    def apply_change():
        candidates = session.scalars(
            select(appointment_model).where(
                appointment_model.stato == 'Confermato',
                appointment_model.archiviato_il.is_(None),
                appointment_model.data <= now.date().isoformat(),
            ).order_by(appointment_model.id).with_for_update()
        ).all()
        completed = 0
        for appointment in candidates:
            try:
                end = interval_end(appointment)
                elapsed = end < now
            except (TypeError, ValueError, OverflowError):
                # Preserve malformed historical rows for manual review.
                continue
            if not elapsed:
                continue
            appointment.stato = 'Concluso'
            session.add(audit_model(
                azione='stato_automatico',
                entita_tipo='Appuntamento',
                entita_id=appointment.id,
                dettagli=json.dumps({'da': 'Confermato', 'a': 'Concluso'}, ensure_ascii=False),
                admin_id=None,
            ))
            completed += 1
        return completed

    _, completed = commit_agenda_change(
        session, appointment_model.__table__, (), (), lambda: True, apply_change,
    )
    return completed
