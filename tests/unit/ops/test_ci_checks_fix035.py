"""FIX-035: CI's browser job says which test failed, and a push can be checked against CI.

What must hold: every browser test file runs, once, in one of the CI steps, one file at a
time, and no step can be skipped unnoticed; a failed test becomes one annotation that names
it, only in GitHub Actions; and scripts/ci/check_github_ci.py answers green only for a green
CI run of exactly the commit asked about (no network: GitHub's answers are made up here).
"""
from __future__ import annotations

import http.client
import importlib.util
import json
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
REPORTER = REPO / "scripts" / "ci" / "gha_test_annotations.mjs"
NODE = shutil.which("node")


def _load_check():
    spec = importlib.util.spec_from_file_location(
        "check_github_ci", REPO / "scripts" / "ci" / "check_github_ci.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load_check()


# -- the browser tests CI runs --------------------------------------------------------

def _scripts() -> dict:
    return json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]


def _groups() -> list[str]:
    return re.findall(r"npm run (test:frontend:[\w-]+)", _scripts()["test:frontend"])


def test_every_browser_test_file_runs_in_exactly_one_group():
    ran = [name for group in _groups()
           for name in re.findall(r"tests/frontend/([\w.-]+\.test\.mjs)", _scripts()[group])]
    on_disk = sorted(p.name for p in (REPO / "tests" / "frontend").glob("*.test.mjs"))
    assert sorted(ran) == on_disk


def test_each_group_runs_one_file_at_a_time_and_names_its_failures():
    for group in _groups():
        command = _scripts()[group]
        assert command.startswith("node --test "), group
        assert "--test-concurrency=1 " in command, group
        # both reporters: the readable one, and the one that writes annotations
        assert "--test-reporter=spec --test-reporter-destination=stdout " in command, group
        assert ("--test-reporter=./scripts/ci/gha_test_annotations.mjs "
                "--test-reporter-destination=stdout ") in command, group


def test_ci_runs_every_group_and_a_failure_hides_no_other_group():
    workflow = yaml.safe_load(
        (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    steps = workflow["jobs"]["browser"]["steps"]
    ran = [s["run"].removeprefix("npm run ") for s in steps
           if s.get("run", "").startswith("npm run test:frontend")]
    assert ran == _groups()
    ids = {s["id"] for s in steps if "id" in s}
    testing = [s for s in steps if s.get("run", "").startswith("npm run test:frontend")]
    assert "if" not in testing[0]
    for step in testing[1:]:
        condition = step["if"]
        assert "!cancelled()" in condition, step["name"]
        # a condition on a step that does not exist is false: the group would be skipped
        # and the job would still pass
        for named in re.findall(r"steps\.([\w-]+)\.", condition):
            assert named in ids, step["name"]
        assert "continue-on-error" not in step


def test_a_hung_group_fails_its_step_before_the_job_is_cancelled():
    # a cancelled job gives no verdict; a step over its own limit is a failure
    job = yaml.safe_load(
        (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))["jobs"]["browser"]
    limits = [s["timeout-minutes"] for s in job["steps"]
              if s.get("run", "").startswith("npm run test:frontend")]
    assert len(limits) == len(_groups())
    assert job["timeout-minutes"] >= sum(limits) + 10     # and room to set up


def test_no_step_ends_before_its_longest_test_could_fail_by_itself():
    # a step killed first writes no annotation: the run would name no test
    job = yaml.safe_load(
        (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))["jobs"]["browser"]
    steps = {s["run"].removeprefix("npm run "): s["timeout-minutes"] for s in job["steps"]
             if s.get("run", "").startswith("npm run test:frontend")}
    folder = REPO / "tests" / "frontend"
    shared = re.search(r"SLOW = \{ timeout: ([\d_]+)",
                       (folder / "architecture_map_harness.mjs").read_text(encoding="utf-8"))[1]
    for group in _groups():
        longest = 0
        for name in re.findall(r"tests/frontend/([\w.-]+\.test\.mjs)", _scripts()[group]):
            text = (folder / name).read_text(encoding="utf-8")
            found = re.findall(r"\btimeout: ([\d_]+)", text) + [shared] * ("SLOW" in text)
            longest = max([longest, *(int(value) for value in found)])
        assert steps[group] * 60_000 > longest, group


# -- the annotation reporter, through node's own test runner -------------------------

def _node_major() -> int:
    out = subprocess.run([NODE, "--version"], capture_output=True, text=True, check=True).stdout
    return int(out.strip().lstrip("v").split(".")[0])


needs_node = pytest.mark.skipif(NODE is None or _node_major() < 20,
                                reason="node 20 or later is not on PATH")

FIXTURE = """
import { test, describe, it } from 'node:test';
import assert from 'node:assert/strict';
test('passes quietly', () => {});
test('a sum: 100% sure, or not', () => { assert.equal(1 + 1, 3, 'first line\\nsecond line'); });
describe('a suite', () => {
  it('inner fails', () => { throw new Error('boom inside'); });
  it('inner passes', () => {});
});
test('too slow', { timeout: 100 }, () => new Promise((done) => setTimeout(done, 5000)));
test('a known gap', { todo: true }, () => { assert.fail('fails, but not the run'); });
"""


def _run_reporter(folder: Path, in_actions: bool) -> str:
    (folder / "fails.test.mjs").write_text(textwrap.dedent(FIXTURE), encoding="utf-8")
    (folder / "broken.test.mjs").write_text("import 'no-such-package-fix035';\n",
                                            encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
    env.pop("NODE_TEST_CONTEXT", None)           # set when pytest itself runs under node
    if in_actions:
        env["GITHUB_ACTIONS"] = "true"
    done = subprocess.run(
        [NODE, "--test", "--test-reporter=spec", "--test-reporter-destination=stdout",
         f"--test-reporter={REPORTER.as_uri()}", "--test-reporter-destination=stdout",
         "fails.test.mjs", "broken.test.mjs"],
        cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    # the failures still fail the run. (A failed assertion here must not print the probe's
    # own annotations into this job's log.)
    assert done.returncode == 1, (done.stdout + done.stderr).replace("::", ": :")
    return done.stdout


def _unescape(text: str) -> str:
    for code, char in (("%0D", "\r"), ("%0A", "\n"), ("%3A", ":"), ("%2C", ","), ("%25", "%")):
        text = text.replace(code, char)
    return text


def _annotations(output: str) -> dict:
    found = {}
    for line in output.splitlines():
        if line.startswith("::error "):
            head, message = line[len("::error "):].split("::", 1)
            props = dict(part.split("=", 1) for part in head.split(","))
            title = _unescape(props["title"])
            assert title not in found, f"two annotations for {title}"
            found[title] = (_unescape(props.get("file", "")), _unescape(message))
    return found


@needs_node
def test_each_failed_test_is_one_annotation_that_names_it(tmp_path):
    found = _annotations(_run_reporter(tmp_path, in_actions=True))
    # no passing test, no failing "todo" one, and not the suite as well as its failed test
    assert sorted(found) == ["a sum: 100% sure, or not", "broken.test.mjs", "inner fails",
                             "too slow"]
    file, message = found["a sum: 100% sure, or not"]
    assert file == "fails.test.mjs"
    assert "first line\nsecond line" in message
    assert "boom inside" in found["inner fails"][1]
    assert "timed out" in found["too slow"][1]
    # a file that will not load says why, not only "test failed"
    assert "no-such-package-fix035" in found["broken.test.mjs"][1]
    assert all(len(message) <= 1500 for _, message in found.values())


@needs_node
def test_outside_github_actions_there_are_no_annotations(tmp_path):
    output = _run_reporter(tmp_path, in_actions=False)
    assert "::error" not in output
    assert "passes quietly" in output            # the spec reporter still reports


# -- what GitHub says about a commit --------------------------------------------------

SHA = "a" * 40
SLUG = "owner/name"


def _run(run_id=1, status="completed", conclusion="success", sha=SHA, path=check.WORKFLOW,
         created="2026-11-28T00:00:00Z", event="push", branch="main"):
    return {"id": run_id, "status": status, "conclusion": conclusion, "head_sha": sha,
            "path": path, "created_at": created, "event": event, "head_branch": branch}


def _github(runs, jobs=(), annotations=None, broken_annotations=False):
    asked = []

    def fetch(url):
        asked.append(url)
        if "/check-runs/" in url:
            if broken_annotations:
                raise check.CannotRead("rate limit")
            return (annotations or {}).get(int(url.split("/check-runs/")[1].split("/")[0]), [])
        if url.endswith("/jobs?per_page=100"):
            return {"jobs": list(jobs)}
        assert f"head_sha={SHA}" in url
        return {"workflow_runs": list(runs)}

    fetch.asked = asked
    return fetch


RED_JOBS = (
    {"id": 7, "name": "Python tests", "conclusion": "success", "steps": []},
    {"id": 8, "name": "Browser suite", "conclusion": "failure",
     "steps": [{"name": "screens", "conclusion": "success"},
               {"name": "the galaxy step", "conclusion": "failure"}]},
)
RED_NOTES = {8: [
    {"annotation_level": "failure", "title": "the search opens",
     "message": "testCodeFailure after 5 ms\n\x1b[31mTimeout 30000ms exceeded\x1b[0m\x07"},
    {"annotation_level": "warning", "title": "", "message": "an old runtime warning"},
    {"annotation_level": "notice", "title": "CI font", "message": "DejaVuSans.ttf: Book"},
]}


def test_a_green_run_of_the_commit_is_green():
    code, lines = check.verdict(SLUG, SHA, _github([_run()]))
    assert code == check.GREEN and "GREEN" in lines[0]


def test_a_red_run_names_the_job_the_step_and_the_failed_test():
    fetch = _github([_run(conclusion="failure")], RED_JOBS, RED_NOTES)
    code, lines = check.verdict(SLUG, SHA, fetch)
    text = "\n".join(lines)
    assert code == check.RED
    for expected in ("RED", "Browser suite", "the galaxy step", "the search opens",
                     "Timeout 30000ms exceeded", "CI font: DejaVuSans.ttf"):
        assert expected in text, expected
    assert "Python tests" not in text and "old runtime warning" not in text
    assert "\x1b" not in text and "\x07" not in text          # what GitHub sends is data
    assert not any("/check-runs/7/" in url for url in fetch.asked)


def test_a_red_run_stays_red_when_its_annotations_cannot_be_read():
    fetch = _github([_run(conclusion="failure")], RED_JOBS, broken_annotations=True)
    code, lines = check.verdict(SLUG, SHA, fetch)
    assert code == check.RED and any("could not read" in line for line in lines)


@pytest.mark.parametrize("runs", [
    [],
    [_run(status="in_progress", conclusion=None)],
    [_run(status="queued", conclusion=None)],
    [_run(conclusion="cancelled")],
    [_run(conclusion="skipped")],
    # a green run of another commit or another workflow says nothing about this one, nor
    # does a pull request's run or a run on another branch
    [_run(sha="b" * 40)],
    [_run(path=".github/workflows/other.yml")],
    [_run(event="pull_request")],
    [_run(branch="story/X")],
])
def test_no_green_without_a_finished_green_ci_run_of_this_commit(runs):
    code, _ = check.verdict(SLUG, SHA, _github(runs))
    assert code == check.NO_VERDICT


def test_a_later_pull_request_run_does_not_hide_the_red_push_to_main():
    runs = [_run(1, conclusion="failure"),
            _run(2, event="pull_request", branch="x", created="2026-11-28T09:00:00Z")]
    assert check.verdict(SLUG, SHA, _github(runs))[0] == check.RED


def test_a_run_started_by_hand_on_main_counts():
    assert check.verdict(SLUG, SHA, _github([_run(event="workflow_dispatch")]))[0] == check.GREEN


@pytest.mark.parametrize("newest,expected", [("success", check.GREEN), ("failure", check.RED)])
def test_the_newest_run_of_the_commit_decides(newest, expected):
    older = "failure" if newest == "success" else "success"
    runs = [_run(2, conclusion=newest, created="2026-11-28T02:00:00Z"),
            _run(1, conclusion=older, created="2026-11-28T01:00:00Z")]
    for order in (runs, runs[::-1]):
        assert check.verdict(SLUG, SHA, _github(order))[0] == expected


@pytest.mark.parametrize("remote", [
    "git@github.com:owner/name.git",
    "ssh://git@github.com/owner/name.git",
    "https://github.com/owner/name",
    "https://github.com/owner/name.git",
    "https://someone:s3cr3t-token@github.com/owner/name.git",
])
def test_the_repository_is_read_from_the_remote_without_its_credential(remote):
    assert check.slug_of(remote) == SLUG


@pytest.mark.parametrize("remote", [
    "git@gitlab.com:owner/name.git", "https://notgithub.com/owner/name.git", "/tmp/a/clone"])
def test_a_remote_that_is_not_github_cannot_be_read(remote):
    with pytest.raises(check.CannotRead):
        check.slug_of(remote)


def _git(sha=SHA, remote="git@github.com:owner/name.git"):
    def run_git(*arguments):
        return sha if arguments[0] == "rev-parse" else remote
    return run_git


def test_the_exit_code_says_the_verdict_and_cannot_read_is_not_green(capsys):
    assert check.main([], fetch=_github([_run()]), run_git=_git()) == check.GREEN
    assert check.main([], fetch=_github([_run(conclusion="failure")]),
                      run_git=_git()) == check.RED

    def offline(url):
        raise check.CannotRead("no network")

    def odd(url):
        return {"message": "API rate limit exceeded"}

    def no_such_commit(*arguments):
        raise check.CannotRead("git rev-parse failed")

    def crashes(url):
        raise RuntimeError("something nobody foresaw")    # Python alone would exit 1: red

    for fetch, run_git in ((offline, _git()), (odd, _git()), (crashes, _git()),
                           (_github([_run()]), no_such_commit)):
        capsys.readouterr()
        assert check.main([], fetch=fetch, run_git=run_git) == check.CANNOT_READ
        assert "could not be read" in capsys.readouterr().out


@pytest.mark.parametrize("failure", [
    http.client.IncompleteRead(b""), http.client.BadStatusLine("junk"), OSError("refused")])
def test_a_broken_reply_cannot_be_read(monkeypatch, failure):
    def urlopen(request, timeout):
        assert not any(name.lower() == "authorization" for name in request.headers)
        raise failure

    monkeypatch.setattr(check.urllib.request, "urlopen", urlopen)
    with pytest.raises(check.CannotRead):
        check.fetch_json(f"{check.API}/{SLUG}/actions/runs")
