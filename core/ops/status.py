"""
core/ops/status.py
==================
SA-041: is production healthy? One verdict with its evidence, from what the app
already records: SA-036's job runs, SA-040's source counts and new kinds of
warning, SA-035's balance readings, the IPO capture ledger, the end-of-day
files, the briefs and the watchdog's state.

Served by GET /ops/status (services/api/routes/ops_api.py), read by
scripts/ops/fetch_status.py, and asked by the 06:30 watchdog before it pings
the outside witness.

    RED    a critical job missed or failed in the last `red_hours`, a source
           with no success in `source_min_attempts` calls, a paid balance
           that ends within `runway_red_days`, or nobody running the
           scheduled jobs (or two at once).
    AMBER  anything stale, partial, late, under a warning limit, told by the
           watchdog and still open, or that could not be read.
    GREEN  none of these.

Three rules hold throughout:

- **Nothing is written.** telemetry.db is opened read-only on a connection of
  its own, files are only read, no folder is made and no network call is made.
  (While no part of the app has telemetry.db open, SQLite itself leaves its two
  helper files beside it, `-shm` and an empty `-wal`.)
- **Unreadable is never GREEN.** A section that fails says so, at AMBER.
- **Nothing private leaves.** Every value is a number, a time, a colour, or a
  name that fits a strict pattern. A job's note, a log message and its shape, an
  alert's text and its subjects are never put in the report, and the notes and
  messages are not even read.

Limits come from config.yaml: `ops.status`, and `watchdog.degradation` for those
the watchdog has too.
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from core.ops import background_owner, provider_budget, witness
from core.ops.watchdog import checks as base
from core.ops.watchdog import degradation

logger = logging.getLogger(__name__)

SCHEMA = 1
GREEN, AMBER, RED = "GREEN", "AMBER", "RED"

# A job's newest due time is looked for this far back, nearest first: cheap for
# a daily job, and far enough for a monthly one.
_LOOK_BACK_DAYS = (2, 8, 35)
_NAME = re.compile(r"[A-Za-z0-9_.\-]{1,64}")
_ERROR = re.compile(r"http_\d{3}|[a-z][a-z_]{1,24}"
                    r"|(?:[A-Z_]\w{0,50})?(?:Error|Exception|Timeout|Warning|Refused|Reset|Aborted)")
_SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9&\-]{0,19}")

Say = Callable[[str, str], None]       # (colour, the evidence in one line)


def _setting(key: str, fallback: Any) -> Any:
    from backend.shared.config.settings.loader import cfg
    return cfg(f"ops.status.{key}", fallback=fallback)


def enabled() -> bool:
    from backend.shared.config.settings.loader import cfg
    return bool(cfg("ops.status_enabled", fallback=True))


def _name(value: object, pattern: re.Pattern = _NAME) -> str:
    """The value when it looks like a name, else "other"."""
    return value if isinstance(value, str) and pattern.fullmatch(value) else "other"


def _ist(value: object) -> datetime | None:
    """An ISO time in IST; None when there is none. One without an offset is UTC."""
    return degradation._utc(str(value)).astimezone(base._IST) if value else None


def _iso(at: datetime | None) -> str | None:
    return at.isoformat(timespec="seconds") if at else None


def _clock(at: datetime) -> str:
    return base._ist_stamp(at.isoformat())


# ---------------------------------------------------------------------------
# Reading telemetry.db without being able to write it
# ---------------------------------------------------------------------------

def _query(sql: str, args: tuple = ()) -> list[dict]:
    """The rows as dicts. Raises when the database is missing or unreadable, so
    "could not look" never reads as "nothing there"."""
    from core.config import settings
    path = Path(settings.TELEMETRY_DB_PATH)
    if not path.is_file():
        raise FileNotFoundError("telemetry.db")
    with closing(sqlite3.connect(f"file:{quote(str(path.resolve()))}?mode=ro", uri=True,
                                 timeout=2.0)) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, args)]


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _triggers() -> dict[str, Any]:
    """What the scheduler registers, worked out once per process: the settings
    it depends on are read when the process starts."""
    from services.scheduler.python.scheduler import registered_triggers
    return registered_triggers()


def _last_due(trigger: Any, now: datetime) -> datetime | None:
    from services.scheduler.python.job_runs import latest_fire_time
    for days in _LOOK_BACK_DAYS:
        due = latest_fire_time(trigger, now, timedelta(days=days))
        if due is not None:
            return due.astimezone(base._IST)
    return None


def _counts(raw: object) -> dict | None:
    try:
        value = json.loads(str(raw)) if raw else None
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _word(run: dict) -> str:
    """The witness's short word for a run: "ok", "partial:ladders 0/5",
    "failed:AttributeError"; never the run's note."""
    return witness.status_word({**run, "expected": _counts(run["expected"]),
                                "produced": _counts(run["produced"])})[1]


def _judge_runs(runs: list[dict]) -> tuple[str, dict]:
    """(state, the run that decides it) from the runs since the job was due,
    newest first. A good run settles a bad one before it; a bad run after a good
    one (a rerun by hand) is still said; a gated run settles nothing a real run
    left open."""
    real = [r for r in runs if r["status"] != "skipped_by_gate"]
    if not real:
        return "skipped", runs[0]
    newest = real[0]
    if newest["status"] == "ok":
        return "ok", newest
    if any(r["status"] == "ok" for r in real):
        return "rerun_bad", newest
    return ("partial" if newest["status"] == "partial" else "failed"), newest


def _jobs(now: datetime, say: Say, running: str | None = None) -> list[dict]:
    from core.config import settings
    from services.scheduler.python.job_runs import JOB_IDS

    critical = set(settings.WITNESS_CHECKS)
    if not critical:
        say(AMBER, "jobs: no critical job is named (ops.witness.checks), so none is judged RED")
    unknown = sorted(critical - set(JOB_IDS))
    if unknown:
        say(AMBER, f"jobs: not a job: {', '.join(_name(j) for j in unknown)} (ops.witness.checks)")
    triggers = _triggers()
    if not _query("SELECT 1 FROM job_runs LIMIT 1"):
        raise LookupError("no run of any job is on record")

    grace = timedelta(hours=degradation._number("job_grace_hours", 3))
    early = timedelta(minutes=degradation._number("run_early_minutes", 5))
    red_for = timedelta(hours=float(_setting("red_hours", 24)))
    other_for = timedelta(days=float(_setting("other_job_amber_days", 7)))

    out = []
    for job_id in JOB_IDS:
        is_critical = job_id in critical
        row: dict[str, Any] = {"id": job_id, "critical": is_critical, "state": "off",
                               "due": None, "started": None, "result": None}
        out.append(row)
        trigger = triggers.get(job_id)
        if trigger is None:
            if is_critical and job_id not in unknown:
                say(AMBER, f"job {job_id}: not scheduled, though ops.witness.checks names it")
            continue
        runs = _query("SELECT status, started_at, expected, produced, error_type FROM job_runs "
                      "WHERE job_id = ? ORDER BY id DESC LIMIT 30", (job_id,))
        due = _last_due(trigger, now)
        if runs:
            row.update(started=_iso(_ist(runs[0]["started_at"])), result=_word(runs[0]))
        if due is None:
            row["state"] = "not_due"
            continue
        row["due"] = _iso(due)
        since = [r for r in runs if _ist(r["started_at"]) >= due - early]
        age = now - due
        if not since and job_id == running:
            row["state"] = "running"        # it is the one asking; its row comes when it ends
        elif not since:
            row["state"] = "missed" if age >= grace else "waiting"
        else:
            row["state"], run = _judge_runs(since)
            row.update(started=_iso(_ist(run["started_at"])), result=_word(run))
        state = row["state"]
        if state in ("ok", "skipped", "running"):
            continue
        if state == "waiting":
            if is_critical:
                say(AMBER, f"job {job_id}: no result yet for {_clock(due)}; it may still be running")
            continue
        told = {"missed": f"was due {_clock(due)} and left no run",
                "rerun_bad": f"ran, then a later run ended {row['result']}",
                }.get(state, f"due {_clock(due)} ended {row['result']}")
        if is_critical and state in ("missed", "failed") and age < red_for:
            say(RED, f"job {job_id}: {told}")
        elif is_critical or age < other_for:
            say(AMBER, f"job {job_id}: {told}")
    return out


# ---------------------------------------------------------------------------
# Who runs the jobs
# ---------------------------------------------------------------------------

def _job_names(value: object) -> list[str]:
    """The jobs in a list or dict, by name; anything that is no job of ours is
    "other"."""
    from services.scheduler.python.job_runs import JOB_IDS
    return sorted(j if j in JOB_IDS else "other" for j in map(str, value)) \
        if isinstance(value, (list, dict)) else []


def _background(now: datetime, say: Say) -> dict:
    """The worker that runs the scheduled jobs, from the record it writes every
    half minute (SA-029, core/ops/background_owner.py). No record, or an old
    one, is a lost owner, except in a process that has just started."""
    record = background_owner.read_record() or {}
    state = background_owner.state_of(record, now, young=background_owner.booting())
    red_for = timedelta(hours=float(_setting("red_hours", 24)))
    losses = background_owner.recent_losses(record, now, red_for)
    second = background_owner.time_of(record.get("second_owner_at"))
    beat = background_owner.time_of(record.get("beat_at"))

    if state == background_owner.STALE:
        say(RED, "scheduled jobs: no sign of life from the worker that runs them since "
                 f"{_clock(beat) if beat else 'it started'}")
    elif state == background_owner.FAILED:
        say(RED, "scheduled jobs: the scheduler has stopped; no job starts")
    elif state != background_owner.RUNNING:
        say(AMBER, "scheduled jobs: " + ("switched off (SCHEDULER_ENABLED)"
                                         if state == background_owner.OFF else "starting"))
    if second and now - second <= red_for:
        say(RED, f"scheduled jobs: a second container ran beside this one, last seen {_clock(second)}; "
                 "jobs may have run twice")
    if losses:
        last = losses[0]
        what = ("the worker that ran them died" if last.get("kind") == background_owner.OWNER_DIED
                else "the scheduler stopped")
        cut = _job_names(last.get("jobs"))
        say(AMBER, f"scheduled jobs: {what} at {_clock(background_owner.time_of(last['at']))}"
                   + (f" during {', '.join(cut[:5])}" if cut else "")
                   + (f"; {len(losses)} such losses in {red_for.total_seconds() / 3600:.0f} h"
                      if len(losses) > 1 else ""))
    return {"state": state, "since": _iso(_ist(record.get("since") or None)),
            "last_sign": _iso(beat and beat.astimezone(base._IST)),
            "running": _job_names(record.get("jobs")),
            "losses": len(losses), "second_container": bool(second)}


# ---------------------------------------------------------------------------
# Outside sources and new kinds of warning
# ---------------------------------------------------------------------------

def _sources(now: datetime, say: Say) -> dict:
    from core.config import settings
    if not settings.SOURCE_HEALTH_ENABLED:
        return {"state": "off"}
    days = max(int(degradation._number("source_window_days", 2)), 1)
    dead = int(degradation._number("source_min_attempts", 5))
    ratio = degradation._number("source_min_success_ratio", 0.5)
    quiet = int(_setting("source_quiet_attempts", 2))
    today = now.date().isoformat()
    first_day = (now.date() - timedelta(days=days - 1)).isoformat()
    history = _query("SELECT day, source, ok, fail, last_ok_at, last_fail_at, last_error_type "
                     "FROM source_health_day WHERE day >= ? ORDER BY day DESC",
                     ((now.date() - timedelta(days=30)).isoformat(),))
    if not history:
        raise LookupError("no source was counted in 30 days")

    out = []
    for source in settings.SOURCE_HEALTH_SOURCES:
        rows = [r for r in history if r["source"] == source]
        window = [r for r in rows if r["day"] >= first_day]
        of_today = [r for r in window if r["day"] == today]
        ok, calls = _tally(window)
        ok_today, calls_today = _tally(of_today)
        error = next((r["last_error_type"] for r in window if r["last_error_type"]), None)
        worked = max((r["last_ok_at"] for r in rows if r["last_ok_at"]), default=None)
        out.append({"source": source, "today_ok": ok_today, "today_calls": calls_today,
                    "window_ok": ok, "window_calls": calls, "last_ok": _iso(_ist(worked)),
                    "last_error": _name(error, _ERROR) if error else None})
        why = f"({_name(error, _ERROR)})" if error else ""
        spans = ((ok_today, calls_today, "today"), (ok, calls, f"in {days} days"))
        if bad := next((s for s in spans if s[1] >= dead and s[0] == 0), None):
            say(RED, f"source {source}: 0 of {bad[1]} calls worked {bad[2]} {why}".rstrip())
        elif bad := next((s for s in spans if s[1] >= dead and s[0] / s[1] < ratio), None):
            say(AMBER, f"source {source}: {bad[0]} of {bad[1]} calls worked {bad[2]} {why}".rstrip())
        elif calls >= quiet and ok == 0:
            say(AMBER, f"source {source}: 0 of {calls} calls worked in {days} days {why}".rstrip())
        elif any(r["last_error_type"] in ("credits", "http_402") for r in of_today):
            say(AMBER, f"source {source}: a call was refused today for lack of credit")
    return {"state": "read", "window_days": days, "sources": out}


def _tally(rows: list[dict]) -> tuple[int, int]:
    ok = sum(r["ok"] for r in rows)
    return ok, ok + sum(r["fail"] for r in rows)


def _new_warnings(now: datetime, say: Say) -> dict:
    """New kinds of warning: where, what type, when. They set no colour here;
    the watchdog's open alert about them does."""
    from core.config import settings
    from services.data.stores.source_health import _HISTORY_LOADED
    if not settings.SOURCE_HEALTH_ENABLED:
        return {"state": "off"}
    hours = degradation._number("new_warning_hours", 48)
    since = (now - timedelta(hours=hours)).astimezone(timezone.utc).isoformat()
    # source_health.new_signatures loads the past first, which is a write; until
    # that has happened nothing can be called new, and that is not "none".
    if not _query("SELECT 1 FROM error_signatures WHERE logger = ? AND sig = ?",
                  _HISTORY_LOADED):
        say(AMBER, "new warnings: not known until the watchdog has loaded the past ones")
        return {"state": "unknown"}
    rows = _query("SELECT logger, error_type, first_seen, count FROM error_signatures "
                  "WHERE seeded = 0 AND first_seen >= ? ORDER BY first_seen DESC", (since,))
    listed = rows[:int(degradation._number("new_warning_listed", 8))]
    return {"state": "read", "hours": hours, "kinds": len(rows), "newest": [
        {"logger": _name(r["logger"]), "count": r["count"],
         "error": _name(r["error_type"], _ERROR) if r["error_type"] else None,
         "first_seen": _iso(_ist(r["first_seen"]))} for r in listed]}


# ---------------------------------------------------------------------------
# Freshness
# ---------------------------------------------------------------------------

def _expected_day(job_id: str, now: datetime) -> date | None:
    """The newest trading day whose `job_id` run should have finished by now."""
    from core.intelligence.rl.nse_calendar import is_trading_day
    trigger = _triggers().get(job_id)
    if trigger is None:
        return None
    at = _last_due(trigger, now - timedelta(hours=degradation._number("job_grace_hours", 3)))
    while at is not None and not is_trading_day(at.date()):
        at = _last_due(trigger, at - timedelta(seconds=1))
    return at.date() if at else None


def _newest_day(names: list[str]) -> date | None:
    days = [n for n in names if re.fullmatch(r"\d{4}-\d{2}-\d{2}", n)]
    return date.fromisoformat(max(days)) if days else None


def _dated(what: str, newest: date | None, expected: date | None, say: Say) -> dict:
    late = expected is not None and (newest is None or newest < expected)
    if late:
        say(AMBER, f"{what}: newest is {newest or 'none'}, {expected} was due")
    return {"newest": newest.isoformat() if newest else None,
            "due": expected.isoformat() if expected else None, "late": late}


def _ipo_captures(now: datetime, say: Say) -> dict:
    if not degradation.ipo_capture_on():
        return {"state": "off"}
    issues = degradation.open_issues(now)
    if issues is None:
        raise FileNotFoundError("ipo.json")
    out = []
    for issue in issues:
        symbol = _name(issue.symbol, _SYMBOL)
        out.append({"symbol": symbol, "captured": _iso(issue.current_to and issue.current_to.astimezone(base._IST)),
                    "has_book": issue.has_book, "stale": issue.stale})
        if issue.stale:
            say(AMBER, f"ipo {symbol}: open, and its demand figures stopped at "
                       f"{_clock(issue.current_to)}")
    return {"state": "read", "open": out}


def _backup(now: datetime, say: Say) -> dict:
    """What the last nightly restore drill found. Whether the backup ran is its
    job's row; this is here because the watchdog's entry that would tell of
    flagged data is a standing one (the off-site copy)."""
    status = json.loads((base._data_dir() / "backups" / "backup_status.json")
                        .read_text(encoding="utf-8"))
    drill = status.get("drill") or {}
    flagged = len(drill.get("warnings") or [])
    if flagged:
        say(AMBER, f"backup: its restore drill flagged {flagged} thing{'s'[:flagged != 1]}")
    return {"drill_ok": drill.get("ok") is True, "flagged": flagged,
            "offsite": (status.get("offsite") or {}).get("confirmed") is True}


def _freshness(now: datetime, say: Say) -> dict:
    from core.config import settings
    eod = [p.stem for p in Path(settings.DISCOVERY_BHAVCOPY_DIR).glob("*.parquet")]
    briefs = [p.stem for p in Path(settings.PORTFOLIO_DATA_DIR).glob("*/briefs/*.json")]
    return {
        "eod_prices": _dated("end-of-day prices", _newest_day(eod),
                             _expected_day("bhavcopy_daily_sync", now), say),
        "morning_brief": _dated("morning brief", _newest_day(briefs),
                                _expected_day("morning_brief", now), say),
        "ipo": _section("ipo", _ipo_captures, now, say),
        "backup": _section("backup", _backup, now, say),
    }


# ---------------------------------------------------------------------------
# Balances and search budgets
# ---------------------------------------------------------------------------

def _balance(provider: str, now: datetime, say: Say) -> dict:
    """What is left of one paid balance. One failed read changes nothing: the
    last good one still counts while it is young enough. No good one is
    "unknown", never 0."""
    rows = _query("SELECT provider, ts, status, remaining, limit_amount, unit, usage_total "
                  "FROM budget_readings WHERE provider = ? ORDER BY ts DESC, id DESC LIMIT 30",
                  (provider,))
    oldest_ok = now - timedelta(hours=degradation._number("balance_max_age_hours", 48))
    needed = max(int(degradation._number("balance_dark_reads", 2)), 1)
    good = next((r for r in rows if r["status"] == provider_budget.OK), None)
    if good and _ist(good["ts"]) < oldest_ok:
        good = None
    out = {"provider": provider, "state": "unknown", "remaining": None, "unit": None,
           "per_day": None, "days_left": None, "read_at": _iso(_ist(good["ts"])) if good else None}
    if not rows or _ist(rows[0]["ts"]) < oldest_ok:
        say(AMBER, f"balance {provider}: not read in the last "
                   f"{degradation._number('balance_max_age_hours', 48):.0f} h, so unknown")
    elif len(rows) >= needed and all(r["status"] != provider_budget.OK for r in rows[:needed]):
        say(AMBER, f"balance {provider}: the last {needed} reads failed, so unknown")
    if good is None or good["remaining"] is None:
        return out                     # a key with no limit has no "remaining" (B-197)

    s = provider_budget._setting
    if provider == provider_budget.PROVIDER:
        spend = provider_budget.spend_per_day(rows)
        warn = provider_budget.assess(
            good, spend, warn_below_usd=s("openrouter.warn_below_usd", 2.0),
            warn_below_days=s("openrouter.warn_below_days", 5))
    else:
        spend = provider_budget.serper_spend_per_day(rows)
        warn = provider_budget.assess_serper(
            good, spend, warn_below_credits=s("serper.warn_below_credits", 1000),
            warn_below_days=s("serper.warn_below_days", 7))
    days = provider_budget.runway_days(good["remaining"], spend)
    out.update(state="read", remaining=round(good["remaining"], 2),
               unit="USD" if provider == provider_budget.PROVIDER else "credits",
               per_day=None if spend is None else round(spend, 2),
               days_left=None if days is None else round(days, 1))
    left = f"balance {provider}: {out['remaining']:,} {out['unit']} left"
    if days is not None:
        left += f", {days:.1f} days"
    if good["remaining"] <= 0 or (days is not None
                                  and days < float(_setting("runway_red_days", 2))):
        say(RED, left)
    elif warn:
        say(AMBER, left)
    return out


def _search_budgets(now: datetime, say: Say) -> list[dict]:
    """This month's counted calls against each provider's monthly budget."""
    from backend.shared.config.settings.loader import cfg
    from services.data.stores import api_usage
    usage = json.loads(api_usage._USAGE_FILE.read_text(encoding="utf-8"))
    month = now.astimezone(timezone.utc).strftime("%Y-%m")       # the counter's month is UTC's
    out = []
    for provider, budget in (cfg("watchdog.degradation.monthly_budget", fallback={}) or {}).items():
        budget = float(budget or 0)
        if budget <= 0:
            continue
        # The file keeps last month's counts until this month's first call.
        calls = int((usage.get(provider) or {}).get("calls") or 0) if usage.get("month") == month else 0
        pct = calls / budget * 100
        out.append({"provider": provider, "month": month, "calls": calls,
                    "budget": int(budget), "pct": round(pct)})
        if pct >= degradation._number("budget_warn_pct", 80):
            say(AMBER, f"searches {provider}: {calls:,} of {budget:,.0f} this month ({pct:.0f}%)")
    return out


def _budgets(now: datetime, say: Say) -> dict:
    from backend.shared.config.settings.loader import cfg
    out: dict[str, Any] = {"balances": "off"}
    if cfg("provider_budget.enabled", fallback=True):
        providers = [provider_budget.PROVIDER]
        if cfg("provider_budget.serper.enabled", fallback=True):
            providers.append("serper")
        out["balances"] = [_balance(p, now, say) for p in providers]
    out["searches"] = _section("searches", _search_budgets, now, say)
    return out


# ---------------------------------------------------------------------------
# What the watchdog has told and is still open
# ---------------------------------------------------------------------------

def _alerts(now: datetime, say: Say) -> list[dict]:
    """The state file's entries that were told as a warning and have not closed,
    and the production watches that failed. Ids, levels and days only: the state
    also holds which stocks a warning named."""
    from core.ops.watchdog import runner
    state = json.loads(runner._STATE_PATH.read_text(encoding="utf-8"))
    standing = set(_setting("standing_alerts", []) or [])
    out = []
    for entry_id, entry in sorted(state["entries"].items()):
        if (entry.get("last_state") == "satisfied"
                or entry.get("last_level") not in ("warning", "critical")):
            continue                    # fine, or its window has not opened yet
        level = entry["last_level"]
        stands = entry_id in standing and level != "critical" \
            and entry.get("last_state") != "unknown"
        out.append({"id": _name(entry_id), "level": level, "standing": stands,
                    "told": _iso_day(entry.get("last_notified_date"))})
        if not stands:
            say(AMBER, f"alert {_name(entry_id)}: open ({level})")
    for watch_id, watch in sorted((state.get("watches") or {}).items()):
        if watch.get("last_state") == "failed":
            out.append({"id": _name(watch_id), "level": "critical", "standing": False,
                        "told": _iso_day(watch.get("last_notified_date"))})
            say(AMBER, f"alert {_name(watch_id)}: a production watch failed")
    return out


def _iso_day(value: object) -> str | None:
    try:
        return date.fromisoformat(str(value)).isoformat() if value else None
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------

def _section(name: str, build: Callable[[datetime, Say], Any], now: datetime, say: Say) -> Any:
    """One part of the report; "unreadable", at AMBER, when it fails."""
    try:
        return build(now, say)
    except Exception as exc:
        kind = type(exc).__name__
        logger.info("[ops_status] %s could not be read: %s", name, kind)
        say(AMBER, f"{name}: could not be read ({kind})")
        return "unreadable"


def build_status(now: datetime | None = None, *, running: str | None = None) -> dict:
    """The whole report, worked out now. Writes nothing. `running` is the job
    that asks, if one does: its own missing result is not a fault."""
    from services.data.stores.job_outcomes import deploy_identity
    now = (now or base._now_ist()).astimezone(base._IST)
    reasons: list[dict] = []

    def say(level: str, line: str) -> None:
        reasons.append({"level": level, "line": line})

    sections = {
        "jobs": _section("jobs", lambda at, tell: _jobs(at, tell, running), now, say),
        "background": _section("scheduled jobs", _background, now, say),
        "sources": _section("sources", _sources, now, say),
        "new_warnings": _section("new warnings", _new_warnings, now, say),
        "freshness": _section("freshness", _freshness, now, say),
        "budgets": _section("budgets", _budgets, now, say),
        "alerts": _section("alerts", _alerts, now, say),
        "watch_report": _section("watch report", lambda _now, _say: watch_report(), now, say),
    }
    reasons.sort(key=lambda r: r["level"] != RED)          # stable: RED first
    deploy_id, commit = deploy_identity()
    levels = {r["level"] for r in reasons}
    return {
        "schema": SCHEMA,
        "generated_at": _iso(now),
        "deploy": {"id": _name(deploy_id) if deploy_id else None,
                   "commit": _name(commit)[:12] if commit else None},
        "verdict": RED if RED in levels else AMBER if AMBER in levels else GREEN,
        "reasons": reasons,
        **sections,
    }


def watch_report(*, full: bool = False) -> dict | None:
    """PR-034's Sunday report: its date and counts, or with `full` every watch's
    row. None when none was written yet; raises when it cannot be read. A watch
    that could not be read carries an exception's text in its line, so that
    line is replaced."""
    from core.ops.watchdog import report
    try:
        data = json.loads(report._REPORT_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    out = {"generated_at": str(data["generated_at"])[:25],
           "counts": {_name(k): int(v) for k, v in data["counts"].items()}}
    if full:
        rows = [dict(r) for r in data["watches"]]
        for row in rows:
            if row["status"] == "unreadable":
                row["line"] = f"{row['id']}: could not be read"
        out.update(headline=data["headline"], watches=rows,
                   passed_earlier=data["passed_earlier"])
    return out


__all__ = ["AMBER", "GREEN", "RED", "SCHEMA", "build_status", "enabled", "watch_report"]
