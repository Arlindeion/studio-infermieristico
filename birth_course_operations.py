"""Birth enrollment evidence, independent of attendance and reminder recipients."""
import json

ATTENDANCE = ('', 'presente', 'assente')
OUTCOMES = ('', 'iscritta', 'da ricontattare', 'non interessata')


def evidence(registration):
    return dict(registration.extra_dict().get('birth_enrollment', {}))


def store(registration, state):
    extra = registration.extra_dict()
    extra['birth_enrollment'] = state
    registration.dati_extra = json.dumps(extra, ensure_ascii=False)


def eligible_series(series, meetings, today):
    return (series.reminder_emails is not None and series.stato not in ('Annullato', 'Concluso', 'Archiviato')
            and any(meeting.data >= today for meeting in meetings))
