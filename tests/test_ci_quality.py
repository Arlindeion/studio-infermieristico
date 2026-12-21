from types import SimpleNamespace

import pytest

from scripts.ci_quality import audit_gate, bandit_gate, coverage_summary, read_result


@pytest.mark.parametrize("severity,confidence,expected", [
    ("HIGH", "HIGH", 1), ("HIGH", "MEDIUM", 0), ("MEDIUM", "HIGH", 0),
    ("LOW", "LOW", 0),
])
def test_bandit_gate(severity, confidence, expected, capsys):
    data = {"results": [{"issue_severity": severity, "issue_confidence": confidence,
                         "code": "never-print-this-payload"}], "errors": []}
    assert bandit_gate(data, 1) == expected
    assert "never-print-this-payload" not in capsys.readouterr().out


def test_bandit_clean_and_incomplete():
    assert bandit_gate({"results": [], "errors": []}, 0) == 0
    with pytest.raises(ValueError):
        bandit_gate({"results": [], "errors": [{"reason": "parse error"}]}, 0)
    with pytest.raises(ValueError):
        bandit_gate({"results": [], "errors": []}, 1)


@pytest.mark.parametrize("vulns,exit_code", [([], 0), ([{"id": "example"}], 1)])
def test_audit_gate(vulns, exit_code, capsys):
    assert audit_gate({"dependencies": [{"name": "fixture", "vulns": vulns}]}, exit_code) == exit_code
    assert "fixture" not in capsys.readouterr().out


@pytest.mark.parametrize("data,exit_code", [
    ({"dependencies": []}, 0),
    ({"dependencies": [{"skip_reason": "not found"}]}, 0),
    ({"dependencies": [{"vulns": []}]}, 1),
])
def test_audit_incomplete_fails(data, exit_code):
    with pytest.raises(ValueError):
        audit_gate(data, exit_code)


@pytest.mark.parametrize("code,stdout", [(2, "{}"), (0, "not-json"), (0, "[]")])
def test_invalid_scanner_report(code, stdout):
    with pytest.raises(ValueError):
        read_result(SimpleNamespace(returncode=code, stdout=stdout))


def test_coverage_reports_separate_metrics(capsys):
    assert coverage_summary({"totals": {"num_statements": 100, "covered_lines": 85,
                                         "num_branches": 20, "covered_branches": 15}}) == 0
    output = capsys.readouterr().out
    assert "lines=85.00%" in output and "branches=75.00%" in output


def test_empty_coverage_fails():
    with pytest.raises(ValueError):
        coverage_summary({"totals": {"num_statements": 0, "num_branches": 0}})


def test_ruff_baseline_reports_only_count_and_status(monkeypatch, capsys):
    from scripts import ci_quality

    results = iter([
        SimpleNamespace(returncode=1, stdout='[{"message": "synthetic private data"}]'),
        SimpleNamespace(returncode=1, stdout="synthetic private data"),
    ])
    monkeypatch.setattr(ci_quality, "run_tool", lambda args: next(results))
    assert ci_quality.ruff_baseline() == 0
    output = capsys.readouterr().out
    assert "1 findings" in output and "findings to review" in output
    assert "synthetic private data" not in output


def test_ruff_invalid_report_fails(monkeypatch):
    from scripts import ci_quality

    monkeypatch.setattr(ci_quality, "run_tool", lambda args: SimpleNamespace(returncode=1, stdout="[]"))
    with pytest.raises(ValueError):
        ci_quality.ruff_baseline()


def coverage_totals(lines=8100, branches=7100):
    return {'totals': {'num_statements': 10000, 'covered_lines': lines,
                       'num_branches': 10000, 'covered_branches': branches}}


@pytest.mark.parametrize('lines,branches,expected', [
    (8100, 7100, 0), (8099, 7100, 1), (8100, 7099, 1),
])
def test_global_coverage_blocks_each_regression_without_rounding(lines, branches, expected):
    assert coverage_summary(coverage_totals(lines, branches)) == expected


@pytest.mark.parametrize('field,value', [
    ('covered_lines', -1), ('covered_lines', 10001), ('covered_lines', True),
    ('covered_branches', -1), ('covered_branches', 10001),
    ('num_statements', 1.5), ('num_branches', '10000'), ('num_branches', False),
])
def test_global_coverage_rejects_invalid_counts(field, value):
    data = coverage_totals()
    data['totals'][field] = value
    with pytest.raises(ValueError):
        coverage_summary(data)


def test_global_coverage_cli_failure_does_not_echo_report(tmp_path, capsys):
    import json
    from scripts.ci_quality import main
    path = tmp_path / 'coverage.json'
    data = coverage_totals(8099)
    data['private'] = 'never-print-this-payload'
    path.write_text(json.dumps(data))
    assert main(['coverage', str(path)]) == 1
    data['totals']['covered_lines'] = True
    path.write_text(json.dumps(data))
    assert main(['coverage', str(path)]) == 2
    captured = capsys.readouterr()
    assert 'never-print-this-payload' not in captured.out + captured.err


def test_coverage_display_rounding_cannot_turn_failure_into_success(capsys):
    report = {'totals': {'num_statements': 1000000, 'covered_lines': 809999,
                         'num_branches': 1000000, 'covered_branches': 710000}}
    assert coverage_summary(report) == 1
    assert 'lines=81.00%, minimum=81%; FAIL' in capsys.readouterr().out
