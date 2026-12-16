"""CI reports with no source snippets, exception payloads or raw scanner output."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def run_tool(args):
    return subprocess.run(
        args, cwd=ROOT, capture_output=True, text=True, check=False
    )


def read_result(result):
    if result.returncode not in (0, 1):
        raise ValueError(f"Scanner failed with exit code {result.returncode}.")
    try:
        data = json.loads(result.stdout)
    except (TypeError, ValueError):
        raise ValueError("Scanner returned no valid JSON report.") from None
    if not isinstance(data, dict):
        raise ValueError("Unexpected scanner report structure.")
    return data


def bandit_gate(data, returncode):
    issues = data.get("results")
    errors = data.get("errors")
    if not isinstance(issues, list) or not isinstance(errors, list) or errors:
        raise ValueError("Bandit could not complete its analysis.")
    counts = Counter()
    blocked = 0
    for issue in issues:
        severity = issue.get("issue_severity")
        confidence = issue.get("issue_confidence")
        if severity not in {"LOW", "MEDIUM", "HIGH"} or confidence not in {
            "LOW", "MEDIUM", "HIGH"
        }:
            raise ValueError("Unexpected Bandit severity or confidence.")
        counts[severity] += 1
        blocked += severity == "HIGH" and confidence == "HIGH"
    if (returncode == 1) != bool(issues):
        raise ValueError("Bandit exit code and report disagree.")
    print("Bandit: " + ", ".join(f"{s}={counts[s]}" for s in ("LOW", "MEDIUM", "HIGH")))
    print(f"High severity and high confidence: {blocked}")
    return int(bool(blocked))


def audit_gate(data, returncode):
    dependencies = data.get("dependencies")
    if not isinstance(dependencies, list) or not dependencies:
        raise ValueError("Audit returned no dependency inventory.")
    count = 0
    for dependency in dependencies:
        vulnerabilities = dependency.get("vulns")
        if dependency.get("skip_reason") or not isinstance(vulnerabilities, list):
            raise ValueError("Dependency audit incomplete (skipped or invalid entry).")
        count += len(vulnerabilities)
    if (returncode == 1) != bool(count):
        raise ValueError("Audit exit code and report disagree.")
    print(f"pip-audit: {len(dependencies)} dependencies, {count} known vulnerabilities.")
    return int(bool(count))


def coverage_summary(data):
    totals = data["totals"]
    statements = totals["num_statements"]
    branches = totals["num_branches"]
    if statements <= 0 or branches <= 0:
        raise ValueError("Missing line or branch coverage measurements.")
    lines_pct = 100 * totals["covered_lines"] / statements
    branches_pct = 100 * totals["covered_branches"] / branches
    print(f"Coverage baseline: lines={lines_pct:.2f}%, branches={branches_pct:.2f}%.")
    return 0


def ruff_baseline():
    result = run_tool([
        "ruff", "check", "--target-version", "py314", "--select", "E,F,I,B,UP",
        "--output-format", "json", ".",
    ])
    if result.returncode not in (0, 1):
        raise ValueError("Ruff lint failed to run.")
    findings = json.loads(result.stdout)
    if not isinstance(findings, list) or (result.returncode == 1) != bool(findings):
        raise ValueError("Ruff exit code and report disagree.")
    print(f"Ruff lint baseline: {len(findings)} findings.")
    result = run_tool(["ruff", "format", "--target-version", "py314", "--check", "."])
    if result.returncode not in (0, 1):
        raise ValueError("Ruff format failed to run.")
    print(f"Ruff format baseline: {'clean' if result.returncode == 0 else 'findings to review'}.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=("bandit", "audit", "coverage", "ruff"))
    parser.add_argument("report", nargs="?", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.check == "bandit":
            result = run_tool([sys.executable, "-m", "bandit", "-r", ".", "-x",
                               "./tests,./venv,./.venv,./.git,./.quality-reports", "-f", "json", "-q"])
            return bandit_gate(read_result(result), result.returncode)
        if args.check == "audit":
            result = run_tool([sys.executable, "-m", "pip_audit", "-r", "requirements.txt",
                               "--strict", "--progress-spinner", "off", "-f", "json"])
            return audit_gate(read_result(result), result.returncode)
        if args.check == "coverage":
            if args.report is None:
                raise ValueError("A coverage JSON path is required.")
            return coverage_summary(json.loads(args.report.read_text(encoding="utf-8")))
        return ruff_baseline()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        # Never echo exception text: third-party failures can contain secrets.
        print("Quality check failed or returned an incomplete report; diagnose locally.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
