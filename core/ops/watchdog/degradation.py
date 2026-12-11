"""Watchdog checks for silent degradation (SA-034).

On 23 Sep 2026 the watchdog said healthy while the IPO refresh had read none
of its bid ladders, two issues' captures were two days old and the search
counter was over its budget. These checks read what the app already records
(SA-036's job runs, SA-040's source counts, SA-035's balance readings, the
IPO capture ledger) and make no network call.

Each speaks the first morning it sees a fault, again when something new joins
it, and then weekly (`watchdog.degradation.repeat_days`). Some are also run as
soon as their job finishes (after_job.py). Every threshold is in config.yaml.

Registered by the import at the foot of checks.py.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from core.ops.watchdog import checks as base
from core.ops.watchdog.checks import CheckResult, check

# The delivery channels have checks of their own (FIX-057) while the outbox
# runs: one dead channel must not be told twice.
_DELIVERY_SOURCES = ("smtp", "resend", "webpush")
_DUE_LOOK_BACK = timedelta(days=14)


def _number(key: str, fallback: float) -> float:
    from backend.shared.config.settings.loader import cfg
    return float(cfg(f"watchdog.degradation.{key}", fallback=fallback))


def _fault(detail: str, evidence: dict, subjects: list[str] | None = None) -> CheckResult:
    return CheckResult("pending", detail, evidence,
                       repeat_days=int(_number("repeat_days", 7)), speak_when_new=True,
                       subjects=tuple(subjects or ()))


def _stamp(at: datetime) -> str:
    return base._ist_stamp(at.isoformat())


# ---------------------------------------------------------------------------
# A due job left no run
# ---------------------------------------------------------------------------

def _cron(**fields):
    from apscheduler.triggers.cron import CronTrigger
    return CronTrigger(timezone="Asia/Kolkata", **fields)


def _job_triggers() -> dict:
    """job id -> the trigger the scheduler gives it (a test holds the two
    together), or None while its switch keeps it unscheduled. The morning
    brief and the Sunday review have their own checks (FIX-057)."""
    from backend.shared.config.settings.loader import cfg
    from core.config import settings

    parts = settings.FEEDBACK_CRON.split()
    review = None
    if len(parts) == 5:
        review = _cron(minute=parts[0], hour=parts[1], day=parts[2], month=parts[3],
                       day_of_week=parts[4])
    ipo = bool(cfg("ipo.enabled", fallback=True))
    return {
        "rl_daily_review": review,
        "data_backup_nightly": _cron(hour=23, minute=30),
        "ipo_refresh_am": _cron(hour=settings.IPO_REFRESH_HOUR, minute=0) if ipo else None,
        "ipo_refresh_pm": _cron(hour=settings.IPO_REFRESH_HOUR_LIVE,
                                minute=settings.IPO_REFRESH_MINUTE_LIVE) if ipo else None,
        "ipo_deep_dive": _cron(hour=settings.IPO_DEEP_DIVE_HOUR,
                               minute=settings.IPO_DEEP_DIVE_MINUTE) if ipo else None,
    }


def _missed_since(job_id: str, trigger, now: datetime) -> datetime | None:
    """When the newest run that is overdue was due, if no run is recorded
    since then; None when the job is up to date."""
    from services.scheduler.python.job_runs import latest_fire_time
    grace = timedelta(hours=_number("job_grace_hours", 3))
    due = latest_fire_time(trigger, now - grace, _DUE_LOOK_BACK)
    if due is None:
        return None
    # A run may start a little before the cron second it is due.
    early = timedelta(minutes=_number("run_early_minutes", 5))
    ran = any(datetime.fromisoformat(r["started_at"]) >= due - early
              for r in base._job_history(job_id))
    return None if ran else due


def _jobs_ran(what: str, job_ids: tuple[str, ...]) -> CheckResult:
    triggers = _job_triggers()
    scheduled = [j for j in job_ids if triggers.get(j) is not None]
    if not scheduled:
        return CheckResult("satisfied", f"The {what} is not scheduled.")
    now = base._now_ist()
    missed = {j: due for j in scheduled
              if (due := _missed_since(j, triggers[j], now)) is not None}
    if not missed:
        return CheckResult("satisfied", f"Every {what} that was due has run.",
                           {"jobs": scheduled})
    told = "; ".join(f"{j} was due {_stamp(due)}" for j, due in missed.items())
    return _fault(f"The {what} did not run: {told}, and no run is recorded since.",
                  {"missed": {j: due.isoformat() for j, due in missed.items()}},
                  list(missed))


@check("daily_review_ran")
def daily_review_ran() -> CheckResult:
    return _jobs_ran("daily review", ("rl_daily_review",))


@check("backup_ran")
def backup_ran() -> CheckResult:
    """Also SA-007 review F1: one missed night is 31 h old at 06:30, inside
    `backup_recoverable`'s 36 h."""
    return _jobs_ran("nightly backup", ("data_backup_nightly",))


@check("ipo_refresh_ran")
def ipo_refresh_ran() -> CheckResult:
    return _jobs_ran("IPO refresh", ("ipo_refresh_am", "ipo_refresh_pm"))


@check("ipo_deep_dive_ran")
def ipo_deep_dive_ran() -> CheckResult:
    return _jobs_ran("IPO deep dive", ("ipo_deep_dive",))


# ---------------------------------------------------------------------------
# The IPO refresh ran but read too little
# ---------------------------------------------------------------------------

def _counts(raw: object) -> dict:
    """A job_runs row's counts column: JSON text, or nothing."""
    if not raw:
        return {}
    value = json.loads(str(raw))
    return value if isinstance(value, dict) else {}


def _ladders_are_read() -> bool:
    """False while a switch stops the refresh reading bid ladders: neither check
    below then has anything to judge."""
    from backend.shared.config.settings.loader import cfg
    from core.config import settings
    return (bool(cfg("ipo.enabled", fallback=True))
            and bool(getattr(settings, "IPO_BID_LADDER_ENABLED", True)))


@check("ipo_ladders_read")
def ipo_ladders_read() -> CheckResult:
    """The newest IPO refresh read the bid ladders it asked for: at least
    `ladder_min_ratio` of them. None asked for (no open issue) is quiet."""
    if not _ladders_are_read():
        return CheckResult("satisfied", "Bid ladder reading is switched off.")
    rows = [r for j in ("ipo_refresh_am", "ipo_refresh_pm")
            for r in base._job_history(j)[:1]]
    if not rows:
        return CheckResult("satisfied", "No IPO refresh is on record yet.")
    last = max(rows, key=lambda r: datetime.fromisoformat(r["started_at"]))
    when = base._ist_stamp(last["started_at"])
    evidence = {"job_id": last["job_id"], "started_at": last["started_at"],
                "status": last["status"]}
    if last["status"] == "failed":
        return _fault(f"The IPO refresh of {when} failed: no list and no bid ladder "
                      "was read.", evidence)
    asked = int(_counts(last.get("expected")).get("ladders") or 0)
    read = int(_counts(last.get("produced")).get("ladders") or 0)
    evidence.update(ladders_asked=asked, ladders_read=read)
    if asked and read / asked < _number("ladder_min_ratio", 0.5):
        return _fault(f"The IPO refresh of {when} read {read} of {asked} bid ladders. "
                      "Open issues' demand figures are not being captured.", evidence)
    return CheckResult(
        "satisfied", f"The IPO refresh of {when} read {read} of {asked} bid ladders."
        if asked else f"The IPO refresh of {when} had no bid ladder to read.", evidence)


# ---------------------------------------------------------------------------
# An open issue's capture has gone stale
# ---------------------------------------------------------------------------

def _refreshes_missed(after: datetime, now: datetime) -> int:
    """The scheduled refreshes on trading days after `after`, leaving out any
    of the last `refresh_settle_hours` that may still be running: one with no
    run recorded since its time."""
    from core.config import settings
    from core.intelligence.rl.nse_calendar import is_trading_day
    from services.data.stores.log_store import job_run_rows
    slots = ((settings.IPO_REFRESH_HOUR, 0),
             (settings.IPO_REFRESH_HOUR_LIVE, settings.IPO_REFRESH_MINUTE_LIVE))
    settled = now - timedelta(hours=_number("refresh_settle_hours", 1))
    # A run may start a little before the cron second it is due.
    early = timedelta(minutes=_number("run_early_minutes", 5))
    for job_id in ("ipo_refresh_am", "ipo_refresh_pm"):
        for run in job_run_rows(job_id, limit=1):
            settled = max(settled, datetime.fromisoformat(run["started_at"]) + early)
    settled = min(settled, now)                  # a slot still ahead is not missed
    day, missed = after.astimezone(base._IST).date(), 0
    while day <= now.date():
        if is_trading_day(day):
            for hour, minute in slots:
                at = datetime(day.year, day.month, day.day, hour, minute, tzinfo=base._IST)
                if after < at <= settled:
                    missed += 1
        day += timedelta(days=1)
    return missed


def _utc(stamp: str) -> datetime:
    at = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def _has_figures(snapshot) -> bool:
    """An answer with no total in it is stored like any other, but it is not a
    capture of the book (the same test SA-040 counts the read by)."""
    return any((book or {}).get("total") is not None
               for book in (snapshot.combined, snapshot.nse_only))


def _captured_as_of(row: dict, snapshot) -> datetime:
    """Up to when the newest snapshot is known to be the book. The ledger
    writes nothing for an unchanged ladder, so a later read that found the
    same figures counts. A read with other figures and no row does not: the
    capture is not landing."""
    at = _utc(snapshot.captured_at)
    ladder, read_at = row.get("bid_ladder"), row.get("ladder_read_at")
    unchanged = (isinstance(ladder, dict)
                 and (ladder.get("combined") or {}) == snapshot.combined
                 and (ladder.get("nse_only") or {}) == snapshot.nse_only
                 and row.get("cutoff_share") == snapshot.cutoff_share)
    return max(at, _utc(read_at)) if read_at and unchanged else at


@dataclass(frozen=True)
class OpenIssue:
    """An IPO whose book is open, and how current its capture is."""
    symbol: str
    current_to: datetime | None      # None: nothing captured yet
    has_book: bool                   # a book with figures in it was captured
    stale: bool


def ipo_capture_on() -> bool:
    from core.config import settings
    return bool(getattr(settings, "IPO_SIGNALS_ENABLED", True)) and _ladders_are_read()


def open_issues(now: datetime) -> list[OpenIssue] | None:
    """Every open issue's newest capture, or None when there is no IPO cache
    yet. Stale: `ipo_capture_missed_refreshes` or more scheduled refreshes have
    passed since a book with figures in it was last captured (or, if none ever
    had any, since the first answer). Writes nothing."""
    from core.ipo.calendar import issue_state
    from core.ipo.signals import IpoSignalStore

    path = base._data_dir() / "market_cache" / "ipo.json"
    if not path.exists():
        return None
    cache = json.loads(path.read_text(encoding="utf-8"))
    limit = int(_number("ipo_capture_missed_refreshes", 2))
    folder = base._data_dir() / "ipo"
    store = IpoSignalStore(base_dir=str(folder)) if folder.is_dir() else None
    issues: list[OpenIssue] = []
    seen: set[str] = set()
    for row in (cache.get("current") or []) + (cache.get("upcoming") or []):
        symbol = row.get("symbol") if isinstance(row, dict) else None
        if not symbol or symbol in seen or issue_state(row, now.date()) != "open":
            continue
        seen.add(symbol)
        snapshots = store.load_symbol(symbol) if store else []
        if not snapshots:
            issues.append(OpenIssue(symbol, None, has_book=False, stale=False))
            continue
        books = [s for s in snapshots if _has_figures(s)]
        current_to = (_captured_as_of(row, books[-1]) if books
                      else _utc(snapshots[0].captured_at))
        issues.append(OpenIssue(symbol, current_to, has_book=bool(books),
                                stale=_refreshes_missed(current_to, now) >= limit))
    return issues


@check("ipo_capture_current")
def ipo_capture_current() -> CheckResult:
    """No open issue's capture is stale (`open_issues`). An issue with no
    capture at all is `ipo_signals_accruing`'s to name."""
    if not ipo_capture_on():
        return CheckResult("satisfied", "IPO capture is switched off.")
    issues = open_issues(base._now_ist())
    if issues is None:
        return CheckResult("satisfied", "No IPO cache yet.")
    stale = {i.symbol: ("last captured " if i.has_book else "no bid figures since ")
             + _stamp(i.current_to) for i in issues if i.stale}
    if not stale:
        return CheckResult("satisfied", f"No capture is stale ({len(issues)} open issue(s)).",
                           {"open_issues": len(issues)})
    told = ", ".join(f"{s} ({why})" for s, why in stale.items())
    return _fault(f"Open issue(s) with a stale capture: {told}.",
                  {"open_issues": len(issues), "stale": stale}, list(stale))


# ---------------------------------------------------------------------------
# An outside source is failing
# ---------------------------------------------------------------------------

@check("sources_working")
def sources_working() -> CheckResult:
    """No source SA-040 counts has failed most of its calls: over today and the
    `source_window_days` - 1 days before, at least `source_min_attempts` calls
    of which fewer than `source_min_success_ratio` worked."""
    from core.config import settings
    from services.data.stores.source_health import source_health

    if not settings.SOURCE_HEALTH_ENABLED:
        return CheckResult("satisfied", "Source counting is switched off.")
    history = source_health(days=30)
    if not history:
        raise RuntimeError("no source count could be read for the last 30 days")
    days = int(_number("source_window_days", 2))
    first_day = (base._now_ist().date() - timedelta(days=days - 1)).isoformat()
    least = int(_number("source_min_attempts", 5))
    ratio = _number("source_min_success_ratio", 0.5)
    skip = _DELIVERY_SOURCES if base._outbox_in_use() else ()

    failing: dict[str, str] = {}
    counted = 0
    for source in settings.SOURCE_HEALTH_SOURCES:
        rows = [r for r in history if r["source"] == source and r["day"] >= first_day]
        ok = sum(r["ok"] for r in rows)
        calls = ok + sum(r["fail"] for r in rows)
        if calls:
            counted += 1
        if source in skip or calls < least or ok / calls >= ratio:
            continue
        worked = max((r["last_ok_at"] for r in history
                      if r["source"] == source and r["last_ok_at"]), default=None)
        broke = next((r["last_error_type"] for r in rows if r["last_error_type"]), "other")
        since = (f"last success {base._ist_stamp(worked)}" if worked
                 else "no success in 30 days")
        failing[source] = f"{source}: {ok} of {calls} calls worked ({broke}; {since})"
    if not failing:
        return CheckResult("satisfied", f"No source is failing ({counted} called in the "
                           f"last {days} days).")
    return _fault(f"In the last {days} days, " + "; ".join(failing.values()) + ".",
                  {"failing": list(failing)}, list(failing))


# ---------------------------------------------------------------------------
# Search budgets and balance readings
# ---------------------------------------------------------------------------

@check("api_budget_within")
def api_budget_within() -> CheckResult:
    """No provider's calls this month have reached `budget_warn_pct` of its
    monthly budget (`monthly_budget`; a provider with none, or 0, is not
    counted: Serper is a prepaid pack, whose balance SA-035 watches)."""
    from backend.shared.config.settings.loader import cfg
    from services.data.stores.api_usage import get_usage

    budgets = cfg("watchdog.degradation.monthly_budget", fallback={}) or {}
    warn_at = _number("budget_warn_pct", 80)
    usage = get_usage()
    over: dict[str, str] = {}
    counted = []
    for provider, budget in budgets.items():
        budget = float(budget or 0)
        if budget <= 0:
            continue
        calls = int((usage.get(provider) or {}).get("calls") or 0)
        pct = calls / budget * 100
        counted.append(f"{provider} {calls:,} of {budget:,.0f}")
        if pct >= warn_at:
            over[provider] = f"{provider}: {calls:,} calls of {budget:,.0f} ({pct:.0f}%)"
    if not over:
        return CheckResult("satisfied", f"{usage.get('month')}: "
                           + (", ".join(counted) or "no monthly budget is set") + ".")
    return _fault(f"In {usage.get('month')}, " + "; ".join(over.values()) + ".",
                  {"month": usage.get("month"), "over": list(over)}, list(over))


@check("balances_readable")
def balances_readable() -> CheckResult:
    """The paid balances can still be read (SA-035 warns when one is low; this
    is the case where it cannot tell). A provider whose newest
    `balance_dark_reads` readings all failed, or with no reading for
    `balance_max_age_hours`, is unknown, which is never "$0" and never fine."""
    from backend.shared.config.settings.loader import cfg
    from services.data.stores.log_store import budget_reading_rows

    if not cfg("provider_budget.enabled", fallback=True):
        return CheckResult("satisfied", "Balance reading is switched off.")
    providers = ["openrouter"]
    if cfg("provider_budget.serper.enabled", fallback=True):
        providers.append("serper")
    needed = int(_number("balance_dark_reads", 2))
    oldest_ok = base._now_ist() - timedelta(hours=_number("balance_max_age_hours", 48))
    unknown: dict[str, str] = {}
    for provider in providers:
        rows = budget_reading_rows(provider, limit=30)
        if not rows:
            unknown[provider] = f"{provider}: no reading is on record"
        elif datetime.fromisoformat(rows[0]["ts"]) < oldest_ok:
            unknown[provider] = (f"{provider}: not read since "
                                 f"{base._ist_stamp(rows[0]['ts'])}")
        elif len(rows) >= needed and all(r["status"] == "dark" for r in rows[:needed]):
            good = next((r["ts"] for r in rows if r["status"] == "ok"), None)
            unknown[provider] = (
                f"{provider}: the last {needed} reads failed "
                f"({rows[0]['error_type'] or 'no reason'}; last good read "
                f"{base._ist_stamp(good) if good else 'not in the last 30'})")
    if not unknown:
        return CheckResult("satisfied", f"Read: {', '.join(providers)}.")
    return _fault("Balance unknown (not zero). " + "; ".join(unknown.values()) + ".",
                  {"unknown": list(unknown)}, list(unknown))


# ---------------------------------------------------------------------------
# A kind of warning never seen before
# ---------------------------------------------------------------------------

@check("new_warning_kinds")
def new_warning_kinds() -> CheckResult:
    """No part of the app has logged a kind of warning for the first time in
    the last `new_warning_hours` (SA-040's signatures). The notice names the
    logger, the error type and when; never the message, whose masking has gaps
    (B-267). What is told once is a logger with an error type, however many
    ways its message is worded, and nothing is said when it ages out. The
    watchdog's own warnings are left out: a check that fails says so itself."""
    from core.config import settings
    from services.data.stores.source_health import new_signatures

    if not settings.SOURCE_HEALTH_ENABLED:
        return CheckResult("satisfied", "Warning counting is switched off.", quiet=True)
    hours = _number("new_warning_hours", 48)
    found = [r for r in new_signatures(base._now_ist() - timedelta(hours=hours), strict=True)
             if not f"{r['logger']}.".startswith("core.ops.watchdog.")]
    if not found:
        return CheckResult("satisfied",
                           f"No new kind of warning in the last {hours:.0f} h.", quiet=True)
    groups: dict[tuple[str, str], list[str]] = {}      # (logger, error): first-seen times
    for row in reversed(found):                        # newest first
        key = (row["logger"], row["error_type"] or "no error type")
        groups.setdefault(key, []).append(row["first_seen"])
    listed = list(groups.items())[:int(_number("new_warning_listed", 8))]
    told = "; ".join(
        f"{name} ({error}, first {base._ist_stamp(min(seen))}"
        + (f", {len(seen)} kinds)" if len(seen) > 1 else ")")
        for (name, error), seen in listed)
    rest = len(found) - sum(len(seen) for _, seen in listed)
    count = f"{len(found)} new kind{'s' if len(found) > 1 else ''} of warning"
    subjects = [f"{name} ({error})" for name, error in groups]
    return _fault(f"{count} in the last {hours:.0f} h: {told}"
                  + (f"; and {rest} more" if rest else "") + ".",
                  {"new_kinds": len(found)}, subjects)
