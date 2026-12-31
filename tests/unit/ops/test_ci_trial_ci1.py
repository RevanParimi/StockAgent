"""CI-1: CI in side-by-side jobs, and its trial beside the box's suite.

What must hold: the Python job runs the whole tree in several processes and finds it; what a
process sees outside any test still fails the run; the run's counts can be read from GitHub
without a token; the push gate's commit reaches a trial branch whose run is checked, is compared
with the box's verdict, and a box failure that GitHub passed is named as a miss; the trial stops
by itself. No network: git and GitHub are made up.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tests import ci_annotations

REPO = Path(__file__).resolve().parents[3]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


trial = _load("ci_trial", REPO / "scripts" / "ci" / "ci_trial.py")
check = _load("check_github_ci_ci1", REPO / "scripts" / "ci" / "check_github_ci.py")
SLUG = "owner/name"
SHA = "a" * 40


def _workflow() -> dict:
    return yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))


def test_the_python_job_runs_the_whole_tree_in_processes_from_an_absolute_path():
    steps = _workflow()["jobs"]["python-tests"]["steps"]
    command = next(s["run"] for s in steps if "pytest" in s.get("run", "") and "pip " not in s["run"])
    words = command.split()
    assert words[words.index("-n") + 1] == "4"
    assert '"$GITHUB_WORKSPACE/tests"' in words      # "tests" collects nothing under -n
    pins = (REPO / "requirements-test.txt").read_text(encoding="utf-8")
    assert "\npytest-xdist==" in pins


def test_a_trial_branch_starts_ci():
    # PyYAML reads the key "on" as true
    assert "ci-trial/**" in _workflow()[True]["push"]["branches"]


SAMPLE = textwrap.dedent('''\
    import socket

    try:                                  # at import: outside any test, in every process
        socket.getaddrinfo("ci1.example.invalid", 443)
    except OSError:
        pass


    def test_passes():
        assert True
    ''')


def _run_in_two_processes(tmp_path, source):
    sample = tmp_path / "test_ci1_sample.py"
    sample.write_text(source, encoding="utf-8")
    env = {k: v for k, v in os.environ.items()
           if k not in ("GITHUB_ACTIONS", "PYTEST_ADDOPTS") and not k.startswith("PYTEST_XDIST")}
    env.update(PYTHONPATH=str(REPO), PYTHONDONTWRITEBYTECODE="1", GITHUB_ACTIONS="true")
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tests.hermetic",
         "-n", "2", "--max-worker-restart=2", str(sample)],
        cwd=tmp_path, env=env, capture_output=True, text=True, encoding="utf-8", timeout=240)
    return done, done.stdout.replace("::", ": :")   # the child's annotations are not this job's


def test_a_process_s_network_call_outside_any_test_still_fails_the_run(tmp_path):
    done, out = _run_in_two_processes(tmp_path, SAMPLE)
    assert done.returncode == 1, out + done.stderr
    assert "1 passed" in out and "outbound network to ci1.example.invalid:443" in out


def test_conftest_registers_every_hook_of_the_boundary():
    # the sample run above loads the boundary by itself; the real suite gets its hooks from conftest
    from tests import conftest, hermetic
    hooks = [name for name in vars(hermetic) if name.startswith("pytest_")]
    assert "pytest_testnodedown" in hooks
    assert [name for name in hooks if getattr(conftest, name, None) is not getattr(hermetic, name)] == []


ENDS_UNSAID = textwrap.dedent('''\
    import os

    import pytest


    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(session):
        if hasattr(session.config, "workeroutput"):
            os._exit(3)                   # after its tests, before it can hand anything over
    ''')


def test_a_process_that_dies_outside_a_test_fails_the_run(tmp_path):
    (tmp_path / "conftest.py").write_text(ENDS_UNSAID, encoding="utf-8")
    done, out = _run_in_two_processes(tmp_path, "def test_passes():\n    assert True\n")
    assert done.returncode == 1, out + done.stderr
    assert "a test process ended unsaid" in out


def test_the_counts_and_the_skip_reasons_are_one_notice():
    skipped = [SimpleNamespace(longrepr=("f.py", 1, "Skipped: node_modules missing"))] * 2
    stats = {"passed": [1, 2, 3], "skipped": skipped, "xfailed": [1]}
    [line] = ci_annotations.counts(stats, {"GITHUB_ACTIONS": "true"})
    assert line.startswith("::notice title=CI counts::passed=3 failed=0 error=0 skipped=2 xfailed=1")
    assert line.endswith("%0A2 x Skipped: node_modules missing") and "\n" not in line
    assert ci_annotations.counts(stats, {}) == []


# -- GitHub's verdict on a branch -----------------------------------------------------

def _run(conclusion="success", branch="ci-trial/" + SHA[:12], minutes=5, sha=SHA, status="completed"):
    return {"id": 1, "status": status, "conclusion": conclusion, "head_sha": sha,
            "path": check.WORKFLOW, "event": "push", "head_branch": branch,
            "created_at": "2026-12-31T00:00:00Z", "updated_at": f"2026-12-31T00:{minutes:02d}:00Z"}


def _github(runs: dict, jobs=(), notes=None):
    def fetch(url):
        if "/check-runs/" in url:
            return (notes or {}).get(int(url.split("/check-runs/")[1].split("/")[0]), [])
        if url.endswith("/jobs?per_page=100"):
            return {"jobs": list(jobs)}
        return {"workflow_runs": runs.get(url.split("head_sha=")[1].split("&")[0], [])}
    return fetch


def test_a_branch_s_run_is_read_only_when_that_branch_is_asked_for():
    fetch = _github({SHA: [_run(branch="ci-trial/x")]})
    assert check.verdict(SLUG, SHA, fetch)[0] == check.NO_VERDICT
    assert check.verdict(SLUG, SHA, fetch, "ci-trial/x")[0] == check.GREEN
    seen = []
    code = check.main(["--branch", "ci-trial/x"], fetch=fetch,
                      run_git=lambda *a: SHA if a[0] == "rev-parse" else "git@github.com:owner/name.git")
    assert code == check.GREEN, seen


# -- the trial --------------------------------------------------------------------------

LOG = textwrap.dedent('''\
    FAILED tests/unit/test_x.py::test_one - AssertionError: no
    ERROR tests/unit/test_y.py::test_two
    1 failed, 100 passed, 5 skipped, 1 xfailed, 9 warnings in 1000.00s (0:16:40)
    [guard] step main: FAILED after 1010 s
    59 passed, 4 warnings in 600.00s (0:10:00)
    ''')


def _compare(path: Path, sha: str, exit_code: int, log: Path) -> None:
    trial.start(sha, path, run=lambda *a: "")
    trial.box(sha, exit_code, str(log), path)


def test_start_sends_the_commit_to_its_own_branch_and_stops_with_a_few_spare(tmp_path):
    path, sent = tmp_path / "records.jsonl", []
    (tmp_path / "log").write_text("5 passed in 1.00s\n", encoding="utf-8")
    trial.start(SHA, path, run=lambda *a: sent.append(a))
    assert sent == [("push", "--quiet", "origin", f"{SHA}:refs/heads/ci-trial/{SHA[:12]}")]
    for n in range(trial.SENT_AT_MOST):
        _compare(path, f"{n:040d}", 0, tmp_path / "log")
    assert trial.start("b" * 40, path, run=lambda *a: sent.append(a)).endswith("nothing sent")
    assert len(sent) == 1


def test_the_box_s_verdict_keeps_the_failed_names_and_a_run_without_a_verdict_is_not_one(tmp_path):
    path = tmp_path / "records.jsonl"
    (tmp_path / "log").write_text(LOG, encoding="utf-8")
    for code in (2, 5, 6, 124):                              # held, stopped from outside: not the commit's
        trial.box(SHA, code, str(tmp_path / "log"), path)
    assert trial.records(path) == {}
    trial.box(SHA, 1, str(tmp_path / "log"), path)
    row = trial.records(path)[SHA]
    assert row["box_failed"] == ["tests/unit/test_x.py::test_one", "tests/unit/test_y.py::test_two"]
    assert row["box_passed"] == 159


def test_a_second_run_that_passes_does_not_hide_what_the_first_one_found(tmp_path):
    path = tmp_path / "records.jsonl"
    (tmp_path / "red").write_text(LOG, encoding="utf-8")
    (tmp_path / "green").write_text("5 passed in 1.00s\n", encoding="utf-8")
    _compare(path, SHA, 1, tmp_path / "red")
    _compare(path, SHA, 0, tmp_path / "green")
    row = trial.records(path)[SHA]
    assert row["box_exit"] == 1
    assert "tests/unit/test_x.py::test_one" in row["box_failed"]


@pytest.mark.parametrize("code, word", [(3, "STOPPED (memory)"), (4, "STOPPED (time)")])
def test_a_run_the_guard_stopped_counts_against_a_green_github(tmp_path, code, word):
    path = tmp_path / "records.jsonl"
    (tmp_path / "log").write_text("", encoding="utf-8")
    _compare(path, SHA, code, tmp_path / "log")
    lines = trial.report(path, check, SLUG, _github({SHA: [_run()]}))
    assert word in lines[0] and "MISS" in lines[0]


def test_a_github_that_is_red_for_another_reason_has_not_found_the_box_s_failure(tmp_path):
    path = tmp_path / "records.jsonl"
    (tmp_path / "log").write_text("FAILED tests/unit/test_x.py::test_one[a b] - boom\n"
                                  "FAILED tests/unit/test_x.py::test_two - boom\n", encoding="utf-8")
    _compare(path, SHA, 1, tmp_path / "log")
    jobs = ({"id": 3, "name": "Python tests (Linux, 3.11)", "conclusion": "failure"},)
    notes = {3: [{"annotation_level": "failure", "title": "failed: tests/unit/test_x.py::test_one[a b]"},
                 {"annotation_level": "failure", "title": "failed: tests/unit/test_x.py::test_two_more"}]}
    text = "\n".join(trial.report(path, check, SLUG, _github({SHA: [_run("failure")]}, jobs, notes)))
    assert "test_one[a b]\n" in text                        # found: nothing said after its name
    assert "test_two  (GitHub did not name it" in text
    assert "box failures GitHub did not name: 1;" in text


def test_the_report_names_a_box_failure_that_github_passed_as_a_miss(tmp_path):
    path, other, third = tmp_path / "records.jsonl", "b" * 40, "c" * 40
    (tmp_path / "log").write_text(LOG, encoding="utf-8")
    _compare(path, SHA, 1, tmp_path / "log")
    _compare(path, other, 0, tmp_path / "log")
    _compare(path, third, 0, tmp_path / "log")                # GitHub has no run of it
    runs = {SHA: [_run(minutes=5)],
            other: [_run("failure", "ci-trial/" + other[:12], 9, other)]}
    jobs = ({"id": 3, "name": "Python tests (Linux, 3.11)", "conclusion": "success"},
            {"id": 4, "name": "Browser (ui)", "conclusion": "failure"})
    notes = {3: [{"annotation_level": "notice", "title": "CI counts", "message": "passed=100 failed=0"}],
             4: [{"annotation_level": "failure", "title": "the screen opens", "message": "x"}]}
    lines = trial.report(path, check, SLUG, _github(runs, jobs, notes))
    text = "\n".join(lines)
    assert "MISS" in lines[0] and "passed=100" in lines[0]
    assert "box failed: tests/unit/test_x.py::test_one" in text
    assert "GitHub failed: Browser (ui): the screen opens" in text
    assert f"{third[:7]}  box passed  GitHub: no verdict" in text
    assert lines[-1] == ("2 compared (the rule needs 10); box runs not passed: 1; of those GitHub passed: 1; "
                         "box failures GitHub did not name: 2; GitHub p90 9.0 min (limit 6)")


def test_the_records_stay_in_the_checkout_when_the_gate_runs_in_its_own_copy(tmp_path):
    checkout, copy = tmp_path / "checkout", tmp_path / "copy"
    (checkout / "scripts" / "ci").mkdir(parents=True)
    shutil.copy(REPO / "scripts" / "ci" / "ci_trial.py", checkout / "scripts" / "ci")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "core.hooksPath=/dev/null", *args],
                       cwd=checkout, env=env, check=True, capture_output=True, timeout=60)

    git("init", "-q")
    git("add", "scripts")
    git("commit", "-qm", "x")
    git("worktree", "add", "-q", "--detach", str(copy))
    (tmp_path / "log").write_text(LOG, encoding="utf-8")
    done = subprocess.run([sys.executable, "-I", "scripts/ci/ci_trial.py", "box", SHA, "0",
                           str(tmp_path / "log")], cwd=copy, env=env, capture_output=True,
                          text=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    assert SHA in (checkout / "analysis_data" / "ci-trial" / "records.jsonl").read_text()
