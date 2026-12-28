from datetime import date, datetime, timedelta
from sqlalchemy import event

import pytest

import app as site
from sleep_economy import (
    SleepEconomyValidationError,
    annual_report,
    program_financial_positions,
    record_transaction,
    record_upgrade,
)
from studio_models import Persona, SleepFollowupCall, SleepProgram, SleepProgramTransaction


@pytest.fixture
def app_context():
    site.app.config.from_object('config.TestingConfig')
    with site.app.app_context():
        site.db.create_all()
        yield
        site.db.session.remove()
        site.db.drop_all()


def _person(name):
    person = Persona(nome=name)
    site.db.session.add(person)
    site.db.session.flush()
    return person


def test_manual_transactions_upgrades_and_annual_report_use_distinct_event_dates(app_context):
    family, child = _person('Genitore'), _person('Bambino')
    program = SleepProgram(
        family_persona_id=family.id, origin='manual', formula='percorso',
        status='active', started_on=date(2026, 4, 2), agreed_amount_cents=20000,
        fonte_dichiarata='professionista',
    )
    site.db.session.add(program)
    site.db.session.flush()
    from studio_models import SleepProgramChild
    participant = SleepProgramChild(
        sleep_program_id=program.id, child_persona_id=child.id,
    )
    site.db.session.add(participant)
    site.db.session.add(SleepFollowupCall(
        participant=participant, scheduled_at=datetime(2026, 6, 10, 10, 0),
        quota_kind='extra', status='scheduled',
    ))
    call = site.CallSonno(
        nome='Genitore Call', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica',
        consenso_privacy=True, data='2026-02-10', ora='10:00', stato='Conclusa',
        formula_scelta='mirata', prezzo_centesimi=7500, stato_pagamento='Confermato',
        pagamento_confermato_il=datetime(2026, 3, 5, 10, 0),
        creato_il=datetime(2026, 1, 15, 10, 0), fonte_dichiarata='passaparola',
        utm_source='instagram',
    )
    site.db.session.add(call)
    site.db.session.commit()

    record_transaction(
        program, kind='incasso', category='acconto', amount_cents=10000,
        occurred_on=date(2026, 4, 2), method='bonifico', reference='AC-01',
    )
    record_transaction(
        program, kind='incasso', category='saldo', amount_cents=10000,
        occurred_on=date(2026, 4, 20), method='bonifico', reference='SA-01',
    )
    record_transaction(
        program, kind='incasso', category='extra', amount_cents=5000,
        occurred_on=date(2026, 6, 1), method='contanti',
    )
    record_transaction(
        program, kind='rimborso', category='extra', amount_cents=2500,
        occurred_on=date(2026, 6, 5), method='bonifico',
    )
    record_transaction(
        call, kind='rimborso', category='saldo', amount_cents=1500,
        occurred_on=date(2026, 3, 18), method='bonifico', reference='RF-01',
    )
    record_upgrade(
        program, formula='affiancamento', amount_cents=35000,
        effective_on=date(2026, 5, 1), note='Concordato manualmente',
    )

    report = annual_report(2026)
    assert program.formula == 'affiancamento'
    assert program.agreed_amount_cents == 35000
    assert len(program.changes) == 1
    assert SleepProgramTransaction.query.count() == 5
    assert report['months'][0]['leads'] == 1
    assert report['months'][1]['appointments'] == 1
    assert report['months'][1]['completed'] == 1
    assert report['months'][2]['paid_calls'] == 1
    assert report['months'][3]['manual_programs'] == 1
    assert report['months'][4]['upgrades'] == 1
    assert report['months'][5]['extra_calls'] == 1
    assert report['totals']['gross_cents'] == 32500
    assert report['totals']['refund_cents'] == 4000
    assert report['totals']['net_cents'] == 28500
    assert report['totals']['current_residual_cents'] == 12500
    assert report['totals']['current_excess_cents'] == 0
    declared = dict(report['sources_declared'])
    technical = dict(report['sources_technical'])
    assert declared['passaparola']['leads'] == 1
    assert declared['passaparola']['completed'] == 1
    assert declared['professionista']['manual_programs'] == 1
    assert declared['professionista']['completion_rate'] is None
    assert declared['professionista']['payment_rate'] is None
    assert declared['passaparola']['completion_rate'] == 1.0
    assert declared['passaparola']['payment_rate'] == 1.0
    assert technical['instagram']['paid'] == 1
    assert call.stato_pagamento == 'Rimborsato parziale'


def test_future_manual_upgrade_does_not_change_current_formula_or_amount(app_context):
    family = _person('Genitore')
    program = SleepProgram(
        family_persona_id=family.id, origin='manual', formula='percorso',
        status='active', agreed_amount_cents=20000,
    )
    site.db.session.add(program)
    site.db.session.commit()
    future = date.today().replace(year=date.today().year + 1)
    record_upgrade(
        program, formula='affiancamento', amount_cents=35000,
        effective_on=future, note='Decorrenza futura concordata',
    )
    assert program.formula == 'percorso'
    assert program.agreed_amount_cents == 20000
    from sleep_economy import effective_program_terms
    assert effective_program_terms(program, date.today()) == ('percorso', 20000)
    assert effective_program_terms(program, future) == ('affiancamento', 35000)


def test_current_financial_position_uses_upgrade_after_its_effective_date(app_context):
    from studio_models import SleepProgramChange

    family = _person('Genitore')
    program = SleepProgram(
        family_persona_id=family.id, origin='manual', formula='percorso',
        status='active', agreed_amount_cents=20000,
    )
    site.db.session.add(program)
    site.db.session.flush()
    program.changes.append(SleepProgramChange(
        previous_formula='percorso', formula='affiancamento',
        previous_amount_cents=20000, amount_cents=35000,
        effective_on=date.today() - timedelta(days=1), note='Decorrenza concordata',
    ))
    site.db.session.commit()

    position = program_financial_positions([program])[program.id]

    assert position['agreed_cents'] == 35000
    assert position['residual_cents'] == 35000


@pytest.mark.parametrize('formula', ['mirata', 'percorso'])
def test_upgrade_rejects_same_formula_and_downgrade_at_effective_date(app_context, formula):
    family = _person('Genitore')
    program = SleepProgram(
        family_persona_id=family.id, origin='manual', formula='percorso',
        status='active', agreed_amount_cents=20000,
    )
    site.db.session.add(program)
    site.db.session.commit()
    with pytest.raises(SleepEconomyValidationError, match='superiore'):
        record_upgrade(
            program, formula=formula, amount_cents=25000,
            effective_on=date.today() + timedelta(days=1),
        )
    assert program.formula == 'percorso'
    assert program.agreed_amount_cents == 20000
    assert not program.changes


def test_annual_report_counts_extra_calls_not_extra_payment_movements(app_context):
    family, child = _person('Genitore'), _person('Bambino')
    program = SleepProgram(
        family_persona_id=family.id, origin='manual', formula='percorso', status='active',
    )
    site.db.session.add(program)
    site.db.session.flush()
    participant = site.SleepProgramChild(program=program, child_persona=child)
    site.db.session.add(participant)
    site.db.session.flush()
    site.db.session.add_all([
        SleepFollowupCall(
            participant=participant, scheduled_at=datetime(2026, 3, 10, 10),
            quota_kind='extra', status='completed',
        ),
        SleepProgramTransaction(
            sleep_program_id=program.id, kind='incasso', category='extra',
            amount_cents=5000, occurred_on=date(2026, 3, 1), method='online',
        ),
        SleepProgramTransaction(
            sleep_program_id=program.id, kind='incasso', category='extra',
            amount_cents=2500, occurred_on=date(2026, 3, 2), method='online',
        ),
    ])
    site.db.session.commit()

    report = annual_report(2026)
    march = report['months'][2]
    assert march['extra_calls'] == 1
    assert march['gross_cents'] == 7500


def test_annual_report_keeps_payment_cohort_stable_after_later_refund(app_context):
    call = site.CallSonno(
        nome='Genitore', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova', consenso_privacy=True,
        data='2026-03-01', ora='10:00', stato='Conclusa', formula_scelta='mirata',
        prezzo_centesimi=10000, stato_pagamento='Confermato',
        pagamento_confermato_il=datetime(2026, 3, 5, 10),
        creato_il=datetime(2026, 2, 1, 10), fonte_dichiarata='instagram',
    )
    site.db.session.add(call)
    site.db.session.commit()
    record_transaction(
        call, kind='rimborso', category='saldo', amount_cents=10000,
        occurred_on=date(2027, 1, 4), method='bonifico',
    )

    report_2026 = annual_report(2026)
    report_2027 = annual_report(2027)
    assert report_2026['months'][2]['paid_calls'] == 1
    assert report_2026['months'][2]['net_cents'] == 10000
    assert report_2027['months'][0]['paid_calls'] == 0
    assert report_2027['months'][0]['refund_cents'] == 10000
    assert report_2027['months'][0]['net_cents'] == -10000
    instagram = dict(report_2026['sources_declared'])['instagram']
    assert instagram['leads'] == 1
    assert instagram['paid'] == 1


def test_full_legacy_refund_does_not_remove_confirmed_payment_from_cohort(app_context):
    call = site.CallSonno(
        nome='Genitore', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova', consenso_privacy=True,
        data='2026-03-01', ora='10:00', stato='Conclusa', formula_scelta='mirata',
        prezzo_centesimi=10000, stato_pagamento='Rimborsato',
        pagamento_confermato_il=datetime(2026, 3, 5, 10),
        creato_il=datetime(2026, 2, 1, 10),
    )
    site.db.session.add(call)
    site.db.session.commit()

    report = annual_report(2026)
    assert report['months'][2]['paid_calls'] == 1
    assert report['months'][2]['unallocated_refund_cents'] == 10000
    assert report['months'][2]['net_cents'] == 0


def test_full_legacy_refund_can_be_reconciled_with_actual_date(app_context):
    family, child = _person('Genitore'), _person('Bambino')
    call = site.CallSonno(
        nome='Genitore', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova', consenso_privacy=True,
        data='2026-03-01', ora='10:00', stato='Conclusa', formula_scelta='mirata',
        prezzo_centesimi=10000, stato_pagamento='Rimborsato',
        pagamento_confermato_il=datetime(2026, 3, 5, 10),
        creato_il=datetime(2026, 2, 1, 10),
    )
    program = SleepProgram(
        family_persona_id=family.id, source_call=call, origin='call',
        formula='mirata', status='active',
    )
    site.db.session.add(program)
    site.db.session.commit()

    with pytest.raises(SleepEconomyValidationError, match='già rimborsata integralmente'):
        record_transaction(
            program, kind='rimborso', category='saldo', amount_cents=5000,
            occurred_on=date(2027, 1, 4), method='bonifico',
        )

    movement = record_transaction(
        program, kind='rimborso', category='saldo', amount_cents=10000,
        occurred_on=date(2027, 1, 4), method='bonifico', reference='RF-LEGACY-01',
    )

    report = annual_report(2027)
    assert movement.sleep_program_id == program.id
    assert report['months'][0]['refund_cents'] == 10000
    assert report['months'][0]['unallocated_refund_cents'] == 0
    assert report['unreconciled_refunds'] == 0
    assert program_financial_positions([program])[program.id]['net_cents'] == 0


def test_refunds_from_program_and_source_call_share_one_balance(app_context):
    family, child = _person('Genitore'), _person('Bambino')
    call = site.CallSonno(
        nome='Genitore', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova', consenso_privacy=True,
        data='2026-03-01', ora='10:00', stato='Conclusa', formula_scelta='mirata',
        prezzo_centesimi=10000, stato_pagamento='Confermato',
        pagamento_confermato_il=datetime(2026, 3, 1, 9, 0),
    )
    program = SleepProgram(
        family_persona_id=family.id, source_call=call, origin='call',
        formula='mirata', status='active',
    )
    site.db.session.add(program)
    site.db.session.commit()
    record_transaction(
        program, kind='rimborso', category='saldo', amount_cents=8000,
        occurred_on=date(2026, 3, 2), method='bonifico',
    )
    with pytest.raises(SleepEconomyValidationError, match='supera gli incassi'):
        record_transaction(
            call, kind='rimborso', category='saldo', amount_cents=3000,
            occurred_on=date(2026, 3, 3), method='bonifico',
        )


def test_refund_cannot_exceed_recorded_income(app_context):
    family, child = _person('Genitore'), _person('Bambino')
    program = SleepProgram(
        family_persona_id=family.id, origin='manual', formula='mirata',
        status='active', agreed_amount_cents=7500,
    )
    site.db.session.add(program)
    site.db.session.commit()

    with pytest.raises(SleepEconomyValidationError, match='supera gli incassi'):
        record_transaction(
            program, kind='rimborso', category='extra', amount_cents=100,
            occurred_on=date(2026, 3, 1), method='contanti',
        )


def test_repeated_transaction_submission_returns_original_movement(app_context):
    family = _person('Genitore')
    program = SleepProgram(
        family_persona_id=family.id, origin='manual', formula='mirata', status='active',
    )
    site.db.session.add(program)
    site.db.session.commit()
    fields = dict(
        kind='incasso', category='acconto', amount_cents=5000,
        occurred_on=date.today(), method='bonifico', reference='AC-02',
        note='Acconto', submission_key='replay-safe-submission-token-01',
    )

    first = record_transaction(program, **fields)
    second = record_transaction(program, **fields)

    assert first.id == second.id
    assert SleepProgramTransaction.query.count() == 1
    with pytest.raises(SleepEconomyValidationError, match='già stato usato'):
        record_transaction(program, **{**fields, 'amount_cents': 6000})


def test_program_financial_positions_load_movements_in_one_query(app_context):
    family = _person('Genitore')
    programs = [
        SleepProgram(
            family_persona_id=family.id, origin='manual', formula='mirata',
            status='active', agreed_amount_cents=10000 + index * 1000,
        )
        for index in range(3)
    ]
    site.db.session.add_all(programs)
    site.db.session.commit()
    for index, program in enumerate(programs, start=1):
        record_transaction(
            program, kind='incasso', category='acconto', amount_cents=index * 1000,
            occurred_on=date(2026, 4, index), method='bonifico',
        )

    statements = []

    def record_query(_connection, _cursor, statement, _parameters, _context, _executemany):
        if 'sleep_program_transaction' in statement.lower():
            statements.append(statement)

    event.listen(site.db.engine, 'before_cursor_execute', record_query)
    try:
        positions = program_financial_positions(programs)
    finally:
        event.remove(site.db.engine, 'before_cursor_execute', record_query)

    assert len(statements) == 1
    assert [positions[item.id]['residual_cents'] for item in programs] == [9000, 9000, 9000]


def test_upgrade_preserves_terms_before_first_effective_day(app_context):
    family = _person('Genitore')
    program = SleepProgram(family_persona_id=family.id, origin='manual', formula='mirata',
                           status='active', agreed_amount_cents=7500)
    site.db.session.add(program)
    site.db.session.commit()
    from sleep_economy import effective_program_terms
    day = date.today() - timedelta(days=2)
    record_upgrade(program, formula='percorso', amount_cents=20000, effective_on=day)
    assert effective_program_terms(program, day - timedelta(days=1)) == ('mirata', 7500)
    assert effective_program_terms(program, day) == ('percorso', 20000)
    with pytest.raises(SleepEconomyValidationError):
        record_upgrade(program, formula='affiancamento', amount_cents=35000,
                       effective_on=day)
    assert len(program.changes) == 1
