"""Regression tests for the sleep retention audit (synthetic records only)."""
from datetime import date, timedelta

import pytest

import app as site
from sleep_program_service import (
    create_manual_program, manage_participant_diary, purge_expired_sleep_diaries,
    SleepProgramValidationError,
)
from studio_models import Persona


@pytest.fixture
def app_context():
    site.app.config.from_object('config.TestingConfig')
    with site.app.app_context():
        site.db.create_all()
        yield
        site.db.session.remove()
        site.db.drop_all()


def make_program(*, diary_enabled, children=1):
    family = Persona(nome='Genitore sintetico')
    child_records = [Persona(nome=f'Bambino sintetico {i}') for i in range(children)]
    site.db.session.add_all([family, *child_records])
    site.db.session.flush()
    return create_manual_program(
        family_persona_id=family.id,
        child_persona_ids=[child.id for child in child_records],
        diary_enabled=diary_enabled,
        diary_due_on=date.today() + timedelta(days=30) if diary_enabled else None,
    )


def test_no_diary_archive_does_not_skip_retention(app_context):
    program = make_program(diary_enabled=False)
    program.status = 'closed'
    participant = program.children[0]
    participant.admin_followup_note = 'Dato sintetico da cancellare'
    program.delete_after = date.today() + timedelta(days=1)
    site.db.session.commit()
    purge_expired_sleep_diaries(today=date.today())
    assert program.status == 'closed'
    assert participant.admin_followup_note
    purge_expired_sleep_diaries(today=program.delete_after)
    assert participant.admin_followup_note is None
    assert program.status == 'archived'


def test_purged_child_cannot_be_reactivated_while_sibling_active(app_context):
    program = make_program(diary_enabled=True, children=2)
    child = program.children[0]
    child.diary.status = 'closed'
    child.diary.closed_at = site.utc_now() - timedelta(days=190)
    child.diary.delete_after = date.today()
    site.db.session.commit()
    purge_expired_sleep_diaries(today=date.today())
    assert child.diary is None
    assert program.children[1].diary.status == 'active'
    with pytest.raises(SleepProgramValidationError):
        manage_participant_diary(child, 'activate', new_deadline=date.today() + timedelta(days=20))


def test_sleep_program_protects_family_and_child_persona(app_context):
    program = make_program(diary_enabled=True)
    assert site._persona_v2_ha_pratiche_identificabili(program.family_persona)
    assert site._persona_v2_ha_pratiche_identificabili(program.children[0].child_persona)


def test_general_retention_preserves_retained_path_then_releases_old_identity(app_context):
    from datetime import datetime
    program = make_program(diary_enabled=True, children=2)
    family = program.family_persona
    child = program.children[0].child_persona
    old = datetime(2020, 1, 1)
    call = site.CallSonno(
        nome='Famiglia sintetica', telefono='0000000000',
        email='family@example.invalid', eta_bambino_mesi=6,
        difficolta_principale='Risvegli', stato='Conclusa',
        data='2020-01-01', ora='10:00', aggiornato_il=old,
        google_meet_url='https://meet.example.invalid/test',
        google_meet_request_id='synthetic',
    )
    site.db.session.add(call)
    program.source_call = call
    family.aggiornato_il = child.aggiornato_il = old
    site.db.session.commit()
    now = datetime.combine(date.today(), datetime.min.time())
    site.applica_conservazione_privacy(now)
    assert call.dati_anonimizzati_il is None
    assert family.dati_anonimizzati_il is None
    assert child.dati_anonimizzati_il is None

    program.status = 'closed'
    program.delete_after = now.date()
    for participant in program.children:
        participant.diary.status = 'closed'
        participant.diary.closed_at = old
        participant.diary.delete_after = now.date()
    site.db.session.commit()
    purge_expired_sleep_diaries(today=now.date())
    assert program.status == 'archived'
    site.applica_conservazione_privacy(now)
    assert call.dati_anonimizzati_il == now
    assert call.google_meet_url is None
    assert call.google_meet_request_id is None
    assert family.dati_anonimizzati_il == now
    assert child.dati_anonimizzati_il == now
