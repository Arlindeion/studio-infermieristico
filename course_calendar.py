"""Durable Calendar effects for courses and birth meetings."""
from sqlalchemy import false, select

from studio_models import AgendaDelivery, Corso, IncontroAccompagnamento

MODELS = {'Corso': Corso, 'IncontroAccompagnamento': IncontroAccompagnamento}


class CalendarLinkUncertain(RuntimeError):
    """The provider response cannot establish one unambiguous event identity."""


def supported(record):
    return isinstance(record, (Corso, IncontroAccompagnamento))


def generation(record):
    return record.creato_il.isoformat(timespec='microseconds') if record.creato_il else ''


def deleted(record):
    return bool(record.archiviato_il or getattr(record, 'stato', None) == 'Annullato')


def invalid(record, action):
    if action == 'delete':
        return not deleted(record)
    return deleted(record) or (isinstance(record, IncontroAccompagnamento) and
                              record.percorso.stato in {'Annullato', 'Archiviato'})


class CalendarChange:
    def __init__(self, record, *, force=False):
        from agenda_delivery import DeliveryBatch
        self.action = 'delete' if deleted(record) else 'sync'
        self.batch = DeliveryBatch()
        self.batch.enqueue(record, self.action, context={'force': True} if force else None)

    def send(self, handler):
        from agenda_delivery import deliver
        return deliver(self.batch.key, self.action, handler)


def claim_allowed(session, batch, action):
    """Serialize claims for one entity, keeping uncertain predecessors visible."""
    if action not in {'sync', 'delete'}:
        return True
    row = session.execute(select(AgendaDelivery.id, AgendaDelivery.entity, AgendaDelivery.entity_id).where(
        AgendaDelivery.batch == batch, AgendaDelivery.action == action)).first()
    if row is None or row.entity not in MODELS:
        return True
    if session.get_bind().dialect.name == 'sqlite':
        session.execute(AgendaDelivery.__table__.update().where(false()).values(id=AgendaDelivery.id))
    session.get(MODELS[row.entity], row.entity_id, populate_existing=True, with_for_update=True)
    other = session.scalar(select(AgendaDelivery.id).where(
        AgendaDelivery.entity == row.entity, AgendaDelivery.entity_id == row.entity_id,
        AgendaDelivery.id != row.id, AgendaDelivery.action.in_(['sync', 'delete']),
        AgendaDelivery.state.in_(['sending', 'review']),
    ).limit(1))
    return other is None


def find_existing(record, service, calendar_id, execute):
    """Inspect every returned page and validate all metadata locally."""
    token = None
    seen = set()
    matches = set()
    expected = generation(record)
    if not expected:
        raise CalendarLinkUncertain('Missing entity generation.')
    for _ in range(10):
        args = dict(calendarId=calendar_id, privateExtendedProperty=f'studioEntityId={record.id}',
                    showDeleted=False, maxResults=100)
        if token:
            args['pageToken'] = token
        response = execute(service.events().list(**args))
        if not isinstance(response, dict) or not isinstance(response.get('items', []), list):
            raise CalendarLinkUncertain('Incomplete event search.')
        for event in response.get('items', []):
            if not isinstance(event, dict):
                raise CalendarLinkUncertain('Invalid event search item.')
            props = ((event.get('extendedProperties') or {}).get('private') or {})
            if props.get('studioEntity') != type(record).__name__ or props.get('studioEntityId') != str(record.id):
                continue
            if event.get('status') == 'cancelled':
                continue
            if (props.get('studioSource') != 'sito-admin' or props.get('studioEntityCreatedAt') != expected
                    or not isinstance(event.get('id'), str) or not event['id']):
                raise CalendarLinkUncertain('Ambiguous event ownership or generation.')
            matches.add(event['id'])
        token = response.get('nextPageToken')
        if not token:
            if len(matches) > 1:
                raise CalendarLinkUncertain('Multiple events match the entity.')
            return next(iter(matches), None)
        if not isinstance(token, str) or token in seen:
            raise CalendarLinkUncertain('Invalid event pagination.')
        seen.add(token)
    raise CalendarLinkUncertain('Event search page limit exceeded.')


def send_action(record, action, context, env):
    if action == 'sync' and record.sincronizzazione in {'difforme', 'eliminato_esternamente'} and not context.get('force'):
        raise CalendarLinkUncertain('External conflict requires an explicit decision.')
    # Stored links retain their existing compatibility. Unknown links require
    # a complete read before any insert, including after a lost response.
    if not record.google_event_id:
        calendar_id = env['app'].config.get('GOOGLE_CALENDAR_ID')
        service = env['_ottieni_servizio_calendario']()
        if calendar_id and service is None and action == 'delete':
            from agenda_delivery import mark_not_submitted
            mark_not_submitted()
            record.sincronizzazione = 'errore'
            env['registra_evento']('google_calendar', 'errore',
                'Eliminazione Calendar non iniziata: servizio non disponibile.', type(record).__name__, record.id)
            return False
        if calendar_id and service is not None:
            identity = find_existing(record, service, calendar_id, env['_esegui_richiesta_calendario'])
            if identity:
                record.google_event_id = identity
                env['db'].session.commit()
                env['registra_evento']('google_calendar', 'avviso',
                    'Collegamento all’evento Calendar recuperato prima della sincronizzazione.',
                    type(record).__name__, record.id, {'google_event_id': identity})
            elif action == 'delete':
                record.sincronizzazione = 'non_collegato'
                env['db'].session.commit()
                return True
    if isinstance(record, Corso):
        handler = env['elimina_evento_calendario_corso'] if action == 'delete' else env['crea_o_aggiorna_evento_calendario_corso']
        return handler(record)
    if action == 'delete':
        return env['elimina_evento_calendario_generico'](record, 'IncontroAccompagnamento')
    return env['crea_o_aggiorna_evento_calendario_incontro'](record)
