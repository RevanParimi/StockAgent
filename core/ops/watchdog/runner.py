"""Watchdog runner — wires registry + checks + engine to state and delivery.

Never raises: this is called from a scheduled job that shares a process with
everything else.
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from core.ops.watchdog import checks as checks_mod
from core.ops.watchdog.engine import (
    Notification,
    evaluate,
    evaluate_after_job,
    evaluate_watches,
)
from core.ops.watchdog.registry import RegistryError, load_registry, load_watches
from core.ops.watchdog.watches import run_watch

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
_REGISTRY_PATH = Path("config/milestones.yaml")
_STATE_PATH = Path("data") / "watchdog_state.json"
# Held from reading the state to saving it: the morning run and a run after a
# job (SA-034) must not overwrite each other's record of what was told.
_STATE_LOCK = threading.Lock()


def _some_channel_took(out: dict) -> bool:
    """Of what `emit_owner_alerts` returned: delivered, or queued in the
    outbox. {"emitted": 0} alone is the day's dedupe: it already went."""
    return any(r.get("delivered") or r.get("queued") or r == {"emitted": 0}
               for r in out["users"].values())


def _broadcast(events, title: str) -> bool:
    """Watchdog notices are operator notices: the owner only (FIX-008).
    False when no channel could take it; the emit itself never raises."""
    from core.delivery.alerts import emit_owner_alerts
    return _some_channel_took(emit_owner_alerts(events, title=title))


def _load_state() -> dict:
    try:
        return json.loads(_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(state: dict) -> None:
    try:
        from core.utils.atomic_io import atomic_write_json
        atomic_write_json(_STATE_PATH, state, indent=None)
    except Exception as exc:
        logger.warning("[watchdog] state write failed (non-fatal): %s", exc)


def _as_events(notes: list[Notification], today: date,
               preps: dict[str, list[str]] | None = None,
               tags: dict[str, str] | None = None):
    """Map notifications onto alert events.

    `n.body` already opens with "[watchdog] <title>" — prepending `n.title`
    again is what made the Inbox read "[watchdog] Atlas C11 live cutover /
    Atlas C11 live cutover comes due on ...". The structured fields ride
    alongside so the Inbox can render a card; `message` stays the plain-text
    form for push and for anything reading the sent-log as prose.

    `tags` ends an entry's kind: the sent-log drops a second event with the
    same day, kind and symbol, and a run after a job may add to what that
    morning said.
    """
    from core.delivery.alerts import AlertEvent
    preps = preps or {}
    tags = tags or {}
    events = []
    for n in notes:
        body, next_step = n.body, n.next_step
        lines = preps.get(n.milestone_id)
        if lines:
            prep = "Automatic prep:\n" + "\n".join(f"  - {l}" for l in lines)
            body += "\n\n" + prep
            next_step = f"{next_step}\n\n{prep}" if next_step else prep
        events.append(AlertEvent(date=today.isoformat(),
                                 kind=(f"watchdog_{n.milestone_id}_{n.level}"
                                       f"{tags.get(n.milestone_id, '')}"),
                                 symbol="", message=body, severity=n.severity,
                                 title=n.title, headline=n.headline,
                                 status=n.status, next_step=next_step,
                                 docs=n.docs))
    return events


def _prep_enabled() -> bool:
    from backend.shared.config.settings.loader import cfg
    return bool(cfg("watchdog.prep_enabled", fallback=True))


def _run_preps(entries, results, today) -> dict[str, list[str]]:
    """Run each due entry's prep. Returns id -> transcript lines.

    Gated deliberately: never prep a `blocked` entry (a precondition already
    failed, so acting would be wrong) and never prep outside the window (the
    work would be stale by the time it can be used).
    """
    if not _prep_enabled():
        return {}
    from core.ops.watchdog.prep import run_prep
    out: dict[str, list[str]] = {}
    for entry in entries:
        if not entry.prep:
            continue
        result = results.get(entry.id)
        if result is None or result.state != "pending":
            continue
        if entry.window is not None and not entry.window.is_open(today):
            continue
        out[entry.id] = run_prep(entry.prep).transcript
    return out


def _alert_registry_broken(detail: str, today: date) -> None:
    from core.delivery.alerts import AlertEvent
    try:
        _broadcast([AlertEvent(
            date=today.isoformat(), kind="watchdog_registry_broken", symbol="",
            message=("The watchdog registry could not be loaded, so NOTHING is "
                     f"being watched: {detail}"),
            severity="critical")], "StockAgent ops alert")
    except Exception as exc:
        logger.warning("[watchdog] registry alert failed: %s", exc)


def _alert_watches_broken(detail: str, today: date) -> None:
    from core.delivery.alerts import AlertEvent
    try:
        _broadcast([AlertEvent(
            date=today.isoformat(), kind="watchdog_watches_broken", symbol="",
            message=("The production watch list could not be loaded, so no watch is "
                     f"checked for violations: {detail}"),
            severity="critical")], "StockAgent ops alert")
    except Exception as exc:
        logger.warning("[watchdog] watch-list alert failed: %s", exc)


def _daily_watches(prior: dict, now: datetime) -> tuple[list[Notification], dict]:
    """PR-034: the production watches' violations. A broken watch list alerts
    and keeps the prior state. Never raises: nothing here may stop the other
    entries' notices, the state save or the heartbeat."""
    try:
        try:
            watches = load_watches(_REGISTRY_PATH)
        except RegistryError as exc:
            logger.error("[watchdog] watch list load failed: %s", exc)
            _alert_watches_broken(str(exc), now.date())
            return [], (prior or {}).get("watches", {})
        return evaluate_watches(watches, {w.id: run_watch(w) for w in watches}, now, prior)
    except Exception as exc:
        # An empty state, so a bad watches block cannot fail every morning; a
        # violation that stands is then simply alerted again.
        logger.error("[watchdog] watch violations not evaluated: %s", exc, exc_info=True)
        return [], {}


def _send_heartbeat(body: str, today: date) -> bool:
    """To the owner by every live channel: the Inbox, push and email
    (FIX-057). False when no channel could take it. With the outbox on, True
    means queued; a row that dies later is the delivery checks' to name."""
    from core.delivery.alerts import AlertEvent, emit_owner_alerts
    return _some_channel_took(emit_owner_alerts(
        [AlertEvent(date=today.isoformat(), kind="watchdog_heartbeat", symbol="",
                    message=body, severity="info", title="Watchdog heartbeat")],
        title="StockAgent watchdog heartbeat"))


def build_heartbeat(entries, results, now: datetime) -> str:
    """Liveness digest: everything tracked and its current state.

    The count that needs attention comes before the list, because a push
    shows only the first lines.
    """
    open_entries = sum(1 for e in entries
                       if e.id not in results or results[e.id].state != "satisfied")
    lines = [f"Watchdog heartbeat — {now.strftime('%Y-%m-%d %H:%M')} IST",
             f"{len(entries)} entr{'y' if len(entries) == 1 else 'ies'} tracked, "
             f"{open_entries} not yet satisfied.",
             ""]
    for e in entries:
        r = results.get(e.id)
        state = r.state if r else "unknown"
        detail = r.detail if r else "no result"
        lines.append(f"  [{state:<9}] {e.title} — {detail}")
    lines += ["", "Silence on any other day means nothing was due."]
    return "\n".join(lines)


def _maybe_heartbeat(entries, results, now: datetime,
                     registry_error: str | None) -> str | None:
    """Sunday only: "sent", "failed", or None on other days. Never raises — a
    failed heartbeat must not stop the run."""
    if now.weekday() != 6:
        return None
    try:
        if registry_error is None:
            body = build_heartbeat(entries, results, now)
        else:
            body = (f"Watchdog heartbeat — {now.strftime('%Y-%m-%d %H:%M')} IST"
                    f"\n\nThe registry could not be loaded, so NOTHING is being "
                    f"watched:\n  {registry_error}")
        if _send_heartbeat(body, now.date()):
            return "sent"
        logger.warning("[watchdog] heartbeat send failed: no channel took it")
    except Exception as exc:
        logger.warning("[watchdog] heartbeat send failed: %s", exc)
    return "failed"


def run_watchdog(now: datetime | None = None) -> dict:
    """Evaluate every entry and notify on transitions. Never raises."""
    now = now or datetime.now(IST)
    today = now.date()
    entries: list = []
    results: dict = {}
    out = {"evaluated": 0, "notified": 0, "levels": []}
    registry_error: str | None = None

    try:
        entries = load_registry(_REGISTRY_PATH)
    except RegistryError as exc:
        registry_error = str(exc)
        logger.error("[watchdog] registry load failed: %s", exc)
        _alert_registry_broken(registry_error, today)

    if registry_error is None:
        with _STATE_LOCK:
            results = {e.id: checks_mod.run_check(e.check) for e in entries}
            prior = _load_state()
            notes, new_state = evaluate(entries, results, now, prior)
            watch_notes, new_state["watches"] = _daily_watches(prior, now)
            notes = notes + watch_notes
            out = {"evaluated": len(entries), "notified": 0, "levels": []}

            if not notes:
                _save_state(new_state)
            else:
                prep_notes = _run_preps(entries, results, today)
                try:
                    _broadcast(_as_events(notes, today, prep_notes),
                               "StockAgent ops alert")
                except Exception as exc:
                    # Do NOT advance state: an undelivered notification must be
                    # retried tomorrow, not silently marked as sent.
                    logger.warning(
                        "[watchdog] delivery failed, state not advanced: %s", exc)
                else:
                    _save_state(new_state)
                    out = {"evaluated": len(entries), "notified": len(notes),
                           "levels": [n.level for n in notes]}

    heartbeat = _maybe_heartbeat(entries, results, now, registry_error)
    if heartbeat:
        out["heartbeat"] = heartbeat
    return out


def _after_job_tags(notes: list[Notification], before: dict, after: dict) -> dict[str, str]:
    """Per entry, a mark of what is newly told since the last morning run. The
    sent-log then drops a repeat of it that day, even if the state could not be
    saved, and lets through something new, or a fault that a morning run saw
    clear and that is back."""
    morning = before.get("last_run_ts")
    tags = {}
    for n in notes:
        old = before.get("entries", {}).get(n.milestone_id, {}).get("told_subjects") or []
        new = set(after["entries"][n.milestone_id].get("told_subjects") or []) - set(old)
        told = "\n".join([str(morning), *sorted(new)])
        digest = hashlib.sha256(told.encode("utf-8")).hexdigest()[:10]
        tags[n.milestone_id] = f"_after_{digest}"
    return tags


def run_after_job(job_id: str, now: datetime | None = None) -> dict:
    """SA-034: evaluate the entries config.yaml scopes to one job, now that it
    has finished, and tell what is new. A broken registry is the morning run's
    to alert."""
    from core.ops.watchdog.after_job import checks_for

    now = now or datetime.now(IST)
    scoped = set(checks_for(job_id))
    out = {"evaluated": 0, "notified": 0}
    if not scoped:
        return out
    try:
        entries = [e for e in load_registry(_REGISTRY_PATH) if e.id in scoped]
    except RegistryError as exc:
        logger.error("[watchdog] registry load failed after %s: %s", job_id, exc)
        return out
    with _STATE_LOCK:
        results = {e.id: checks_mod.run_check(e.check) for e in entries}
        prior = _load_state()
        notes, new_state = evaluate_after_job(entries, results, now, prior, after=job_id)
        out["evaluated"] = len(entries)
        if not notes:
            logger.info("[watchdog] after %s: %d checked, nothing new", job_id, len(entries))
            return out
        tags = _after_job_tags(notes, prior, new_state)
        try:
            taken = _broadcast(_as_events(notes, now.date(), tags=tags),
                               "StockAgent ops alert")
        except Exception as exc:
            logger.error("[watchdog] delivery after %s failed: %s", job_id, exc)
            taken = False
        if taken is False:
            # State not advanced: the next run tells it.
            logger.error("[watchdog] no channel took the notice after %s, "
                         "state not advanced", job_id)
            return out
        _save_state(new_state)
    out["notified"] = len(notes)
    logger.info("[watchdog] after %s: told %s", job_id,
                [n.milestone_id for n in notes])
    return out
