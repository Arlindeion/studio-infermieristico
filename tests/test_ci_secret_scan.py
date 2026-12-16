"""Exercise the shell wrapper using a fake Docker binary and synthetic commits."""

import os
from pathlib import Path
import shutil
import subprocess

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ci_secret_scan.sh"
pytestmark = pytest.mark.skipif(
    os.name == "nt" or not shutil.which("git") or not shutil.which("bash"),
    reason="Requires POSIX bash and git.",
)


@pytest.fixture
def scan_fixture(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    git("init", "-q")
    git("config", "user.name", "Synthetic test")
    git("config", "user.email", "test@example.invalid")
    (repo / "fixture.txt").write_text("synthetic fixture\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    (repo / "fixture.txt").write_text("second synthetic fixture\n", encoding="utf-8")
    git("commit", "-qam", "head")
    head = git("rev-parse", "HEAD")
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    docker = fake_bin / "docker"
    docker.write_text(
        '#!/bin/sh\n'
        'if [ "$1" = pull ]; then exit 0; fi\n'
        'printf "%s\\n" "$*" >> "$FAKE_DOCKER_CALLS"\n'
        'echo "raw synthetic scanner payload" >&2\n'
        'exit "${FAKE_DOCKER_STATUS:-0}"\n',
        encoding="utf-8",
    )
    docker.chmod(0o700)
    calls = tmp_path / "calls.txt"
    env = dict(os.environ, PATH=f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
               GITLEAKS_IMAGE="fixture-image", FAKE_DOCKER_CALLS=str(calls),
               EVENT_NAME="pull_request", BASE_SHA=base, HEAD_SHA=head)
    return repo, env, calls


def run_scan(fixture, mode="current", **changes):
    repo, env, calls = fixture
    result = subprocess.run(["bash", str(SCRIPT), mode], cwd=repo,
                            env=dict(env, **changes), capture_output=True, text=True)
    assert "raw synthetic scanner payload" not in result.stdout + result.stderr
    return result, calls.read_text(encoding="utf-8") if calls.exists() else ""


def test_current_scan_uses_snapshot_and_commit_range(scan_fixture):
    result, calls = run_scan(scan_fixture)
    assert result.returncode == 0
    assert "dir /repo" in calls and "git /repo" in calls
    _, env, _ = scan_fixture
    assert f"--log-opts={env['BASE_SHA']}..{env['HEAD_SHA']}" in calls
    assert "--redact=100" in calls and "--network none" in calls


@pytest.mark.parametrize("status", ["23", "125"])
def test_scan_fails_closed(scan_fixture, status):
    result, _ = run_scan(scan_fixture, FAKE_DOCKER_STATUS=status)
    assert result.returncode != 0
    assert "::error::" in result.stdout


def test_missing_base_fails_closed(scan_fixture):
    result, calls = run_scan(scan_fixture, BASE_SHA="")
    assert result.returncode != 0
    assert "Missing or invalid base commit" in result.stdout
    assert "git /repo" not in calls


def test_manual_history_scans_all_fetched_refs(scan_fixture):
    result, calls = run_scan(scan_fixture, "history", EVENT_NAME="workflow_dispatch")
    assert result.returncode == 0
    assert "--log-opts=--all" in calls
