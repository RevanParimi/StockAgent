"""Is it a job-free window to push main? The one copy of the rule (HARNESS-34).

Every push to main redeploys the app, and the new version takes over 11 to 15 minutes later: a job
that runs at that moment is cut and not repeated. The owner's rule (24 Dec 2026): **at the push, no job
of the app runs and none is due in the next 40 minutes.** The windows are worked out from the app's own
job timetable (services/scheduler/python/scheduler.py with config.yaml), so a moved job moves them.
On top of the timetable:

* each job is taken as busy for BUSY_MINUTES from its due time (measured runs, rounded up);
* the time before the 16:30 review is held closed, so a bad deploy can be put right before it trades;
* on the 1st, closed until the monthly jobs are over;
* an open stretch under an hour is not a window (a push and its suite would not fit).

    python scripts/ci/push_window.py                          # now, by the timetable
    python scripts/ci/push_window.py --at "2026-12-09 00:10"  # a time in IST
    python scripts/ci/push_window.py --for 45                 # open now and for the next 45 minutes
    python scripts/ci/push_window.py --live                   # also ask the running app (railway ssh)

It prints one line, open and until when, or closed, why, and when it next opens, and exits 0 when
open, 1 when closed, 2 for arguments it cannot read. The clock is read as UTC and turned into IST
here, so a box whose `date` prints UTC under an IST label cannot mislead it. Anything that cannot be
read, the timetable or the app's answer, means closed. The autopilot runs this file as its check
(`[push] check` in harness.toml). --live asks the deployed app what runs now, what was started by hand
and what is due in 40 minutes by its own timetable and settings: the commit that is about to go out may
have moved or dropped a job the running app still has.
"""
from __future__ import annotations

import argparse
import base64
import functools
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
import time as clock
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IST = timezone(timedelta(hours=5, minutes=30))     # India keeps no summer time
QUIET = timedelta(minutes=40)                      # no job due this soon after the push
REVIEW = "rl_daily_review"
REVIEW_HELD = timedelta(minutes=90)                # closed this long before the review
MONTHLY = ("scorecard_monthly", "rl_monthly_forecast")     # their day is closed until they are over
MIN_OPEN = timedelta(minutes=60)
LOOK_AHEAD = timedelta(days=8)                     # the longest closed stretch is under 2 days
# Minutes a job is taken to run from its due time: the longest run recorded 29 Nov to 23 Dec 2026, with
# room to spare. A job not named here gets DEFAULT_BUSY, so a new one is held clear of.
BUSY_MINUTES = {
    "rl_daily_review": 110,          # measured 99
    "rl_monthly_forecast": 185,      # measured 60; the 1st stays closed to 12:05
    "discovery_weekly": 150,         # measured 91 to 113; PR-025's repeats add 20 (back to 130 after), PR-024 10
    "ipo_deep_dive": 70,             # measured 3, but several issues can close on one day
    "audit_nightly": 25,
    "company_events_am": 15,         # measured 9
    "company_events_pm": 15,
    "ledger_cleanup_weekly": 10,
    "guest_book_daily": 10,
    "watch_report": 10,
    "scorecard_monthly": 5,
    "rl_calendar_update": 5,
    "macro_market_news": 5,
    "macro_daily_news": 5,
    "morning_brief": 5,
    "preopen_shock_check": 5,
    "bhavcopy_daily_sync": 5,
    "weekly_review": 5,
    "event_ingest_weekly": 5,
    "research_loop_weekly": 5,
    "ipo_refresh_am": 5,
    "ipo_refresh_pm": 5,
    "data_backup_nightly": 5,
    "atlas_universe_recompute": 5,
    "atlas_cost_rollup": 5,
    "atlas_retention": 5,
    "ops_watchdog": 5,
    "provider_budget_read": 5,
}
DEFAULT_BUSY = 60
STALE_BEAT_S = 120                                 # core/ops/background_owner.py STALE_SECONDS
PROJECT = "carefree-renewal"
SSH_TIMEOUT_S = 60
LIVE_TRIES = 3                                     # one lost answer would cost a finished suite its push
RETRY_WAIT_S = 10

# Run in the app's container, from its folder. It reads two records, calls /health and builds the job
# timetable without starting it; it writes nothing.
PROBE = f"""
import glob, json, logging, os, socket, sys, urllib.request
from datetime import datetime, timedelta, timezone
out = {{"project": os.environ.get("RAILWAY_PROJECT_NAME"), "health": None, "beat_age_s": None, "jobs": [],
       "manual": []}}
now = datetime.now(timezone.utc)
def at(value):
    t = datetime.fromisoformat(value)
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
try:
    url = "http://127.0.0.1:%s/health" % (os.environ.get("PORT") or "8000")
    with urllib.request.urlopen(url, timeout=15) as answer:
        out["health"] = answer.status
except Exception as exc:
    out["health_error"] = type(exc).__name__
try:
    with open("data/ops/background_owner.json", encoding="utf-8") as f:
        record = json.load(f)
    out["jobs"] = sorted(record.get("jobs") or {{}})
    out["beat_age_s"] = (now - at(record["beat_at"])).total_seconds()
except Exception as exc:
    out["record_error"] = type(exc).__name__
def born(pid):
    try:
        with open("/proc/%d/stat" % pid) as f:
            return int(f.read().rsplit(")", 1)[1].split()[19])
    except Exception:
        return None
for name in glob.glob("data/ops/manual_runs/*.json"):
    try:
        with open(name, encoding="utf-8") as f:
            mark = json.load(f)
        if mark["host"] != socket.gethostname():
            continue
        os.kill(int(mark["pid"]), 0)
        was, is_now = mark.get("born"), born(int(mark["pid"]))
        if was is not None and is_now is not None and was != is_now:
            continue                               # its process died and another has the number
        out["manual"].append(str(mark["kind"]))
    except ProcessLookupError:
        continue
    except FileNotFoundError:
        continue                                   # it ended while we looked
    except Exception as exc:
        out["manual"].append("unreadable (%s)" % type(exc).__name__)
try:
    sys.path[:0] = ["src", "."]
    logging.disable(logging.CRITICAL)
    from services.scheduler.python.scheduler import AutomobileScheduler
    jobs = AutomobileScheduler()._scheduler.get_jobs()
    if {REVIEW!r} not in [job.id for job in jobs]:
        raise LookupError("no review job")
    now = datetime.now(timezone.utc)
    soon = now + timedelta(minutes={int(QUIET.total_seconds() // 60)})
    out["due"] = sorted(job.id for job in jobs if (job.trigger.get_next_fire_time(None, now) or soon) < soon)
except Exception as exc:
    out["timetable_error"] = type(exc).__name__
print("PUSH_JSON " + json.dumps(out))
"""


def in_ist(moment: datetime) -> datetime:
    """The moment in IST; a time without a zone is taken as IST already."""
    return moment.replace(tzinfo=IST) if moment.tzinfo is None else moment.astimezone(IST)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def busy_minutes(job_id: str) -> int:
    return BUSY_MINUTES.get(job_id, DEFAULT_BUSY)


def timetable() -> list[tuple[str, object]]:
    """Every job the app's scheduler registers, with its trigger. Built, never started."""
    for folder in (ROOT / "src", ROOT):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    before = logging.root.manager.disable
    logging.disable(logging.CRITICAL)              # the build narrates each job
    try:
        from services.scheduler.python.scheduler import AutomobileScheduler
        return [(job.id, job.trigger) for job in AutomobileScheduler()._scheduler.get_jobs()]
    finally:
        logging.disable(before)


def _fires(trigger, start: datetime, end: datetime) -> list[datetime]:
    out, at = [], trigger.get_next_fire_time(None, start)
    while at is not None and at < end:
        out.append(in_ist(at))
        at = trigger.get_next_fire_time(None, at + timedelta(seconds=1))
    return out


@functools.lru_cache(maxsize=32)
def _closed(day: date):
    """What closes `day` and the days around it: (spans, merged, error). A span is (from, to, kind,
    job, due); merged joins them and fills every open stretch under MIN_OPEN. `error` says why the
    timetable could not be read, and then nothing else is given."""
    try:
        jobs = timetable()
        if REVIEW not in {job_id for job_id, _ in jobs}:
            raise LookupError(f"no {REVIEW} job in it")
        start = datetime.combine(day, time(0), IST) - timedelta(days=2)
        end = start + timedelta(days=5)
        spans, monthly = [], {}
        for job_id, trigger in jobs:
            for due in _fires(trigger, start, end):
                over = due + timedelta(minutes=busy_minutes(job_id))
                spans.append((due - QUIET, over, "job", job_id, due))
                if job_id == REVIEW:
                    spans.append((due - REVIEW_HELD, due, "review", job_id, due))
                if job_id in MONTHLY:
                    monthly[due.date()] = max(over, monthly.get(due.date(), over))
        for on, over in monthly.items():
            spans.append((datetime.combine(on, time(0), IST), over, "monthly", "", over))
    except Exception as exc:
        return (), (), f"the job timetable cannot be read ({type(exc).__name__}: {str(exc)[:120]})"
    spans.sort(key=lambda s: (s[0], s[1]))
    merged: list[list[datetime]] = []
    for first, last, *_ in spans:
        if merged and first - merged[-1][1] < MIN_OPEN:
            merged[-1][1] = max(merged[-1][1], last)
        else:
            merged.append([first, last])
    return tuple(spans), tuple((a, b) for a, b in merged), None


def forget() -> None:
    """Drop what was read of the timetable (tests change it)."""
    _closed.cache_clear()


def closed_because(moment: datetime) -> str | None:
    """None when main may be pushed at this moment, else the reason it may not."""
    t = in_ist(moment)
    spans, merged, error = _closed(t.date())
    if error:
        return error
    if not any(first <= t < last for first, last in merged):
        return None
    inside = [s for s in spans if s[0] <= t < s[1]]
    if not inside:                                                   # a gap too short to be a window
        ahead = next((s for s in spans if s[0] > t and s[2] == "job"), None)
        return f"too short a gap before {ahead[3]} at {ahead[4]:%H:%M}" if ahead else "between jobs"
    order = {"monthly": 0, "review": 2, "job": 1}
    _, _, kind, job_id, due = min(inside, key=lambda s: (order[s[2]], s[4]))
    if kind == "monthly":
        return "the 1st of the month: closed until the monthly jobs are over"
    if kind == "review":
        return f"held clear before the {due:%H:%M} review, so a bad deploy can be put right"
    return f"{job_id} is due at {due:%H:%M}" if t < due else f"{job_id} started at {due:%H:%M} and may still run"


def is_open(moment: datetime) -> bool:
    return closed_because(moment) is None


def next_change(moment: datetime) -> datetime | None:
    """The first whole minute after this moment at which the window opens or closes."""
    t = in_ist(moment).replace(second=0, microsecond=0)
    now_open = is_open(moment)
    step = timedelta(minutes=1)
    end = t + LOOK_AHEAD
    t += step
    while t <= end:
        if is_open(t) != now_open:
            return t
        t += step
    return None


def describe(moment: datetime, for_minutes: int = 0) -> tuple[bool, str]:
    """(open, the one line to print). With `for_minutes`, open only if it stays open that long."""
    reason = closed_because(moment)
    change = next_change(moment)
    when = f"{change:%a %d %b %H:%M} IST" if change else "not within 8 days"
    if reason is None:
        if change is not None and change - in_ist(moment) <= timedelta(minutes=for_minutes):
            return False, f"push window: closes at {when}, under {for_minutes} minutes from now"
        return True, f"push window: open until {when}"
    return False, f"push window: closed, {reason}; opens {when}"


def _checkout() -> Path:
    """The repository's own folder, also from a worktree of it (the runner's clean copy): Railway's
    link is kept by folder."""
    try:
        done = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                              capture_output=True, text=True, timeout=30)
        if done.returncode == 0 and done.stdout.strip():
            return Path(done.stdout.strip()).parent
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ROOT


def ask_app() -> dict:
    """What the running app says of itself, or {"error": why} when there is no clean answer."""
    railway = os.environ.get("PUSH_RAILWAY") or shutil.which("railway") \
        or str(Path.home() / ".local" / "bin" / "railway")
    code = base64.b64encode(PROBE.encode()).decode()
    command = [railway, "ssh", f"echo {code} | base64 -d | (cd /app && python -B -)"]
    try:
        # No stdin, and a session of its own: a command that reads the runner's terminal is stopped by the
        # kernel under `timeout`, and a kill of the wrapper alone leaves the ssh under it running.
        with subprocess.Popen(command, cwd=_checkout(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, start_new_session=True) as child:
            try:
                out, _ = child.communicate(timeout=SSH_TIMEOUT_S)
            except subprocess.TimeoutExpired:
                if hasattr(os, "killpg"):
                    os.killpg(child.pid, signal.SIGKILL)
                else:
                    child.kill()
                raise
        for line in out.splitlines():
            if line.startswith("PUSH_JSON "):
                return json.loads(line[len("PUSH_JSON "):])
        return {"error": f"railway ssh gave no answer (exit {child.returncode})"}
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return {"error": type(exc).__name__}


def ask_app_again_if_lost() -> dict:
    """ask_app, asked again when no answer came at all. An answer is taken as it is."""
    report = ask_app()
    for _ in range(LIVE_TRIES - 1):
        if not report.get("error"):
            break
        clock.sleep(RETRY_WAIT_S)
        report = ask_app()
    return report


def busy_reason(report: dict) -> str | None:
    """None when the app's answer says nothing runs, else why the push holds."""
    if report.get("error") or report.get("health") != 200:
        return f"the app does not answer ({report.get('error') or report.get('health_error') or 'health ' + str(report.get('health'))})"
    if report.get("project") not in (None, PROJECT):
        return "railway answers for another project"
    age = report.get("beat_age_s")
    if age is None or age > STALE_BEAT_S:
        return "the app's job worker gives no sign of life"
    if report.get("jobs"):
        return f"a job runs now: {', '.join(report['jobs'])}"
    if report.get("manual"):
        return f"a run started by hand is going: {', '.join(report['manual'])}"
    if report.get("timetable_error") or not isinstance(report.get("due"), list):
        return f"the app's own job timetable cannot be read ({report.get('timetable_error') or 'no answer'})"
    if report["due"]:
        return f"the running app has a job due in 40 minutes: {', '.join(report['due'])}"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--at", help='a time in IST, "YYYY-MM-DD HH:MM" (default: now)')
    parser.add_argument("--for", dest="for_minutes", type=int, default=0, metavar="MIN",
                        help="open only if it stays open this many minutes")
    parser.add_argument("--live", action="store_true", help="also ask the running app what runs now")
    args = parser.parse_args(argv)
    if args.at and args.live:
        print("push window: --live asks about now; it cannot be joined with --at")
        return 2
    if args.at:
        try:
            moment = datetime.strptime(args.at, "%Y-%m-%d %H:%M").replace(tzinfo=IST)
        except ValueError:
            print(f'push window: cannot read --at {args.at!r}; give "YYYY-MM-DD HH:MM" (IST)')
            return 2
    else:
        moment = _now()
    is_open_now, line = describe(moment, args.for_minutes)
    if is_open_now and args.live:
        running = busy_reason(ask_app_again_if_lost())
        if running:
            is_open_now, line = False, f"push window: closed, {running}"
    print(line)
    return 0 if is_open_now else 1


if __name__ == "__main__":
    sys.exit(main())
