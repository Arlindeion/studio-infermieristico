import os
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from patient_cutover_preflight import build_patient_cutover_preflight


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TABLES = {
    'sleep_withdrawal',
    'sleep_contract_record',
    'agenda_delivery',
    'admin',
    'alembic_version',
    'appuntamento',
    'call_sonno',
    'corso',
    'incontro_accompagnamento',
    'iscrizione_corso',
    'percorso_accompagnamento',
    'persona_corso',
    'presenza_accompagnamento',
    'questionario_sonno',
    'registro_evento',
    'attivita_admin',
    'nota_admin',
    'email_operativa',
    'proposta_slot',
    'blocco_agenda',
    'registro_modifica',
    'collegamento_persona',
    'consenso_privacy_paziente',
    'richiesta_azienda',
    'autorizzazione_immagini',
    'persona',
    'recapito_persona',
    'relazione_persona',
    'segnalazione_duplicato',
    'fusione_persona',
    'calendar_patient_decision',
    'sandbox_payment_attempt',
    'sandbox_course_payment_attempt',
    'nexi_payment_attempt',
    'patient_contact_review',
    'sleep_program',
    'sleep_program_child',
    'sleep_diary',
    'sleep_family_access',
    'sleep_diary_day',
    'sleep_diary_nap',
    'sleep_diary_night_event',
    'sleep_diary_archive',
    'sleep_followup_goal',
    'sleep_followup_call',
    'sleep_diary_preset',
    'sleep_diary_phase',
    'sleep_program_document',
    'sleep_program_transaction',
    'sleep_program_change',
}

LATEST_REVISION = 'd4b6c8d90123'
PATIENT_CUTOVER_REVISION = 'd4a7c2e9f610'


def test_sleep_family_email_migration_redacts_legacy_copies_only(tmp_path):
    database_path = tmp_path / 'sleep_family_email.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade', '6b9d2f4a1c80')
    old_body = 'Apri il diario: https://example.invalid/sonno/synthetic-link-for-migration-only'
    with sqlite3.connect(database_path) as connection:
        connection.executemany('''INSERT INTO email_operativa
            (entita_tipo, entita_id, destinatario, oggetto, corpo, stato, creata_il, scade_il)
            VALUES (?, 1, 'family@example.invalid', 'Oggetto prova', ?, ?, CURRENT_TIMESTAMP, '2027-06-26')''', [
            ('SleepProgram', old_body, 'inviata'),
            ('SleepProgram', old_body, 'fallita'),
            ('CallSonno', 'Riepilogo sintetico da conservare', 'inviata'),
        ])
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        rows = connection.execute('SELECT entita_tipo, corpo, stato, destinatario, oggetto FROM email_operativa ORDER BY id').fetchall()
    assert len(rows) == 3
    assert all('synthetic-link-for-migration-only' not in row[1] and 'Link riservato' in row[1] for row in rows[:2])
    assert [row[2] for row in rows] == ['inviata', 'fallita', 'inviata']
    assert all(row[3:] == ('family@example.invalid', 'Oggetto prova') for row in rows)
    assert rows[2][1] == 'Riepilogo sintetico da conservare'


def test_sleep_withdrawal_migration_preserves_submitted_declarations(tmp_path):
    database_path = tmp_path / 'sleep_withdrawals.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        connection.execute('''INSERT INTO sleep_withdrawal
            (submission_key, access_token, requester_name, requester_email,
             contract_reference, declaration, submitted_at, receipt_state, alert_state)
            VALUES ('synthetic', 'synthetic', 'Test', 'test@example.invalid',
                    'Synthetic order', 'Recesso', CURRENT_TIMESTAMP, 'pending', 'pending')''')
    with pytest.raises(subprocess.CalledProcessError) as error:
        _run_flask(env, 'db', 'downgrade', 'f916c0a12001')
    assert 'Conservare le dichiarazioni' in error.value.stderr
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT count(*) FROM sleep_withdrawal').fetchone() == (1,)
        connection.execute('DELETE FROM sleep_withdrawal')
    _run_flask(env, 'db', 'downgrade', 'f916c0a12001')
    _run_flask(env, 'db', 'upgrade')
    _run_flask(env, 'db', 'check')


def _migration_env(database_path):
    env = os.environ.copy()
    env.update({
        'FLASK_ENV': 'development',
        'APP_ENV': 'development',
        'DATABASE_URL': f'sqlite:///{database_path}',
        'SECRET_KEY': 'migration-test-only',
        'DISABLE_SCHEDULER': 'true',
    })
    return env


def _run_flask(env, *args):
    return subprocess.run(
        [sys.executable, '-m', 'flask', '--app', 'app', *args],
        cwd=PROJECT_ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def _table_names(database_path):
    with sqlite3.connect(database_path) as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    return {row[0] for row in rows}


def _column_names(database_path, table_name):
    with sqlite3.connect(database_path) as connection:
        rows = connection.execute(f'PRAGMA table_info({table_name})').fetchall()
    return {row[1] for row in rows}


def _column_type(database_path, table_name, column_name):
    with sqlite3.connect(database_path) as connection:
        rows = connection.execute(f'PRAGMA table_info({table_name})').fetchall()
    return next(row[2] for row in rows if row[1] == column_name)


def _column_nullable(database_path, table_name, column_name):
    with sqlite3.connect(database_path) as connection:
        rows = connection.execute(f'PRAGMA table_info({table_name})').fetchall()
    return next(row[3] == 0 for row in rows if row[1] == column_name)


def test_predeploy_accepts_sleep_revision_then_course_upgrade_and_redeploy(tmp_path):
    database_path = tmp_path / 'nexi_predeploy.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade', 'f3c8a1b6d902')
    engine = create_engine(f'sqlite:///{database_path}')
    try:
        assert build_patient_cutover_preflight(engine, allow_applied=True) == {
            'status': 'cutover_gia_applicato', 'alembic_revision': 'f3c8a1b6d902',
        }
        _run_flask(env, 'db', 'upgrade')
        _run_flask(env, 'db', 'check')
        cutover = build_patient_cutover_preflight(engine, allow_applied=True)
        assert cutover['status'] == 'cutover_gia_applicato'
        assert cutover['alembic_revision'] == LATEST_REVISION
        with sqlite3.connect(database_path) as connection:
            revision = connection.execute(
                'SELECT version_num FROM alembic_version'
            ).fetchone()[0]
        assert revision == LATEST_REVISION
    finally:
        engine.dispose()


def test_upgrade_crea_schema_vuoto_ed_e_idempotente(tmp_path):
    database_path = tmp_path / 'empty.sqlite'
    env = _migration_env(database_path)

    _run_flask(env, 'db', 'upgrade')
    assert EXPECTED_TABLES <= _table_names(database_path)
    call_columns = _column_names(database_path, 'call_sonno')
    assert 'promemoria_email_24h_il' in call_columns
    assert 'promemoria_email_2h_il' in call_columns
    assert 'proposta_token' in call_columns
    assert 'stato_pagamento' in call_columns
    assert 'condizioni_versione' in call_columns
    assert 'avvio_anticipato' in call_columns
    assert 'fase_percorso' in call_columns
    assert 'supporto_whatsapp_attivato_il' in call_columns
    assert 'fonte_dichiarata' in call_columns
    assert 'fonte_dichiarata' in _column_names(database_path, 'sleep_program')
    assert 'consenso_whatsapp' not in call_columns
    assert 'promemoria_whatsapp_24h_il' not in call_columns
    assert 'promemoria_whatsapp_2h_il' not in call_columns
    appointment_columns = _column_names(database_path, 'appuntamento')
    assert 'duration_minutes' in appointment_columns
    assert 'consenso_privacy' in appointment_columns
    assert 'scadenza_gestione' in appointment_columns
    assert 'sincronizzazione' in appointment_columns
    assert 'dati_anonimizzati_il' in appointment_columns
    registration_columns = _column_names(database_path, 'iscrizione_corso')
    assert 'consenso_dati_gravidanza' in registration_columns
    assert 'consenso_dati_gravidanza_il' in registration_columns
    assert 'informativa_terzi_consegnata_il' in registration_columns
    assert 'informativa_terzi_destinatario' in registration_columns
    assert 'dati_anonimizzati_il' in registration_columns
    assert _column_type(database_path, 'iscrizione_corso', 'data_corso') == 'VARCHAR(255)'
    assert _column_nullable(database_path, 'persona_corso', 'telefono') is True
    assert 'persona_id' in _column_names(database_path, 'appuntamento')
    assert 'persona_id' in _column_names(database_path, 'call_sonno')
    assert 'persona_v2_id' in _column_names(database_path, 'iscrizione_corso')
    assert _column_nullable(database_path, 'appuntamento', 'persona_id') is True
    assert _column_nullable(database_path, 'call_sonno', 'persona_id') is True
    assert _column_nullable(database_path, 'iscrizione_corso', 'persona_v2_id') is True
    assert 'dati_anonimizzati_il' in _column_names(database_path, 'persona')
    assert 'persona_v2_id' in _column_names(database_path, 'consenso_privacy_paziente')
    assert _column_nullable(database_path, 'consenso_privacy_paziente', 'persona_id') is True
    assert _column_nullable(database_path, 'consenso_privacy_paziente', 'persona_v2_id') is True
    assert _column_names(database_path, 'calendar_patient_decision') >= {
        'persona_id', 'google_event_id', 'decision', 'decided_at', 'admin_id',
    }
    assert _column_names(database_path, 'sleep_followup_call') >= {
        'quota_kind', 'payment_link', 'replaces_call_id',
    }
    _run_flask(env, 'db', 'upgrade')
    check = _run_flask(env, 'db', 'check')
    assert 'No new upgrade operations detected' in check.stdout + check.stderr


def test_questionnaire_consent_migration_separates_evidence_and_preserves_downgrade(tmp_path):
    database_path = tmp_path / 'questionnaire_consent_scope.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade', 'ca4e7b1d2096')
    with sqlite3.connect(database_path) as connection:
        call_id = connection.execute(
            """INSERT INTO call_sonno
               (nome, telefono, email, eta_bambino_mesi, difficolta_principale,
                consenso_privacy, data, ora, stato, creato_il, aggiornato_il)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ('Genitore Prova', '0000000000', 'test@example.invalid', 8,
             'Prova sintetica', 1, '2026-12-01', '10:00', 'Conclusa',
             '2026-12-01 09:00:00', '2026-12-01 09:00:00'),
        ).lastrowid
        connection.execute(
            """INSERT INTO questionario_sonno
               (call_sonno_id, risposte, consenso_dati_sanitari,
                consenso_marketing, compilato_il)
               VALUES (?, ?, ?, ?, ?)""",
            (call_id, '{"nome_bambino":"Bambino Prova"}', 1, 0,
             '2026-12-02 09:00:00'),
        )
        connection.commit()

    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        columns = _column_names(database_path, 'questionario_sonno')
        assert {'sleep_program_child_id', 'delete_after'} <= columns
        assert not {'consenso_dati_sanitari', 'consenso_marketing'} & columns
        answers, child_id, delete_after = connection.execute(
            'SELECT risposte, sleep_program_child_id, delete_after FROM questionario_sonno'
        ).fetchone()
        evidence = connection.execute(
            "SELECT snapshot_json FROM sleep_contract_record "
            "WHERE sleep_call_id = ? AND kind = 'privacy_consent'", (call_id,),
        ).fetchone()
    assert json.loads(answers) == {'nome_bambino': 'Bambino Prova'}
    assert child_id is None and delete_after is None
    consent = json.loads(evidence[0])
    assert consent['health_data_consent'] is True
    assert consent['marketing_consent'] is False

    _run_flask(env, 'db', 'downgrade', 'ca4e7b1d2096')
    with sqlite3.connect(database_path) as connection:
        answers, health_consent, marketing_consent = connection.execute(
            'SELECT risposte, consenso_dati_sanitari, consenso_marketing FROM questionario_sonno'
        ).fetchone()
    assert json.loads(answers) == {'nome_bambino': 'Bambino Prova'}
    assert (health_consent, marketing_consent) == (1, 0)


def test_cutover_pazienti_v2_preserva_consensi_legacy_e_vincola_il_modello(tmp_path):
    database_path = tmp_path / 'patient_cutover.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade', '8f2c7d1e4a90')

    with sqlite3.connect(database_path) as connection:
        legacy_id = connection.execute(
            "INSERT INTO persona_corso (nome) VALUES ('Persona Legacy')"
        ).lastrowid
        connection.execute(
            """
            INSERT INTO consenso_privacy_paziente
                (persona_id, entita_tipo, entita_id, accettato, creato_il)
            VALUES (?, 'Appuntamento', 1, 1, '2026-09-09 10:00:00')
            """,
            (legacy_id,),
        )
        connection.commit()

    _run_flask(env, 'db', 'upgrade')

    with sqlite3.connect(database_path) as connection:
        connection.execute('PRAGMA foreign_keys=ON')
        legacy_row = connection.execute(
            'SELECT persona_id, persona_v2_id FROM consenso_privacy_paziente'
        ).fetchone()
        assert legacy_row == (legacy_id, None)
        persona_v2_id = connection.execute(
            "INSERT INTO persona (nome, cognome, stato) VALUES ('Anna', 'Neri', 'attiva')"
        ).lastrowid
        connection.execute(
            """
            INSERT INTO consenso_privacy_paziente
                (persona_v2_id, entita_tipo, entita_id, accettato, creato_il)
            VALUES (?, 'CallSonno', 2, 1, '2026-09-09 10:00:00')
            """,
            (persona_v2_id,),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO consenso_privacy_paziente
                    (entita_tipo, entita_id, accettato, creato_il)
                VALUES ('IscrizioneCorso', 3, 1, '2026-09-09 10:00:00')
                """
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO consenso_privacy_paziente
                    (persona_id, persona_v2_id, entita_tipo, entita_id, accettato, creato_il)
                VALUES (?, ?, 'IscrizioneCorso', 4, 1, '2026-09-09 10:00:00')
                """,
                (legacy_id, persona_v2_id),
            )


def test_cutover_pazienti_v2_downgrade_sicuro_prima_delle_scritture(tmp_path):
    database_path = tmp_path / 'patient_cutover_downgrade.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    _run_flask(env, 'db', 'downgrade', '8f2c7d1e4a90')

    assert 'dati_anonimizzati_il' not in _column_names(database_path, 'persona')
    assert 'persona_v2_id' not in _column_names(database_path, 'consenso_privacy_paziente')
    assert 'calendar_patient_decision' not in _table_names(database_path)
    assert _column_nullable(database_path, 'consenso_privacy_paziente', 'persona_id') is False


def test_cutover_pazienti_v2_blocca_downgrade_dopo_una_nuova_anagrafica(tmp_path):
    database_path = tmp_path / 'patient_cutover_unsafe_downgrade.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO persona (nome, cognome, stato) VALUES ('Anna', 'Neri', 'attiva')"
        )
        connection.commit()

    with pytest.raises(subprocess.CalledProcessError):
        _run_flask(env, 'db', 'downgrade', '8f2c7d1e4a90')

    with sqlite3.connect(database_path) as connection:
        revision = connection.execute(
            'SELECT version_num FROM alembic_version'
        ).fetchone()[0]
    assert revision == PATIENT_CUTOVER_REVISION


def test_calendar_patient_decision_blocks_destructive_downgrade(tmp_path):
    database_path = tmp_path / 'calendar_patient_decision_downgrade.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        admin_id = connection.execute(
            "INSERT INTO admin (username, password) VALUES ('admin-test', 'hash-test')"
        ).lastrowid
        patient_id = connection.execute(
            "INSERT INTO persona (nome, cognome, stato) VALUES ('Anna', 'Neri', 'attiva')"
        ).lastrowid
        connection.execute(
            """
            INSERT INTO calendar_patient_decision
                (persona_id, google_event_id, decision, admin_id)
            VALUES (?, 'calendar-test-1', 'linked', ?)
            """,
            (patient_id, admin_id),
        )
        connection.commit()

    with pytest.raises(subprocess.CalledProcessError):
        _run_flask(env, 'db', 'downgrade', PATIENT_CUTOVER_REVISION)

    with sqlite3.connect(database_path) as connection:
        revision = connection.execute(
            'SELECT version_num FROM alembic_version'
        ).fetchone()[0]
        decisions = connection.execute(
            'SELECT COUNT(*) FROM calendar_patient_decision'
        ).fetchone()[0]
    assert revision == 'e8b1c4d7a902'
    assert decisions == 1


def test_course_payment_downgrade_preserves_existing_attempt(tmp_path):
    database_path = tmp_path / 'course_payment_downgrade.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    setup = """
from app import app, db, IscrizioneCorso, SandboxCoursePaymentAttempt, utc_now, timedelta
with app.app_context():
    registration = IscrizioneCorso(corso_tipo='disostruzione-pediatrica', corso_titolo='Corso di prova', nome='Partecipante di prova', telefono='0000000000', codice_fiscale='TESTONLY00000000')
    db.session.add(registration)
    db.session.flush()
    db.session.add(SandboxCoursePaymentAttempt(registration_id=registration.id, active_registration_id=registration.id, order_id='NX'+'a'*16, access_token='a'*64, amount_cents=3400, currency='EUR', participation='Singolo 34 euro', purchase_digest='b'*64, status='pending', expires_at=utc_now()+timedelta(minutes=15)))
    db.session.commit()
"""
    subprocess.run([sys.executable, '-c', setup], cwd=PROJECT_ROOT, env=env, check=True,
                   capture_output=True, text=True)
    with pytest.raises(subprocess.CalledProcessError):
        _run_flask(env, 'db', 'downgrade', 'f3c8a1b6d902')
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT COUNT(*) FROM sandbox_course_payment_attempt').fetchone()[0] == 1
        assert connection.execute('SELECT version_num FROM alembic_version').fetchone()[0] == 'b7e2d9c4a601'


def test_upgrade_durata_appuntamento_preserva_righe_esistenti(tmp_path):
    database_path = tmp_path / 'pre_duration.sqlite'
    env = _migration_env(database_path)

    _run_flask(env, 'db', 'upgrade', '7f3c1a2d9e40')
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO appuntamento
                (nome, telefono, email, servizio, data, ora, stato)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                'Persona Test',
                '0000000000',
                'test@example.invalid',
                'Prestazione test',
                '2099-01-01',
                '10:00',
                'In attesa',
            ),
        )
        connection.commit()

    _run_flask(env, 'db', 'upgrade')

    with sqlite3.connect(database_path) as connection:
        row = connection.execute(
            'SELECT nome, duration_minutes FROM appuntamento'
        ).fetchone()
        revision = connection.execute(
            'SELECT version_num FROM alembic_version'
        ).fetchone()[0]

    assert row == ('Persona Test', 30)
    assert revision == LATEST_REVISION


def test_upgrade_estende_data_corso_e_preserva_righe_esistenti(tmp_path):
    database_path = tmp_path / 'pre_data_corso_length.sqlite'
    env = _migration_env(database_path)

    _run_flask(env, 'db', 'upgrade', 'd91e6b4f2a30')
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO iscrizione_corso
                (corso_tipo, corso_titolo, nome, telefono, codice_fiscale,
                 data_corso, tipo_richiesta, posti, consenso_privacy,
                 consenso_immagini, stato, posti_richiesti)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                'disostruzione-pediatrica',
                'Disostruzione pediatrica',
                'Persona Test',
                '0000000000',
                'TSTPRS80A01G482X',
                '02/01/2027',
                'richiesta_iscrizione',
                1,
                1,
                0,
                'Nuova',
                1,
            ),
        )
        connection.commit()

    _run_flask(env, 'db', 'upgrade')

    etichetta = '02/01/2027 - ore 10:00 - S.C. Studio Infermieristico'
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            'UPDATE iscrizione_corso SET data_corso = ? WHERE nome = ?',
            (etichetta, 'Persona Test'),
        )
        connection.commit()
        data_corso = connection.execute(
            'SELECT data_corso FROM iscrizione_corso WHERE nome = ?',
            ('Persona Test',),
        ).fetchone()[0]
        revision = connection.execute(
            'SELECT version_num FROM alembic_version'
        ).fetchone()[0]

    assert _column_type(database_path, 'iscrizione_corso', 'data_corso') == 'VARCHAR(255)'
    assert data_corso == etichetta
    assert revision == LATEST_REVISION


def test_upgrade_rende_opzionale_telefono_paziente_e_preserva_righe(tmp_path):
    database_path = tmp_path / 'pre_optional_patient_phone.sqlite'
    env = _migration_env(database_path)

    _run_flask(env, 'db', 'upgrade', 'e2f4a6b8c901')
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO persona_corso (nome, telefono, email)
            VALUES (?, ?, ?)
            """,
            ('Persona Test', '0000000000', 'test@example.invalid'),
        )
        connection.commit()

    _run_flask(env, 'db', 'upgrade')

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            'UPDATE persona_corso SET telefono = NULL WHERE nome = ?',
            ('Persona Test',),
        )
        connection.commit()
        row = connection.execute(
            'SELECT nome, telefono, email FROM persona_corso'
        ).fetchone()
        revision = connection.execute(
            'SELECT version_num FROM alembic_version'
        ).fetchone()[0]

    assert _column_nullable(database_path, 'persona_corso', 'telefono') is True
    assert row == ('Persona Test', None, 'test@example.invalid')
    assert revision == LATEST_REVISION


def test_upgrade_traccia_consensi_collegati_senza_inventare_quelli_appuntamento(tmp_path):
    database_path = tmp_path / 'pre_patient_privacy.sqlite'
    env = _migration_env(database_path)

    _run_flask(env, 'db', 'upgrade', 'f4c8a2d7e901')
    with sqlite3.connect(database_path) as connection:
        patient_id = connection.execute(
            "INSERT INTO persona_corso (nome, telefono, email) VALUES (?, ?, ?)",
            ('Persona Test', '0000000000', 'test@example.invalid'),
        ).lastrowid
        appointment_id = connection.execute(
            """
            INSERT INTO appuntamento
                (nome, telefono, email, servizio, data, ora, stato, creato_il)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                'Persona Test',
                '0000000000',
                'test@example.invalid',
                'Prestazione test',
                '2099-01-01',
                '10:00',
                'In attesa',
                '2026-08-28 08:00:00',
            ),
        ).lastrowid
        connection.execute(
            """
            INSERT INTO collegamento_persona
                (persona_id, entita_tipo, entita_id, creato_il)
            VALUES (?, ?, ?, ?)
            """,
            (patient_id, 'Appuntamento', appointment_id, '2026-08-28 08:05:00'),
        )
        registration_id = connection.execute(
            """
            INSERT INTO iscrizione_corso
                (persona_id, corso_tipo, corso_titolo, nome, telefono,
                 codice_fiscale, data_corso, tipo_richiesta, posti,
                 consenso_privacy, consenso_immagini, stato, posti_richiesti,
                 creato_il)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                'blsd',
                'BLSD',
                'Persona Test',
                '0000000000',
                'TSTPRS80A01G482X',
                '02/01/2099',
                'richiesta_iscrizione',
                1,
                1,
                0,
                'Confermato',
                1,
                '2026-08-28 09:00:00',
            ),
        ).lastrowid
        connection.commit()

    _run_flask(env, 'db', 'upgrade')

    with sqlite3.connect(database_path) as connection:
        rows = connection.execute(
            """
            SELECT entita_tipo, entita_id, accettato, accettato_il
            FROM consenso_privacy_paziente
            ORDER BY entita_tipo
            """
        ).fetchall()
        appointment_consent = connection.execute(
            'SELECT consenso_privacy FROM appuntamento WHERE id = ?',
            (appointment_id,),
        ).fetchone()[0]
        revision = connection.execute(
            'SELECT version_num FROM alembic_version'
        ).fetchone()[0]

    assert rows == [
        ('Appuntamento', appointment_id, 0, None),
        ('IscrizioneCorso', registration_id, 1, '2026-08-28 09:00:00'),
    ]
    assert appointment_consent == 0
    assert revision == LATEST_REVISION


def test_baseline_adotta_schema_rappresentativo_senza_perdere_dati(tmp_path):
    database_path = tmp_path / 'representative.sqlite'
    env = _migration_env(database_path)
    setup_script = """
from app import app, db, Admin, Appuntamento
from werkzeug.security import generate_password_hash

with app.app_context():
    db.create_all()
    db.session.add(Admin(username='utente-test', password=generate_password_hash('password-test-lunga-2026')))
    db.session.add(Appuntamento(
        nome='Persona Test',
        telefono='0000000000',
        email='test@example.invalid',
        servizio='Prestazione test',
        data='2099-01-01',
        ora='10:00',
    ))
    db.session.commit()
"""
    subprocess.run(
        [sys.executable, '-c', setup_script],
        cwd=PROJECT_ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )

    _run_flask(env, 'db', 'stamp', 'head')
    _run_flask(env, 'db', 'upgrade')
    _run_flask(env, 'db', 'check')

    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT COUNT(*) FROM admin').fetchone()[0] == 1
        assert connection.execute('SELECT COUNT(*) FROM appuntamento').fetchone()[0] == 1
        revision = connection.execute(
            'SELECT version_num FROM alembic_version'
        ).fetchone()[0]
    assert revision == LATEST_REVISION


def test_course_operations_additive_migrations_roundtrip(tmp_path):
    database_path = tmp_path / 'course_operations_roundtrip.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    _run_flask(env, 'db', 'check')
    with sqlite3.connect(database_path) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {'course_receipt', 'course_recovery_invitation'} <= tables
    _run_flask(env, 'db', 'downgrade', 'a157c012d901')
    with sqlite3.connect(database_path) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert not {'course_receipt', 'course_recovery_invitation'} & tables
    _run_flask(env, 'db', 'upgrade')
    _run_flask(env, 'db', 'check')


def test_agenda_downgrade_protects_unresolved_deliveries(tmp_path):
    database_path = tmp_path / 'agenda_downgrade.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            INSERT INTO agenda_delivery
                (batch, entity, entity_id, action, fingerprint, state, attempts, created_at, available_at)
            VALUES ('sample', 'CallSonno', 1, 'sync', 'test', 'review', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """)
    with pytest.raises(subprocess.CalledProcessError) as error:
        _run_flask(env, 'db', 'downgrade', 'c516c0a12001')
    assert 'notifiche agenda ancora aperte' in error.value.stderr
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT state FROM agenda_delivery').fetchone() == ('review',)
        connection.execute("UPDATE agenda_delivery SET state='resolved'")
    _run_flask(env, 'db', 'downgrade', 'c516c0a12001')
    assert 'agenda_delivery' not in _table_names(database_path)
    _run_flask(env, 'db', 'upgrade')
    assert 'agenda_delivery' in _table_names(database_path)


def test_course_delivery_context_survives_upgrade_and_blocks_unsafe_downgrade(tmp_path):
    database_path = tmp_path / 'course_delivery.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade', 'd716c0a12001')
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            INSERT INTO agenda_delivery
                (batch, entity, entity_id, action, fingerprint, state, attempts, created_at, available_at)
            VALUES ('sample', 'Appuntamento', 1, 'alert', 'test', 'pending', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """)
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT context FROM agenda_delivery').fetchone() == (None,)
        connection.execute("UPDATE agenda_delivery SET entity='IscrizioneCorso', state='review', action='course_move', context='{}'")
    with pytest.raises(subprocess.CalledProcessError) as error:
        _run_flask(env, 'db', 'downgrade', 'd716c0a12001')
    assert 'notifiche dei corsi ancora aperte' in error.value.stderr
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT context FROM agenda_delivery').fetchone() == ('{}',)
        connection.execute("UPDATE agenda_delivery SET state='resolved'")
    _run_flask(env, 'db', 'downgrade', 'd716c0a12001')
    assert 'context' not in _column_names(database_path, 'agenda_delivery')
    _run_flask(env, 'db', 'upgrade')
    assert 'reserved_at' in _column_names(database_path, 'course_recovery_invitation')


def test_course_downgrade_keeps_uncertain_seat_reservations(tmp_path):
    database_path = tmp_path / 'uncertain_reservation.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    setup = """
from app import app, db, Corso, IscrizioneCorso, CourseRecoveryInvitation, utc_now, timedelta
with app.app_context():
    course = Corso(tipo='incontro-sonno', titolo='Test', data='2099-01-03', ora='10:00')
    item = IscrizioneCorso(corso=course, corso_tipo=course.tipo, corso_titolo=course.titolo,
        nome='Test', telefono='0000000000', email='test@example.invalid', codice_fiscale='', stato='Annullato')
    db.session.add(item)
    db.session.flush()
    db.session.add(CourseRecoveryInvitation(source_registration_id=item.id, edition_id=course.id,
        token='synthetic-reservation', seats=1, reserved_at=utc_now(),
        hold_until=utc_now()+timedelta(days=7), send_status='Da verificare'))
    db.session.commit()
"""
    subprocess.run([sys.executable, '-c', setup], cwd=PROJECT_ROOT, env=env,
                   check=True, capture_output=True, text=True)
    with pytest.raises(subprocess.CalledProcessError) as error:
        _run_flask(env, 'db', 'downgrade', 'd716c0a12001')
    assert 'riserve di recupero con invio incerto' in error.value.stderr
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT reserved_at FROM course_recovery_invitation').fetchone()[0]
        connection.execute("UPDATE course_recovery_invitation SET send_status='Riserva liberata'")
    _run_flask(env, 'db', 'downgrade', 'd716c0a12001')


def test_scheduled_delivery_migration_preserves_queue_and_blocks_loss_of_meeting_evidence(tmp_path):
    database_path = tmp_path / 'scheduled_delivery.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade', 'e816c0a12001')
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            INSERT INTO agenda_delivery
                (batch, entity, entity_id, action, fingerprint, state, attempts, created_at, available_at)
            VALUES ('previous', 'Appuntamento', 1, 'alert', 'test', 'pending', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """)
    _run_flask(env, 'db', 'upgrade')
    assert '32' in _column_type(database_path, 'agenda_delivery', 'entity')
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT entity FROM agenda_delivery').fetchone() == ('Appuntamento',)
        connection.execute("""
            INSERT INTO agenda_delivery
                (batch, entity, entity_id, action, fingerprint, state, attempts, created_at, available_at)
            VALUES ('meeting', 'IncontroAccompagnamento', 1, 'reminder_meeting', 'test', 'done', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """)
    with pytest.raises(subprocess.CalledProcessError) as error:
        _run_flask(env, 'db', 'downgrade', 'e816c0a12001')
    assert 'Conservare le notifiche degli incontri' in error.value.stderr
    with sqlite3.connect(database_path) as connection:
        assert connection.execute('SELECT COUNT(*) FROM agenda_delivery').fetchone()[0] == 2
        connection.execute("DELETE FROM agenda_delivery WHERE batch='meeting'")
    _run_flask(env, 'db', 'downgrade', 'e816c0a12001')
    assert '20' in _column_type(database_path, 'agenda_delivery', 'entity')
    _run_flask(env, 'db', 'upgrade')


def test_sleep_metric_coverage_migration_adds_nullable_sections_without_new_tables(tmp_path):
    database_path = tmp_path / 'sleep_metric_coverage.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        columns = {row[1]: row for row in connection.execute('PRAGMA table_info(sleep_diary_day)')}
        revision = connection.execute('SELECT version_num FROM alembic_version').fetchone()[0]
        table_names = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        admin_columns = {row[1] for row in connection.execute('PRAGMA table_info(admin)')}
    assert revision == LATEST_REVISION
    assert {'nap_completeness', 'night_completeness', 'feeding_completeness'} <= columns.keys()
    assert all(columns[name][3] == 0 for name in (
        'nap_completeness', 'night_completeness', 'feeding_completeness',
    ))
    assert 'sleep_diary_day' in table_names
    assert {'sleep_alert_preferences', 'sleep_alerts_read'} <= admin_columns


def test_participant_retention_marker_blocks_loss_on_downgrade(tmp_path):
    database_path = tmp_path / 'participant_retention.sqlite'
    env = _migration_env(database_path)
    _run_flask(env, 'db', 'upgrade')
    _run_flask(env, 'db', 'downgrade', 'a1d3f5b7c902')
    _run_flask(env, 'db', 'upgrade')
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "INSERT INTO sleep_program (id, created_at, updated_at) VALUES (1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
        connection.execute("INSERT INTO persona (id, nome, stato) VALUES (1, 'Bambino sintetico', 'attiva')")
        connection.execute(
            "INSERT INTO sleep_program_child (id, sleep_program_id, child_persona_id, created_at, content_purged_at) "
            "VALUES (1, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )
    with pytest.raises(subprocess.CalledProcessError) as error:
        _run_flask(env, 'db', 'downgrade', 'a1d3f5b7c902')
    assert 'Downgrade non sicuro' in error.value.stderr
    assert 'content_purged_at' in _column_names(database_path, 'sleep_program_child')
    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT content_purged_at FROM sleep_program_child").fetchone()[0]
