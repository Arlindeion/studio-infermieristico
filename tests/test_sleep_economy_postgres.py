"""PostgreSQL race checks for the shared sleep-payment ledger."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest


POSTGRES_URL = os.environ.get('SLEEP_DIARY_TEST_DATABASE_URL')
pytestmark = pytest.mark.skipif(
    not POSTGRES_URL,
    reason='SLEEP_DIARY_TEST_DATABASE_URL non configurata per PostgreSQL usa-e-getta.',
)


def test_call_and_program_refunds_serialize_against_one_shared_balance():
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve())],
        env=dict(
            os.environ,
            FLASK_ENV='paz_a2_postgres_testing',
            DISABLE_SCHEDULER='true',
        ),
        capture_output=True,
        text=True,
        timeout=90,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def probe():
    from concurrent.futures import ThreadPoolExecutor
    from datetime import date, datetime
    from threading import Barrier
    import uuid

    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    schema = 'sleep_economy_c06_' + uuid.uuid4().hex[:16]
    admin_engine = create_engine(POSTGRES_URL, pool_pre_ping=True)
    with admin_engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    test_url = make_url(POSTGRES_URL).update_query_dict(
        {'options': f'-csearch_path={schema}'}
    ).render_as_string(hide_password=False)
    os.environ['PAZ_A2_TEST_DATABASE_URL'] = test_url
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    import app as site
    from sleep_economy import SleepEconomyValidationError, record_transaction

    try:
        with site.app.app_context():
            site.db.create_all()
            family = site.Persona(nome='Famiglia prova C06')
            call = site.CallSonno(
                nome='Famiglia prova C06', telefono='0000000000',
                email='c06@example.invalid', eta_bambino_mesi=8,
                difficolta_principale='Prova concorrenza', consenso_privacy=True,
                data='2026-03-01', ora='10:00', stato='Conclusa',
                formula_scelta='mirata', prezzo_centesimi=10000,
                stato_pagamento='Confermato',
                pagamento_confermato_il=datetime(2026, 3, 5, 10),
            )
            program = site.SleepProgram(
                family_persona=family, source_call=call, origin='call',
                formula='mirata', status='active',
            )
            site.db.session.add(program)
            site.db.session.commit()
            program_id, call_id = program.id, call.id

        barrier = Barrier(2)

        def attempt(owner_type, amount, key):
            with site.app.app_context():
                try:
                    owner_model = site.SleepProgram if owner_type == 'program' else site.CallSonno
                    owner_id = program_id if owner_type == 'program' else call_id
                    owner = site.db.session.get(owner_model, owner_id)
                    barrier.wait(timeout=10)
                    record_transaction(
                        owner, kind='rimborso', category='saldo',
                        amount_cents=amount, occurred_on=date(2027, 1, 4),
                        method='bonifico', submission_key=key,
                    )
                    return True
                except SleepEconomyValidationError:
                    site.db.session.rollback()
                    return False
                finally:
                    site.db.session.remove()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                lambda args: attempt(*args),
                [
                    ('program', 7000, 'c06-program-refund-submission-0001'),
                    ('call', 5000, 'c06-call-refund-submission-00001'),
                ],
            ))

        assert sorted(results) == [False, True]
        with site.app.app_context():
            refunds = site.SleepProgramTransaction.query.filter_by(kind='rimborso').all()
            assert len(refunds) == 1
            assert refunds[0].amount_cents in {5000, 7000}
            assert refunds[0].sleep_program_id == program_id or refunds[0].call_sonno_id == call_id
    finally:
        with site.app.app_context():
            site.db.session.remove()
            site.db.engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()


if __name__ == '__main__':
    probe()
