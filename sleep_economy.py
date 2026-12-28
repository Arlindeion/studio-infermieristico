"""Manual sleep-program economy records and year-by-year admin reporting."""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from studio_models import (
    CallSonno, SleepFollowupCall, SleepProgram, SleepProgramChange,
    SleepProgramTransaction,
)
from studio_models.base import db, utc_now


SOURCE_LABELS = {
    'instagram': 'Instagram',
    'facebook': 'Facebook',
    'tiktok': 'TikTok',
    'google': 'Google',
    'passaparola': 'Passaparola',
    'professionista': 'Professionista',
    'percorso_nascita': 'Corso preparto / percorso nascita',
    'altra_attivita_studio': 'Altra attività dello Studio',
    'cliente_studio': 'Cliente dello Studio',
    'altro': 'Altro',
}
TRANSACTION_KINDS = {'incasso', 'rimborso'}
TRANSACTION_CATEGORIES = {'acconto', 'saldo', 'upgrade', 'extra', 'altro'}
PAYMENT_METHODS = {'contanti', 'bonifico', 'carta', 'online', 'altro'}
FORMULAS = {'mirata', 'percorso', 'affiancamento'}
FORMULA_LEVEL = {'mirata': 1, 'percorso': 2, 'affiancamento': 3}


class SleepEconomyValidationError(ValueError):
    """Raised when a manual economic record is incomplete or inconsistent."""


def record_transaction(
    owner, *, kind, category, amount_cents, occurred_on, method, reference=None, note=None,
    submission_key=None,
):
    if kind not in TRANSACTION_KINDS:
        raise SleepEconomyValidationError('Seleziona incasso o rimborso.')
    if category not in TRANSACTION_CATEGORIES:
        raise SleepEconomyValidationError('Seleziona una causale valida.')
    if not isinstance(amount_cents, int) or isinstance(amount_cents, bool) or amount_cents <= 0:
        raise SleepEconomyValidationError('L’importo deve essere maggiore di zero.')
    if not isinstance(occurred_on, date):
        raise SleepEconomyValidationError('Inserisci la data del movimento.')
    if method not in PAYMENT_METHODS:
        raise SleepEconomyValidationError('Seleziona un metodo valido.')
    reference = (reference or '').strip() or None
    note = (note or '').strip() or None
    if reference and len(reference) > 120:
        raise SleepEconomyValidationError('Il riferimento può contenere al massimo 120 caratteri.')
    if note and len(note) > 300:
        raise SleepEconomyValidationError('La nota può contenere al massimo 300 caratteri.')
    if submission_key is not None and (
        not isinstance(submission_key, str) or not 24 <= len(submission_key) <= 80
    ):
        raise SleepEconomyValidationError('Ricarica il modulo prima di registrare il movimento.')
    if isinstance(owner, SleepProgram):
        locked_program = SleepProgram.query.filter_by(id=owner.id).with_for_update().one()
        program_id, call_id = locked_program.id, None
        source_call = locked_program.source_call
        if source_call is not None:
            # Both entry points serialize against the same source call row.
            source_call = CallSonno.query.filter_by(id=source_call.id).with_for_update().one()
    elif isinstance(owner, CallSonno):
        linked_program = SleepProgram.query.filter_by(source_call_id=owner.id).one_or_none()
        if linked_program is not None:
            locked_program = SleepProgram.query.filter_by(id=linked_program.id).with_for_update().one()
            balance_program_id = locked_program.id
        else:
            balance_program_id = None
        source_call = CallSonno.query.filter_by(id=owner.id).with_for_update().one()
        program_id, call_id = None, source_call.id
    else:
        raise SleepEconomyValidationError('Pratica economica non valida.')

    if submission_key:
        existing = SleepProgramTransaction.query.filter_by(idempotency_key=submission_key).one_or_none()
        expected_owner = (program_id, call_id)
        existing_owner = (
            (existing.sleep_program_id, existing.call_sonno_id) if existing else None
        )
        existing_payload = (
            (existing.kind, existing.category, existing.amount_cents, existing.occurred_on,
             existing.method, existing.reference, existing.note) if existing else None
        )
        requested_payload = (
            kind, category, amount_cents, occurred_on, method, reference, note,
        )
        if existing is not None:
            if existing_owner == expected_owner and existing_payload == requested_payload:
                db.session.rollback()
                return existing
            raise SleepEconomyValidationError('Questo invio è già stato usato per un altro movimento.')

    balance_program_id = program_id
    if source_call is not None and balance_program_id is None:
        linked_program = SleepProgram.query.filter_by(source_call_id=source_call.id).one_or_none()
        balance_program_id = linked_program.id if linked_program is not None else None
    previous_transactions = SleepProgramTransaction.query.filter(
        db.or_(
            SleepProgramTransaction.call_sonno_id == source_call.id if source_call else db.false(),
            SleepProgramTransaction.sleep_program_id == balance_program_id if balance_program_id else db.false(),
        )
    ).all()
    if kind == 'rimborso':
        online_paid = (
            source_call.prezzo_centesimi or 0
            if source_call and source_call.pagamento_confermato_il else 0
        )
        has_recorded_refund = any(
            item.kind == 'rimborso' for item in previous_transactions
        )
        legacy_full_refund = bool(
            source_call and source_call.stato_pagamento == 'Rimborsato'
            and online_paid and not has_recorded_refund
        )
        if legacy_full_refund and amount_cents != online_paid:
            raise SleepEconomyValidationError(
                'La call risulta già rimborsata integralmente: per riconciliarla '
                'registra l’importo del pagamento originario.'
            )
        received = online_paid + sum(
            item.amount_cents for item in previous_transactions if item.kind == 'incasso'
        )
        refunded = sum(
            item.amount_cents for item in previous_transactions if item.kind == 'rimborso'
        )
        if amount_cents > received - refunded:
            raise SleepEconomyValidationError('Il rimborso supera gli incassi registrati.')
    transaction = SleepProgramTransaction(
        sleep_program_id=program_id, call_sonno_id=call_id,
        kind=kind, category=category, amount_cents=amount_cents,
        occurred_on=occurred_on, method=method, reference=reference, note=note,
        idempotency_key=submission_key,
    )
    db.session.add(transaction)
    if source_call is not None and source_call.pagamento_confermato_il:
        original = source_call.prezzo_centesimi or 0
        paid = original + sum(
            item.amount_cents for item in previous_transactions if item.kind == 'incasso'
        ) + (amount_cents if kind == 'incasso' else 0)
        refunded = sum(
            item.amount_cents for item in previous_transactions if item.kind == 'rimborso'
        ) + (amount_cents if kind == 'rimborso' else 0)
        legacy_refund_state = source_call.stato_pagamento in {
            'Rimborsato', 'Rimborsato parziale',
        } and not any(item.kind == 'rimborso' for item in previous_transactions)
        if not legacy_refund_state or kind == 'rimborso':
            source_call.stato_pagamento = (
                'Rimborsato' if refunded >= paid and refunded else
                'Rimborsato parziale' if refunded else 'Confermato'
            )
    db.session.commit()
    return transaction


def record_upgrade(program, *, formula, amount_cents, effective_on, note=None):
    if formula not in FORMULAS:
        raise SleepEconomyValidationError('Seleziona una formula valida.')
    if not isinstance(amount_cents, int) or isinstance(amount_cents, bool) or amount_cents < 0:
        raise SleepEconomyValidationError('L’importo concordato non è valido.')
    if not isinstance(effective_on, date):
        raise SleepEconomyValidationError('Inserisci la data di decorrenza.')
    # Serialize upgrades for the same program and read fresh history after locking.
    program = SleepProgram.query.filter_by(id=program.id).with_for_update().one()
    db.session.expire(program, ['changes'])
    # Keep one chronological history: later insertions cannot rewrite accepted terms.
    if any(change.effective_on >= effective_on for change in program.changes):
        raise SleepEconomyValidationError('La decorrenza deve essere successiva all’ultimo upgrade registrato.')
    prior_formula, prior_amount = effective_program_terms(program, effective_on)
    if prior_formula in FORMULA_LEVEL and FORMULA_LEVEL[formula] <= FORMULA_LEVEL[prior_formula]:
        raise SleepEconomyValidationError('La nuova formula deve essere superiore alla formula valida alla decorrenza.')
    note = (note or '').strip() or None
    if note and len(note) > 300:
        raise SleepEconomyValidationError('La nota può contenere al massimo 300 caratteri.')
    change = SleepProgramChange(
        program=program, previous_formula=prior_formula, formula=formula,
        previous_amount_cents=prior_amount, amount_cents=amount_cents,
        effective_on=effective_on, note=note,
    )
    if effective_on <= datetime.now(ZoneInfo('Europe/Rome')).date():
        program.formula = formula
        program.agreed_amount_cents = amount_cents
    db.session.add(change)
    db.session.commit()
    return change


def effective_program_terms(program, on_date):
    """Return manually agreed formula and amount effective on a calendar date."""
    changes = sorted(program.changes, key=lambda change: (change.effective_on, change.id or 0))
    if not changes:
        return program.formula, program.agreed_amount_cents
    applicable = [change for change in changes if change.effective_on <= on_date]
    if applicable:
        latest = applicable[-1]
        return latest.formula, latest.amount_cents
    first = changes[0]
    return first.previous_formula, first.previous_amount_cents


def _financial_position_from_transactions(program, transactions):
    call = program.source_call
    online_paid = (call.prezzo_centesimi or 0) if call and call.pagamento_confermato_il else 0
    received = online_paid + sum(
        item.amount_cents for item in transactions if item.kind == 'incasso'
    )
    refunded = sum(item.amount_cents for item in transactions if item.kind == 'rimborso')
    if call and call.stato_pagamento == 'Rimborsato' and not refunded:
        refunded = online_paid
    net_received = received - refunded
    _formula, agreed = effective_program_terms(
        program, datetime.now(ZoneInfo('Europe/Rome')).date(),
    )
    if agreed is None and call is not None:
        agreed = call.prezzo_centesimi
    balance = agreed - net_received if agreed is not None else None
    return {
        'agreed_cents': agreed, 'received_cents': received,
        'refunded_cents': refunded, 'net_cents': net_received,
        'residual_cents': max(balance, 0) if balance is not None else None,
        'excess_cents': max(-balance, 0) if balance is not None else None,
        'unreconciled_partial_refund': bool(
            call and call.stato_pagamento == 'Rimborsato parziale'
            and not any(item.kind == 'rimborso' for item in transactions)
        ),
    }


def program_financial_positions(programs):
    """Return current balances for programs with one batched movement query."""
    programs = list(programs)
    if not programs:
        return {}
    program_ids = [program.id for program in programs]
    call_ids = [program.source_call_id for program in programs if program.source_call_id]
    transactions = SleepProgramTransaction.query.filter(db.or_(
        SleepProgramTransaction.sleep_program_id.in_(program_ids),
        SleepProgramTransaction.call_sonno_id.in_(call_ids) if call_ids else db.false(),
    )).all()
    by_program = defaultdict(list)
    program_by_call = {
        program.source_call_id: program.id for program in programs if program.source_call_id
    }
    for item in transactions:
        if item.sleep_program_id is not None:
            by_program[item.sleep_program_id].append(item)
        elif item.call_sonno_id in program_by_call:
            by_program[program_by_call[item.call_sonno_id]].append(item)
    return {
        program.id: _financial_position_from_transactions(
            program, by_program[program.id],
        )
        for program in programs
    }


def program_financial_position(program):
    """Return the current balance of one program and its linked call."""
    return program_financial_positions([program])[program.id]


def _local_date(value):
    if value is None:
        return None
    if hasattr(value, 'date'):
        if getattr(value, 'tzinfo', None) is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(ZoneInfo('Europe/Rome')).date()
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def annual_report(year):
    local_zone = ZoneInfo('Europe/Rome')
    start_utc = datetime(year, 1, 1, tzinfo=local_zone).astimezone(timezone.utc).replace(tzinfo=None)
    end_utc = datetime(year + 1, 1, 1, tzinfo=local_zone).astimezone(timezone.utc).replace(tzinfo=None)
    start_day, end_day = date(year, 1, 1), date(year + 1, 1, 1)
    all_calls = CallSonno.query.filter(db.or_(
        db.and_(CallSonno.creato_il >= start_utc, CallSonno.creato_il < end_utc),
        db.and_(CallSonno.pagamento_confermato_il >= start_utc,
                CallSonno.pagamento_confermato_il < end_utc),
        db.and_(CallSonno.supporto_whatsapp_attivato_il >= start_utc,
                CallSonno.supporto_whatsapp_attivato_il < end_utc),
        CallSonno.data.like(f'{year}-%'),
    )).all()
    transactions = SleepProgramTransaction.query.filter(
        SleepProgramTransaction.occurred_on >= start_day,
        SleepProgramTransaction.occurred_on < end_day,
    ).all()
    programs = SleepProgram.query.filter(db.or_(
        db.and_(SleepProgram.started_on >= start_day, SleepProgram.started_on < end_day),
        db.and_(SleepProgram.created_at >= start_utc, SleepProgram.created_at < end_utc),
    )).all()
    related_program_ids = {
        item.sleep_program_id for item in transactions if item.sleep_program_id is not None
    }
    relevant_programs = {
        program.id: program.source_call_id
        for program in SleepProgram.query.filter(
            db.or_(
                SleepProgram.id.in_(related_program_ids) if related_program_ids else db.false(),
                SleepProgram.source_call_id.in_([call.id for call in all_calls]) if all_calls else db.false(),
            )
        ).all()
    }
    program_source_calls = {
        program_id: call_id for program_id, call_id in relevant_programs.items() if call_id
    }
    call_transactions = defaultdict(list)
    call_ids = {call.id for call in all_calls}
    linked_program_ids = {
        program_id for program_id, call_id in program_source_calls.items() if call_id in call_ids
    }
    relevant_call_transactions = SleepProgramTransaction.query.filter(db.or_(
        SleepProgramTransaction.call_sonno_id.in_(call_ids) if call_ids else db.false(),
        SleepProgramTransaction.sleep_program_id.in_(linked_program_ids)
        if linked_program_ids else db.false(),
    )).all()
    for transaction in relevant_call_transactions:
        if transaction.call_sonno_id is not None:
            call_transactions[transaction.call_sonno_id].append(transaction)
        elif transaction.sleep_program_id in program_source_calls:
            call_transactions[program_source_calls[transaction.sleep_program_id]].append(transaction)
    month_rows = [
        {'month': month, 'leads': 0, 'appointments': 0, 'completed': 0,
         'paid_calls': 0, 'manual_programs': 0, 'whatsapp_started': 0,
         'upgrades': 0, 'extra_calls': 0, 'gross_cents': 0,
         'refund_cents': 0, 'unallocated_refund_cents': 0, 'net_cents': 0}
        for month in range(1, 13)
    ]
    source_calls = []
    for call in all_calls:
        created = _local_date(call.creato_il)
        if created and created.year == year:
            month_rows[created.month - 1]['leads'] += 1
            source_calls.append(call)
    for call in all_calls:
        whatsapp_started = _local_date(call.supporto_whatsapp_attivato_il)
        if whatsapp_started and whatsapp_started.year == year:
            month_rows[whatsapp_started.month - 1]['whatsapp_started'] += 1
        try:
            scheduled = date.fromisoformat(call.data[:10])
        except (TypeError, ValueError):
            continue
        if scheduled.year != year:
            continue
        if call.stato not in {'Annullata', 'Scaduta'}:
            month_rows[scheduled.month - 1]['appointments'] += 1
        if call.stato == 'Conclusa':
            month_rows[scheduled.month - 1]['completed'] += 1
    for call in all_calls:
        paid_on = _local_date(call.pagamento_confermato_il)
        if not paid_on or paid_on.year != year:
            continue
        row = month_rows[paid_on.month - 1]
        amount = call.prezzo_centesimi or 0
        row['gross_cents'] += amount
        recorded_refund = sum(
            item.amount_cents for item in call_transactions[call.id] if item.kind == 'rimborso'
        )
        row['paid_calls'] += 1
        if call.stato_pagamento == 'Rimborsato' and not recorded_refund:
            row['unallocated_refund_cents'] += amount
    for program in programs:
        if program.origin == 'manual':
            started = program.started_on or _local_date(program.created_at)
            if started and started.year == year:
                month_rows[started.month - 1]['manual_programs'] += 1
    for transaction in transactions:
        if transaction.occurred_on.year != year:
            continue
        row = month_rows[transaction.occurred_on.month - 1]
        if transaction.kind == 'incasso':
            row['gross_cents'] += transaction.amount_cents
        else:
            row['refund_cents'] += transaction.amount_cents
    for change in SleepProgramChange.query.filter(
        SleepProgramChange.effective_on >= start_day,
        SleepProgramChange.effective_on < end_day,
    ):
        month_rows[change.effective_on.month - 1]['upgrades'] += 1
    for followup in SleepFollowupCall.query.filter(
        SleepFollowupCall.quota_kind == 'extra',
        SleepFollowupCall.status.in_({'scheduled', 'completed'}),
        SleepFollowupCall.scheduled_at >= datetime(year, 1, 1),
        SleepFollowupCall.scheduled_at < datetime(year + 1, 1, 1),
    ):
        month_rows[followup.scheduled_at.month - 1]['extra_calls'] += 1
    for row in month_rows:
        row['net_cents'] = row['gross_cents'] - row['refund_cents'] - row['unallocated_refund_cents']
        for key in ('gross_cents', 'refund_cents', 'unallocated_refund_cents', 'net_cents'):
            value = row[key]
            sign = '−' if value < 0 else ''
            whole, fraction = divmod(abs(value), 100)
            row[key.replace('_cents', '_display')] = (
                f'{sign}€{whole:,}'.replace(',', '.') + f',{fraction:02d}'
            )

    source_stats = {'declared': defaultdict(lambda: {
                        'leads': 0, 'completed': 0, 'paid': 0, 'manual_programs': 0,
                    }),
                    'technical': defaultdict(lambda: {'leads': 0, 'completed': 0, 'paid': 0})}
    for call in source_calls:
        created = _local_date(call.creato_il)
        if not created or created.year != year:
            continue
        declared = call.fonte_dichiarata or 'non_indicata'
        technical = (call.utm_source or '').strip().lower() or 'non_attribuito'
        for group, key in (('declared', declared), ('technical', technical)):
            item = source_stats[group][key]
            item['leads'] += 1
            item['completed'] += call.stato == 'Conclusa'
            item['paid'] += call.pagamento_confermato_il is not None
    current_residual_cents = 0
    current_excess_cents = 0
    programs_without_agreed_amount = 0
    financial_positions = program_financial_positions(programs)
    for program in programs:
        if program.origin == 'manual':
            key = program.fonte_dichiarata or 'non_indicata'
            source_stats['declared'][key]['manual_programs'] += 1
        position = financial_positions[program.id]
        if position['residual_cents'] is None:
            programs_without_agreed_amount += 1
            continue
        current_residual_cents += position['residual_cents']
        current_excess_cents += position['excess_cents']
    for group in source_stats.values():
        for item in group.values():
            item['completion_rate'] = item['completed'] / item['leads'] if item['leads'] else None
            item['payment_rate'] = item['paid'] / item['leads'] if item['leads'] else None
    totals = {key: sum(row[key] for row in month_rows) for key in (
        'leads', 'appointments', 'completed', 'paid_calls', 'manual_programs',
        'whatsapp_started', 'upgrades', 'extra_calls',
        'gross_cents', 'refund_cents', 'net_cents',
    )}
    totals['unallocated_refund_cents'] = sum(
        row['unallocated_refund_cents'] for row in month_rows
    )
    totals['current_residual_cents'] = current_residual_cents
    totals['current_excess_cents'] = current_excess_cents
    totals['programs_without_agreed_amount'] = programs_without_agreed_amount
    for key in ('gross_cents', 'refund_cents', 'unallocated_refund_cents', 'net_cents',
                'current_residual_cents', 'current_excess_cents'):
        value = totals[key]
        sign = '−' if value < 0 else ''
        whole, fraction = divmod(abs(value), 100)
        totals[key.replace('_cents', '_display')] = (
            f'{sign}€{whole:,}'.replace(',', '.') + f',{fraction:02d}'
        )
    unreconciled_refunds = sum(
        call.stato_pagamento in {'Rimborsato', 'Rimborsato parziale'}
        and _local_date(call.pagamento_confermato_il) is not None
        and _local_date(call.pagamento_confermato_il).year == year
        and not any(item.kind == 'rimborso' for item in call_transactions[call.id])
        for call in all_calls
    )
    return {
        'year': year, 'months': month_rows, 'totals': totals,
        'sources_declared': sorted(source_stats['declared'].items()),
        'sources_technical': sorted(source_stats['technical'].items()),
        'source_labels': SOURCE_LABELS,
        'source_calls': sorted(source_calls, key=lambda item: item.creato_il or utc_now(), reverse=True),
        'unreconciled_refunds': unreconciled_refunds,
        'programs_without_agreed_amount': programs_without_agreed_amount,
    }
