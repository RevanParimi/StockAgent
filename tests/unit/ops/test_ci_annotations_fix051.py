"""FIX-051: in GitHub Actions the Python suite names each failure as an annotation.

What must hold: a red Python job says which test failed, which setup broke and which
network call or checkout write happened outside any test, in annotations anyone can
read; GitHub's workflow-command escaping is applied, so a message cannot end early or
inject a second command; no more than GitHub keeps, with the count of the rest; and
nothing at all outside GitHub Actions. The end-to-end cases run a real pytest child
with the suite's own hermetic boundary loaded, as CI's job does.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

from tests import ci_annotations, hermetic

REPO = Path(__file__).resolve().parents[3]

SAMPLE = textwrap.dedent('''\
    import socket

    import pytest

    try:                                  # at import: outside any test
        socket.getaddrinfo("fix051.example.invalid", 443)
    except OSError:
        pass


    def test_passes():
        assert True


    def test_fails():
        assert 1 + 1 == 3, "sum: 100%, off by one"


    @pytest.fixture
    def broken():
        raise RuntimeError("setup broke, badly")


    def test_setup_breaks(broken):
        pass
    ''')


def _run_child(tmp_path: Path, in_actions: bool) -> subprocess.CompletedProcess:
    sample = tmp_path / "test_fix051_sample.py"
    sample.write_text(SAMPLE, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "PYTEST_ADDOPTS")}
    env.update(PYTHONPATH=str(REPO), PYTHONDONTWRITEBYTECODE="1")
    if in_actions:
        env["GITHUB_ACTIONS"] = "true"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tests.hermetic",
         str(sample)],
        cwd=tmp_path, env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)


def _errors(stdout: str) -> list[str]:
    return [line for line in stdout.splitlines() if line.startswith("::error")]


def test_github_escaping_keeps_one_command_per_failure():
    line = ci_annotations.annotation("failed: tests/a.py::t[1,2]", "50% off\nnext: line\r",
                                     "tests/a.py", 12)
    assert line == ("::error file=tests/a.py,line=12,title=failed%3A tests/a.py%3A%3At[1%2C2]"
                    "::50%25 off%0Anext: line%0D")
    assert ci_annotations.annotation("hermetic boundary: outside any test", "x") == (
        "::error title=hermetic boundary%3A outside any test::x")


def test_in_github_actions_each_failure_is_named_where_it_is(tmp_path):
    done = _run_child(tmp_path, in_actions=True)
    assert done.returncode == 1, done.stdout + done.stderr
    errors = _errors(done.stdout)
    assert len(errors) == 3, done.stdout
    fails_at = SAMPLE.splitlines().index("def test_fails():") + 1
    breaks_at = SAMPLE.splitlines().index("def test_setup_breaks(broken):") + 1
    failed, setup, outside = errors
    assert failed.startswith(f"::error file=test_fix051_sample.py,line={fails_at},"
                             "title=failed%3A test_fix051_sample.py%3A%3Atest_fails::")
    assert "sum: 100%25, off by one" in failed and "\n" not in failed
    assert setup.startswith(f"::error file=test_fix051_sample.py,line={breaks_at},title=error "
                            "in setup%3A test_fix051_sample.py%3A%3Atest_setup_breaks::")
    assert "RuntimeError: setup broke, badly" in setup
    assert outside.startswith("::error title=hermetic boundary%3A outside any test::<collection>: "
                              "outbound network to fix051.example.invalid:443, from ")
    assert not any("test_passes" in line for line in errors)


def test_outside_github_actions_there_are_none_and_the_run_still_says_why(tmp_path):
    done = _run_child(tmp_path, in_actions=False)
    assert done.returncode == 1, done.stdout + done.stderr
    assert not any(line.startswith("::") for line in done.stdout.splitlines())
    assert "hermetic boundary: outside any test" in done.stdout
    assert "fix051.example.invalid:443" in done.stdout


def _report(n: int, when: str = "call") -> SimpleNamespace:
    return SimpleNamespace(nodeid=f"tests/t.py::test_{n}", when=when,
                           location=("tests/t.py", n, f"test_{n}"), longrepr=f"boom {n}")


def test_github_keeps_ten_so_the_tenth_counts_them_all():
    stats = {"failed": [_report(n) for n in range(10)], "error": [_report(99, "teardown")],
             "passed": [_report(500)]}
    outside = [("<between tests>", "api.example.invalid:443", "core/x.py:3 in f")]
    errors = ci_annotations.lines(stats, outside, (), environ={"GITHUB_ACTIONS": "true"})
    assert len(errors) == 10
    assert errors[0] == "::error file=tests/t.py,line=1,title=failed%3A tests/t.py%3A%3Atest_0::boom 0"
    assert errors[8].startswith("::error file=tests/t.py,line=9,")
    assert errors[9] == ("::error title=12 failures in all::10 failed, 1 errors, 1 outside any test;"
                         " the first 9 are named, the rest are in the job's log")
    assert ci_annotations.lines(stats, outside, (), environ={"GITHUB_ACTIONS": "false"}) == []
    assert ci_annotations.lines(stats, outside, (), environ={}) == []


def test_a_file_that_cannot_be_collected_is_named():
    report = SimpleNamespace(nodeid="tests/unit/test_gone.py",
                             longrepr="ImportError while importing test module\nno module x")
    [line] = ci_annotations.lines({"error": [report]}, environ={"GITHUB_ACTIONS": "true"})
    assert line == ("::error file=tests/unit/test_gone.py,title=cannot collect%3A "
                    "tests/unit/test_gone.py::ImportError while importing test module%0Ano module x")


def test_the_suites_own_session_writes_them(pytestconfig, monkeypatch):
    hooks = pytestconfig.pluginmanager.hook.pytest_terminal_summary.get_hookimpls()
    assert hermetic.pytest_terminal_summary in [impl.function for impl in hooks]
    written = []
    reporter = SimpleNamespace(stats={"failed": [_report(4)]}, write_line=written.append)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    hermetic.pytest_terminal_summary(reporter)
    counts = "::notice title=CI counts::passed=0 failed=1 error=0 skipped=0 xfailed=0 xpassed=0"
    assert written == [counts, "::error file=tests/t.py,line=5,title=failed%3A tests/t.py%3A%3Atest_4::boom 4"]
    monkeypatch.delenv("GITHUB_ACTIONS")
    hermetic.pytest_terminal_summary(reporter)
    assert len(written) == 2   # nothing more outside GitHub Actions
