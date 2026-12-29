from datetime import date, timedelta
from datetime import time as clock_time
from io import BytesIO
import hashlib
import json
import re
import secrets

import pytest

import app as site
import sleep_program_service as sleep_service
from sleep_program_service import (
    SleepProgramValidationError,
    create_manual_program as _create_manual_program,
    get_or_create_program_for_call,
    get_active_family_access,
    issue_family_access,
    manage_program_diaries,
    manage_participant_diary,
    advance_sleep_program_lifecycle,
    purge_expired_sleep_diaries,
    revoke_family_access,
)
from studio_models import (
    Persona, SleepDiary, SleepDiaryArchive, SleepDiaryDay, SleepDiaryNap, SleepDiaryNightEvent,
    SleepDiaryDraft, SleepDiaryPhase, SleepFollowupCall, SleepFollowupGoal,
    SleepProgram, SleepProgramChild,
)


def create_manual_program(**kwargs):
    # Most service tests need a usable active diary; the production service now
    # rejects active diaries without a future deadline.
    if kwargs.get('diary_enabled') and 'diary_due_on' not in kwargs:
        kwargs['diary_due_on'] = date.today() + timedelta(days=60)
    return _create_manual_program(**kwargs)


def test_active_manual_diary_requires_future_deadline(app_context):
    family, child = person('Genitore'), person('Bambino')
    with pytest.raises(SleepProgramValidationError, match='future deadline'):
        _create_manual_program(
            family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        )


@pytest.fixture
def app_context(monkeypatch):
    site.app.config.from_object('config.TestingConfig')
    with site.app.app_context():
        site.db.create_all()
        yield
        site.db.session.remove()
        site.db.drop_all()


def person(name):
    record = Persona(nome=name)
    site.db.session.add(record)
    site.db.session.flush()
    return record


def test_manual_program_can_have_two_children_and_independent_diaries(app_context):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(
        family_persona_id=family.id,
        child_persona_ids=[child_a.id, child_b.id],
        formula='percorso', started_on=date(2026, 12, 1),
        agreed_amount_cents=20000, diary_enabled=True,
    )
    assert program.origin == 'manual'
    assert len(program.children) == 2
    assert all(participant.diary.status == 'active' for participant in program.children)
    program.children[0].diary.status = 'closed'
    site.db.session.commit()
    assert sorted(diary.status for diary in SleepDiary.query.all()) == ['active', 'closed']


def test_manual_program_can_start_without_diaries(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False,
    )
    assert program.status == 'draft'
    assert program.children[0].diary is None


def test_sibling_diaries_suspend_independently_by_deadline(app_context):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id],
        diary_enabled=True, diary_due_on=date(2027, 1, 10),
    )
    diary_a, diary_b = [child.diary for child in program.children]
    diary_a.due_on = date(2026, 12, 24)
    diary_b.due_on = date(2027, 1, 10)
    site.db.session.commit()
    result = advance_sleep_program_lifecycle(today=date(2026, 12, 24))
    assert result['suspended'] == 1
    assert diary_a.status == 'suspended'
    assert diary_b.status == 'active'
    assert program.status == 'active'


def test_admin_extension_updates_each_active_diary_effective_deadline(app_context):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id],
        diary_enabled=True, diary_due_on=date(2027, 1, 10),
    )
    diary_a, diary_b = [child.diary for child in program.children]
    diary_a.due_on = date(2027, 1, 5)
    diary_b.due_on = date(2027, 1, 20)
    site.db.session.commit()

    manage_program_diaries(program, 'extend', today=date(2026, 12, 26), extension_days=30)

    assert program.diary_due_on == date(2027, 2, 9)
    assert diary_a.due_on == date(2027, 2, 4)
    assert diary_b.due_on == date(2027, 2, 19)
    assert site._diary_is_effectively_active(program, diary_a, date(2027, 1, 6))
    assert site._diary_is_effectively_active(program, diary_b, date(2027, 1, 21))


def test_sibling_diary_can_close_and_reactivate_independently(app_context, monkeypatch):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id],
        diary_enabled=True, diary_due_on=date(2027, 2, 1),
    )
    participant_a, participant_b = program.children
    diary_a, diary_b = participant_a.diary, participant_b.diary
    diary_a.due_on = date(2027, 1, 15)
    diary_b.due_on = date(2027, 2, 1)
    def fake_archive(diary):
        archive = SleepDiaryArchive(diary=diary, pdf_content=b'%PDF child', sha256='child')
        site.db.session.add(archive)
        return archive
    monkeypatch.setattr(sleep_service, '_create_diary_archive', fake_archive)
    token = issue_family_access(program)
    client = site.app.test_client()
    assert client.get(f'/sonno/{token}').status_code == 302

    manage_participant_diary(participant_a, 'close', today=date(2026, 12, 26))

    assert diary_a.status == 'closed' and diary_a.archive.pdf_content == b'%PDF child'
    assert diary_a.delete_after == date(2027, 6, 26)
    assert diary_b.status == 'active' and diary_b.due_on == date(2027, 2, 1)
    assert program.status == 'active'
    assert get_active_family_access(token, today=date(2026, 12, 26)) is not None
    assert client.get(f'/diario-sonno/bambino/{participant_a.id}').status_code == 404
    assert client.get(f'/diario-sonno/bambino/{participant_b.id}').status_code == 200

    manage_participant_diary(
        participant_a, 'activate', today=date(2027, 1, 10), new_deadline=date(2027, 2, 10),
    )
    assert diary_a.status == 'active' and diary_a.due_on == date(2027, 2, 10)
    assert diary_b.status == 'active' and diary_b.due_on == date(2027, 2, 1)
    assert diary_a.delete_after is None


def test_sibling_diary_retention_extension_is_independent(app_context):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id],
        diary_enabled=True, diary_due_on=date(2027, 2, 1),
    )
    first, second = [child.diary for child in program.children]
    manage_participant_diary(program.children[0], 'close', today=date(2026, 12, 26))
    manage_participant_diary(program.children[1], 'close', today=date(2026, 12, 28))
    first_deadline, second_deadline = first.delete_after, second.delete_after

    manage_participant_diary(
        program.children[0], 'extend_retention', today=date(2027, 1, 10), extension_days=30,
    )

    assert first.delete_after == first_deadline + timedelta(days=30)
    assert second.delete_after == second_deadline


def test_sibling_diary_purge_keeps_other_child_archive_until_its_deadline(app_context, monkeypatch):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id],
        diary_enabled=True, diary_due_on=date(2027, 2, 1),
    )
    def fake_archive(diary):
        archive = SleepDiaryArchive(
            diary=diary, pdf_content=f'%PDF {diary.program_child_id}'.encode(), sha256=str(diary.id),
        )
        site.db.session.add(archive)
        return archive
    monkeypatch.setattr(sleep_service, '_create_diary_archive', fake_archive)
    first_participant, second_participant = program.children
    manage_participant_diary(first_participant, 'close', today=date(2026, 1, 1))
    manage_participant_diary(second_participant, 'close', today=date(2026, 1, 10))
    first_diary_id = first_participant.diary.id
    second_id = second_participant.id

    assert purge_expired_sleep_diaries(today=date(2026, 7, 2)) == 1

    assert site.db.session.get(SleepDiary, first_diary_id) is None
    assert second_participant.diary is not None
    assert second_participant.diary.archive.pdf_content == f'%PDF {second_id}'.encode()
    assert program.status == 'closed'
    assert program.delete_after == date(2026, 7, 10)


def test_admin_reactivation_of_one_sibling_rotates_shared_link(app_context, monkeypatch):
    from werkzeug.security import generate_password_hash

    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    today = date.today()
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id],
        diary_enabled=True, diary_due_on=today + timedelta(days=60),
    )
    diary_a, diary_b = [child.diary for child in program.children]
    diary_a.status = 'closed'
    diary_a.closed_at = site.utc_now()
    diary_a.delete_after = today + timedelta(days=180)
    old_token = issue_family_access(program)
    sent_tokens = []
    monkeypatch.setattr(site, 'send_sleep_family_access_link', lambda current, token: sent_tokens.append(token) or True)
    site.db.session.add(site.Admin(
        username='sleep-admin-individual-reactivation',
        password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-admin-individual-reactivation', 'password': 'test-password-123',
        '_csrf_token': csrf,
    })
    detail = client.get(f'/admin/sonno/percorso/{program.id}')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', detail.text).group(1)

    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{program.children[0].id}/diario',
        data={'_csrf_token': csrf, 'action': 'activate', 'new_deadline': (today + timedelta(days=90)).isoformat()},
    )

    assert response.status_code == 302
    assert diary_a.status == diary_b.status == 'active'
    assert len(sent_tokens) == 1
    assert get_active_family_access(old_token) is None
    assert get_active_family_access(sent_tokens[0]) is not None


def test_archived_program_cannot_be_reactivated_even_with_new_deadline(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date(2027, 1, 1),
    )
    program.status = 'archived'
    program.delete_after = date(2027, 6, 1)
    program.children[0].diary.status = 'closed'
    program.children[0].diary.closed_at = site.utc_now() - timedelta(days=40)
    site.db.session.commit()

    with pytest.raises(SleepProgramValidationError, match='Archived'):
        manage_program_diaries(
            program, 'activate', today=date(2027, 2, 10),
            new_deadline=date(2027, 3, 10),
        )

    assert program.status == 'archived'
    assert program.delete_after == date(2027, 6, 1)
    assert program.children[0].diary.status == 'closed'


def test_admin_can_activate_close_and_reopen_diaries_with_six_month_retention(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False,
    )
    manage_program_diaries(program, 'activate', today=date(2026, 12, 23))
    diary = program.children[0].diary
    assert program.status == 'active' and diary.status == 'active'
    manage_program_diaries(program, 'close', today=date(2026, 12, 23))
    assert program.status == 'closed' and diary.status == 'closed'
    assert diary.delete_after == date(2027, 6, 23)
    assert diary.archive is not None
    assert diary.archive.pdf_content.startswith(b'%PDF-')
    assert diary.archive.sha256 == hashlib.sha256(diary.archive.pdf_content).hexdigest()
    archived_at = diary.archive.generated_at
    manage_program_diaries(
        program, 'extend_retention', today=date(2026, 12, 30), extension_days=30,
    )
    assert program.status == 'closed' and diary.status == 'closed'
    assert diary.delete_after == date(2027, 7, 23)
    assert diary.archive is not None
    manage_program_diaries(
        program, 'activate', today=date(2027, 1, 22),
        new_deadline=date(2027, 2, 1),
    )
    assert program.status == 'active' and diary.status == 'active'
    assert program.diary_due_on == date(2027, 2, 1)
    assert diary.delete_after is None
    assert diary.archive is not None
    assert diary.archive.generated_at == archived_at


def test_admin_dashboard_hides_reactivation_after_thirty_day_window(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    today = date.today()
    manage_program_diaries(program, 'close', today=today - timedelta(days=31))
    site.db.session.add(site.Admin(
        username='sleep-admin-expired', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-admin-expired', 'password': 'test-password-123',
        '_csrf_token': token,
    })

    dashboard = client.get('/admin/sonno')
    assert dashboard.status_code == 200
    assert 'Termine di riattivazione e proroga scaduto' in dashboard.text
    assert 'Riattiva entro 30 giorni' not in dashboard.text
    assert 'Proroga archivio +30 giorni' not in dashboard.text


def test_admin_can_extend_closed_diary_retention_without_reopening_family_access(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    today = date.today()
    access_token = issue_family_access(program)
    manage_program_diaries(program, 'close', today=today)
    original_delete_after = program.children[0].diary.delete_after
    site.db.session.add(site.Admin(
        username='sleep-admin-retention', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-admin-retention', 'password': 'test-password-123',
        '_csrf_token': token,
    })

    dashboard = client.get('/admin/sonno')
    assert 'Proroga archivio +30 giorni' in dashboard.text
    action_token = re.search(r'name="_csrf_token" value="([^"]+)"', dashboard.text).group(1)
    response = client.post(f'/admin/sonno/{program.id}/azione', data={
        '_csrf_token': action_token,
        'action': 'extend_retention',
        'extension_days': '30',
    })
    assert response.status_code == 302
    assert program.status == 'closed'
    assert program.children[0].diary.status == 'closed'
    assert program.children[0].diary.delete_after == original_delete_after + timedelta(days=30)
    assert program.children[0].diary.archive is not None
    assert get_active_family_access(access_token) is None


def test_closed_diary_cannot_be_reopened_after_thirty_days(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
    )
    manage_program_diaries(program, 'close', today=date(2026, 12, 1))
    with pytest.raises(SleepProgramValidationError):
        manage_program_diaries(program, 'activate', today=date(2027, 1, 1))
    with pytest.raises(SleepProgramValidationError):
        manage_program_diaries(
            program, 'extend_retention', today=date(2027, 1, 1), extension_days=30,
        )


def test_expired_closed_diary_is_deleted_without_deleting_program_or_child(app_context):
    family, expired_child, active_child = person('Genitore'), person('Bambino archiviato'), person('Bambino attivo')
    expired_program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[expired_child.id], diary_enabled=True,
    )
    active_program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[active_child.id], diary_enabled=True,
    )
    expired = expired_program.children[0].diary
    expired_day = SleepDiaryDay(diary=expired, observed_on=date(2026, 12, 1), mood='Dato da eliminare')
    site.db.session.add(expired_day)
    site.db.session.flush()
    manage_program_diaries(expired_program, 'close', today=date(2026, 12, 23))
    manage_program_diaries(active_program, 'close', today=date(2027, 1, 10))
    active_diary = active_program.children[0].diary
    active_diary.delete_after = date(2027, 7, 11)
    site.db.session.commit()

    assert purge_expired_sleep_diaries(today=date(2027, 6, 23)) == 1
    assert site.db.session.get(SleepDiary, expired.id) is None
    assert SleepDiaryPhase.query.filter_by(program_child_id=expired_program.children[0].id).count() == 0
    assert SleepDiaryArchive.query.filter_by(sleep_diary_id=expired.id).count() == 0
    assert SleepDiaryDay.query.filter_by(sleep_diary_id=expired.id).count() == 0
    assert site.db.session.get(SleepProgram, expired_program.id) is not None
    assert site.db.session.get(SleepProgramChild, expired_program.children[0].id) is not None
    assert expired_program.status == 'archived'
    assert site.db.session.get(SleepDiary, active_diary.id) is not None
    assert SleepDiaryArchive.query.filter_by(sleep_diary_id=active_diary.id).count() == 1


def test_sleep_lifecycle_is_idempotent_revokes_access_and_reopen_ignores_old_deadline(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
    )
    due_on = date.today() + timedelta(days=5)
    program.diary_due_on = due_on
    site.db.session.commit()
    old_token = issue_family_access(program)

    suspended = advance_sleep_program_lifecycle(today=due_on)
    assert suspended == {
        'suspended': 1, 'closed': 0, 'programs_suspended': 1, 'programs_closed': 0,
    }
    assert get_active_family_access(old_token) is None
    assert advance_sleep_program_lifecycle(today=due_on) == {
        'suspended': 0, 'closed': 0, 'programs_suspended': 0, 'programs_closed': 0,
    }

    closed_on = due_on + timedelta(days=30)
    closed = advance_sleep_program_lifecycle(today=closed_on)
    assert closed == {'suspended': 0, 'closed': 1, 'programs_suspended': 0, 'programs_closed': 1}
    diary = program.children[0].diary
    first_archive = diary.archive.pdf_content
    from sleep_diary_schedule import DiaryRetention
    assert diary.delete_after == DiaryRetention(closed_on).delete_on
    assert advance_sleep_program_lifecycle(today=closed_on) == {
        'suspended': 0, 'closed': 0, 'programs_suspended': 0, 'programs_closed': 0,
    }

    manage_program_diaries(
        program, 'activate', today=closed_on + timedelta(days=11),
        new_deadline=closed_on + timedelta(days=41),
    )
    fresh_token = issue_family_access(program)
    assert get_active_family_access(old_token) is None
    assert get_active_family_access(fresh_token) is not None
    assert diary.status == 'active' and diary.delete_after is None
    assert diary.archive.pdf_content == first_archive
    assert advance_sleep_program_lifecycle(today=closed_on + timedelta(days=26))['closed'] == 0
    assert diary.status == 'active'


def test_archive_pdf_paginates_and_failed_rebuild_keeps_previous_valid_archive(app_context, monkeypatch):
    from pypdf import PdfReader
    import sleep_program_service as sleep_service
    import tracemalloc

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
    )
    diary = program.children[0].diary
    for day_number in range(1, 26):
        diary.days.append(SleepDiaryDay(
            observed_on=date(2026, 1, day_number),
            mood=f'Annotazione sintetica {day_number}. ' + ('Contesto familiare osservato. ' * 45),
        ))
    site.db.session.commit()
    tracemalloc.start()
    measured_pdf = sleep_service.build_sleep_diary_pdf(program.children[0])
    _current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert len(measured_pdf) < 1_000_000
    assert peak_bytes < 32 * 1024 * 1024
    manage_program_diaries(program, 'close', today=date(2026, 2, 1))
    first_archive = diary.archive.pdf_content
    first_hash = diary.archive.sha256
    reader = PdfReader(BytesIO(first_archive))
    text = '\n'.join(page.extract_text() or '' for page in reader.pages)
    assert len(reader.pages) > 1
    assert 'Annotazione sintetica 1' in text and 'Annotazione sintetica 25' in text
    assert len(first_archive) < 1_000_000

    manage_program_diaries(
        program, 'activate', today=date(2026, 2, 2), new_deadline=date(2026, 3, 2),
    )
    diary.days.append(SleepDiaryDay(
        observed_on=date(2026, 2, 2), mood='Nuova annotazione da conservare nell’archivio aggiornato.',
    ))
    site.db.session.commit()
    manage_program_diaries(program, 'close', today=date(2026, 2, 10))
    updated_archive = diary.archive.pdf_content
    assert diary.archive.sha256 != first_hash
    assert b'%' in updated_archive[:10]
    assert 'Nuova annotazione da conservare' in '\n'.join(
        page.extract_text() or '' for page in PdfReader(BytesIO(updated_archive)).pages
    )

    manage_program_diaries(
        program, 'activate', today=date(2026, 2, 11), new_deadline=date(2026, 3, 11),
    )
    def fail_archive(_participant):
        raise RuntimeError('simulated PDF generation failure')
    monkeypatch.setattr(sleep_service, 'build_sleep_diary_pdf', fail_archive)
    manage_program_diaries(program, 'close', today=date(2026, 2, 15))
    assert diary.status == 'closed'
    assert diary.archive.pdf_content == updated_archive
    assert diary.archive.sha256 == hashlib.sha256(updated_archive).hexdigest()


def test_expired_closed_program_without_diary_purges_only_sleep_material(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False,
    )
    program.status = 'closed'
    program.closed_at = site.utc_now() - timedelta(days=190)
    program.delete_after = date(2026, 12, 24)
    participant = program.children[0]
    participant.admin_followup_note = 'Nota privata da eliminare alla scadenza.'
    participant.followup_goals.append(SleepFollowupGoal(description='Obiettivo scaduto'))
    plan = b'%PDF-1.4\nsynthetic private plan'
    participant.plan_documents.append(site.SleepProgramDocument(
        version=1, original_filename='piano.pdf', sha256=hashlib.sha256(plan).hexdigest(),
        pdf_content=plan,
    ))
    followup = SleepFollowupCall(
        scheduled_at=site.utc_now(), duration_minutes=30, status='completed',
        note='Nota call privata da eliminare.',
    )
    participant.followup_calls.append(followup)
    site.db.session.commit()
    document = participant.plan_documents[0]
    document_id, followup_id = document.id, followup.id
    for entity_type, entity_id in (
        ('SleepProgramDocument', document_id), ('SleepFollowupCall', followup_id),
    ):
        site.db.session.add(site.EmailOperativa(
            entita_tipo=entity_type, entita_id=entity_id,
            destinatario='famiglia@example.invalid', oggetto='Riepilogo sonno',
            corpo='Contenuto privato da eliminare.', stato='inviata',
            scade_il=site.utc_now() + timedelta(days=365),
        ))
        site.db.session.add(site.AgendaDelivery(
            batch=f'expired-{entity_type}-{entity_id}', entity=entity_type, entity_id=entity_id,
            action='confirm', fingerprint='a' * 64, state='sent',
            available_at=site.utc_now(), context={'recipient': 'famiglia@example.invalid'},
        ))
    site.db.session.commit()

    assert purge_expired_sleep_diaries(today=date(2026, 12, 24)) == 0
    site.db.session.refresh(program)
    site.db.session.refresh(participant)
    assert program.status == 'archived'
    assert participant.admin_followup_note is None
    assert SleepFollowupGoal.query.filter_by(program_child_id=participant.id).count() == 0
    assert site.SleepProgramDocument.query.filter_by(program_child_id=participant.id).count() == 0
    assert SleepFollowupCall.query.filter_by(program_child_id=participant.id).count() == 0
    assert site.EmailOperativa.query.filter(
        site.EmailOperativa.entita_id.in_([document_id, followup_id]),
    ).count() == 0
    assert site.AgendaDelivery.query.filter(
        site.AgendaDelivery.entity_id.in_([document_id, followup_id]),
    ).count() == 0
    assert site.db.session.get(SleepProgram, program.id) is not None
    assert site.db.session.get(Persona, child.id) is not None


def test_questionnaire_answers_follow_one_child_deadline_and_consent_evidence_remains(app_context):
    from sleep_contracts import freeze_questionnaire_consent

    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    now = site.utc_now()
    call = site.CallSonno(
        nome='Genitore Prova', telefono='0000000000', email='genitore@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica',
        consenso_privacy=True, data='2026-12-20', ora='10:00', stato='Conclusa',
        formula_scelta='percorso', prezzo_centesimi=20000,
        pagamento_confermato_il=now, persona_id=family.id,
    )
    site.db.session.add(call)
    site.db.session.flush()
    questionnaire = site.QuestionarioSonno(
        call_sonno=call,
        risposte='{"nome_bambino":"Bambino A","gestione_sonno":"Risposta privata"}',
        compilato_il=now,
    )
    site.db.session.add(questionnaire)
    freeze_questionnaire_consent(
        call, health_data=True, marketing=False, recorded_at=now,
    )
    site.db.session.commit()

    program, created = get_or_create_program_for_call(
        call, child_persona_ids=[child_a.id, child_b.id], diary_enabled=True,
        questionnaire_child_persona_id=child_a.id,
    )
    assert created is True
    participant_a = next(child for child in program.children if child.child_persona_id == child_a.id)
    participant_b = next(child for child in program.children if child.child_persona_id == child_b.id)
    assert questionnaire.sleep_program_child_id == participant_a.id

    manage_program_diaries(program, 'close', today=date(2026, 12, 23))
    deadline_a = participant_a.diary.delete_after
    deadline_b = participant_b.diary.delete_after + timedelta(days=30)
    diary_a_id = participant_a.diary.id
    diary_b_id = participant_b.diary.id
    participant_b.diary.delete_after = deadline_b
    site.db.session.commit()
    assert questionnaire.delete_after == deadline_a

    assert purge_expired_sleep_diaries(today=deadline_a) == 1
    site.db.session.refresh(questionnaire)
    assert questionnaire.risposte_dict() == {}
    assert questionnaire.sleep_program_child_id is None
    assert questionnaire.delete_after is None
    assert site.db.session.get(SleepDiary, diary_a_id) is None
    assert site.db.session.get(SleepDiary, diary_b_id) is not None
    evidence = site.SleepContractRecord.query.filter_by(
        sleep_call_id=call.id, kind='privacy_consent',
    ).one()
    assert evidence.snapshot()['health_data_consent'] is True


def test_admin_detail_displays_questionnaire_retention_deadline_read_only(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    now = site.utc_now()
    call = site.CallSonno(
        nome='Genitore Prova', telefono='0000000000', email='genitore@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica',
        consenso_privacy=True, data='2026-12-20', ora='10:00', stato='Conclusa',
        formula_scelta='percorso', prezzo_centesimi=20000,
        pagamento_confermato_il=now, persona_id=family.id,
    )
    site.db.session.add(call)
    site.db.session.flush()
    call.questionario = site.QuestionarioSonno(
        risposte='{"nome_bambino":"Bambino"}', compilato_il=now,
    )
    site.db.session.commit()
    program, _ = get_or_create_program_for_call(
        call, child_persona_ids=[child.id], diary_enabled=True,
    )
    manage_program_diaries(program, 'close', today=date(2026, 12, 23))
    site.db.session.add(site.Admin(
        username='sleep-admin-readonly-deadline',
        password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()

    client = site.app.test_client()
    login_page = client.get('/admin/login')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-admin-readonly-deadline', 'password': 'test-password-123',
        '_csrf_token': token,
    })
    detail = client.get(f'/admin/sonno/percorso/{program.id}')
    assert detail.status_code == 200
    assert 'Risposte del questionario: cancellazione prevista il 23/06/2027.' in detail.text
    assert 'Scadenza in sola lettura.' in detail.text
    assert 'name="delete_after"' not in detail.text


def test_family_access_is_denied_at_program_deadline_without_lifecycle_job(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id],
        diary_enabled=True, diary_due_on=date.today() + timedelta(days=1),
    )
    token = issue_family_access(program)
    due_on = program.diary_due_on
    assert get_active_family_access(token, today=due_on - timedelta(days=1)) is not None
    assert get_active_family_access(token, today=due_on) is None
    # The scheduler has not run: stored states remain active, access is still denied.
    assert program.status == 'active'
    assert program.children[0].diary.status == 'active'


def test_existing_family_session_is_blocked_on_due_date_before_scheduler(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    today = date.today()
    due_on = today + timedelta(days=1)
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id],
        diary_enabled=True, diary_due_on=due_on,
    )
    token = issue_family_access(program)
    monkeypatch.setattr(site, 'local_today', lambda: today)
    client = site.app.test_client()
    entered = client.get(f'/sonno/{token}')
    assert entered.status_code == 302
    url = f'/diario-sonno/bambino/{program.children[0].id}'
    form = client.get(url)
    assert form.status_code == 200
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', form.text).group(1)

    monkeypatch.setattr(site, 'local_today', lambda: due_on)
    assert client.get(url).status_code == 404
    denied_save = client.post(url, data={
        '_csrf_token': csrf, 'observed_on': today.isoformat(), 'mood': 'Dopo scadenza',
    })
    assert denied_save.status_code == 404
    assert SleepDiaryDay.query.count() == 0


def test_family_access_is_hashed_rotated_and_revoked(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    first_token = issue_family_access(program)
    access = get_active_family_access(first_token)
    assert access is not None
    assert access.token_hash == hashlib.sha256(first_token.encode()).hexdigest()
    second_token = issue_family_access(program)
    assert get_active_family_access(first_token) is None
    assert get_active_family_access(second_token) is not None
    assert revoke_family_access(program) is True
    assert get_active_family_access(second_token) is None


def test_family_access_email_keeps_secret_out_of_operational_copy(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    site.db.session.add(site.RecapitoPersona(
        persona=family, tipo='email', valore='family@example.invalid',
        valore_normalizzato='family@example.invalid', principale=True,
    ))
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
    )
    token = issue_family_access(program)
    delivered = []

    def capture_delivery(message):
        delivered.append(message.body)
        # The operational record is committed before the SMTP attempt.
        record = site.EmailOperativa.query.filter_by(entita_tipo='SleepProgram', entita_id=program.id).one()
        assert token not in record.corpo

    monkeypatch.setattr(site.mail, 'send', capture_delivery)
    with site.app.test_request_context('/'):
        assert site.send_sleep_family_access_link(program, token) is True
    assert len(delivered) == 1 and f'/sonno/{token}' in delivered[0]
    record = site.EmailOperativa.query.filter_by(entita_tipo='SleepProgram', entita_id=program.id).one()
    assert token not in record.corpo
    assert 'Link riservato' in record.corpo
    assert record.stato == 'soppressa'
    assert site.app.test_client().get(f'/sonno/{token}').status_code == 302


def test_family_access_email_failure_is_recoverable_without_storing_secret(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    site.db.session.add(site.RecapitoPersona(
        persona=family, tipo='email', valore='family@example.invalid',
        valore_normalizzato='family@example.invalid', principale=True,
    ))
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
    )
    token = issue_family_access(program)

    def fail_delivery(message):
        raise ConnectionRefusedError('SMTP sintetico')

    monkeypatch.setattr(site.mail, 'send', fail_delivery)
    with site.app.test_request_context('/'):
        assert site.send_sleep_family_access_link(program, token) is False
    record = site.EmailOperativa.query.filter_by(entita_tipo='SleepProgram', entita_id=program.id).one()
    assert record.stato == 'fallita'
    assert token not in record.corpo
    assert record.errore == 'ConnectionRefusedError'
    assert get_active_family_access(token) is not None
    replacement = issue_family_access(program)
    monkeypatch.setattr(site.mail, 'send', lambda message: None)
    with site.app.test_request_context('/'):
        assert site.send_sleep_family_access_link(program, replacement) is True
    assert get_active_family_access(token) is None
    assert get_active_family_access(replacement) is not None
    assert all(replacement not in item.corpo and token not in item.corpo
               for item in site.EmailOperativa.query.filter_by(entita_tipo='SleepProgram').all())


def test_family_theme_preference_and_release_switch(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    token = issue_family_access(program)
    client = site.app.test_client()
    response = client.get('/diario-sonno/tema/scuro')
    assert response.status_code == 302
    assert 'sleep_family_theme=scuro' in response.headers['Set-Cookie']
    monkeypatch.setenv('SLEEP_FAMILY_APP_ENABLED', 'off')
    assert client.get(f'/sonno/{token}').status_code == 404


def test_family_can_copy_common_events_to_sibling_independently(app_context):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id],
        diary_enabled=True, diary_due_on=date.today() + timedelta(days=60),
    )
    observed_on = date.today()
    source = SleepDiaryDay(
        sleep_diary_id=program.children[0].diary.id, observed_on=observed_on,
        special_events='["dentizione", "viaggio"]', special_events_note='Siamo stati fuori.',
        mood='Sereno',
    )
    target = SleepDiaryDay(
        sleep_diary_id=program.children[1].diary.id, observed_on=observed_on, mood='Stanco',
    )
    site.db.session.add_all([source, target])
    site.db.session.commit()
    token = issue_family_access(program)
    client = site.app.test_client()
    client.get(f'/sonno/{token}')
    page = client.get(f'/diario-sonno/bambino/{program.children[0].id}?day={observed_on.isoformat()}')
    csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    copied = client.post(
        f'/diario-sonno/bambino/{program.children[1].id}/copia-eventi',
        data={
            '_csrf_token': csrf_token, 'source_child_id': str(program.children[0].id),
            'observed_on': observed_on.isoformat(),
        },
    )
    assert copied.status_code == 302
    site.db.session.expire_all()
    sibling_day = SleepDiaryDay.query.filter_by(sleep_diary_id=program.children[1].diary.id).one()
    assert json.loads(sibling_day.special_events) == ['dentizione', 'viaggio']
    assert sibling_day.special_events_note == 'Siamo stati fuori.'
    assert sibling_day.mood == 'Stanco'
    assert source.mood == 'Sereno'


def test_family_link_opens_shared_diary_and_saves_editable_day(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    program.children[0].diary.activated_at = site.utc_now() - timedelta(days=7)
    site.db.session.commit()
    token = issue_family_access(program)
    client = site.app.test_client()
    entry = client.get(f'/sonno/{token}')
    assert entry.status_code == 302
    home = client.get(entry.headers['Location'])
    assert home.status_code == 200
    assert 'Bambino' in home.text
    assert 'Non occorre indicare ogni minuto' in home.text
    assert 'page-sleep-family' in home.text
    assert 'css/internal-pages.css?v=2.0' in home.text
    assert home.text.count('<main') == 1

    diary_url = f'/diario-sonno/bambino/{program.children[0].id}'
    form = client.get(diary_url)
    assert 'Calendario del diario' in form.text
    assert 'page-sleep-family' in form.text
    assert form.text.count('<main') == 1
    assert 'class="sleep-night-row"' in form.text
    blank_date = date.today() - timedelta(days=2)
    blank_day_form = client.get(
        diary_url + f'?day={blank_date.isoformat()}&month={blank_date.strftime("%Y-%m")}'
    )
    assert f'name="observed_on" value="{blank_date.isoformat()}"' in blank_day_form.text
    assert 'da compilare' in blank_day_form.text
    csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', form.text).group(1)
    draft_day = date.today() - timedelta(days=1)
    autosaved = client.post(
        f'/diario-sonno/bambino/{program.children[0].id}/bozza',
        data={
            '_csrf_token': csrf_token, 'observed_on': draft_day.isoformat(),
            'mood': 'Bozza riprendibile', 'nap_start': ['10:00', ''],
            'nap_place': ['Casa', ''],
        },
    )
    assert autosaved.status_code == 200
    assert SleepDiaryDraft.query.count() == 1
    resumed = client.get(f'{diary_url}?day={draft_day.isoformat()}')
    assert 'sleep-resumable-draft' in resumed.text
    assert 'Bozza riprendibile' in resumed.text
    saved = client.post(diary_url, data={
        '_csrf_token': csrf_token,
        'observed_on': date.today().isoformat(),
        'compiler_role': 'Nonna',
        'nap_times': 'Dopo pranzo, circa un’ora',
        'mood': 'Sereno',
        'sleep_settler': 'Nonna',
        'nap_start': ['13:15', '16:00'],
        'nap_end': ['14:00', '16:25'],
        'nap_completeness': 'complete',
        'nap_place': ['Casa', 'Passeggino'],
        'nap_caregiver': ['Nonna', 'Mamma'],
        'nap_strategy': ['Carezza', 'Passeggiata'],
        'nap_wakes': ['', 'Un risveglio'],
        'nap_mood': ['Sereno', 'Allegro'],
        'nap_notes': ['', ''],
        'night_wakes': 'Un risveglio, poi si è riaddormentato',
        'night_completeness': 'complete',
        'feeding_completeness': 'complete',
        'night_wake_at': ['23:50'],
        'night_wake_day': ['same'],
        'night_resettled_at': ['00:20'],
        'night_resettled_day': ['next'],
        'night_caregiver': ['Nonna'],
        'night_comfort': ['Carezza'],
        'night_feeding': ['yes'],
        'night_feeding_minutes': ['8'],
        'night_notes': ['Si è riaddormentato tranquillo'],
        'helpful_comfort': 'Voce bassa e carezza',
        'questions_for_followup': 'Come gestiamo il risveglio lungo del weekend?',
    })
    assert saved.status_code == 302


    result = client.get(diary_url)
    assert result.status_code == 200
    assert 'Dopo pranzo, circa un’ora' in result.text
    assert 'Voce bassa e carezza' in result.text
    assert 'Come gestiamo il risveglio lungo del weekend?' in result.text
    assert '13:15–14:00 · 45 min' in result.text
    assert '16:00–16:25 · 25 min' in result.text
    assert SleepDiaryNap.query.count() == 2
    saved_day = SleepDiaryDay.query.one()
    assert saved_day.nap_completeness == 'complete'
    assert saved_day.night_completeness == 'complete'
    assert saved_day.feeding_completeness == 'complete'
    night_event = SleepDiaryNightEvent.query.one()
    assert night_event.awake_minutes == 30
    assert '23:50 → 00:20 (giorno seguente) · 30 min' in result.text
    assert 'Carezza' in result.text
    assert 'non occorre indicare ogni minuto' in result.text.lower()
    assert 'no-store' in result.headers['Cache-Control']
    assert 'giornata salvata' in result.text

    stale_form = client.get(diary_url + f'?day={date.today().isoformat()}')
    stale_token = re.search(r'name="_csrf_token" value="([^"]+)"', stale_form.text).group(1)
    stale_version = re.search(r'name="entry_version" value="([^"]+)"', stale_form.text).group(1)
    day = SleepDiaryDay.query.one()
    day.mood = 'Aggiornato da un altro caregiver'
    site.db.session.commit()
    concurrent_version = day.updated_at
    assert site._claim_sleep_diary_day_version(day.id, concurrent_version)
    site.db.session.commit()
    assert not site._claim_sleep_diary_day_version(day.id, concurrent_version)
    site.db.session.rollback()
    conflict = client.post(diary_url, data={
        '_csrf_token': stale_token,
        'entry_version': stale_version,
        'observed_on': date.today().isoformat(),
        'mood': 'Modifica obsoleta',
        'night_wakes': 'La mia aggiunta',
    })
    assert conflict.status_code == 200
    assert 'Versione salvata da un altro caregiver' in conflict.text
    assert 'Aggiornato da un altro caregiver' in conflict.text
    assert 'La mia aggiunta' in conflict.text
    assert 'Versione salvata da un altro caregiver' in conflict.text
    assert 'Ricarica la giornata salvata' in conflict.text
    site.db.session.expire_all()
    assert SleepDiaryDay.query.one().mood == 'Aggiornato da un altro caregiver'


def test_family_caregivers_keep_independent_drafts_for_same_day(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    program.children[0].diary.activated_at = site.utc_now() - timedelta(days=7)
    site.db.session.commit()
    token = issue_family_access(program)
    diary_url = f'/diario-sonno/bambino/{program.children[0].id}'
    draft_day = date.today() - timedelta(days=1)
    clients = [site.app.test_client(), site.app.test_client()]
    values = ['Bozza della mamma', 'Bozza della babysitter']

    for client, value in zip(clients, values):
        client.get(f'/sonno/{token}')
        page = client.get(diary_url + f'?day={draft_day.isoformat()}')
        csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
        saved = client.post(
            f'{diary_url}/bozza',
            data={
                '_csrf_token': csrf_token, 'observed_on': draft_day.isoformat(),
                'mood': value,
            },
        )
        assert saved.status_code == 200

    resumed_pages = [
        client.get(diary_url + f'?day={draft_day.isoformat()}').text for client in clients
    ]
    assert values[0] in resumed_pages[0]
    assert values[1] not in resumed_pages[0]
    assert values[1] in resumed_pages[1]
    assert values[0] not in resumed_pages[1]


def test_family_first_session_claims_legacy_drafts(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    participant = program.children[0]
    participant.diary.activated_at = site.utc_now() - timedelta(days=7)
    draft_day = date.today() - timedelta(days=1)
    site.db.session.add(SleepDiaryDraft(
        sleep_diary_id=participant.diary.id, observed_on=draft_day,
        editor_key='', payload='{"mood":["Bozza precedente alla migrazione"]}',
    ))
    site.db.session.commit()
    token = issue_family_access(program)
    client = site.app.test_client()
    client.get(f'/sonno/{token}')

    resumed = client.get(
        f'/diario-sonno/bambino/{participant.id}?day={draft_day.isoformat()}'
    )
    assert 'Bozza precedente alla migrazione' in resumed.text
    site.db.session.expire_all()
    assert SleepDiaryDraft.query.one().editor_key


def test_family_uses_effective_phase_for_backfilled_day_and_preserves_old_sleep_series(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    participant = program.children[0]
    today = site.local_today()
    participant.diary.activated_at = site.utc_now() - timedelta(days=5)
    older = SleepDiaryPhase(
        participant=participant, effective_from=today - timedelta(days=4),
        status='active', question_ids='["day_context"]', custom_questions='[]',
        night_detail_mode='detailed', nap_end_enabled=True, activated_at=site.utc_now(),
    )
    newer = SleepDiaryPhase(
        participant=participant, effective_from=today,
        status='active', question_ids='["night_feeding_notes"]', custom_questions='[]',
        night_detail_mode='summary', nap_end_enabled=False, activated_at=site.utc_now(),
    )
    site.db.session.add_all([older, newer])
    old_day = SleepDiaryDay(
        diary=participant.diary, observed_on=today - timedelta(days=1), phase=older,
        self_assessment_answers='{"day_context":"Tranquilla"}',
    )
    old_day.naps.append(SleepDiaryNap(started_at=clock_time(13), ended_at=clock_time(14)))
    old_day.night_events.append(SleepDiaryNightEvent(
        woke_at=clock_time(23, 30), resettled_at=clock_time(23, 50), feeding='yes',
    ))
    site.db.session.add(old_day)
    site.db.session.commit()
    token = issue_family_access(program)
    client = site.app.test_client()
    entry = client.get(f'/sonno/{token}')
    client.get(entry.headers['Location'])
    diary_url = f'/diario-sonno/bambino/{participant.id}'

    historical_form = client.get(diary_url + f'?day={(today - timedelta(days=1)).isoformat()}')
    assert historical_form.status_code == 200
    assert 'Com’è stata la giornata?' in historical_form.text
    assert 'Poppate, biberon o pasti durante la notte' not in historical_form.text
    assert 'name="nap_end"' in historical_form.text
    assert 'name="night_wake_at"' in historical_form.text

    current_form = client.get(diary_url + f'?day={today.isoformat()}')
    assert current_form.status_code == 200
    assert 'Poppate, biberon o pasti durante la notte' in current_form.text
    assert 'Com’è stata la giornata?' not in current_form.text
    assert 'name="nap_end"' not in current_form.text
    assert 'name="night_wake_at"' not in current_form.text
    csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', current_form.text).group(1)
    saved = client.post(diary_url, data={
        '_csrf_token': csrf_token, 'observed_on': today.isoformat(),
        'mood': 'Giornata annotata con modello sintetico',
    })
    assert saved.status_code == 302
    assert SleepDiaryNap.query.count() == 1
    assert SleepDiaryNightEvent.query.count() == 1
    assert SleepDiaryDay.query.filter_by(observed_on=today).one().phase_id == newer.id
    revoke_family_access(program)
    assert client.get(diary_url).status_code == 404


def test_admin_can_save_activate_and_apply_dated_diary_phases(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
    )
    participant = program.children[0]
    site.db.session.add(site.Admin(
        username='sleep-phase-admin', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-phase-admin', 'password': 'test-password-123',
        '_csrf_token': csrf_token,
    })

    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    assert page.status_code == 200
    assert 'Diario completo' in page.text
    assert 'Anteprima delle domande attive nel diario' in page.text
    csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    today = site.local_today()
    active = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/autovalutazioni',
        data={
            '_csrf_token': csrf_token, 'config_action': 'save',
            'model_ids': ['risvegli_notturni', 'riduzione_poppate'],
            'effective_from': today.isoformat(),
            'night_detail_mode': 'summary', 'period_start': '', 'period_end': '',
            'custom_question_text': 'Quale cambiamento vi è stato utile?',
        },
    )
    assert active.status_code == 302
    phase = SleepDiaryPhase.query.filter_by(
        program_child_id=participant.id, status='active',
    ).one()
    assert phase.night_detail_mode == 'summary'
    assert phase.nap_end_enabled is False
    assert [item['label'] for item in json.loads(phase.custom_questions)] == [
        'Quale cambiamento vi è stato utile?',
    ]
    assert json.loads(phase.question_ids) == [
        'night_waking_story', 'night_feeding_notes', 'long_waking',
        'helped_during_night', 'settling_without_movement',
    ]

    config_page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', config_page.text).group(1)
    draft = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/autovalutazioni',
        data={
            '_csrf_token': csrf_token, 'config_action': 'save_draft',
            'question_ids': ['day_context'], 'effective_from': (today + timedelta(days=1)).isoformat(),
            'night_detail_mode': 'detailed', 'nap_end_enabled': 'on',
        },
    )
    assert draft.status_code == 302
    phase_draft = SleepDiaryPhase.query.filter_by(program_child_id=participant.id, status='draft').one()
    assert json.loads(phase_draft.question_ids) == ['day_context']
    assert json.loads(phase_draft.custom_questions) == []
    assert participant.self_assessment_question_ids == phase.question_ids

    config_page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf_token = re.search(r'name="_csrf_token" value="([^"]+)"', config_page.text).group(1)
    activated = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/autovalutazioni',
        data={'_csrf_token': csrf_token, 'config_action': 'activate_draft', 'phase_id': str(phase_draft.id)},
    )
    assert activated.status_code == 302
    assert SleepDiaryPhase.query.filter_by(id=phase_draft.id).one().status == 'active'
    assert participant.self_assessment_question_ids == '["day_context"]'


def test_admin_alert_preferences_read_state_and_affiancamento_call_quota(app_context, monkeypatch):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    today = site.local_today()
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='affiancamento',
        started_on=today, diary_enabled=True,
    )
    program.questionnaire_submitted_on = today - timedelta(days=60)
    admin = site.Admin(username='sleep-alert-admin', password=generate_password_hash('test-password-123'))
    site.db.session.add(admin)
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-alert-admin', 'password': 'test-password-123', '_csrf_token': token,
    })

    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    assert 'Quota inclusa nel percorso: 3 call' in page.text
    dashboard = client.get('/admin/sonno')
    assert 'Diario al giorno 60' in dashboard.text
    alert_key = re.search(r'name="alert_key" value="(deadline:[^"]+)"', dashboard.text).group(1)
    token = re.search(r'name="_csrf_token" value="([^"]+)"', dashboard.text).group(1)
    marked = client.post('/admin/sonno/avvisi', data={
        '_csrf_token': token, 'alert_action': 'read', 'alert_key': alert_key,
    })
    assert marked.status_code == 302
    assert alert_key not in client.get('/admin/sonno').text
    assert alert_key in client.get('/admin/sonno?show_read=1').text

    dashboard = client.get('/admin/sonno')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', dashboard.text).group(1)
    saved = client.post('/admin/sonno/avvisi', data={
        '_csrf_token': token, 'alert_action': 'preferences', 'deletion': 'on',
    })
    assert saved.status_code == 302
    assert 'Diario al giorno 60' not in client.get('/admin/sonno?show_read=1').text
    assert 'Avvisi sui giorni 60 e 70' in client.get('/admin/sonno').text


@pytest.mark.parametrize(('tracked_state', 'expected'), [
    ('inviata', 'sent'),
    ('fallita', 'failed'),
    (None, 'failed'),
    ('in_preparazione', 'failed'),
])
def test_admin_resolves_uncertain_plan_email_only_after_explicit_check(
    app_context, tracked_state, expected,
):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False,
    )
    participant = program.children[0]
    document = site.SleepProgramDocument(
        participant=participant, version=1, original_filename='piano.pdf',
        pdf_content=b'%PDF-1.4 synthetic', sha256=hashlib.sha256(b'%PDF-1.4 synthetic').hexdigest(),
        email_status='sending', email_started_at=site.utc_now() - timedelta(minutes=11),
    )
    site.db.session.add(document)
    if tracked_state is not None:
        site.db.session.add(site.EmailOperativa(
            entita_tipo='SleepProgramDocument', entita_id=1,
            destinatario='famiglia@example.invalid', oggetto='Piano', corpo='Piano',
            stato=tracked_state, scade_il=site.utc_now() + timedelta(days=30),
        ))
    site.db.session.add(site.Admin(
        username='sleep-email-recovery', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    if tracked_state is not None:
        site.db.session.query(site.EmailOperativa).filter_by(
            entita_tipo='SleepProgramDocument', entita_id=document.id,
        ).update({'entita_id': document.id})
        site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-email-recovery', 'password': 'test-password-123', '_csrf_token': csrf,
    })
    page = client.get(f'/admin/sonno/percorso/{program.id}')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/piano/{document.id}/invia',
        data={'_csrf_token': csrf, 'resolve_uncertain': 'yes', 'confirm_not_received': 'yes'},
    )
    assert response.status_code == 302
    site.db.session.refresh(document)
    assert document.email_status == expected


def test_admin_does_not_allow_retry_of_recent_uncertain_plan_email(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False,
    )
    participant = program.children[0]
    document = site.SleepProgramDocument(
        participant=participant, version=1, original_filename='piano.pdf',
        pdf_content=b'%PDF-1.4 synthetic', sha256=hashlib.sha256(b'%PDF-1.4 synthetic').hexdigest(),
        email_status='sending', email_started_at=site.utc_now() - timedelta(minutes=2),
    )
    site.db.session.add_all([
        document,
        site.Admin(username='sleep-email-recent', password=generate_password_hash('test-password-123')),
    ])
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-email-recent', 'password': 'test-password-123', '_csrf_token': csrf,
    })
    page = client.get(f'/admin/sonno/percorso/{program.id}')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)

    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/piano/{document.id}/invia',
        data={'_csrf_token': csrf, 'resolve_uncertain': 'yes', 'confirm_not_received': 'yes'},
    )

    assert response.status_code == 302
    site.db.session.refresh(document)
    assert document.email_status == 'sending'
    assert document.email_started_at is not None


def test_admin_reconciles_delivered_plan_email_without_resending(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False,
    )
    participant = program.children[0]
    document = site.SleepProgramDocument(
        participant=participant, version=1, original_filename='piano.pdf',
        pdf_content=b'%PDF-1.4 synthetic', sha256=hashlib.sha256(b'%PDF-1.4 synthetic').hexdigest(),
        email_status='sending', email_started_at=site.utc_now() - timedelta(minutes=11),
    )
    site.db.session.add(document)
    site.db.session.flush()
    sent_at = site.utc_now() - timedelta(minutes=10)
    site.db.session.add(site.EmailOperativa(
        entita_tipo='SleepProgramDocument', entita_id=document.id,
        destinatario='famiglia@example.invalid', oggetto='Piano', corpo='Piano',
        stato='inviata', inviata_il=sent_at, scade_il=site.utc_now() + timedelta(days=30),
    ))
    site.db.session.add(site.Admin(
        username='sleep-email-reconcile', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-email-reconcile', 'password': 'test-password-123', '_csrf_token': csrf,
    })
    page = client.get(f'/admin/sonno/percorso/{program.id}')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)

    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/piano/{document.id}/invia',
        data={'_csrf_token': csrf, 'reconcile_delivery': 'yes'},
    )

    assert response.status_code == 302
    site.db.session.refresh(document)
    assert document.email_status == 'sent'
    assert document.sent_at == sent_at


def test_admin_cannot_recreate_plan_or_notes_after_retention_expired(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False,
    )
    program.status = 'archived'
    program.delete_after = date.today() - timedelta(days=1)
    site.db.session.add(site.Admin(
        username='sleep-retention-admin', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-retention-admin', 'password': 'test-password-123', '_csrf_token': csrf,
    })
    detail = client.get(f'/admin/sonno/percorso/{program.id}')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', detail.text).group(1)
    participant = program.children[0]
    upload = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/piano',
        data={'_csrf_token': csrf, 'plan_pdf': (BytesIO(b'%PDF-1.4 synthetic'), 'piano.pdf')},
        content_type='multipart/form-data',
    )
    note = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/nota-follow-up',
        data={'_csrf_token': csrf, 'admin_followup_note': 'Non deve essere salvata'},
    )
    assert upload.status_code == 410
    assert note.status_code == 410
    guidance = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/indicazioni-famiglia',
        data={'_csrf_token': csrf, 'guidance_action': 'save_draft',
              'family_guidance_draft': 'Non deve essere salvata'},
    )
    goal = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/obiettivi-follow-up',
        data={'_csrf_token': csrf, 'goal_action': 'add', 'description': 'Non deve essere salvato'},
    )
    assert guidance.status_code == 410
    assert goal.status_code == 410
    assert participant.plan_documents == []
    assert participant.admin_followup_note is None
    assert participant.family_guidance_draft is None
    assert participant.followup_goals == []


def test_admin_can_send_child_plan_and_activate_single_child_diary(app_context, monkeypatch):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='percorso', diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    program.status = 'draft'
    program.children[0].diary.status = 'draft'
    site.db.session.add(site.Admin(
        username='sleep-plan-admin', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-plan-admin', 'password': 'test-password-123', '_csrf_token': token,
    })

    page = client.get(f'/admin/sonno/percorso/{program.id}')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    uploaded = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{program.children[0].id}/piano',
        data={'_csrf_token': token, 'plan_pdf': (BytesIO(b'%PDF-1.4\nsynthetic'), 'piano.pdf')},
        content_type='multipart/form-data',
    )
    assert uploaded.status_code == 302
    document = program.children[0].plan_documents[0]
    captured = []
    monkeypatch.setattr(site, '_invia_email_tracciata', lambda message, *args, **kwargs: captured.append(message))
    link_deliveries = []
    monkeypatch.setattr(
        site, 'send_sleep_family_access_link',
        lambda current, token: link_deliveries.append(token) or True,
    )
    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{program.children[0].id}/piano/{document.id}/invia',
        data={
            '_csrf_token': token, 'recipient': 'famiglia@example.invalid',
            'subject': 'Piano sonno', 'body': 'In allegato il piano.',
            'confirm_send': 'yes', 'activate_and_send': 'yes',
            'new_deadline': (date.today() + timedelta(days=60)).isoformat(),
        },
    )
    assert response.status_code == 302
    assert document.email_status == 'sent'
    assert document.email_started_at is not None
    assert captured and captured[0].recipients == ['famiglia@example.invalid']
    assert len(link_deliveries) == 1
    assert get_active_family_access(link_deliveries[0]) is not None
    assert program.status == 'active'
    assert program.children[0].diary.status == 'active'
    site.db.session.expire_all()
    assert site.SleepFamilyAccess.query.count() == 1
    site.db.session.expire(program, ['family_access'])
    assert program.family_access is not None


def test_program_admin_and_followup_quota_use_effective_upgrade_terms(app_context):
    from werkzeug.security import generate_password_hash
    from studio_models import SleepProgramChange

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='mirata',
        diary_enabled=True, diary_due_on=date.today() + timedelta(days=60),
        agreed_amount_cents=7500,
    )
    program.changes.append(SleepProgramChange(
        previous_formula='mirata', formula='affiancamento',
        previous_amount_cents=7500, amount_cents=35000,
        effective_on=date.today() - timedelta(days=1), note='Decorrenza concordata',
    ))
    site.db.session.add(site.Admin(
        username='sleep-admin-effective-terms', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-admin-effective-terms', 'password': 'test-password-123',
        '_csrf_token': csrf,
    })

    detail = client.get(f'/admin/sonno/percorso/{program.id}')
    followup = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')

    assert 'value="affiancamento" selected' in detail.text
    assert '350,00 €' in detail.text
    assert 'Quota inclusa nel percorso: 3 call' in followup.text


def test_sleep_admin_pages_share_admin_assets_and_single_actions_script(app_context):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore sintetico'), person('Bambino sintetico')
    create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id],
        started_on=site.local_today(),
    )
    site.db.session.add(site.Admin(
        username='sleep-admin-assets', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-admin-assets', 'password': 'test-password-123',
        '_csrf_token': csrf,
    })

    for path in ('/admin/sonno', '/admin/sonno/nuovo', '/admin/sonno/statistiche'):
        response = client.get(path)
        assert response.status_code == 200
        assert response.text.count('css/admin.css') == 1
        assert response.text.count('js/admin-azioni.js') == 1
        assert re.search(r'class="admin-shell-nav-link attivo" href="/admin/sonno" aria-current="page"', response.text)


def test_followup_calendar_creates_meet_and_persists_selene_link(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    followup = SleepFollowupCall(
        participant=program.children[0], scheduled_at=site.datetime(2099, 1, 2, 10),
        duration_minutes=45, status='scheduled',
    )
    site.db.session.add(followup)
    site.db.session.commit()
    calls = []

    class FakeRequest:
        def __init__(self, response):
            self.response = response

    class FakeEvents:
        def insert(self, **kwargs):
            calls.append(('insert', kwargs))
            return FakeRequest({'id': 'followup-event', 'conferenceData': {
                'createRequest': {'status': {'statusCode': 'pending'}},
            }})

        def get(self, **kwargs):
            calls.append(('get', kwargs))
            return FakeRequest({'id': 'followup-event', 'hangoutLink': 'https://meet.google.com/abc-defg-hij'})

        def patch(self, **kwargs):
            calls.append(('patch', kwargs))
            return FakeRequest({'id': 'followup-event'})

    class FakeCalendar:
        def events(self):
            return FakeEvents()

    monkeypatch.setattr(site, '_ottieni_servizio_calendario', lambda: FakeCalendar())
    monkeypatch.setattr(site, '_esegui_richiesta_calendario', lambda request, **kwargs: request.response)
    monkeypatch.setitem(site.app.config, 'GOOGLE_CALENDAR_ID', 'calendar@example.invalid')

    assert site.crea_o_aggiorna_evento_calendario_sleep_followup(followup) is True
    assert followup.google_event_id == 'followup-event'
    assert followup.google_meet_request_id
    insert = calls[0][1]
    assert insert['conferenceDataVersion'] == 1
    assert insert['body']['conferenceData']['createRequest']['requestId'] == followup.google_meet_request_id

    assert site.aggiorna_link_meet_sleep_followup(followup) is True
    assert followup.google_meet_url == 'https://meet.google.com/abc-defg-hij'
    update = calls[-1][1]
    assert update['conferenceDataVersion'] == 1
    assert 'Link Google Meet per Selene: https://meet.google.com/abc-defg-hij' in update['body']['description']


def test_followup_confirmation_and_final_reminder_use_per_call_meet_link(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    family.recapiti.append(site.RecapitoPersona(
        tipo='email', valore='family@example.invalid',
        valore_normalizzato='family@example.invalid', principale=True,
    ))
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    followup = SleepFollowupCall(
        participant=program.children[0], scheduled_at=site.datetime(2099, 1, 2, 10),
        duration_minutes=45, status='scheduled',
        google_meet_url='https://meet.google.com/abc-defg-hij',
    )
    site.db.session.add(followup)
    site.db.session.commit()
    messages = []
    monkeypatch.setattr(site, '_invia_email_tracciata', lambda message, *args, **kwargs: messages.append(message) or True)

    assert site.send_sleep_followup_confirmation(followup) is True
    assert site.invia_email_promemoria_followup_sonno(followup, 2) is True

    assert len(messages) == 2
    assert all('https://meet.google.com/abc-defg-hij' in message.body for message in messages)
    assert all('example.invalid/call' not in message.body for message in messages)


def test_followup_final_reminder_waits_when_meet_link_is_not_ready(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    family.recapiti.append(site.RecapitoPersona(
        tipo='email', valore='family@example.invalid',
        valore_normalizzato='family@example.invalid', principale=True,
    ))
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    followup = SleepFollowupCall(
        participant=program.children[0], scheduled_at=site.datetime(2099, 1, 2, 10),
        duration_minutes=30, status='scheduled',
    )
    site.db.session.add(followup)
    site.db.session.commit()
    messages = []
    monkeypatch.setattr(site, 'aggiorna_link_meet_sleep_followup', lambda call: False)
    monkeypatch.setattr(site, '_invia_email_tracciata', lambda message, *args, **kwargs: messages.append(message) or True)

    assert site.invia_email_promemoria_followup_sonno(followup, 2) is False
    assert messages == []
    site.agenda_delivery._connect_failure.set(False)


def test_followup_notes_goals_and_published_guidance_keep_admin_notes_private(app_context, monkeypatch):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='percorso', diary_enabled=True,
        diary_due_on=date.today() + timedelta(days=60),
    )
    family_token = issue_family_access(program)
    site.db.session.add(site.Admin(
        username='sleep-followup-admin', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    agenda_effects = []
    monkeypatch.setattr(site, '_run_agenda_effect', lambda batch, action: agenda_effects.append(action) or True)
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-followup-admin', 'password': 'test-password-123', '_csrf_token': token,
    })
    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    participant = program.children[0]
    call_url = f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/call-follow-up'
    scheduled = client.post(call_url, data={
        '_csrf_token': token, 'call_action': 'schedule', 'scheduled_on': '2099-01-02',
        'scheduled_time': '10:00', 'duration_minutes': '30',
    })
    assert scheduled.status_code == 302
    assert agenda_effects[:2] == ['sync', 'confirm']
    call = SleepFollowupCall.query.one()
    call.reminder_24h_sent_at = site.utc_now()
    call.reminder_2h_sent_at = site.utc_now()
    site.db.session.commit()
    moved = client.post(call_url, data={
        '_csrf_token': token, 'call_action': 'reschedule', 'call_id': str(call.id),
        'scheduled_on': '2099-01-03', 'scheduled_time': '11:00', 'duration_minutes': '45',
    })
    assert moved.status_code == 302
    site.db.session.refresh(call)
    assert call.data == '2099-01-03' and call.duration_minutes == 45
    assert call.reminder_24h_sent_at is None and call.reminder_2h_sent_at is None
    assert SleepFollowupCall.query.filter_by(
        quota_kind='included', status='scheduled',
    ).count() == 1
    noted = client.post(call_url, data={
        '_csrf_token': token, 'call_action': 'save_note', 'call_id': str(call.id),
        'note': 'Riservato: verificare la routine familiare.',
    })
    assert noted.status_code == 302
    goal_url = f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/obiettivi-follow-up'
    added_goal = client.post(goal_url, data={
        '_csrf_token': token, 'goal_action': 'add', 'description': 'Osservare il riposino del pomeriggio',
    })
    assert added_goal.status_code == 302
    goal = SleepFollowupGoal.query.one()
    client.post(goal_url, data={
        '_csrf_token': token, 'goal_action': 'toggle', 'goal_id': str(goal.id),
    })
    site.db.session.refresh(goal)
    assert goal.completed_at is not None

    guidance_url = f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/indicazioni-famiglia'
    client.post(guidance_url, data={
        '_csrf_token': token, 'guidance_action': 'save_draft', 'days': '14',
        'family_guidance_draft': 'Bozza ancora privata.',
    })
    client.get(f'/sonno/{family_token}', follow_redirects=True)
    family_page_url = f'/diario-sonno/bambino/{participant.id}'
    assert 'Bozza ancora privata.' not in client.get(family_page_url).text
    client.post(guidance_url, data={
        '_csrf_token': token, 'guidance_action': 'publish', 'days': '14',
        'effective_from': site.local_today().isoformat(),
        'family_guidance_draft': 'Bozza ancora privata.',
    })
    family_page = client.get(family_page_url)
    assert 'Bozza ancora privata.' in family_page.text
    assert 'Riservato: verificare la routine familiare.' not in family_page.text


@pytest.mark.parametrize('program_status,expired', [('suspended', False), ('active', True)])
def test_suspended_or_expired_program_cannot_reschedule_existing_followup(
    app_context, program_status, expired,
):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='percorso',
        diary_enabled=True, diary_due_on=date.today() + timedelta(days=30),
    )
    program.status = program_status
    if expired:
        program.children[0].diary.due_on = date.today()
    call = SleepFollowupCall(
        participant=program.children[0], scheduled_at=site.datetime(2099, 1, 2, 10),
        status='scheduled', quota_kind='included',
    )
    site.db.session.add_all([call, site.Admin(
        username='sleep-followup-suspended-admin',
        password=generate_password_hash('test-password-123'),
    )])
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-followup-suspended-admin', 'password': 'test-password-123',
        '_csrf_token': csrf,
    })
    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)

    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{program.children[0].id}/call-follow-up',
        data={
            '_csrf_token': csrf, 'call_action': 'reschedule', 'call_id': str(call.id),
            'scheduled_on': '2099-01-03', 'scheduled_time': '11:00',
            'duration_minutes': '45',
        },
    )

    assert response.status_code == 302
    site.db.session.expire_all()
    assert site.db.session.get(SleepFollowupCall, call.id).scheduled_at == site.datetime(2099, 1, 2, 10)
    assert site.AgendaDelivery.query.filter_by(
        entity='SleepFollowupCall', entity_id=call.id, action='sync',
    ).count() == 0


def test_admin_detail_shows_child_diary_entries(app_context):
    from werkzeug.security import generate_password_hash
    from pypdf import PdfReader

    family, child, other_child = person('Genitore'), person('Bambino'), person('Altro bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id, other_child.id], diary_enabled=True,
    )
    program.children[0].diary.activated_at = site.utc_now() - timedelta(days=40)
    site.db.session.commit()
    day = SleepDiaryDay(
        diary=program.children[0].diary, observed_on=date.today(),
        compiler_role='Nonna', night_wakes='Un risveglio osservato',
        questions_for_followup='Cosa proviamo quando il secondo riposino salta?',
    )
    site.db.session.add(day)
    day.naps.append(SleepDiaryNap(
        started_at=clock_time(13, 10), ended_at=clock_time(13, 55),
        place='Casa', caregiver_role='Nonna', helpful_strategy='Carezza',
    ))
    day.night_events.append(SleepDiaryNightEvent(
        woke_at=clock_time(23, 50), resettled_at=clock_time(0, 20),
        resettled_next_day=True, caregiver_role='Papà', comfort='Voce bassa',
        feeding='no',
    ))
    other_day = SleepDiaryDay(
        diary=program.children[1].diary, observed_on=date.today(),
        night_wakes='Contenuto esclusivo dell’altro bambino',
    )
    older_day = SleepDiaryDay(
        diary=program.children[0].diary, observed_on=date.today() - timedelta(days=29),
        mood='Annotazione di quasi un mese fa',
    )
    site.db.session.add(other_day)
    site.db.session.add(older_day)
    site.db.session.add(site.Admin(
        username='sleep-admin-test', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    manage_program_diaries(program, 'close', today=date.today())

    client = site.app.test_client()
    login_page = client.get('/admin/login')
    token = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-admin-test', 'password': 'test-password-123',
        '_csrf_token': token,
    })
    detail = client.get(f'/admin/sonno/percorso/{program.id}')
    assert detail.status_code == 200
    assert 'Diario di Bambino' in detail.text
    assert '13:10–13:55 · 45 min' in detail.text
    assert 'Un risveglio osservato' in detail.text
    assert '23:50 → 00:20 (giorno seguente) · 30 min' in detail.text
    assert 'Medie con copertura dichiarata' in detail.text
    assert 'notti parziali' in detail.text
    assert 'Sezioni con contenuti:' in detail.text
    assert 'Domande per la prossima call' in detail.text
    assert 'Cosa proviamo quando il secondo riposino salta?' in detail.text
    assert 'Riattivabile fino al' in detail.text
    assert 'Cancellazione prevista il' in detail.text
    assert 'PDF archiviato' in detail.text

    archive = client.get(
        f'/admin/sonno/percorso/{program.id}/bambino/{program.children[0].id}/archivio.pdf'
    )
    assert archive.status_code == 200
    assert archive.mimetype == 'application/pdf'
    assert 'no-store' in archive.headers['Cache-Control']
    pdf_text = '\n'.join(page.extract_text() or '' for page in PdfReader(BytesIO(archive.data)).pages)
    assert 'Diario del sonno' in pdf_text
    assert 'Voce bassa' in pdf_text
    assert 'Cosa proviamo quando il secondo riposino salta?' in pdf_text
    assert 'Contenuto esclusivo dell’altro bambino' not in pdf_text
    assert program.children[0].diary.archive is not None
    assert archive.data == program.children[0].diary.archive.pdf_content
    assert program.children[0].diary.archive.sha256 == hashlib.sha256(archive.data).hexdigest()
    assert 'Giornate compilate nel periodo' in detail.text and '<dd>2</dd>' in detail.text
    assert '45 min' in detail.text
    assert 'no-store' in detail.headers['Cache-Control']
    detail_week = client.get(f'/admin/sonno/percorso/{program.id}?days=7')
    assert '7 giorni' in detail_week.text
    assert '<dd>1</dd>' in detail_week.text
    assert 'Annotazione di quasi un mese fa' not in detail_week.text
    followup = client.get(f'/admin/sonno/percorso/{program.id}/follow-up?days=30')
    assert followup.status_code == 200
    assert 'Preparazione call' in followup.text
    assert 'Cosa proviamo quando il secondo riposino salta?' in followup.text
    assert 'Annotazione di quasi un mese fa' in followup.text
    assert 'no-store' in followup.headers['Cache-Control']


@pytest.mark.parametrize('child_ids', [[], [2, 2]])
def test_manual_program_rejects_missing_or_duplicate_children(app_context, child_ids):
    family = person('Genitore')
    child = person('Bambino')
    ids = child_ids or []
    if ids == [2, 2]:
        ids = [child.id, child.id]
    with pytest.raises(SleepProgramValidationError):
        create_manual_program(family_persona_id=family.id, child_persona_ids=ids)
    assert SleepProgram.query.count() == 0


def test_manual_program_rejects_anonymized_child_and_rolls_back(app_context):
    family, child = person('Genitore'), person('Bambino')
    child.dati_anonimizzati_il = site.utc_now()
    site.db.session.commit()
    with pytest.raises(SleepProgramValidationError):
        create_manual_program(family_persona_id=family.id, child_persona_ids=[child.id])
    assert SleepProgram.query.count() == 0


def test_confirmed_call_is_linked_once_and_retry_returns_existing_program(app_context):
    family, child = person('Genitore'), person('Bambino')
    now = site.utc_now()
    call = site.CallSonno(
        nome='Cliente sintetico', telefono='0000000000', email='cliente@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
        data='2026-12-20', ora='10:00', stato='Conclusa', formula_scelta='percorso',
        prezzo_centesimi=20000, pagamento_confermato_il=now, persona_id=family.id,
        token_questionario=secrets.token_urlsafe(48),
    )
    site.db.session.add(call)
    site.db.session.commit()
    first, created = get_or_create_program_for_call(call, child_persona_ids=[child.id], diary_enabled=True)
    second, created_again = get_or_create_program_for_call(call, child_persona_ids=[child.id], diary_enabled=True)
    assert created is True
    assert created_again is False
    assert first.id == second.id
    assert SleepProgram.query.filter_by(source_call_id=call.id).count() == 1
    assert SleepProgramChild.query.filter_by(sleep_program_id=first.id).count() == 1


def test_online_link_requires_payment_formula_and_verified_family(app_context):
    call = site.CallSonno(
        nome='Cliente sintetico', telefono='0000000000', email='cliente@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
        data='2026-12-20', ora='10:00', stato='Conclusa', formula_scelta='percorso',
    )
    site.db.session.add(call)
    site.db.session.commit()
    with pytest.raises(SleepProgramValidationError):
        get_or_create_program_for_call(call, child_persona_ids=[1])
    assert SleepProgram.query.count() == 0


def test_annual_call_anonymization_preserves_linked_sleep_material_and_contract(app_context):
    family, child = person('Genitore'), person('Bambino')
    call = site.CallSonno(
        nome='Genitore', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova', consenso_privacy=True,
        data='2025-01-01', ora='10:00', stato='Conclusa', formula_scelta='percorso',
    )
    site.db.session.add(call)
    site.db.session.flush()
    questionnaire = site.QuestionarioSonno(
        call_sonno=call, risposte='{"risposta":"privata"}',
        compilato_il=site.utc_now(),
    )
    record = site.SleepContractRecord(
        sleep_call_id=call.id, kind='purchase', snapshot_json='{}',
    )
    program = SleepProgram(
        family_persona_id=family.id, source_call=call, origin='call',
        formula='percorso', status='active',
    )
    site.db.session.add_all([questionnaire, record, program])
    site.db.session.commit()

    site._anonimizza_call_sonno(call, site.utc_now())
    site.db.session.commit()
    assert site.db.session.get(site.QuestionarioSonno, questionnaire.id) is not None
    assert site.db.session.get(site.SleepContractRecord, record.id) is not None
    assert call.google_meet_url is None and call.google_meet_request_id is None


def test_extra_followup_call_uses_manual_pay_by_link_without_consuming_included_quota(app_context, monkeypatch):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='mirata', diary_enabled=True,
    )
    participant = program.children[0]
    site.db.session.add(SleepFollowupCall(
        participant=participant, scheduled_at=site.datetime(2099, 1, 2, 10),
        status='completed', quota_kind='included',
    ))
    site.db.session.add(site.Admin(
        username='sleep-extra-admin', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    monkeypatch.setattr(site, '_run_agenda_effect', lambda *args, **kwargs: True)
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-extra-admin', 'password': 'test-password-123', '_csrf_token': csrf,
    })
    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/call-follow-up',
        data={
            '_csrf_token': csrf, 'call_action': 'schedule', 'quota_kind': 'extra',
            'payment_link': 'https://pay.example.invalid/checkout/123',
            'scheduled_on': '2099-01-03', 'scheduled_time': '11:00', 'duration_minutes': '30',
        },
    )
    assert response.status_code == 302
    extra = SleepFollowupCall.query.filter_by(quota_kind='extra').one()
    assert extra.payment_link == 'https://pay.example.invalid/checkout/123'
    assert extra.status == 'scheduled'


@pytest.mark.parametrize(('quota_kind', 'payment_link'), [
    ('included', None), ('extra', 'https://pay.example.invalid/checkout/recovery'),
])
def test_followup_recovery_replaces_cancelled_call_without_second_quota_charge(
    app_context, monkeypatch, quota_kind, payment_link,
):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='mirata', diary_enabled=True,
    )
    participant = program.children[0]
    original = SleepFollowupCall(
        participant=participant, scheduled_at=site.datetime(2099, 1, 2, 10),
        status='cancelled', quota_kind=quota_kind, payment_link=payment_link,
    )
    site.db.session.add_all([original, site.Admin(
        username='sleep-recovery-admin', password=generate_password_hash('test-password-123'),
    )])
    site.db.session.commit()
    monkeypatch.setattr(site, '_run_agenda_effect', lambda *args, **kwargs: True)
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-recovery-admin', 'password': 'test-password-123', '_csrf_token': csrf,
    })
    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    response = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/call-follow-up',
        data={
            '_csrf_token': csrf, 'call_action': 'recovery', 'call_id': str(original.id),
            'scheduled_on': '2099-01-03', 'scheduled_time': '11:00', 'duration_minutes': '30',
        },
    )
    assert response.status_code == 302
    recovery = SleepFollowupCall.query.filter(SleepFollowupCall.replaces_call_id == original.id).one()
    assert recovery.quota_kind == quota_kind
    assert recovery.payment_link == payment_link
    assert recovery.status == 'scheduled'
    assert SleepFollowupCall.query.filter_by(
        quota_kind='included', status='scheduled',
    ).count() == (1 if quota_kind == 'included' else 0)
    duplicate = client.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/call-follow-up',
        data={
            '_csrf_token': csrf, 'call_action': 'recovery', 'call_id': str(original.id),
            'scheduled_on': '2099-01-04', 'scheduled_time': '11:00', 'duration_minutes': '30',
        },
    )
    assert duplicate.status_code == 302
    assert SleepFollowupCall.query.filter_by(replaces_call_id=original.id).count() == 1


def test_extra_followup_payment_link_is_in_confirmation_and_reminder_email(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    source_call = site.CallSonno(
        nome='Genitore', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova', consenso_privacy=True,
        data='2099-01-01', ora='09:00', stato='Conclusa', formula_scelta='percorso',
    )
    site.db.session.add(source_call)
    site.db.session.flush()
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], formula='percorso', diary_enabled=True,
    )
    program.source_call = source_call
    link = 'https://pay.example.invalid/checkout/456'
    followup = SleepFollowupCall(
        participant=program.children[0], scheduled_at=site.datetime(2099, 1, 2, 10),
        status='scheduled', quota_kind='extra', payment_link=link,
    )
    site.db.session.add(followup)
    site.db.session.commit()
    delivered = []
    monkeypatch.setattr(site, '_invia_email_tracciata', lambda message, *args: delivered.append(message) or True)

    assert site.send_sleep_followup_confirmation(followup)
    assert site.invia_email_promemoria_followup_sonno(followup, 24)
    assert len(delivered) == 2
    assert all(link in message.body for message in delivered)


def test_manual_program_searches_people_on_demand_and_preserves_values_after_validation_error(app_context, monkeypatch):
    delivered = []
    monkeypatch.setattr(site, 'send_sleep_family_access_link', lambda p, token, recipient: delivered.append(recipient) or True)
    from werkzeug.security import generate_password_hash

    people = [person(f'Persona {index:03d}') for index in range(251)]
    family, child = people[0], people[-1]
    site.db.session.add(site.Admin(
        username='sleep-create-admin', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-create-admin', 'password': 'test-password-123', '_csrf_token': csrf,
    })

    page = client.get('/admin/sonno/nuovo')
    assert page.status_code == 200
    assert 'Persona 000' not in page.text
    assert 'Persona 250' not in page.text
    assert 'sleep-person-search' in page.text
    assert 'Nuovo paziente' in page.text
    assert 'static/js/sleep-program-create.js' in page.text
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    search_url = '/admin/sonno/pazienti/cerca'
    assert client.post(search_url, data={'q': 'Persona 250'}).status_code == 400
    search = client.post(search_url, data={'q': '250 persona', '_csrf_token': csrf})
    assert search.headers['Cache-Control'].startswith('no-store')
    assert search.json == {'people': [{'id': child.id, 'name': 'Persona 250', 'birth_date': ''}], 'more': False}
    broad = client.post(search_url, data={'q': 'persona', '_csrf_token': csrf})
    assert len(broad.json['people']) == 12 and broad.json['more']
    assert client.post(search_url, data={'q': 'p', '_csrf_token': csrf}).json['people'] == []

    new_patient = client.post('/admin/paziente/aggiungi', headers={'Accept': 'application/json'}, data={
        '_csrf_token': csrf, 'nome': 'Nuovo', 'cognome': 'Paziente sintetico', 'data_nascita': '2020-03-02',
    })
    assert new_patient.status_code == 201
    assert new_patient.json['person']['birth_date'] == '02/03/2020'
    assert site.db.session.get(site.Persona, new_patient.json['person']['id']).nome == 'Nuovo'
    values = {
        '_csrf_token': csrf, 'family_persona_id': str(family.id),
        'child_persona_ids': str(child.id), 'formula': 'percorso',
        'fonte_dichiarata': 'instagram', 'started_on': 'data-non-valida',
        'diary_due_on': '2099-03-01', 'amount_euro': '123,45',
        'action': 'send', 'self_assessment_question_ids': 'day_context',
        'custom_question_text': 'Quale passaggio è stato utile?',
    }
    rejected = client.post('/admin/sonno/nuovo', data=values)
    assert rejected.status_code == 200
    assert f'name="family_persona_id" value="{family.id}"' in rejected.text
    assert f'name="child_persona_ids" value="{child.id}"' in rejected.text
    assert 'Persona 125' not in rejected.text
    assert 'value="percorso" selected' in rejected.text
    assert 'value="instagram" selected' in rejected.text
    assert 'value="2099-03-01"' in rejected.text
    assert 'value="123,45"' in rejected.text
    assert re.search(r'type="text"[^>]*inputmode="decimal"[^>]*name="amount_euro"', rejected.text)
    assert 'Salva la bozza ed esci' in rejected.text
    assert 'value="day_context" checked' in rejected.text
    assert 'Quale passaggio è stato utile?' in rejected.text

    values['started_on'] = '2099-02-01'
    draft = site.SleepSetupDraft.query.one()
    edit_url = f'/admin/sonno/nuovo?draft={draft.id}'
    assert client.post(edit_url, data=dict(values, action='draft')).status_code == 302
    assert 'Quale passaggio è stato utile?' in client.get(edit_url).text
    preview = client.post(edit_url, data=dict(values, action='preview'))
    assert 'Scegli il diario' in preview.text and not delivered
    assert 'Aggiungi un indirizzo email' in client.post(edit_url, data=values).text
    created = client.post(edit_url, data=dict(values, parent_id=family.id, manual_email='genitore@example.org'))
    assert delivered == ['genitore@example.org']
    assert family.email == delivered[0]
    assert created.status_code == 302
    program = SleepProgram.query.one()
    assert program.family_persona_id == family.id
    assert [participant.child_persona_id for participant in program.children] == [child.id]
    assert program.agreed_amount_cents == 12345
    assert program.fonte_dichiarata == 'instagram'


@pytest.mark.parametrize('two_parents', [False, True])
def test_create_program_from_completed_unpaid_site_call(app_context, monkeypatch, two_parents):
    sent = []
    monkeypatch.setattr(site, 'send_sleep_family_access_link', lambda p, token, recipient: sent.append(recipient) or True)
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    site._imposta_recapito_principale(family, 'email', 'anagrafica@example.org')
    call = site.CallSonno(
        nome='Famiglia sintetica', telefono='0000000000', email='famiglia@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
        data='2026-12-20', ora='10:00', stato='Conclusa', persona_id=family.id,
    )
    site.db.session.add_all([call, site.Admin(
        username='sleep-call-admin', password=generate_password_hash('test-password-123'),
    )])
    pending_offer = site.CallSonno(
        nome='Offerta sintetica', telefono='0000000000', email='offerta@example.invalid',
        eta_bambino_mesi=8, difficolta_principale='Prova sintetica', consenso_privacy=True,
        data='2026-12-21', ora='10:00', stato='Conclusa', persona_id=family.id,
        proposta_token=secrets.token_urlsafe(24),
        proposta_scade_il=site.utc_now() + timedelta(days=3),
    )
    site.db.session.add(pending_offer)
    site.db.session.commit()
    client = site.app.test_client()
    login_page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    client.post('/admin/login', data={
        'username': 'sleep-call-admin', 'password': 'test-password-123', '_csrf_token': csrf,
    })

    page = client.get(f'/admin/sonno/nuovo?origin=call&call_id={call.id}')
    assert page.status_code == 200
    assert 'Percorso da call svolta' in page.text
    assert f'name="family_persona_id" value="{family.id}"' in page.text
    assert 'Offerta sintetica' not in page.text
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    data = {
        '_csrf_token': csrf, 'origin': 'call', 'source_call_id': str(call.id),
        'family_persona_id': str(family.id), 'child_persona_ids': str(child.id),
        'formula': 'percorso', 'amount_euro': '200', 'diary_due_on': '2099-01-01',
        'action': 'send',
    }
    if not two_parents:
        created = client.post('/admin/sonno/nuovo', data=data)
        assert created.status_code == 302 and sent == ['anagrafica@example.org']
        return
    other = person('Secondo genitore')
    site._imposta_recapito_principale(other, 'email', 'secondo@example.org')
    site.db.session.add(site.RelazionePersona(persona_assistita_id=child.id, persona_referente_id=other.id, ruolo='padre'))
    site.db.session.commit()
    popup = client.post('/admin/sonno/nuovo', data=data)
    assert 'Scegli a chi inviare il diario' in popup.text and sent == []
    draft = site.SleepSetupDraft.query.one()
    created = client.post(f'/admin/sonno/nuovo?draft={draft.id}', data={
        '_csrf_token': csrf, 'action': 'send', 'saved_form': '1', 'parent_id': family.id,
    })
    assert sent == ['anagrafica@example.org']
    assert created.status_code == 302
    program = SleepProgram.query.one()
    assert program.origin == 'manual' and program.source_call_id == call.id
    assert program.family_persona_id == family.id and program.agreed_amount_cents == 20000
    assert program.children[0].diary.status == 'active'
    assert str(call.id) not in client.get('/admin/sonno/nuovo?origin=call').text.split('<select name="call_id"')[1].split('</select>')[0]


def test_creation_questions_keep_section_and_multiple_answers_in_family_diary(app_context):
    from werkzeug.datastructures import MultiDict
    from sleep_diary_questions import build_creation_questions, read_custom_questions

    family, child = person('Genitore'), person('Bambino')
    form = MultiDict([
        ('self_assessment_question_ids', 'day_context'),
        ('choice_config_day_context', '1'),
        ('choice_option_day_context', 'Tranquilla'),
        ('choice_option_day_context', 'Dentizione'),
        ('choice_extra_day_context', 'Giornata in viaggio'),
        ('custom_giornata', 'Chi era con il bambino?'),
    ])
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id],
        diary_enabled=True, self_assessment_question_ids=['day_context'], question_form=form,
    )
    participant = program.children[0]
    questions = read_custom_questions(participant.self_assessment_custom_questions)
    assert next(item for item in questions if item['id'] == 'day_context')['options'] == (
        'Tranquilla', 'Dentizione', 'Giornata in viaggio',
    )
    assert next(item for item in questions if item['label'] == 'Chi era con il bambino?')['group'] == 'Giornata'

    token = issue_family_access(program)
    client = site.app.test_client()
    assert client.get(f'/sonno/{token}').status_code == 302
    diary = client.get(f'/diario-sonno/bambino/{participant.id}')
    assert diary.status_code == 200
    assert 'Giornata in viaggio' in diary.text
    assert 'name="assessment_day_context" value="Dentizione"' in diary.text
    assert 'name="assessment_day_context" value="Intensa"' not in diary.text
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', diary.text).group(1)
    saved = client.post(f'/diario-sonno/bambino/{participant.id}', data=MultiDict([
        ('_csrf_token', csrf), ('observed_on', date.today().isoformat()),
        ('assessment_day_context', 'Dentizione'),
        ('assessment_day_context', 'Giornata in viaggio'),
    ]))
    assert saved.status_code == 302
    entry = SleepDiaryDay.query.filter_by(sleep_diary_id=participant.diary.id).one()
    assert json.loads(entry.self_assessment_answers)['day_context'] == '["Dentizione", "Giornata in viaggio"]'
    reopened = client.get(saved.headers['Location'])
    assert reopened.status_code == 200
    assert 'name="assessment_day_context" value="Dentizione" checked' in reopened.text
    assert 'name="assessment_day_context" value="Giornata in viaggio" checked' in reopened.text

    from werkzeug.security import generate_password_hash
    site.db.session.add(site.Admin(
        username='sleep-phase-admin', password=generate_password_hash('test-password-123'),
    ))
    site.db.session.commit()
    admin = site.app.test_client()
    login_page = admin.get('/admin/login')
    login_csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login_page.text).group(1)
    admin.post('/admin/login', data={
        'username': 'sleep-phase-admin', 'password': 'test-password-123', '_csrf_token': login_csrf,
    })
    prep = admin.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    assert prep.status_code == 200
    assert 'Chi era con il bambino?' in prep.text
    phase_csrf = re.search(r'name="_csrf_token" value="([^"]+)"', prep.text).group(1)
    updated = admin.post(
        f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/autovalutazioni',
        data={
            '_csrf_token': phase_csrf, 'config_action': 'save',
            'effective_from': '2099-01-01', 'question_ids': 'day_context',
            'custom_giornata': 'Chi era con il bambino?', 'night_detail_mode': 'detailed',
            'nap_end_enabled': 'on',
        },
    )
    assert updated.status_code == 302
    phase_questions = read_custom_questions(participant.self_assessment_custom_questions)
    assert next(item for item in phase_questions if item['id'] == 'day_context')['type'] == 'multi_choice'
    assert next(item for item in phase_questions if item['label'] == 'Chi era con il bambino?')['group'] == 'Giornata'


@pytest.mark.parametrize('action', ['reconcile_delivery', 'resolve_uncertain'])
@pytest.mark.parametrize('old_state', ['fallita', 'inviata'])
def test_previous_plan_attempt_does_not_resolve_current_attempt(app_context, action, old_state):
    from werkzeug.security import generate_password_hash

    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=False)
    participant = program.children[0]
    now = site.utc_now()
    document = site.SleepProgramDocument(
        participant=participant, version=1, original_filename='piano.pdf',
        pdf_content=b'%PDF-1.4 synthetic', sha256=hashlib.sha256(b'%PDF-1.4 synthetic').hexdigest(),
        email_status='sending', email_started_at=now - timedelta(minutes=1),
    )
    site.db.session.add(document)
    site.db.session.flush()
    site.db.session.add_all([
        site.EmailOperativa(entita_tipo='SleepProgramDocument', entita_id=document.id,
                            destinatario='test@example.invalid', oggetto='Piano', corpo='Piano',
                            stato=old_state, creata_il=now - timedelta(minutes=5),
                            scade_il=now + timedelta(days=30)),
        site.Admin(username='attempt-test', password=generate_password_hash('test-password-123')),
    ])
    site.db.session.commit()
    client = site.app.test_client()
    login = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', login.text).group(1)
    client.post('/admin/login', data={'username': 'attempt-test', 'password': 'test-password-123', '_csrf_token': csrf})
    page = client.get(f'/admin/sonno/percorso/{program.id}')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    response = client.post(f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/piano/{document.id}/invia',
                           data={'_csrf_token': csrf, action: 'yes', 'confirm_not_received': 'yes'})
    assert response.status_code == 302
    site.db.session.refresh(document)
    assert document.email_status == 'sending'


def test_family_pause_blocks_existing_session_copy_and_theme(app_context, monkeypatch):
    family, child_a, child_b = person('Genitore'), person('Bambino A'), person('Bambino B')
    program = create_manual_program(family_persona_id=family.id, child_persona_ids=[child_a.id, child_b.id], diary_enabled=True)
    source, target = program.children
    site.db.session.add(SleepDiaryDay(sleep_diary_id=source.diary.id, observed_on=date.today(), special_events='["viaggio"]'))
    site.db.session.commit()
    client = site.app.test_client()
    assert client.get(f'/sonno/{issue_family_access(program)}').status_code == 302
    page = client.get(f'/diario-sonno/bambino/{source.id}')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    monkeypatch.setenv('SLEEP_FAMILY_APP_ENABLED', 'off')
    response = client.post(f'/diario-sonno/bambino/{target.id}/copia-eventi', data={
        '_csrf_token': csrf, 'source_child_id': source.id, 'observed_on': date.today().isoformat(),
    })
    assert response.status_code == 404
    assert client.get('/diario-sonno/tema/scuro').status_code == 404
    assert SleepDiaryDay.query.filter_by(sleep_diary_id=target.diary.id).count() == 0


def test_paused_family_access_does_not_send_link(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    site.db.session.add(site.RecapitoPersona(persona=family, tipo='email', valore='family@example.invalid', valore_normalizzato='family@example.invalid', principale=True))
    program = create_manual_program(family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True)
    token = issue_family_access(program)
    monkeypatch.setenv('SLEEP_FAMILY_APP_ENABLED', 'off')
    sent = []
    monkeypatch.setattr(site.mail, 'send', lambda message: sent.append(message))
    with site.app.test_request_context('/'):
        assert site.send_sleep_family_access_link(program, token) is False
    assert not sent


def _spec_regression_admin_client():
    from werkzeug.security import generate_password_hash
    site.db.session.add(site.Admin(username='spec-review-admin', password=generate_password_hash('test-password-123')))
    site.db.session.commit()
    client = site.app.test_client()
    page = client.get('/admin/login')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    client.post('/admin/login', data={'username': 'spec-review-admin', 'password': 'test-password-123', '_csrf_token': csrf})
    return client


def test_recovery_cannot_exceed_included_quota_after_replacement_booking(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(family_persona_id=family.id, child_persona_ids=[child.id], formula='mirata', diary_enabled=True)
    participant = program.children[0]
    original = SleepFollowupCall(participant=participant, scheduled_at=site.datetime(2099, 1, 2, 10), status='cancelled', quota_kind='included')
    site.db.session.add_all([original, SleepFollowupCall(participant=participant, scheduled_at=site.datetime(2099, 1, 3, 10), status='scheduled', quota_kind='included')])
    client = _spec_regression_admin_client()
    monkeypatch.setattr(site, '_run_agenda_effect', lambda *args, **kwargs: True)
    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    client.post(f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/call-follow-up', data={'_csrf_token': csrf, 'call_action': 'recovery', 'call_id': str(original.id), 'scheduled_on':'2099-01-04','scheduled_time':'11:00','duration_minutes':'30'})
    assert SleepFollowupCall.query.filter_by(status='scheduled', quota_kind='included').count() == 1
    assert SleepFollowupCall.query.filter_by(replaces_call_id=original.id).count() == 0


def test_mirata_without_diary_can_activate_and_book_followup(app_context, monkeypatch):
    family, child = person('Genitore'), person('Bambino')
    deadline = site.local_today() + timedelta(days=30)
    program = create_manual_program(family_persona_id=family.id, child_persona_ids=[child.id], formula='mirata', diary_enabled=False)
    manage_program_diaries(program, 'activate', new_deadline=deadline)
    assert program.status == 'active' and not program.diary_enabled
    participant = program.children[0]
    assert participant.diary is None
    client = _spec_regression_admin_client()
    monkeypatch.setattr(site, '_run_agenda_effect', lambda *args, **kwargs: True)
    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    tomorrow = (site.local_today() + timedelta(days=1)).isoformat()
    client.post(f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/call-follow-up', data={'_csrf_token': csrf, 'call_action': 'schedule', 'scheduled_on':tomorrow,'scheduled_time':'11:00','duration_minutes':'30'})
    call = SleepFollowupCall.query.filter_by(program_child_id=participant.id, status='scheduled').one()
    assert site.scheduled_delivery.sleep_followup_is_active(call)
    manage_program_diaries(program, 'close')
    assert program.status == 'closed'
    assert not site.scheduled_delivery.sleep_followup_is_active(call)


def test_future_guidance_publication_preserves_previous_baseline(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(family_persona_id=family.id, child_persona_ids=[child.id], formula='percorso', diary_enabled=True)
    participant = program.children[0]
    participant.family_guidance_published = 'Indicazione originaria'
    participant.family_guidance_draft = 'Indicazione futura'
    client = _spec_regression_admin_client()
    page = client.get(f'/admin/sonno/percorso/{program.id}/follow-up')
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    future = site.local_today() + timedelta(days=2)
    client.post(f'/admin/sonno/percorso/{program.id}/bambino/{participant.id}/indicazioni-famiglia', data={'_csrf_token':csrf,'guidance_action':'publish','family_guidance_draft':'Indicazione futura','effective_from':future.isoformat()})
    old_phase = site._sleep_phase_for_day(participant, site.local_today())
    future_phase = site._sleep_phase_for_day(participant, future)
    assert site._sleep_phase_payload(participant, old_phase)['family_guidance'] == 'Indicazione originaria'
    assert site._sleep_phase_payload(participant, future_phase)['family_guidance'] == 'Indicazione futura'


def test_sleep_family_older_draft_remains_resumable_after_other_caregiver_saves(app_context):
    family, child = person('Genitore'), person('Bambino')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id], diary_enabled=True,
    )
    token = issue_family_access(program)
    editor = site.app.test_client()
    other = site.app.test_client()
    path = f'/diario-sonno/bambino/{program.children[0].id}'
    for client in (editor, other):
        client.get(f'/sonno/{token}')
    page = editor.get(path)
    csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
    observed_on = site.local_today().isoformat()
    baseline = json.dumps({'fields': {}, 'naps': [], 'nights': []})
    assert editor.post(path + '/bozza', data={
        '_csrf_token': csrf, 'observed_on': observed_on, 'entry_version': '',
        'baseline_snapshot': baseline, 'baseline_date': observed_on,
        'mood': 'Nota della prima persona',
    }).status_code == 200
    other_page = other.get(path)
    other_csrf = re.search(r'name="_csrf_token" value="([^"]+)"', other_page.text).group(1)
    assert other.post(path, data={
        '_csrf_token': other_csrf, 'observed_on': observed_on,
        'helpful_comfort': 'Nota della seconda persona',
    }).status_code == 302
    resumed = editor.get(path)
    encoded = re.search(r'id="sleep-resumable-draft">(.*?)</script>', resumed.text).group(1)
    draft = json.loads(encoded)
    assert re.search(r'<textarea name="mood"[^>]*>Nota della prima persona</textarea>', resumed.text)
    assert 'name="entry_version" value=""' in resumed.text
    assert draft['mood'] == ['Nota della prima persona']
    assert draft['entry_version'] == ['']
    assert draft['baseline_snapshot'] == [baseline]
    result = editor.post(path, data={'_csrf_token': csrf, **draft})
    assert result.status_code == 302
    site.db.session.expire_all()
    day = SleepDiaryDay.query.one()
    assert day.mood == 'Nota della prima persona'
    assert day.helpful_comfort == 'Nota della seconda persona'
    assert SleepDiaryDraft.query.count() == 0


def test_mirata_without_diary_automatically_suspends_and_closes_at_deadline(app_context):
    family, child = person('Genitore'), person('Bambino')
    today = site.local_today()
    due = today + timedelta(days=5)
    program = create_manual_program(family_persona_id=family.id, child_persona_ids=[child.id], formula='mirata', diary_enabled=False)
    manage_program_diaries(program, 'activate', today=today, new_deadline=due)
    advance_sleep_program_lifecycle(today=due)
    assert program.status == 'suspended'
    advance_sleep_program_lifecycle(today=due + timedelta(days=30))
    assert program.status == 'closed'
    assert program.delete_after is not None
    assert program.children[0].diary is None


def test_all_sleep_admin_routes_require_authentication_even_with_family_session(app_context):
    from flask import url_for

    family, child = person('Genitore sintetico'), person('Bambino sintetico')
    program = create_manual_program(
        family_persona_id=family.id, child_persona_ids=[child.id],
        diary_enabled=True,
    )
    token = issue_family_access(program)
    site.db.session.commit()
    anonymous = site.app.test_client()
    family_client = site.app.test_client()
    assert family_client.get(f'/sonno/{token}', follow_redirects=True).status_code == 200
    with site.app.test_request_context():
        routes = [
            (url_for(rule.endpoint, **{arg: 1 for arg in rule.arguments}), method)
            for rule in site.app.url_map.iter_rules()
            if rule.rule.startswith(('/admin/sonno', '/admin/call-sonno'))
            for method in rule.methods & {'GET', 'POST'}
        ]
    assert len(routes) >= 20
    for client in (anonymous, family_client):
        for path, method in routes:
            result = client.open(path, method=method)
            assert result.status_code == 302, (method, path, result.status_code)
            assert '/admin/login' in result.headers['Location'], (method, path)


def test_family_session_cannot_read_or_write_another_family_diary(app_context):
    from flask import url_for

    first = create_manual_program(
        family_persona_id=person('Famiglia A').id,
        child_persona_ids=[person('Bambino A').id],
        diary_enabled=True,
    )
    second = create_manual_program(
        family_persona_id=person('Famiglia B').id,
        child_persona_ids=[person('Bambino B').id],
        diary_enabled=True,
    )
    first_token, second_token = issue_family_access(first), issue_family_access(second)
    child_a, child_b = first.children[0].id, second.children[0].id
    db = site.db
    db.session.commit()
    clients = [site.app.test_client(), site.app.test_client()]
    for client, token, own, other in (
        (clients[0], first_token, child_a, child_b),
        (clients[1], second_token, child_b, child_a),
    ):
        with site.app.test_request_context():
            own_url = url_for('sleep_family_child_diary', participant_id=own)
            other_url = url_for('sleep_family_child_diary', participant_id=other)
        client.get(f'/sonno/{token}')
        page = client.get(own_url)
        assert page.status_code == 200
        csrf = re.search(r'name="_csrf_token" value="([^"]+)"', page.text).group(1)
        for suffix, method in (('', 'GET'), ('', 'POST'), ('/bozza', 'POST'), ('/copia-eventi', 'POST')):
            client.get(f'/sonno/{token}')
            response = client.open(other_url + suffix, method=method, data={
                '_csrf_token': csrf, 'observed_on': site.local_today().isoformat(),
                'mood': 'Scrittura non autorizzata', 'source_child_id': own,
            })
            assert response.status_code == 404, (suffix, method)
    assert SleepDiaryDay.query.count() == 0
    assert SleepDiaryDraft.query.count() == 0


def test_conflict_page_has_server_merged_fields_without_javascript(app_context):
    from html import unescape

    program = create_manual_program(
        family_persona_id=person('Genitore sintetico').id,
        child_persona_ids=[person('Bambino sintetico').id],
        diary_enabled=True,
    )
    token = issue_family_access(program)
    diary = program.children[0].diary
    today = site.local_today()
    entry = SleepDiaryDay(diary=diary, observed_on=today, mood='Prima')
    site.db.session.add(entry)
    site.db.session.commit()
    path = f'/diario-sonno/bambino/{program.children[0].id}'
    client = site.app.test_client()
    client.get(f'/sonno/{token}')
    initial = client.get(path).text
    def field(name):
        return unescape(re.search(r'name="' + name + r'" value="([^"]*)"', initial).group(1))
    entry.mood = 'Altro caregiver'
    entry.helpful_comfort = 'Conforto indipendente'
    site.db.session.commit()
    response = client.post(path, data={
        '_csrf_token': field('_csrf_token'), 'observed_on': today.isoformat(),
        'entry_version': field('entry_version'), 'baseline_snapshot': field('baseline_snapshot'),
        'baseline_date': today.isoformat(), 'mood': 'Mia modifica',
    })
    assert response.status_code == 200
    assert 'Conflitto su modifiche contemporanee' in response.text
    assert re.search(r'<textarea name="helpful_comfort"[^>]*>Conforto indipendente</textarea>', response.text)
    assert re.search(r'<textarea name="mood"[^>]*>Mia modifica</textarea>', response.text)
    assert SleepDiaryDay.query.one().mood == 'Altro caregiver'


def test_final_diary_collision_keeps_both_caregivers_values(app_context, monkeypatch):
    from html import unescape
    from sqlalchemy.exc import IntegrityError

    program = create_manual_program(
        family_persona_id=person('Genitore sintetico').id,
        child_persona_ids=[person('Bambino sintetico').id],
        diary_enabled=True,
    )
    token = issue_family_access(program)
    diary_id = program.children[0].diary.id
    site.db.session.commit()
    path = f'/diario-sonno/bambino/{program.children[0].id}'
    client = site.app.test_client()
    client.get(f'/sonno/{token}')
    page = client.get(path).text
    def field(name):
        return unescape(re.search(r'name="' + name + r'" value="([^"]*)"', page).group(1))
    original_commit = site.db.session.commit
    def competing_commit():
        site.db.session.rollback()
        site.db.session.add(SleepDiaryDay(
            sleep_diary_id=diary_id, observed_on=site.local_today(),
            helpful_comfort='Conforto concorrente',
        ))
        original_commit()
        raise IntegrityError('synthetic collision', {}, Exception('unique constraint'))
    monkeypatch.setattr(site.db.session, 'commit', competing_commit)
    response = client.post(path, data={
        '_csrf_token': field('_csrf_token'), 'observed_on': site.local_today().isoformat(),
        'entry_version': field('entry_version'), 'baseline_snapshot': field('baseline_snapshot'),
        'baseline_date': field('baseline_date'), 'mood': 'Nota da conservare',
    })
    assert response.status_code == 200
    assert 'Conflitto su modifiche contemporanee' in response.text
    assert re.search(r'<textarea name="helpful_comfort"[^>]*>Conforto concorrente</textarea>', response.text)
    assert re.search(r'<textarea name="mood"[^>]*>Nota da conservare</textarea>', response.text)
    assert SleepDiaryDay.query.one().helpful_comfort == 'Conforto concorrente'
