"""Course notification intents stored in the enrollment transaction."""
import json

from agenda_delivery import DeliveryBatch, deliver


class CourseNotifications:
    """Independent claim keys for each participant and action."""

    def __init__(self):
        self.items = []

    def enqueue(self, registration, action, **context):
        # Preserve the existing policy for absent addresses and waitlists.
        if action != 'alert' and (not registration.email or registration.stato in {'Lista attesa', 'Invitato'}):
            return
        batch = DeliveryBatch()
        batch.enqueue(registration, action, context=context or None)
        self.items.append((registration.id, action, batch.key))

    def send(self, registration, action, handler):
        matches = [key for identity, verb, key in self.items
                   if identity == registration.id and verb == action]
        if not matches:
            return None
        return deliver(matches[0], action, handler)


def send_course_action(record, action, context, env):
    """Rebuild the current message only after the durable claim."""
    context = context or {}
    if action == 'recovery_invite':
        return env['course_recovery_service']['deliver_invitation'](record, context['invitation_id'])
    if action == 'alert':
        return env['invia_email_alert_nuova_iscrizione'](record)
    if action == 'withdrawal':
        body = 'La rinuncia è registrata.'
        if record.extra_dict().get('recovery_pending'):
            body += ' Seguirà un invito personale alla prima edizione successiva disponibile, senza nuova iscrizione automatica.'
        return env['_invia_email_partecipante_corso'](record, 'Conferma della disdetta',
            body + '\n' + env['_firma_email_studio'](), 'Conferma disdetta non inviata.')
    if action == 'course_cancel':
        return env['invia_email_annullamento_iscrizione_corso'](record, context['previous_status'])
    if action == 'course_move':
        return env['invia_email_spostamento_iscrizione_corso'](record, context['previous_edition'])
    if action == 'edition_cancel':
        return env['invia_email_annullamento_edizione_corso'](record, record.corso, context['edition'])
    if action == 'course_update':
        return env['_invia_email_partecipante_corso'](record,
            f'Aggiornamento · {record.corso.titolo}',
            f'Buongiorno {record.nome},\n\nsono stati aggiornati i dettagli dell’edizione di {record.corso.titolo}.\n\n'
            f'Data e luogo: {env['_etichetta_data_corso'](record.corso)}\n\n'
            'Per chiarimenti o per comunicare una variazione, puoi contattare '
            f'lo studio ai seguenti recapiti:\n\n{env['_firma_email_studio']()}',
            'Aggiornamento corso non inviato a un partecipante.')
    if action != 'confirm':
        raise ValueError('Unknown course notification action.')
    sent = env['invia_email_conferma_iscrizione_corso'](record)
    extra = record.extra_dict()
    if extra.get('nexi_payment', {}).get('status') == 'paid':
        extra['nexi_payment']['email_status'] = 'sent' if sent is True else 'failed'
        record.dati_extra = json.dumps(extra, ensure_ascii=False)
        env['db'].session.commit()
    return sent
