"""Synthetic report tests; no external connections or application import."""

from copy import deepcopy
import json
import xml.etree.ElementTree as ET

import pytest

from scripts.release_gate import COVERAGE_FLOORS, POSTGRES_MINIMUMS, coverage_gate, main, postgres_gate


def coverage_report():
    return {
        'meta': {'branch_coverage': True},
        'files': {
            name: {'summary': {
                'covered_lines': 100, 'num_statements': 100,
                'covered_branches': 20, 'num_branches': 20,
            }} for name in COVERAGE_FLOORS
        },
    }


def test_coverage_floors_pass_at_exact_boundary():
    data = coverage_report()
    for name, (line, branch) in COVERAGE_FLOORS.items():
        data['files'][name]['summary'].update(
            covered_lines=line, num_statements=100,
            covered_branches=branch, num_branches=100,
        )
    assert coverage_gate(data) == 0


@pytest.mark.parametrize('field,value', [('covered_lines', 89), ('covered_branches', 14)])
def test_coverage_rejects_regressions(field, value):
    data = coverage_report()
    data['files']['csrf_security.py']['summary'][field] = value
    assert coverage_gate(data) == 1


@pytest.mark.parametrize('mutation', ['missing', 'wrong_path', 'disabled', 'empty', 'negative', 'bool', 'overcount', 'no_branches'])
def test_coverage_rejects_invalid_report(mutation):
    data = coverage_report()
    summary = data['files']['csrf_security.py']['summary']
    if mutation == 'missing':
        del data['files']['csrf_security.py']
    elif mutation == 'wrong_path':
        data['files']['tests/csrf_security.py'] = data['files'].pop('csrf_security.py')
    elif mutation == 'disabled':
        data['meta']['branch_coverage'] = False
    elif mutation == 'empty':
        summary.update(covered_lines=0, num_statements=0)
    elif mutation == 'negative':
        summary['covered_lines'] = -1
    elif mutation == 'bool':
        summary['covered_lines'] = True
    elif mutation == 'overcount':
        summary['covered_lines'] = 101
    else:
        summary.update(covered_branches=0, num_branches=0)
    with pytest.raises((ValueError, KeyError)):
        coverage_gate(data)


def test_branchless_endpoint_contract():
    data = coverage_report()
    data['files']['endpoint_contract.py']['summary'].update(covered_branches=0, num_branches=0)
    assert coverage_gate(data) == 0


def junit_report(minimums):
    root = ET.Element('testsuites')
    suite = ET.SubElement(root, 'testsuite', tests=str(sum(minimums.values())), errors='0', failures='0', skipped='0')
    for module, count in minimums.items():
        for index in range(count):
            suffix = '[postgresql]' if module == 'test_agenda_reservation' else ''
            ET.SubElement(suite, 'testcase', classname='tests.' + module, name=f'test_case_{index}{suffix}')
    return root


@pytest.mark.parametrize('kind', list(POSTGRES_MINIMUMS))
def test_required_postgres_cases_pass(kind):
    minimums = POSTGRES_MINIMUMS[kind]
    assert postgres_gate(junit_report(minimums), minimums) == 0


@pytest.mark.parametrize('missing_module', ['test_sleep_diary_postgres', 'test_sleep_economy_postgres'])
def test_sleep_postgres_requires_both_concurrency_modules(missing_module):
    minimums = POSTGRES_MINIMUMS['sleep-postgres']
    assert minimums == {'test_sleep_diary_postgres': 1, 'test_sleep_economy_postgres': 1}
    root = junit_report(minimums)
    suite = root[0]
    for case in list(suite):
        if case.attrib['classname'] == 'tests.' + missing_module:
            suite.remove(case)
    suite.set('tests', str(len(suite)))
    assert postgres_gate(root, minimums) == 1


def test_sleep_postgres_rejects_skipped_concurrency_case():
    minimums = POSTGRES_MINIMUMS['sleep-postgres']
    root = junit_report(minimums)
    ET.SubElement(root[0][0], 'skipped')
    root[0].set('skipped', '1')
    with pytest.raises(ValueError):
        postgres_gate(root, minimums)


def test_postgres_rejects_missing_cases_even_if_all_passed():
    minimums = POSTGRES_MINIMUMS['patients-postgres']
    root = junit_report(minimums)
    suite = root[0]
    suite.remove(suite[0])
    suite.set('tests', str(len(suite)))
    assert postgres_gate(root, minimums) == 1


@pytest.mark.parametrize('mutation', ['skipped', 'failure', 'error', 'duplicate', 'sqlite', 'wrong_module', 'count', 'empty'])
def test_postgres_rejects_invalid_or_nonpassing_report(mutation):
    minimums = POSTGRES_MINIMUMS['agenda-postgres']
    root = junit_report(minimums)
    suite = root[0]
    if mutation in {'skipped', 'failure', 'error'}:
        ET.SubElement(suite[0], mutation, message='do not print this')
    elif mutation == 'duplicate':
        suite.append(deepcopy(suite[0]))
        suite.set('tests', str(len(suite)))
    elif mutation == 'sqlite':
        suite[0].set('name', 'test_case_0[sqlite]')
    elif mutation == 'wrong_module':
        suite[0].set('classname', 'tests.other')
    elif mutation == 'count':
        suite.set('tests', '1')
    else:
        root.remove(suite)
    with pytest.raises(ValueError):
        postgres_gate(root, minimums)


def test_cli_reports_no_raw_data(tmp_path, capsys):
    path = tmp_path / 'report.json'
    path.write_text('invalid synthetic private payload')
    assert main(['coverage', str(path)]) == 2
    captured = capsys.readouterr()
    assert 'synthetic private payload' not in captured.err + captured.out
    path.write_text(json.dumps(coverage_report()))
    assert main(['coverage', str(path)]) == 0
