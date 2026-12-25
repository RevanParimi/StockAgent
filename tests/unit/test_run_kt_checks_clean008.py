"""CLEAN-008: the KT document's test runner removes its copy of the repository.

Every run made a fresh copy under analysis_data/kt_20260915/ and left it there
(40 copies, 534 MB, on 24 Dec 2026).
"""
import importlib.util
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "docs" / "run_kt_checks.py"


@pytest.fixture
def runner(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("run_kt_checks_clean008", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **k: b"app.py\0")
    monkeypatch.setattr("sys.argv", ["run_kt_checks.py"])
    return module


def copies(tmp_path):
    return list((tmp_path / "analysis_data/kt_20260915").glob("test_checkout_*"))


@pytest.mark.parametrize("exit_code", [0, 1])
def test_the_copy_is_gone_after_a_run_and_the_results_stay(
        runner, tmp_path, monkeypatch, exit_code):
    seen = []
    another = tmp_path / "analysis_data/kt_20260915/test_checkout_of_another_run"
    another.mkdir(parents=True)

    def run(command, cwd, stdout, **kwargs):
        seen.append((Path(cwd) / "app.py").is_file())
        stdout.write("child output\n")
        return subprocess.CompletedProcess(command, exit_code)

    monkeypatch.setattr(subprocess, "run", run)

    assert runner.main() == exit_code
    assert seen == [True], "the tests run inside the copy"
    assert copies(tmp_path) == [another], "only this run's own copy is removed"
    work = tmp_path / "analysis_data/kt_20260915"
    assert (work / "pytest.log").read_text(encoding="utf-8") == "child output\n"
    assert (work / "test_summary.json").is_file()
    assert (tmp_path / "app.py").is_file()


def test_the_copy_is_gone_when_the_run_is_interrupted(runner, tmp_path, monkeypatch):
    def run(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(subprocess, "run", run)

    with pytest.raises(KeyboardInterrupt):
        runner.main()
    assert copies(tmp_path) == []
