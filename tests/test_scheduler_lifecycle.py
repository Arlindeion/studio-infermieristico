from unittest.mock import Mock

import pytest

from scheduler_lifecycle import JOB_SPECS, scheduler_enabled, start_scheduler_if_enabled


@pytest.mark.parametrize(('testing', 'debug', 'env', 'expected'), [
    (True, False, {}, False),
    (True, True, {'WERKZEUG_RUN_MAIN': 'true'}, False),
    (False, False, {}, True),
    (False, True, {}, False),
    (False, True, {'WERKZEUG_RUN_MAIN': 'false'}, False),
    (False, True, {'WERKZEUG_RUN_MAIN': 'true'}, True),
    (False, False, {'DISABLE_SCHEDULER': '1'}, False),
    (False, False, {'DISABLE_SCHEDULER': 'TRUE'}, False),
    (False, True, {'DISABLE_SCHEDULER': 'yes', 'WERKZEUG_RUN_MAIN': 'true'}, False),
    (False, False, {'DISABLE_SCHEDULER': 'false'}, True),
])
def test_scheduler_policy(testing, debug, env, expected):
    assert scheduler_enabled(testing=testing, debug=debug, environ=env) is expected


def callbacks():
    return {job.id: Mock() for job in JOB_SPECS}


def scheduler_double():
    scheduler = Mock()
    scheduler.running = False
    scheduler.start.side_effect = lambda: setattr(scheduler, 'running', True)
    return scheduler


def test_disabled_scheduler_never_registers_or_starts_jobs():
    scheduler = scheduler_double()
    assert not start_scheduler_if_enabled(scheduler, {}, testing=True, debug=False, environ={})
    scheduler.add_job.assert_not_called()
    scheduler.start.assert_not_called()


def test_start_registers_all_jobs_once_with_original_intervals():
    scheduler = scheduler_double()
    funcs = callbacks()
    assert start_scheduler_if_enabled(scheduler, funcs, testing=False, debug=False, environ={})
    assert not start_scheduler_if_enabled(scheduler, funcs, testing=False, debug=False, environ={})
    scheduler.start.assert_called_once_with()
    expected = {
        'course_questionnaire_reminders': None,
        'ricordi_24h_job': 60,
        'promemoria_call_sonno_job': 15,
        'promemoria_richieste_job': 60,
        'riconciliazione_calendar_job': 60,
        'manutenzione_admin_job': 1440,
        'complete_appointments_job': 5,
        'recover_agenda_deliveries': 1,
    }
    assert scheduler.add_job.call_count == len(expected)
    for call in scheduler.add_job.call_args_list:
        args = call.kwargs
        minutes = expected.pop(args['id'])
        if minutes is None:
            assert args['trigger'] == 'cron' and args['minute'] == '*'
        else:
            assert args['trigger'] == 'interval' and args['minutes'] == minutes
        assert args['func'] is funcs[args['id']]
        assert args['replace_existing'] and args['coalesce']
        assert args['max_instances'] == 1
    assert not expected
    assert all(func.call_count == 0 for func in funcs.values())
    assert scheduler.mock_calls[-1][0] == 'start'


@pytest.mark.parametrize('bad', ['missing', 'extra', 'not-callable'])
def test_bad_callback_set_fails_before_scheduler_mutation(bad):
    scheduler = scheduler_double()
    funcs = callbacks()
    if bad == 'missing':
        funcs.pop(JOB_SPECS[0].id)
    elif bad == 'extra':
        funcs['unexpected'] = Mock()
    else:
        funcs[JOB_SPECS[0].id] = None
    with pytest.raises(ValueError):
        start_scheduler_if_enabled(scheduler, funcs, testing=False, debug=False, environ={})
    scheduler.add_job.assert_not_called()
    scheduler.start.assert_not_called()


def test_registration_failure_prevents_start():
    scheduler = scheduler_double()
    scheduler.add_job.side_effect = RuntimeError('test registration failure')
    with pytest.raises(RuntimeError):
        start_scheduler_if_enabled(scheduler, callbacks(), testing=False, debug=False, environ={})
    scheduler.start.assert_not_called()
