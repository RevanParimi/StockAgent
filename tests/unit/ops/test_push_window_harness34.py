"""The push rule (HARNESS-34): scripts/ci/push_window.py.

The owner's rule of 24 Dec 2026: main is pushed only when no job of the app runs and none is due in the
next 40 minutes. What must hold: the windows it gives are the ones the owner approved (CLAUDE.md
section 3), worked out from the app's own job timetable, so a moved job moves its window; a job that
runs now, or a run started by hand, holds the push; and anything that cannot be read means closed.
"""
from __future__ import annotations

import importlib.util
import json
import os
import socket
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from apscheduler.triggers.cron import CronTrigger

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "ci" / "push_window.py"
_spec = importlib.util.spec_from_file_location("push_window", SCRIPT)
window = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(window)

IST = timezone(timedelta(hours=5, minutes=30))
UTC = timezone.utc


def _ist(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=IST)


def _open_stretches(day: str) -> list[str]:
    """The day's open stretches, minute by minute, as "HH:MM-HH:MM" (the end is the first closed minute)."""
    at, out, since = _ist(f"{day} 00:00"), [], None
    for m in range(24 * 60 + 1):
        t = at + timedelta(minutes=m)
        now_open = m < 24 * 60 and window.is_open(t)
        if now_open and since is None:
            since = t
        elif not now_open and since is not None:
            out.append(f"{since:%H:%M}-{'24:00' if m == 24 * 60 else f'{t:%H:%M}'}")
            since = None
    return out


# CLAUDE.md section 3 (owner, 24 Dec 2026), on one date of each kind; Saturday's afternoon
# opens later since PR-025 and PR-024 lengthened discovery_weekly.
WEEKDAY = ["00:10-05:45", "09:05-11:20", "12:05-14:20", "20:10-22:20"]
SATURDAY = ["00:10-05:45", "08:05-09:20", "15:00-17:05", "20:10-22:20"]
SUNDAY = ["00:10-05:45", "08:05-17:05", "20:10-22:20"]


@pytest.mark.parametrize("day, windows", [
    ("2026-12-08", WEEKDAY),                                                    # Tuesday
    ("2026-12-11", WEEKDAY),                                                    # Friday
    ("2026-12-12", SATURDAY),
    ("2026-12-13", SUNDAY),
    ("2026-12-14", ["00:10-02:50", "03:40-05:45", "09:05-11:20", "12:05-14:20", "20:10-22:20"]),  # Monday
    ("2027-01-01", ["12:05-14:20", "20:10-22:20"]),                             # the 1st, a Friday
    ("2027-05-01", ["15:00-17:05", "20:10-22:20"]),                             # the 1st, a Saturday
])
def test_the_windows_are_the_ones_the_owner_approved(day, windows):
    assert _open_stretches(day) == windows


def test_the_edges_are_exact_and_read_in_ist_whatever_zone_comes_in():
    assert not window.is_open(datetime(2026, 12, 7, 18, 39, 59, tzinfo=UTC))    # 00:09:59 IST, 8 Dec
    assert window.is_open(datetime(2026, 12, 7, 18, 40, tzinfo=UTC))            # 00:10 IST
    assert window.is_open(datetime(2026, 12, 8, 0, 10))                         # no zone: IST
    assert window.is_open(_ist("2026-12-08 05:44"))
    assert not window.is_open(_ist("2026-12-08 05:45"))                         # 40 min before 06:25


def test_no_open_minute_has_a_job_within_40_minutes_or_still_running():
    """Against the scheduler itself, over a week with a 1st in it: the rule, not the table above."""
    jobs = window.timetable()
    start, end = _ist("2026-12-28 00:00"), _ist("2027-01-04 00:00")
    fires = []
    for job_id, trigger in jobs:
        at = trigger.get_next_fire_time(None, start - timedelta(days=1))
        while at is not None and at < end + timedelta(days=1):
            fires.append((job_id, at))
            at = trigger.get_next_fire_time(None, at + timedelta(seconds=1))
    assert len(fires) > 100
    t, open_minutes = start, 0
    while t < end:
        if window.is_open(t):
            open_minutes += 1
            soon = [(j, f) for j, f in fires if t < f + timedelta(minutes=window.busy_minutes(j))
                    and f - t < timedelta(minutes=40)]
            assert not soon, (t, soon)
        t += timedelta(minutes=1)
    assert open_minutes > 30 * 60


@pytest.fixture
def moved(monkeypatch):
    """The app's timetable with changes: {job id: new trigger or None to drop it}."""
    real = window.timetable()

    def change(changes: dict, extra: list | None = None):
        jobs = [(j, changes.get(j, t)) for j, t in real if changes.get(j, t) is not None]
        monkeypatch.setattr(window, "timetable", lambda: jobs + (extra or []))
        window.forget()
    yield change
    window.forget()


def test_a_moved_job_moves_its_window(moved):
    moved({"ipo_refresh_pm": CronTrigger(hour=16, minute=45, timezone="Asia/Kolkata")})
    assert "15:00-16:05" in _open_stretches("2026-12-12")      # 40 min before 16:45
    assert "15:00-17:05" not in _open_stretches("2026-12-12")


def test_a_job_the_timetable_gains_closes_time_around_it(moved):
    moved({}, [("brand_new", CronTrigger(hour=13, minute=0, timezone="Asia/Kolkata"))])
    assert not window.is_open(_ist("2026-12-13 12:30"))        # a Sunday, open without it
    assert not window.is_open(_ist("2026-12-13 13:45"))        # its busy time is a careful default
    assert window.is_open(_ist("2026-12-13 14:30"))


def test_the_review_is_held_clear_so_a_bad_deploy_can_be_put_right(moved):
    moved({"macro_market_news": None})                          # without the 15:00 read
    assert not window.is_open(_ist("2026-12-08 15:10"))
    assert "review" in window.describe(_ist("2026-12-08 15:10"))[1]


def test_a_timetable_that_cannot_be_read_means_closed(monkeypatch):
    def broken():
        raise ImportError("no scheduler")
    monkeypatch.setattr(window, "timetable", broken)
    window.forget()
    try:
        is_open, line = window.describe(_ist("2026-12-08 00:30"))
        assert not is_open and "cannot be read" in line and "no scheduler" in line
    finally:
        window.forget()


@pytest.mark.parametrize("at, line", [
    ("2026-12-09 00:10", "push window: open until Wed 09 Dec 05:45 IST"),
    ("2026-12-09 05:45", "push window: closed, provider_budget_read is due at 06:25; opens Wed 09 Dec 09:05 IST"),
    ("2026-12-09 16:45", "push window: closed, rl_daily_review started at 16:30 and may still run; "
                         "opens Wed 09 Dec 20:10 IST"),
    ("2027-01-01 04:00", "push window: closed, the 1st of the month: closed until the monthly jobs are over; "
                         "opens Fri 01 Jan 12:05 IST"),
])
def test_the_line_says_why_and_when_it_next_changes(at, line, capsys):
    window.main(["--at", at])
    assert capsys.readouterr().out.strip() == line


def test_open_for_the_next_minutes_too(capsys):
    assert window.main(["--at", "2026-12-09 10:00", "--for", "45"]) == 0       # 10:45, before 11:20
    assert window.main(["--at", "2026-12-09 10:36", "--for", "45"]) == 1       # 11:21
    assert "11:20" in capsys.readouterr().out


def test_an_unreadable_time_is_refused_not_guessed(capsys):
    assert window.main(["--at", "9 Dec 00:10"]) == 2
    assert "cannot read" in capsys.readouterr().out


# --- the app's own word, just before the push ---------------------------------------------------------

def _report(**changes) -> dict:
    return {"health": 200, "project": "carefree-renewal", "beat_age_s": 4.0, "jobs": [], "manual": [], "due": [],
            **changes}


@pytest.mark.parametrize("report, says", [
    (_report(), None),
    (_report(jobs=["rl_daily_review"]), "a job runs now: rl_daily_review"),
    (_report(manual=["review"]), "a run started by hand is going: review"),
    (_report(health=500), "does not answer"),
    (_report(beat_age_s=600.0), "no sign of life"),
    (_report(beat_age_s=None), "no sign of life"),
    (_report(project="responsible-motivation"), "another project"),
    ({"error": "TimeoutExpired"}, "does not answer"),
    ({}, "does not answer"),
    (_report(due=["macro_market_news"]), "due in 40 minutes: macro_market_news"),
    (_report(timetable_error="ImportError", due=None), "own job timetable cannot be read (ImportError)"),
    (_report(due=None), "own job timetable cannot be read"),
])
def test_what_the_app_says_holds_the_push(report, says):
    reason = window.busy_reason(report)
    assert reason is None if says is None else says in reason


@pytest.mark.parametrize("report, code, word", [
    (_report(), 0, "open until"),
    (_report(jobs=["morning_brief"]), 1, "a job runs now: morning_brief"),
])
def test_live_asks_the_app_only_when_the_timetable_is_open(report, code, word, monkeypatch, capsys):
    asked = []
    monkeypatch.setattr(window, "ask_app", lambda: asked.append(1) or report)
    monkeypatch.setattr(window, "_now", lambda: _ist("2026-12-09 00:30"))
    assert window.main(["--live"]) == code
    assert word in capsys.readouterr().out and asked == [1]
    monkeypatch.setattr(window, "_now", lambda: _ist("2026-12-09 07:00"))
    assert window.main(["--live"]) == 1
    assert asked == [1]                                                        # closed already: not asked


class _Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()

    def log_message(self, *args):
        pass


APP_SCHEDULER = '''
import json
from datetime import datetime, timedelta, timezone
from apscheduler.triggers.date import DateTrigger

class _Job:
    def __init__(self, name, minutes):
        self.id = name
        self.trigger = DateTrigger(datetime.now(timezone.utc) + timedelta(minutes=minutes), timezone=timezone.utc)

class _Built:
    def get_jobs(self):
        return [_Job(name, minutes) for name, minutes in json.load(open("jobs.json")).items()]

class AutomobileScheduler:
    def __init__(self):
        self._scheduler = _Built()
'''


def _app_jobs(folder: Path, **minutes_from_now):
    (folder / "jobs.json").write_text(json.dumps(minutes_from_now))


@pytest.fixture
def app_dir(tmp_path):
    """A stand-in for the app's container: its folder and a /health server."""
    server = HTTPServer(("127.0.0.1", 0), _Health)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    (tmp_path / "data" / "ops" / "manual_runs").mkdir(parents=True)
    package = tmp_path / "services" / "scheduler" / "python"
    package.mkdir(parents=True)
    for folder in (tmp_path / "services", tmp_path / "services" / "scheduler", package):
        (folder / "__init__.py").write_text("")
    (package / "scheduler.py").write_text(APP_SCHEDULER)
    _app_jobs(tmp_path, rl_daily_review=600)
    yield tmp_path, server.server_address[1]
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def _probe(folder: Path, port: int) -> dict:
    done = subprocess.run([sys.executable, "-I", "-c", window.PROBE], cwd=folder, capture_output=True, text=True,
                          timeout=60, env={**os.environ, "PORT": str(port), "RAILWAY_PROJECT_NAME": "carefree-renewal"})
    assert done.returncode == 0, done.stderr
    line = next(l for l in done.stdout.splitlines() if l.startswith("PUSH_JSON "))
    return json.loads(line[len("PUSH_JSON "):])


def test_the_probe_reads_the_apps_record_and_hand_started_runs(app_dir):
    folder, port = app_dir
    ops = folder / "data" / "ops"
    now = datetime.now(UTC)
    (ops / "background_owner.json").write_text(json.dumps(
        {"beat_at": now.isoformat(), "jobs": {"weekly_review": now.isoformat()}}))
    host = socket.gethostname()
    born = int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]) if os.path.exists("/proc") else None
    long_ago = (now - timedelta(hours=30)).isoformat()
    marks = {"alive": {"kind": "review", "host": host, "pid": os.getpid(), "born": born},
             "long": {"kind": "backfill", "host": host, "pid": os.getpid(), "born": born, "started_at": long_ago},
             "other_box": {"kind": "forecast", "host": "gone", "pid": os.getpid(), "born": born},
             "dead": {"kind": "advisor", "host": host, "pid": 2 ** 22 + 7},
             "reused": {"kind": "discovery", "host": host, "pid": os.getpid(), "born": 1 if born != 1 else 2}}
    if born is None:
        del marks["reused"]
    for name, mark in marks.items():
        (ops / "manual_runs" / f"{name}.json").write_text(json.dumps({"started_at": now.isoformat(), **mark}))
    got = _probe(folder, port)
    assert got["health"] == 200 and got["jobs"] == ["weekly_review"] and sorted(got["manual"]) == ["backfill", "review"]
    assert got["project"] == "carefree-renewal" and got["beat_age_s"] < 60 and got["due"] == []
    assert window.busy_reason(got) == "a job runs now: weekly_review"


def test_the_probe_asks_the_running_app_what_is_due_in_40_minutes(app_dir):
    folder, port = app_dir                  # the commit about to go out may have dropped this job
    _app_jobs(folder, rl_daily_review=600, macro_market_news=39, audit_nightly=41)
    assert _probe(folder, port)["due"] == ["macro_market_news"]


def test_an_app_whose_timetable_cannot_be_read_holds_the_push(app_dir):
    folder, port = app_dir
    _app_jobs(folder, audit_nightly=600)    # no review job in it: something is wrong with what was read
    assert _probe(folder, port)["timetable_error"] == "LookupError"
    (folder / "services" / "scheduler" / "python" / "scheduler.py").unlink()
    got = _probe(folder, port)
    assert "due" not in got and got["timetable_error"] == "ModuleNotFoundError"


def test_the_probe_says_what_it_cannot_read(app_dir):
    folder, port = app_dir                                       # no record at all
    got = _probe(folder, port)
    assert got["beat_age_s"] is None and got["jobs"] == []
    assert "no sign of life" in window.busy_reason(got)
    assert "does not answer" in window.busy_reason(_probe(folder, 1))     # nothing listens there


def test_an_ssh_that_cannot_be_started_means_closed(monkeypatch, tmp_path):
    monkeypatch.setenv("PUSH_RAILWAY", str(tmp_path / "not-there"))
    assert "does not answer" in window.busy_reason(window.ask_app())


def _railway(folder: Path, body: str) -> Path:
    path = folder / "railway"
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)
    return path


# The runner's terminal is this process's stdin: whatever is on it must not reach the ssh.
ASK = """import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("push_window", sys.argv[1])
window = importlib.util.module_from_spec(spec)
spec.loader.exec_module(window)
window.SSH_TIMEOUT_S = float(sys.argv[2])
print(json.dumps(window.ask_app()))
"""


def _ask(folder: Path, railway: Path, timeout_s: float, typed: str = "") -> dict:
    done = subprocess.run([sys.executable, "-c", ASK, str(SCRIPT), str(timeout_s)], input=typed, capture_output=True,
                          text=True, timeout=60, env={**os.environ, "PUSH_RAILWAY": str(railway)})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_ssh_sends_the_probe_and_reads_nothing_from_the_runners_terminal(tmp_path):
    railway = _railway(tmp_path, f'''typed=$(cat | wc -c)
[ "$1" = ssh ] || exit 9
sent=$(echo "$2" | sed -n 's/^echo \\([^ ]*\\) .*/\\1/p' | base64 -d | grep -c PUSH_JSON)
echo "PUSH_JSON {{\\"typed\\": $typed, \\"probe_lines\\": $sent}}"
''')
    got = _ask(tmp_path, railway, 30, typed="yes\n")
    assert got["typed"] == 0 and got["probe_lines"] >= 1


def test_a_hung_ssh_is_ended_with_everything_under_it(tmp_path):
    railway = _railway(tmp_path, f"sleep 30 &\necho $! > {tmp_path}/under\nwait\n")
    assert _ask(tmp_path, railway, 1) == {"error": "TimeoutExpired"}
    under = int((tmp_path / "under").read_text())
    stat = Path(f"/proc/{under}/stat")
    for _ in range(50):                                     # gone, or a zombie nobody has reaped yet
        if not stat.exists() or stat.read_text().rsplit(")", 1)[1].split()[0] == "Z":
            return
        threading.Event().wait(0.1)
    pytest.fail("the process under railway was left running")


@pytest.mark.parametrize("answers, code, asked", [
    ([{"error": "TimeoutExpired"}, {"error": "OSError"}, _report()], 0, 3),
    ([{"error": "TimeoutExpired"}] * 4, 1, 3),
    ([_report(jobs=["morning_brief"]), _report()], 1, 1),           # an answer is not asked again
])
def test_a_lost_answer_is_asked_for_again(answers, code, asked, monkeypatch):
    left, calls = list(answers), []
    monkeypatch.setattr(window, "ask_app", lambda: calls.append(1) or left.pop(0))
    monkeypatch.setattr(window, "_now", lambda: _ist("2026-12-09 00:30"))
    monkeypatch.setattr(window.clock, "sleep", lambda s: None)
    assert window.main(["--live"]) == code and len(calls) == asked


def test_a_timetable_without_the_review_means_closed(monkeypatch):
    monkeypatch.setattr(window, "timetable", lambda: [])
    window.forget()
    try:
        is_open, line = window.describe(_ist("2026-12-08 00:30"))
        assert not is_open and "no rl_daily_review job" in line
    finally:
        window.forget()


def test_railways_link_is_looked_up_from_the_repositorys_own_folder(tmp_path, monkeypatch):
    repo, copy = tmp_path / "repo", tmp_path / "copy"
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C"]
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run([*git, str(repo), "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    subprocess.run([*git, str(repo), "worktree", "add", "-q", "--detach", str(copy)], check=True)
    monkeypatch.setattr(window, "ROOT", copy)
    assert window._checkout() == repo
