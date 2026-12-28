"""PostgreSQL race checks for family diary writes and access revocation."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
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


def test_family_save_serializes_with_manual_close_and_link_revocation():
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
    from threading import Event
    import time
    import uuid

    from sqlalchemy import create_engine, text
    from sqlalchemy.engine import make_url

    raw = POSTGRES_URL
    schema = 'sleep_diary_c02_' + uuid.uuid4().hex[:16]
    admin_engine = create_engine(raw, pool_pre_ping=True)
    with admin_engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    test_url = make_url(raw).update_query_dict(
        {'options': f'-csearch_path={schema}'}
    ).render_as_string(hide_password=False)
    os.environ['PAZ_A2_TEST_DATABASE_URL'] = test_url
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    import app as site

    errors = []
    try:
        with site.app.app_context():
            site.db.create_all()

            def create_family(label):
                family = site.Persona(nome=f'Genitore {label}')
                child_persona = site.Persona(nome=f'Bambino {label}')
                program = site.SleepProgram(
                    family_persona=family,
                    status='active',
                    diary_enabled=True,
                    diary_due_on=date.today() + timedelta(days=30),
                )
                participant = site.SleepProgramChild(
                    program=program, child_persona=child_persona,
                )
                diary = site.SleepDiary(
                    participant=participant,
                    status='active',
                    activated_at=datetime.now(timezone.utc),
                    due_on=program.diary_due_on,
                )
                access = site.SleepFamilyAccess(
                    program=program, token_hash=(label * 64)[:64],
                )
                site.db.session.add_all([family, child_persona, program, participant, diary, access])
                site.db.session.commit()
                return program.id, participant.id, diary.id, access.id, access.token_hash

            program_id, participant_id, diary_id, access_id, access_hash = create_family('a')
            revoked_ids = create_family('b')

        writer_has_lock = Event()
        allow_writer_commit = Event()
        close_started = Event()
        close_finished = Event()

        def writer():
            try:
                with site.app.app_context():
                    assert site._claim_active_sleep_diary_write(
                        access_id, access_hash, diary_id,
                    )
                    site.db.session.add(site.SleepDiaryDay(
                        sleep_diary_id=diary_id,
                        observed_on=date.today(),
                        mood='Salvataggio iniziato prima della chiusura',
                    ))
                    writer_has_lock.set()
                    if not allow_writer_commit.wait(timeout=10):
                        raise TimeoutError('Il test non ha rilasciato il salvataggio famiglia.')
                    site.db.session.commit()
            except Exception as error:  # surfaced in the main test thread
                errors.append(error)
            finally:
                with site.app.app_context():
                    site.db.session.remove()

        def closer():
            try:
                with site.app.app_context():
                    program = site.db.session.get(site.SleepProgram, program_id)
                    close_started.set()
                    site.manage_program_diaries(program, 'close', today=date.today())
                    site.revoke_family_access(program)
                    close_finished.set()
            except Exception as error:  # surfaced in the main test thread
                errors.append(error)
            finally:
                with site.app.app_context():
                    site.db.session.remove()

        with ThreadPoolExecutor(max_workers=2) as pool:
            writer_future = pool.submit(writer)
            assert writer_has_lock.wait(timeout=10)
            closer_future = pool.submit(closer)
            assert close_started.wait(timeout=10)
            # The close must wait on the family access row held by the writer.
            assert not close_finished.wait(timeout=0.2)
            allow_writer_commit.set()
            writer_future.result(timeout=10)
            closer_future.result(timeout=10)

        assert not errors, errors
        with site.app.app_context():
            day = site.SleepDiaryDay.query.filter_by(sleep_diary_id=diary_id).one()
            assert day.mood == 'Salvataggio iniziato prima della chiusura'
            closed_diary = site.db.session.get(site.SleepDiary, diary_id)
            assert closed_diary.status == 'closed'
            closed_access = site.db.session.get(site.SleepFamilyAccess, access_id)
            assert closed_access.revoked_at is not None
            assert not site._claim_active_sleep_diary_write(
                access_id, access_hash, diary_id,
            )
            site.db.session.rollback()

            revoked_program_id, revoked_child_id, revoked_diary_id, revoked_access_id, revoked_hash = revoked_ids
            program = site.db.session.get(site.SleepProgram, revoked_program_id)
            site.revoke_family_access(program)
            assert not site._claim_active_sleep_diary_write(
                revoked_access_id, revoked_hash, revoked_diary_id,
            )
            site.db.session.rollback()
            assert site.db.session.get(site.SleepProgramChild, revoked_child_id) is not None
    finally:
        with site.app.app_context():
            site.db.session.remove()
            site.db.engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()


if __name__ == '__main__':
    probe()
