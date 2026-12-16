"""Append-only local receipts. No provider, email or calendar side effects."""
from copy import deepcopy

METHODS = ('Contanti', 'POS', 'Bonifico')


def balance(item):
    extra = item.extra_dict()
    if extra.get('manual_payment') == 'Pagamento già effettuato':
        return 0
    quote = extra.get('offer_quote') or extra.get('nexi_quote') or {}
    return extra.get('balance_cents', quote.get('balance_cents', 0))


def positions(item):
    extra = item.extra_dict()
    pair = item.corso_tipo == 'disostruzione-pediatrica' and bool(extra.get('nome_secondo_partecipante'))
    members = [('first', item.nome), ('second', extra['nome_secondo_partecipante'])] if pair else [('all', item.nome)]
    statuses = extra.get('receipt_positions', {})
    active = [key for key, _ in members if key not in statuses]
    due = balance(item)
    return [dict(member=key, name=name, status=statuses.get(key),
                 balance=due // len(active) if key in active else 0) for key, name in members]


def financial_guard(item, extra):
    keys = ('balance_cents', 'receipt_positions', 'weaning_family', 'weaning_reductions',
            'weaning_credits_received', 'recovery_pending', 'recovery_used', 'manual_payment',
            'offer_quote', 'nexi_quote', 'refund_status')
    return dict(state=item.stato, seats=item.posti, financial={key: deepcopy(extra.get(key)) for key in keys})


def apply(item, action, member, method=None):
    if item.stato != 'Confermato':
        raise ValueError('Posizione non confermata.')
    extra = item.extra_dict()
    if extra.get('recovery_pending'):
        raise ValueError('Gestire prima il recupero.')
    position = next((p for p in positions(item) if p['member'] == member), None)
    if (not position or position['status'] == 'No show'
            or (action == 'settle' and (position['status'] or position['balance'] <= 0))):
        raise ValueError('Saldo già gestito o partecipante non valido.')
    if action == 'settle' and method not in METHODS:
        raise ValueError('Seleziona Contanti, POS o Bonifico.')
    before = financial_guard(item, extra)
    amount = position['balance']
    extra.setdefault('receipt_positions', {})[member] = 'Saldato' if action == 'settle' else 'No show'
    extra['balance_cents'] = balance(item) - amount
    if action == 'settle' and extra.get('weaning_family'):
        extra['weaning_family']['paid_cents'] += amount
    if action == 'no_show':
        item.posti = max(0, item.posti - 1) if member != 'all' else 0
        if item.posti == 0:
            item.stato = 'Annullato'
    # Attendance is separate from cancellations: no recovery, cancellation mail or provider writes.
    return extra, amount, before


def restore(item, operation):
    extra = item.extra_dict()
    if financial_guard(item, extra) != operation.after:
        raise ValueError('La posizione economica è cambiata: impossibile correggere automaticamente.')
    item.stato = operation.before['state']
    item.posti = operation.before['seats']
    before = operation.before['financial']
    for key in ('balance_cents', 'receipt_positions', 'weaning_family'):
        if before[key] is None:
            extra.pop(key, None)
        else:
            extra[key] = deepcopy(before[key])
    return extra
