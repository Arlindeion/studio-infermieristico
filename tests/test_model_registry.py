"""Contract tests for the extracted ORM registry, on synthetic data only."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import inspect
from sqlalchemy.orm import configure_mappers

from application_factory import create_core_app
from studio_models import (
    Admin, Appuntamento, CallSonno, CollegamentoPersona, Corso,
    IscrizioneCorso, Persona, PersonaCorso, RecapitoPersona,
    db, patient_practices,
)
import studio_models


TABLES = {
    'sleep_withdrawal',
    'sleep_contract_record',
    'agenda_delivery',
    'course_receipt', 'course_recovery_invitation', 'course_reminder',
    'patient_contact_review', 'nexi_payment_attempt',
    'admin', 'appuntamento', 'call_sonno', 'questionario_sonno',
    'sandbox_payment_attempt', 'sandbox_course_payment_attempt', 'corso',
    'persona_corso', 'persona', 'calendar_patient_decision', 'recapito_persona',
    'relazione_persona', 'segnalazione_duplicato', 'fusione_persona',
    'percorso_accompagnamento', 'incontro_accompagnamento', 'iscrizione_corso',
    'richiesta_azienda', 'autorizzazione_immagini', 'presenza_accompagnamento',
    'registro_evento', 'attivita_admin', 'nota_admin', 'email_operativa',
    'proposta_slot', 'blocco_agenda', 'registro_modifica', 'collegamento_persona',
    'consenso_privacy_paziente',
    'sleep_program', 'sleep_program_child', 'sleep_diary', 'sleep_family_access',
    'sleep_diary_day', 'sleep_diary_nap', 'sleep_diary_night_event',
    'sleep_diary_archive', 'sleep_diary_revision', 'sleep_diary_draft', 'sleep_followup_goal',
    'sleep_followup_call', 'sleep_diary_preset', 'sleep_diary_phase', 'sleep_program_document',
    'sleep_program_transaction', 'sleep_program_change', 'sleep_setup_draft',
}


class ModelTestConfig:
    TESTING = True
    APP_ENV = 'testing'
    SECRET_KEY = 'synthetic-model-registry-test-only'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAIL_SUPPRESS_SEND = True


@pytest.fixture
def model_app():
    app, extensions = create_core_app(
        __name__, 'testing', ModelTestConfig, database=db,
    )
    assert extensions.db is db
    with app.app_context():
        db.create_all()
        try:
            yield app
        finally:
            db.session.remove()
            db.drop_all()


def test_model_import_does_not_import_legacy_web_app():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, '-c',
         'import sys; import studio_models; '
         'assert "app" not in sys.modules; '
         'assert len(studio_models.db.metadata.tables) == 55'],
        cwd=root, env={**os.environ, 'FLASK_ENV': 'testing', 'DISABLE_SCHEDULER': 'true'},
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_single_registry_and_table_names(model_app):
    configure_mappers()
    assert set(db.metadata.tables) == TABLES
    assert set(inspect(db.engine).get_table_names()) == TABLES
    mapped = list(db.Model.registry.mappers)
    assert len(mapped) == 55
    assert {mapper.class_ for mapper in mapped} == {
        getattr(studio_models, name) for name in studio_models.__all__
        if isinstance(getattr(studio_models, name), type)
    }


def test_legacy_imports_reference_the_same_mappers(model_app):
    import app as legacy

    assert legacy.db is db
    assert legacy._patient_practices is patient_practices
    for mapper in db.Model.registry.mappers:
        name = mapper.class_.__name__
        assert getattr(legacy, name) is mapper.class_


def test_shared_model_metadata_and_separate_database_engines(model_app):
    another_app, extensions = create_core_app(
        __name__, 'testing', ModelTestConfig, database=db,
    )
    assert extensions.db is db
    with model_app.app_context():
        first_engine = db.engine
        db.session.add(Admin(username='fixture-admin', password='synthetic-hash'))
        db.session.commit()
    with another_app.app_context():
        assert db.engine is not first_engine
        db.create_all()
        assert Admin.query.count() == 0
        db.session.remove()
        db.drop_all()
    with model_app.app_context():
        assert Admin.query.count() == 1


def test_schema_critical_foreign_keys_and_defaults(model_app):
    appointment = Appuntamento.__table__
    assert appointment.c.duration_minutes.default.arg == 30
    assert Corso.__table__.c.durata_ore.default.arg == 2
    for model, column in [(Appuntamento, 'persona_id'), (CallSonno, 'persona_id'),
                          (IscrizioneCorso, 'persona_v2_id')]:
        key = next(iter(model.__table__.c[column].foreign_keys))
        assert key.target_fullname == 'persona.id'
        assert key.ondelete == 'RESTRICT'
    assert Persona.__table__.c.creato_il.default.arg(None).tzinfo is None


def test_storage_events_and_relationships_still_work(model_app):
    patient = Persona(nome='  Mario  ', cognome='  Rossi  ')
    db.session.add(patient)
    db.session.flush()
    contact = RecapitoPersona(persona=patient, tipo='email', valore='Test@Example.invalid', principale=True)
    db.session.add(contact)
    db.session.commit()
    assert patient.nome == 'Mario'
    assert patient.cognome == 'Rossi'
    assert contact.valore_normalizzato == 'test@example.invalid'
    assert patient.email == 'Test@Example.invalid'


def test_practice_history_preserves_legacy_deduplication(model_app):
    old = PersonaCorso(nome='Fixture Patient')
    db.session.add(old)
    db.session.flush()
    patient = Persona(nome='Fixture', cognome='Patient', legacy_persona_corso_id=old.id)
    db.session.add(patient)
    db.session.flush()
    appointment = Appuntamento(
        nome='Fixture Patient', telefono='0000000', email='fixture@example.invalid',
        servizio='Fixture', data='2099-01-05', ora='10:00', persona_id=patient.id,
    )
    db.session.add(appointment)
    db.session.flush()
    db.session.add(CollegamentoPersona(
        persona_id=old.id, entita_tipo='Appuntamento', entita_id=appointment.id,
    ))
    db.session.commit()
    assert patient_practices(patient) == [('Appuntamento', appointment)]
    assert patient.numero_pratiche == 1
    patient._numero_pratiche_precaricato = 7
    assert patient.numero_pratiche == 7
