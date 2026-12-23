"""
Audit Wave 1 (AUD-039) — self-monitoring alerts through the existing push channel.

The 2026-07-11 incident: the OpenRouter key died, 887 calls returned 401 over
~3 hours, every scheduled job logged "complete" with zero output, and no human
was told. Two tiny helpers close that gap:

    record_llm_result(success)             — called once per model call by the
                                             client factory's observer
                                             (services/clients/llm_failures.py,
                                             SA-035 step B);
                                             >= _FAIL_STREAK consecutive failures
                                             emits ONE critical alert, throttled.
    alert_llm_credits(failure)             — the first model call of a day (IST)
                                             refused for credits alerts the
                                             owner at once, naming the last
                                             balance reading (SA-035 step B). It
                                             does not wait for a streak: a low
                                             balance refuses large calls while
                                             small ones succeed.
    alert_job_zero_output(job, produced, expected)
                                           — call from a job's summary point;
                                             "completed with 0/N output" alerts
                                             (same-day repeats deduped by the
                                             alerts layer's date|kind key).
    alert_background_lost(notice)          — the worker that ran the scheduled
                                             jobs died, or its scheduler stopped
                                             (SA-029, core/ops/background_owner.py).
    alert_jobs_not_run(missed, cut)        — critical jobs that fell due while
                                             the app was away and are not caught
                                             up, or that a stop cut (SA-037).

They persist minimal state in data/ops_alerts_state.json and NEVER raise —
telemetry must not take down the pipeline it watches.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

_STATE_PATH = Path("data") / "ops_alerts_state.json"
_FAIL_STREAK = 10            # consecutive LLM failures before alerting
_THROTTLE_S = 6 * 3600       # at most one streak alert per 6 h
# Model calls run on many threads at once (the deep dives fan out); each
# read-modify-write of the state file holds this, so no count is lost.
_state_lock = threading.Lock()

IST = ZoneInfo("Asia/Kolkata")
CREDITS_ALERT_KIND = "llm_credits_refused"
_CREDITS_DOCS = "docs/planning/PI-2026-09/stories/SA-035.md"
_BUDGET_PROVIDER = "openrouter"            # budget_readings.provider (SA-035 step A)
_credits_alerted_on: str | None = None     # this process's guard; the file is the shared one


def _load_state() -> dict:
    try:
        return json.loads(_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(state: dict) -> None:
    try:
        from core.utils.atomic_io import atomic_write_json
        atomic_write_json(_STATE_PATH, state, indent=None)   # AUD-057
    except Exception as exc:
        logger.debug("[ops_alerts] state write failed (non-fatal): %s", exc)


def _emit(kind: str, message: str) -> None:
    """One critical alert through the existing delivery layer, to the owner
    only (FIX-008). Never raises from callers' perspective (they wrap us
    anyway)."""
    from core.delivery.alerts import AlertEvent, emit_owner_alerts
    emit_owner_alerts(
        [AlertEvent(date=date.today().isoformat(), kind=kind, symbol="",
                    message=message, severity="critical")],
        title="StockAgent ops alert")


def record_llm_result(success: bool) -> None:
    """Track consecutive LLM failures; alert once per streak (AUD-039)."""
    try:
        with _state_lock:
            state = _load_state()
            if success:
                if state.get("llm_consecutive_failures"):
                    state["llm_consecutive_failures"] = 0
                    _save_state(state)
                return
            streak = int(state.get("llm_consecutive_failures", 0)) + 1
            state["llm_consecutive_failures"] = streak
            now = time.time()
            alert = streak >= _FAIL_STREAK and \
                now - float(state.get("last_llm_alert_ts", 0)) > _THROTTLE_S
            if alert:
                state["last_llm_alert_ts"] = now
            _save_state(state)
        if alert:
            try:
                _emit("llm_failure_streak",
                      f"LLM provider failing: {streak} consecutive call failures — "
                      "check OPENROUTER_API_KEY validity, key limit, and balance.")
            except Exception as exc:
                logger.warning("[ops_alerts] llm alert emit failed: %s", exc)
    except Exception as exc:
        logger.debug("[ops_alerts] record_llm_result failed (non-fatal): %s", exc)


# ---------------------------------------------------------------------------
# SA-035 step B: the first credits refusal of a day
# ---------------------------------------------------------------------------

def _dispatch(send: Callable[[], None], name: str = "llm-credits-alert") -> threading.Thread:
    """Run `send` on its own thread: the model call that was refused, or the
    worker that took the jobs over, goes on at once, without waiting for push
    or mail."""
    thread = threading.Thread(target=send, name=name, daemon=True)
    thread.start()
    return thread


def _ist_clock(iso: Any) -> str | None:
    """'06:25 IST 29 Nov' from a stored UTC timestamp; None when unreadable."""
    try:
        when = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    when = when.astimezone(IST)
    return f"{when:%H:%M} IST {when.day} {when:%b}"


def _money(value: Any) -> str:
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return "unknown"


def _balance_line(view: dict) -> str:
    """The last balance reading (SA-035 step A), in one sentence. Unknown is
    said as unknown, never as $0."""
    status = view.get("status")
    when = _ist_clock(view.get("read_at"))
    at = f" ({when})" if when else ""
    if status == "ok" and view.get("remaining") is not None:
        limit = view.get("limit")
        cap = f" of the key's {_money(limit)} limit" if limit is not None else ""
        return f"Last balance reading{at}: {_money(view['remaining'])} left{cap}."
    if status == "ok":
        return (f"Last balance reading{at}: the key has no limit set, so what is left "
                "is unknown.")
    if status == "dark":
        line = (f"The last balance read failed{at}, "
                f"{view.get('error_type') or 'unknown error'}: balance unknown, not $0.")
        last_ok = view.get("last_ok") or {}
        if last_ok.get("remaining") is not None:
            ok_when = _ist_clock(last_ok.get("read_at"))
            line += (f" The last good reading{f' ({ok_when})' if ok_when else ''} had "
                     f"{_money(last_ok['remaining'])} left.")
        return line
    if status == "none":
        return "No balance reading yet (the daily provider_budget_read job)."
    return "The balance readings could not be read."


def _last_reading() -> dict:
    """The latest stored balance reading (SA-035 step A's budget_readings),
    with the last ok one beside a dark one. Read from the store, not through
    step A's reader module: nothing on a model call's path may import the
    balance reader (step A's rule, a test checks it). Never raises."""
    try:
        from services.data.stores import log_store
        if log_store._get_conn() is None:
            return {"status": "unreadable"}
        rows = log_store.budget_reading_rows(_BUDGET_PROVIDER, limit=50)
        if not rows:
            return {"status": "none"}
        latest = rows[0]
        view = {"status": latest.get("status"), "read_at": latest.get("ts"),
                "remaining": latest.get("remaining"), "limit": latest.get("limit_amount"),
                "error_type": latest.get("error_type")}
        if view["status"] == "dark":
            ok = next((r for r in rows if r.get("status") == "ok"), None)
            view["last_ok"] = ({"read_at": ok.get("ts"), "remaining": ok.get("remaining")}
                               if ok else None)
        return view
    except Exception as exc:
        logger.warning("[ops_alerts] balance not read for the credits alert: %s",
                       type(exc).__name__)
        return {"status": "unreadable"}


def _credits_notice(failure: Any, now: datetime) -> dict:
    status = getattr(failure, "status", None)
    reason = getattr(failure, "reason", None)
    where = getattr(failure, "where", None)
    model = getattr(failure, "model", None) or "a model"
    how = f"{status}" if status is not None else "no status"
    if where == "body":
        how += ", in the answer's body"
    if reason:
        how += f", {reason}"
    view = _last_reading()
    headline = (f"OpenRouter refused a call to {model} for credits ({how}) at "
                f"{now.astimezone(IST):%H:%M} IST. {_balance_line(view)}")
    next_step = ("Calls that need more credits than are left fail until you add credits "
                 "at openrouter.ai/settings/credits, or raise this key's limit at "
                 "openrouter.ai/settings/keys; analyses and reviews that need them are "
                 "skipped. One alert a day; each refusal is logged as [llm] CREDITS.")
    return {"headline": headline, "next_step": next_step}


def _send_credits_alert(failure: Any, now: datetime) -> None:
    try:
        notice = _credits_notice(failure, now)
        from core.delivery.alerts import AlertEvent, emit_owner_alerts
        out = emit_owner_alerts([AlertEvent(
            date=now.astimezone(IST).date().isoformat(), kind=CREDITS_ALERT_KIND,
            symbol="", message=f"{notice['headline']} {notice['next_step']}",
            severity="critical", title="OpenRouter credits",
            headline=notice["headline"], next_step=notice["next_step"],
            docs=_CREDITS_DOCS)],
            title="StockAgent ops alert")
        if not (isinstance(out, dict) and out.get("emitted")):
            logger.warning("[ops_alerts] credits alert not emitted (already sent today, "
                           "or no owner to send it to)")
    except Exception as exc:
        logger.warning("[ops_alerts] credits alert failed (non-fatal): %s",
                       type(exc).__name__)


def alert_llm_credits(failure: Any, now: datetime | None = None) -> bool:
    """The first credits refusal of a day (IST): one critical alert to the
    owner, naming the call and the last balance reading. Later refusals the
    same day send nothing: this process remembers the day, and the state file
    tells the other workers; the alerts layer's date-and-kind dedupe is the
    last guard. The alert is sent on its own thread. True when this call sent
    it. Never raises."""
    global _credits_alerted_on
    try:
        now = now or datetime.now(timezone.utc)
        today = now.astimezone(IST).date().isoformat()
        if _credits_alerted_on == today:
            return False
        with _state_lock:
            if _credits_alerted_on == today:
                return False
            state = _load_state()
            _credits_alerted_on = today
            if state.get("llm_credits_alert_date") == today:
                return False
            state["llm_credits_alert_date"] = today
            _save_state(state)
        _dispatch(lambda: _send_credits_alert(failure, now))
        return True
    except Exception as exc:
        logger.warning("[ops_alerts] credits alert not raised (non-fatal): %s",
                       type(exc).__name__)
        return False


def alert_job_zero_output(job: str, produced: int, expected: int, detail: str = "") -> None:
    """A job that 'completed' with zero output against nonzero expected input
    is the silent-failure signature (AUD-039). Same-day repeats are deduped by
    the alerts layer (date|kind key). `detail` names what is missing and why
    (SA-004); without it the message guesses the usual cause."""
    try:
        if expected <= 0 or produced > 0:
            return
        why = (f"missing: {detail}" if detail
               else "likely a provider/key failure being swallowed")
        try:
            _emit(f"job_zero_output_{job}",
                  f"Job '{job}' completed with 0/{expected} output — {why}. Check logs.")
        except Exception as exc:
            logger.warning("[ops_alerts] zero-output alert emit failed: %s", exc)
    except Exception as exc:
        logger.debug("[ops_alerts] alert_job_zero_output failed (non-fatal): %s", exc)


def alert_job_partial_output(job: str, produced: int, expected: int, detail: str = "") -> None:
    """A job that completed only PART of its input (e.g. 13/16 reviews after a
    harvest timeout, AUD-084/090b) is invisible to the zero-output alert.
    Warning severity — the day still ran; same-day repeats deduped by the
    alerts layer (date|kind key). `detail` names what is missing and why
    (SA-004), e.g. a skipped no_envelope, which is neither timed out nor
    failed."""
    try:
        if expected <= 0 or produced <= 0 or produced >= expected:
            return
        why = f"missing: {detail}" if detail else "the rest timed out or failed"
        from core.delivery.alerts import AlertEvent, emit_owner_alerts
        emit_owner_alerts([AlertEvent(
            date=date.today().isoformat(),
            kind=f"job_partial_output_{job}", symbol="",
            message=f"Job '{job}' completed {produced}/{expected} — {why}. Check logs.",
            severity="warning")],
            title="StockAgent ops alert")
    except Exception as exc:
        logger.debug("[ops_alerts] alert_job_partial_output failed (non-fatal): %s", exc)


def alert_job_crashed(job: str, error: str) -> None:
    """An exception escaped a scheduled job entirely (AUD-084 listener class):
    everything after the crash point — alerts, portfolio pipeline — did not
    run. Same-day repeats deduped by the alerts layer (date|kind key)."""
    try:
        _emit(f"job_crashed_{job}",
              f"Scheduled job '{job}' CRASHED: {error[:300]} — steps after the "
              "crash (alerts / portfolio pipeline) did not run. Check logs.")
    except Exception as exc:
        logger.debug("[ops_alerts] alert_job_crashed failed (non-fatal): %s", exc)


# ---------------------------------------------------------------------------
# SA-029: the background work was lost
# ---------------------------------------------------------------------------

_BACKGROUND_DOCS = "docs/modules/M12-operations.md"


_CAUGHT_UP = "A critical job that was due in between runs now or you are told."


def _catches_up() -> bool:
    from core.config import settings
    return bool(settings.SCHEDULER_CATCH_UP_ENABLED)


def _background_notice(notice: dict) -> dict:
    """The words for a loss core/ops/background_owner.py tells. The kind
    carries the number of deaths in this deployment up to 3: alerts are sent
    once a day and kind, and a second death may have cut the review. So does
    the end of an outage that was told: that message promised word of it."""
    at = _ist_clock(notice.get("at")) or "an unknown time"
    seen = _ist_clock(notice.get("last_seen"))
    jobs = notice.get("jobs") or {}
    cut = ", ".join(f"{job} (started {_ist_clock(start) or 'at an unknown time'})"
                    for job, start in sorted(jobs.items()))
    if notice["kind"] == "owner_died":
        count = int(notice.get("count") or 1)
        number = "" if count <= 1 else f"_{min(count, 3)}"
        last = f" Its last sign of life was at {seen}." if seen else ""
        return {
            "kind": f"background_owner_lost{number}", "title": "Scheduled jobs",
            "headline": f"The worker that ran the scheduled jobs died. Another took them over at "
                        f"{at}.{last}" + (f" Cut while running: {cut}." if cut else
                                          " No job was running.")
                        + (f" It is death number {count} since the last deploy." if count > 1 else ""),
            "next_step": "Jobs run again from now on. " + (
                f"A run that was cut is not repeated. {_CAUGHT_UP}" if _catches_up() else
                "A run that was cut, or was due in between, is not repeated.")}
    running = f" Running then: {cut}." if cut else ""
    if notice.get("back"):
        return {
            "kind": "scheduler_back_as_told" if notice.get("told_down") else "scheduler_back",
            "title": "Scheduled jobs",
            "headline": f"The scheduler had stopped and runs again since {at}.{running}",
            "next_step": _CAUGHT_UP if _catches_up() else
                         "A job that was due in between is not repeated."}
    return {
        "kind": "scheduler_down", "title": "Scheduled jobs",
        "headline": f"The scheduler stopped and did not start again (tried until {at}). No scheduled "
                    f"job starts.{running}",
        "next_step": "The app goes on trying, at least every 5 minutes, and tells you when it runs "
                     "again. If it does not, restart the app in Railway."}


def _missed_notices(missed: list[dict], cut: dict[str, str]) -> list[dict]:
    """The words for what services/scheduler/python/catch_up.py did not run."""
    return [{
        "kind": f"job_missed_{m['job']}", "title": "Scheduled jobs",
        "headline": f"{m['job']} was due at {_ist_clock(m['due'])} while the app was away, and is "
                    f"not run: {m['why']}.",
        "next_step": "If you need its result before its next run, run it by hand."}
        for m in missed] + [{
            "kind": f"job_cut_{job}", "title": "Scheduled jobs",
            "headline": f"{job} started at {_ist_clock(started)} and was cut when the app was stopped. "
                        "It is not repeated: part of its work may be done.",
            "next_step": "Look at what it left before you run it by hand."}
        for job, started in sorted(cut.items())]


def _send_background_alert(notices: Callable[[], list[dict]]) -> None:
    try:
        from core.delivery.alerts import AlertEvent, emit_owner_alerts
        events = [AlertEvent(
            date=datetime.now(IST).date().isoformat(), kind=words["kind"], symbol="",
            message=f"{words['headline']} {words['next_step']}", severity="critical",
            title=words["title"], headline=words["headline"], next_step=words["next_step"],
            docs=_BACKGROUND_DOCS) for words in notices()]
        out = emit_owner_alerts(events, title="StockAgent ops alert")
        if not (isinstance(out, dict) and out.get("emitted")):
            logger.warning("[ops_alerts] %s not emitted (already sent today, or no owner to "
                           "send it to)", ", ".join(e.kind for e in events))
    except Exception as exc:
        logger.warning("[ops_alerts] background alert failed (non-fatal): %s", type(exc).__name__)


def alert_background_lost(notice: dict) -> None:
    """Tell the owner that the background work was lost, on a thread of its
    own: the worker that took it over does not wait for push or mail."""
    _dispatch(lambda: _send_background_alert(lambda: [_background_notice(notice)]),
              name="background-lost-alert")


def alert_jobs_not_run(missed: list[dict], cut: dict[str, str]) -> None:
    """Tell the owner of critical jobs that are not caught up (`missed`: job,
    due, why) and of those a stop cut (`cut`: job, its start), in one message on
    a thread of its own. One a day for each job, as `job_crashed_<job>`."""
    _dispatch(lambda: _send_background_alert(lambda: _missed_notices(missed, cut)),
              name="jobs-not-run-alert")
