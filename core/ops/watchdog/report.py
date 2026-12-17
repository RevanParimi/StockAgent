"""The Sunday report on every open production watch (PR-034).

One message to the owner, Sunday 20:00 IST, after the weekly review and the IPO
deep dive:

    Production watches: 1 passed, 30 waiting, 5 need your eyes, 1 failed
    FIX-028-W1: 6 sales that emptied a holding, 1 left on the managed list (ABC), FAILED
    ...

and the same content in data/ops/watch_report.json. Both hold counts, dates
and stock symbols only.

- Every open watch is named once. A **passed** watch is named in one delivered
  report and then no more (data/ops/watch_report_state.json); its entry leaves
  config/milestones.yaml when a session records it (AGENTS.md step 1). Until
  then the headline counts it and the file lists it under `passed_earlier`, so a
  pass nobody recorded cannot drop out of sight.
- Lines come in the order of what needs doing, failures first: a push shows
  only the first 1,500 characters, and the app and the email show all of it.
- A violation does not wait for Sunday: the daily 06:30 watchdog alerts it
  (engine.evaluate_watches).
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from core.ops.watchdog.checks import CheckResult
from core.ops.watchdog.registry import RegistryError, Watch, load_watches
from core.ops.watchdog.watches import run_watch

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
_REGISTRY_PATH = Path("config/milestones.yaml")
_REPORT_PATH = Path("data") / "ops" / "watch_report.json"
_STATE_PATH = Path("data") / "ops" / "watch_report_state.json"
_TITLE = "StockAgent production watches"
_NEXT_STEP = ("The week's first \"continue\" records this report (AGENTS.md, step 1): paste "
              "this message, or let it read data/ops/watch_report.json.")
_DECIDE = "extend with a reason, or close"
# What needs doing first.
_ORDER = {"failed": 0, "overdue": 1, "unreadable": 2, "passed": 3, "eyes": 4, "waiting": 5}


def _day(d: date, today: date) -> str:
    text = f"{d.day} {d:%b}"
    return text if d.year == today.year else f"{text} {d.year}"


def classify(watch: Watch, result: CheckResult, today: date) -> tuple[str, bool]:
    """(status, past its deadline). Status is failed, unreadable, passed,
    eyes (a manual watch the owner can look at now) or waiting."""
    past = today > watch.deadline
    if result.state == "failed":
        return "failed", False
    if result.state == "satisfied":
        return "passed", False
    if result.state == "unknown":
        return "unreadable", past
    if watch.needs == "eyes" and (watch.due is None or today >= watch.due):
        return "eyes", past
    return "waiting", past


def _counts_text(result: CheckResult, with_needed: bool) -> str:
    ev = result.evidence
    of = f" of {ev['needed']}" if with_needed else ""
    text = f"{ev['occasions']}{of} {ev['what']}, {ev['violations']} {ev['wrong']}"
    if ev.get("symbols"):
        text += f" ({', '.join(ev['symbols'])})"
    return text


def describe(watch: Watch, result: CheckResult, status: str, past: bool,
             today: date) -> str:
    """One watch's line in the report."""
    if watch.manual:
        if status == "eyes":
            line = f"needs your eyes by {_day(watch.deadline, today)}: {watch.title}"
        elif watch.needs == "eyes":
            line = (f"waiting until {_day(watch.due, today)}, then your eyes: {watch.title}"
                    if watch.due else f"waiting: {watch.title}")
        elif watch.due is None:
            line = f"waiting for its read: {watch.title}"
        elif today < watch.due:
            line = f"waiting until {_day(watch.due, today)}: {watch.title}"
        else:
            line = f"ready to read since {_day(watch.due, today)}: {watch.title}"
    elif status == "unreadable":
        line = f"could not be read: {result.detail}"
    elif status == "waiting":
        line = f"{_counts_text(result, True)}, waiting"
    else:
        word = "FAILED" if status == "failed" else "passed"
        line = f"{_counts_text(result, False)}, {word}"
    if past:
        line += f"; past its deadline {_day(watch.deadline, today)}: {_DECIDE}"
    return f"{watch.id}: {line}"


def headline(counts: dict) -> str:
    text = (f"Production watches: {counts['passed']} passed, {counts['waiting']} waiting, "
            f"{counts['eyes']} need your eyes, {counts['failed']} failed")
    if counts["unreadable"]:
        text += f", {counts['unreadable']} could not be read"
    if counts["past_deadline"]:
        text += f"; {counts['past_deadline']} past their deadline need a decision"
    if counts.get("passed_earlier"):
        text += (f"; {counts['passed_earlier']} passed earlier and not yet recorded "
                 "(named in the report file)")
    return text


def build_report(watches: list[Watch], results: dict[str, CheckResult], today: date,
                 reported_passed: dict) -> dict:
    """The report as data. Pure: no clock, no I/O."""
    rows, earlier = [], []
    for w in watches:
        result = results.get(w.id) or CheckResult("unknown", "no result")
        status, past = classify(w, result, today)
        if status == "passed" and w.id in reported_passed:
            earlier.append({"id": w.id, "story": w.story,
                            "reported_on": reported_passed[w.id],
                            "line": describe(w, result, status, past, today)})
            continue
        ev = result.evidence if not w.manual else {}
        rows.append({
            "id": w.id, "story": w.story, "status": status, "past_deadline": past,
            "since": w.since.astimezone(IST).date().isoformat(),
            "due": w.due.isoformat() if w.due else None,
            "deadline": w.deadline.isoformat(),
            "occasions": ev.get("occasions"), "needed": ev.get("needed", w.needed),
            "violations": ev.get("violations"), "symbols": ev.get("symbols", []),
            "line": describe(w, result, status, past, today),
        })
    rows.sort(key=lambda r: (
        _ORDER["failed"] if r["status"] == "failed" else
        _ORDER["overdue"] if r["past_deadline"] else _ORDER[r["status"]],
        r["deadline"], r["id"]))
    counts = {name: sum(1 for r in rows if r["status"] == name)
              for name in ("passed", "waiting", "eyes", "failed", "unreadable")}
    counts["past_deadline"] = sum(1 for r in rows if r["past_deadline"])
    counts["passed_earlier"] = len(earlier)
    return {"headline": headline(counts), "counts": counts, "watches": rows,
            "passed_earlier": earlier}


def _load_state() -> dict:
    try:
        state = json.loads(_STATE_PATH.read_text(encoding="utf-8"))
        return state if isinstance(state, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        # Conservative: a passed watch is named again rather than dropped.
        logger.warning("[watch-report] state unreadable, naming every watch: %s", exc)
        return {}


def _save_json(path: Path, data: dict, *, keep: str = "") -> None:
    """Write `path`. With `keep` (LOG-2 step C2), what the file held that
    `data` drops (last week's report) is kept first in data/archive/<same
    path>/<name>.dropped.jsonl; when that fails, the file is not written."""
    try:
        from core.utils.atomic_io import atomic_write_json
        if keep:
            from services.data.stores import record_archive
            record_archive.keep_previous(path, data, what=keep)
        atomic_write_json(path, data, indent=2)
    except Exception as exc:
        logger.warning("[watch-report] %s not written (non-fatal): %s", path.name, exc)


def _miss_factors(today: date) -> dict:
    """ALERT-1: the week's kept and dropped miss factors; {} when unreadable."""
    try:
        from core.intelligence.rl.agents.feedback_agent import miss_factor_counts
        return miss_factor_counts(today)
    except Exception as exc:
        logger.warning("[watch-report] miss factor count unread (non-fatal): %s", exc)
        return {}


def _send(events: list, title: str) -> dict:
    """The report is an operator notice: the owner only (FIX-008)."""
    from core.delivery.alerts import emit_owner_alerts
    return emit_owner_alerts(events, title=title)


def _any_user(sent: dict, state: str) -> bool:
    """Whether any owner's notice reached `state`: "delivered" (a transport
    accepted it) or "queued" (it waits in the outbox, FIX-058)."""
    return any(r.get(state) for r in (sent.get("users") or {}).values())


def _message(report: dict, today: date):
    from core.delivery.alerts import AlertEvent
    lines = "\n".join(r["line"] for r in report["watches"]) or "No other watch is open."
    miss = report.get("miss_factors") or {}
    total = miss.get("kept", 0) + miss.get("dropped", 0)
    if total:
        lines += (f"\nMiss factors dropped in 7 days: {miss['dropped']} of {total} "
                  f"({miss['dropped'] / total:.0%})")
    counts = report["counts"]
    severity = "warning" if counts["failed"] or counts["past_deadline"] else "info"
    return AlertEvent(
        date=today.isoformat(), kind="watch_report", symbol="",
        message=f"{report['headline']}\n{lines}", severity=severity,
        title="Production watches", headline=report["headline"], status=lines,
        next_step=_NEXT_STEP, docs="docs/TECHNICAL_DESIGN.md")


def _broken(detail: str, today: date) -> None:
    from core.delivery.alerts import AlertEvent
    try:
        _send([AlertEvent(
            date=today.isoformat(), kind="watch_report_broken", symbol="",
            message=("The production watch list could not be loaded, so there is no "
                     f"report this week: {detail}"),
            severity="critical")], _TITLE)
    except Exception as exc:
        logger.warning("[watch-report] broken-list alert failed: %s", exc)


def run_watch_report(now: datetime | None = None) -> dict:
    """Evaluate every watch, send the owner one report and write it. Never raises."""
    now = now or datetime.now(IST)
    today = now.date()
    out = {"listed": 0, "delivered": False, "queued": False, "counts": {}}
    try:
        try:
            watches = load_watches(_REGISTRY_PATH)
        except RegistryError as exc:
            logger.error("[watch-report] watch list load failed: %s", exc)
            _broken(str(exc), today)
            return out
        state = _load_state()
        reported = dict(state.get("reported_passed") or {})
        results = {w.id: run_watch(w) for w in watches}
        report = build_report(watches, results, today, reported)
        report["miss_factors"] = _miss_factors(today)
        delivered = queued = False
        if report["watches"] or report["passed_earlier"]:
            sent = _send([_message(report, today)], _TITLE)
            delivered = _any_user(sent, "delivered")
            queued = _any_user(sent, "queued")
        _save_json(_REPORT_PATH, {"generated_at": now.isoformat(timespec="seconds"),
                                  "delivered": delivered, "queued": queued, **report},
                   keep="watch_report")
        # Forget a pass that has failed or whose entry has left the list, so a
        # later pass is reported again. A week that cannot be read keeps it.
        listed = {w.id for w in watches}
        reported = {k: v for k, v in reported.items()
                    if k in listed and results[k].state != "failed"}
        if delivered or queued:
            reported.update({r["id"]: today.isoformat()
                             for r in report["watches"] if r["status"] == "passed"})
        _save_json(_STATE_PATH, {"reported_passed": reported})
        out = {"listed": len(report["watches"]), "delivered": delivered,
               "queued": queued, "counts": report["counts"]}
    except Exception as exc:
        logger.warning("[watch-report] run failed (non-fatal): %s", exc, exc_info=True)
    return out
