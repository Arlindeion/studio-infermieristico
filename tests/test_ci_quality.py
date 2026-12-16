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
    assert "lines=85.00%, branches=75.00%" in capsys.readouterr().out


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
