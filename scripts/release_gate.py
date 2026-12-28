"""Fail-closed acceptance checks on locally generated CI reports.

Print only known module names and numeric counts, never report payloads.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


# Floors measured on the isolated SQLite suite for patches 0001–0011.
# Full-suite coverage is still reported separately, without invented baseline.
COVERAGE_FLOORS = {
    'csrf_security.py': (90, 75),
    'secure_logging.py': (90, 75),
    'auth_security.py': (90, 75),
    'scheduled_delivery.py': (90, 75),
    'course_calendar.py': (90, 75),
    'course_delivery.py': (90, 75),
    'agenda_delivery.py': (90, 75),
    'agenda_reservation.py': (90, 75),
    'post_commit_effects.py': (90, 75),
    'appointment_maintenance.py': (90, 75),
    'scheduler_lifecycle.py': (90, 75),
    'endpoint_contract.py': (90, 75),
    'admin_dashboard.py': (90, 75),
    'admin_dashboard_queries.py': (90, 75),
}
POSTGRES_MINIMUMS = {
    'patients-postgres': {
        'test_patient_a1_postgres': 3,
        'test_patient_a2_postgres': 4,
    },
    'booking-postgres': {
        'test_booking_postgres': 1,
        'test_course_receipts_postgres': 1,
        'test_course_recovery_postgres': 1,
        'test_weaning_families_postgres': 1,
    },
    'agenda-postgres': {'test_agenda_reservation': 24},
    'sleep-postgres': {
        'test_sleep_diary_postgres': 1,
        'test_sleep_economy_postgres': 1,
    },
}


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError('Invalid measurement.')
    return value


def _ratio(summary, covered_key, total_key):
    covered = _count(summary[covered_key])
    total = _count(summary[total_key])
    if covered > total:
        raise ValueError('Invalid coverage counts.')
    return covered, total


def coverage_gate(data):
    if data['meta']['branch_coverage'] is not True:
        raise ValueError('Branch coverage was not enabled.')
    files = data['files']
    if not isinstance(files, dict):
        raise ValueError('Missing coverage files.')
    blocked = False
    for module, (line_floor, branch_floor) in COVERAGE_FLOORS.items():
        # Only exact repository-relative paths count, not similarly named tests.
        summary = files[module]['summary']
        lc, lt = _ratio(summary, 'covered_lines', 'num_statements')
        bc, bt = _ratio(summary, 'covered_branches', 'num_branches')
        if lt == 0:
            raise ValueError('Empty required module.')
        # Only the endpoint contract currently has no branches. A future module
        # with branches must meet the same branch floor; zero is not 100%.
        if bt == 0 and module != 'endpoint_contract.py':
            raise ValueError('Missing required branch measurements.')
        ok = lc * 100 >= line_floor * lt and (
            bt == 0 or bc * 100 >= branch_floor * bt
        )
        branches = f'{100 * bc / bt:.2f}%' if bt else 'n/a (0 branches)'
        print(f'{module}: lines={100 * lc / lt:.2f}%, branches={branches}; '
              f'{"PASS" if ok else "FAIL"}')
        blocked |= not ok
    return int(blocked)


def postgres_gate(root, minimums):
    if root.tag == 'testsuite':
        suites = [root]
    elif root.tag == 'testsuites':
        suites = list(root)
    else:
        raise ValueError('Unexpected JUnit root.')
    if not suites or any(suite.tag != 'testsuite' for suite in suites):
        raise ValueError('Missing JUnit test suites.')
    seen = set()
    counts = Counter()
    for suite in suites:
        cases = suite.findall('testcase')
        if not cases or int(suite.attrib['tests']) != len(cases):
            raise ValueError('Incomplete JUnit report.')
        for field in ('errors', 'failures', 'skipped'):
            if int(suite.attrib[field]) != 0:
                raise ValueError('PostgreSQL acceptance has non-passing tests.')
        for case in cases:
            classname = case.attrib['classname']
            name = case.attrib['name']
            module = classname.removeprefix('tests.')
            if module not in minimums or not name:
                raise ValueError('Unexpected test in PostgreSQL report.')
            if module == 'test_agenda_reservation' and '[postgresql' not in name:
                raise ValueError('SQLite case cannot satisfy PostgreSQL acceptance.')
            if any(case.find(tag) is not None for tag in ('failure', 'error', 'skipped')):
                raise ValueError('PostgreSQL acceptance has non-passing tests.')
            identity = (module, name)
            if identity in seen:
                raise ValueError('Duplicate test in PostgreSQL report.')
            seen.add(identity)
            counts[module] += 1
    blocked = False
    for module, minimum in minimums.items():
        print(f'{module}: {counts[module]} passed, at least {minimum} required.')
        blocked |= counts[module] < minimum
    return int(blocked)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('check', choices=('coverage', *POSTGRES_MINIMUMS))
    parser.add_argument('report', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.check == 'coverage':
            return coverage_gate(json.loads(args.report.read_text(encoding='utf-8')))
        # Reports are generated by pytest in the current job, not downloaded.
        return postgres_gate(ET.parse(args.report).getroot(), POSTGRES_MINIMUMS[args.check])
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ET.ParseError):
        print('Acceptance report missing, invalid or incomplete.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
