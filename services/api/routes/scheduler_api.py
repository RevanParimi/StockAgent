"""
services/api/routes/scheduler_api.py
=====================================
HTTP triggers and status monitor for the RL scheduler.

Endpoints
---------
POST /scheduler/forecast              Generate monthly prediction envelopes
POST /scheduler/daily-review          Run daily RL feedback review for a date
POST /scheduler/backfill              Run daily reviews for every past trading day this month
GET  /scheduler/status                Full RL state per configured ticker

Authentication
--------------
Set SCHEDULER_KEY in your environment. Pass it as header: X-Scheduler-Key: <value>
If SCHEDULER_KEY is not set, requests are allowed but a warning is logged.

Design
------
All POST endpoints return 202 immediately and run the work as a background task.
The actual work (9-agent analysis + RL loops) takes 1-2 min per ticker.
Use GET /scheduler/status to monitor progress.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from services.api.auth import require_owner

from core.ops.background_owner import manual_run
from core.portfolio.pipeline import run_post_review_pipeline
from core.portfolio.promotion import due_for_review

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/scheduler", tags=["Scheduler"])

_SECTOR = "automobile"


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _last_trading_day() -> date:
    """Most recent NSE trading day strictly before today, IST (AUD-051)."""
    from core.intelligence.rl.nse_calendar import now_ist, trading_days_ago
    return trading_days_ago(now_ist().date(), 1)


def _trading_days_for_backfill(month: str | None = None) -> list[date]:
    """
    Trading days to backfill, capped at yesterday. NSE-holiday-aware.

    month=None      → 1st of the current month … yesterday (original behavior)
    month="2026-06" → every trading day of that month (… yesterday if current)
    """
    from core.intelligence.rl.nse_calendar import is_trading_day
    today     = date.today()
    yesterday = today - timedelta(days=1)
    if month:
        year_s, month_s = month.split("-")
        start = date(int(year_s), int(month_s), 1)
        end   = min(_last_day_of_month(start), yesterday)
    else:
        start = today.replace(day=1)
        end   = yesterday
    days = []
    d = start
    while d <= end:
        if is_trading_day(d):
            days.append(d)
        d += timedelta(days=1)
    return days


def _last_day_of_month(any_day: date) -> date:
    next_month_first = (any_day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return next_month_first - timedelta(days=1)


def _resolve_tickers(ticker_param: str | None) -> list[dict]:
    """
    Resolve the ticker set to operate on, as [{"sym", "sector"}, ...].

    Source of truth is managed_tickers.json (the UI-managed list the scheduler
    crons run on — all four sectors), falling back to the legacy automobile
    SCHEDULER_TICKERS when the managed list is empty/unreadable. A ticker
    param narrows to that one symbol, with its managed sector when known.
    """
    entries: list[dict] = []
    try:
        from services.api.log_buffer import get_active_tickers_with_sector
        entries = get_active_tickers_with_sector()
    except Exception as exc:
        logger.warning("[scheduler_api] managed tickers unavailable — falling back: %s", exc)
    if not entries:
        from core.config import settings
        entries = [{"sym": t, "sector": _SECTOR} for t in settings.SCHEDULER_TICKERS]
    if ticker_param:
        sym = ticker_param.strip().upper()
        matched = [e for e in entries if e["sym"] == sym]
        return matched or [{"sym": sym, "sector": _SECTOR}]
    return entries


def _syms(entries: list[dict]) -> list[str]:
    return [e["sym"] for e in entries]


# ---------------------------------------------------------------------------
# Background task implementations  (sync → run via asyncio.to_thread)
# ---------------------------------------------------------------------------

def _run_forecasts(tickers: list[dict]) -> list[dict]:
    """Generate prediction envelopes for each ticker. Sync, heavy (9-agent pipeline)."""
    from core.intelligence.rl.workflows.generate_forecast import generate_forecast
    results = []
    for entry in tickers:
        ticker, sector = entry["sym"], entry.get("sector", _SECTOR)
        try:
            env = generate_forecast(ticker, sector=sector)
            result = {
                "ticker":           ticker,
                "sector":           sector,
                "status":           "ok",
                "cycle_id":         env.cycle_id,
                "horizon_days":     len(env.daily_forecasts),
                "base_close":       round(env.base_close, 2),
                "weight_version":   env.weight_version_used,
            }
            logger.info(
                "[scheduler_api] Forecast OK: %s cycle=%s horizon=%dd base=₹%.2f",
                ticker, env.cycle_id, len(env.daily_forecasts), env.base_close,
            )
        except Exception as exc:
            result = {"ticker": ticker, "sector": sector, "status": "error", "detail": str(exc)}
            logger.error("[scheduler_api] Forecast FAILED for %s: %s", ticker, exc, exc_info=True)
        results.append(result)
    return results


def _has_feedback_entry(ticker: str, review_date: date, sector: str = "automobile") -> bool:
    """True when a feedback entry already exists for this ticker+date (in the
    cycle the review would write to — own month first, then previous month,
    mirroring daily_review's cross-month resolution)."""
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    store = PredictionStore(ticker, sector=sector)
    date_str = review_date.isoformat()
    for cycle_day in (review_date, review_date.replace(day=1) - timedelta(days=1)):
        log = store.load_feedback_log(store.cycle_id_for(cycle_day))
        if any(e.date == date_str for e in log.entries):
            return True
    return False


def _run_reviews(tickers: list[dict], dates: list[date], skip_existing: bool = False) -> list[dict]:
    """Run daily_review for each (ticker, date) pair. Sync."""
    from core.intelligence.rl.workflows.daily_review import run_daily_review
    results = []
    for review_date in dates:
        for entry in tickers:
            ticker, sector = entry["sym"], entry.get("sector", _SECTOR)
            if not due_for_review(entry, review_date):
                logger.info(
                    "[scheduler_api] Skip %s %s — weekly cadence, not due today",
                    ticker, review_date,
                )
                results.append({
                    "ticker": ticker, "date": review_date.isoformat(),
                    "status": "skipped_cadence",
                })
                continue
            try:
                if skip_existing and _has_feedback_entry(ticker, review_date, sector=sector):
                    logger.info(
                        "[scheduler_api] Skip %s %s — feedback entry already exists",
                        ticker, review_date,
                    )
                    results.append({
                        "ticker": ticker, "date": review_date.isoformat(),
                        "status": "skipped_existing",
                    })
                    continue
                summary = run_daily_review(ticker, review_date, sector=sector)
                status  = summary.get("status", "unknown")
                logger.info(
                    "[scheduler_api] Review %s %s — status=%s direction=%s lessons=%s",
                    ticker, review_date, status,
                    summary.get("direction_correct"), summary.get("lessons_added"),
                )
                results.append({"ticker": ticker, "date": review_date.isoformat(), **summary})
            except Exception as exc:
                logger.error(
                    "[scheduler_api] Review FAILED %s %s: %s", ticker, review_date, exc, exc_info=True
                )
                results.append({
                    "ticker": ticker, "date": review_date.isoformat(),
                    "status": "error", "detail": str(exc),
                    "error_type": type(exc).__name__,
                })
    return results


# What _run_reviews says of a pair it did not review: no outcome to record.
_NOT_REVIEWED = ("skipped_cadence", "skipped_existing")


def _review_outcomes(results: object) -> dict:
    """SA-036 step D: {review date: {ticker: SA-004 outcome}} for the pairs
    _run_reviews reviewed, in SA-004's words (the scheduled job's): a raised
    review is failed with its error class; a result is classified as the
    16:30 job classifies one. Pairs it skipped are left out."""
    from core.intelligence.rl.workflows import review_outcomes as ro
    by_date: dict[str, dict] = {}
    for row in results if isinstance(results, list) else []:
        if not isinstance(row, dict) or row.get("status") in _NOT_REVIEWED:
            continue
        sym, day = row.get("ticker"), row.get("date")
        if not isinstance(sym, str) or not isinstance(day, str):
            continue
        if row.get("status") == "error":
            got = ro.ReviewOutcome(sym, ro.FAILED,
                                   f"exception: {row.get('error_type') or 'unknown'}")
        else:
            got = ro.classify(sym, day, row)
        by_date.setdefault(day, {})[sym] = got
    return by_date


# Async wrappers for BackgroundTasks
async def _forecast_task(tickers: list[dict]) -> None:
    with manual_run("forecast"):
        results = await asyncio.to_thread(_run_forecasts, tickers)
    ok = sum(1 for r in results if r["status"] == "ok")
    logger.info("[scheduler_api] Forecast task complete: %d/%d ok", ok, len(results))


async def _review_task(tickers: list[dict], dates: list[date], skip_existing: bool = False,
                       trigger: str = "manual run") -> None:
    with manual_run("review"):             # the reviews and the pipeline after them
        from core.intelligence.rl.workflows import review_outcomes as ro
        started_at = datetime.now(timezone.utc).isoformat()
        results = await asyncio.to_thread(_run_reviews, tickers, dates, skip_existing)
        completed = sum(1 for r in results if r.get("status") == "completed")
        logger.info(
            "[scheduler_api] Review task complete: %d completed across %d ticker-date pairs",
            completed, len(results),
        )
        # Compass Phase A: advisor + digest run EVENT-TRIGGERED on review completion
        # (never clock-scheduled — at 40 tickers the review runs ~80 min). Non-fatal:
        # a pipeline failure must never mark the reviews themselves as failed.
        pipeline, pipeline_error, shortfall = "failed", "", ""
        try:
            summary = await asyncio.to_thread(run_post_review_pipeline, dates[-1])
            logger.info("[scheduler_api] Post-review portfolio pipeline: %s", summary)
            pipeline = ro.pipeline_status(summary)
            shortfall = ro.pipeline_shortfall(summary)
            if pipeline == "malformed":
                pipeline_error = f"malformed result: {str(summary)[:200]}"
        except Exception as exc:
            pipeline_error = str(exc)[:300]
            logger.error(
                "[scheduler_api] Post-review portfolio pipeline failed (non-fatal): %s",
                exc, exc_info=True,
            )
        # SA-036 step D: the manual run is recorded as rl_daily_review runs, one
        # per date it reviewed, merged into the day's record (review_runs).
        try:
            from services.scheduler.python.review_runs import record_manual_reviews
            await asyncio.to_thread(
                record_manual_reviews, trigger, started_at, _review_outcomes(results),
                pipeline_date=dates[-1].isoformat(), pipeline=pipeline,
                pipeline_error=pipeline_error, pipeline_shortfall=shortfall)
        except Exception as exc:
            logger.warning("[scheduler_api] manual review run not recorded (non-fatal): %s", exc)


# ---------------------------------------------------------------------------
# POST /scheduler/forecast
# ---------------------------------------------------------------------------

@router.post(
    "/forecast",
    status_code=202,
    summary="Generate monthly prediction envelopes (runs full 9-agent analysis per ticker)",
)
async def trigger_forecast(
    background_tasks: BackgroundTasks,
    ticker: str | None = Query(default=None, description="NSE ticker. Omit for all managed tickers (all sectors)."),
    _owner: dict = Depends(require_owner),
) -> dict:
    """
    Kick off envelope generation in the background. Returns 202 immediately.

    What it does per ticker:
      1. Runs the full 9-agent pipeline (same as clicking Analyze in the UI)
      2. Saves a 30-day PredictionEnvelope with predicted close, agent scores, confidence per day
      3. Initialises WeightMemory if this is the first run ever

    Takes ~2 min per ticker. Monitor progress with GET /scheduler/status.
    Must run before any daily reviews can execute.
    """
    tickers = _resolve_tickers(ticker)
    background_tasks.add_task(_forecast_task, tickers)
    return {
        "status":   "accepted",
        "message":  f"Forecast generation started for {_syms(tickers)}. Takes ~2 min per ticker.",
        "tickers":  _syms(tickers),
        "monitor":  "/scheduler/status",
    }


# ---------------------------------------------------------------------------
# POST /scheduler/daily-review
# ---------------------------------------------------------------------------

@router.post(
    "/daily-review",
    status_code=202,
    summary="Run daily RL feedback review for a specific trading date",
)
async def trigger_daily_review(
    background_tasks: BackgroundTasks,
    ticker: str | None = Query(default=None, description="NSE ticker. Omit for all managed tickers (all sectors)."),
    review_date: str | None = Query(
        default=None,
        description="ISO date to review e.g. 2026-05-02. Default: last trading day.",
    ),
    _owner: dict = Depends(require_owner),
) -> dict:
    """
    Kick off the 8-step daily RL feedback loop for one date in the background.

    What it does per ticker per date:
      1. Compares actual closing price to the predicted value in the envelope
      2. FeedbackAgent classifies the miss type and generates lessons
      3. WeightAdapter adjusts agent weights and saves WeightMemory v(N+1)
      4. Lessons are merged into the LearningLedger and propagated to sector/market ledgers
      5. Remaining forecasts in the envelope are revised with new weights

    Requires envelope to exist — run POST /scheduler/forecast first.
    Returns immediately. Monitor with GET /scheduler/status.
    """
    tickers = _resolve_tickers(ticker)

    if review_date:
        try:
            target = date.fromisoformat(review_date)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid date '{review_date}'. Use ISO format: YYYY-MM-DD.",
            )
        from core.intelligence.rl.nse_calendar import now_ist, session_close_at
        now = now_ist()
        if target > now.date():
            # AUD-044: the post-review pipeline would stamp the autopilot
            # marker forward and brick its monotonic guard.
            raise HTTPException(
                status_code=422,
                detail=f"review_date {target} is in the future (IST) — refusing.",
            )
        if session_close_at(target) > now:
            # FIX-024: before 15:30 IST the session has no close to grade, and
            # the portfolio pipeline after the reviews would book its trades at
            # the session before's closes, under decisions made today.
            raise HTTPException(
                status_code=422,
                detail=(f"review_date {target} has not closed yet (15:30 IST); review the "
                        "previous session, or run after the close — refusing."),
            )
    else:
        target = _last_trading_day()

    background_tasks.add_task(_review_task, tickers, [target],
                              trigger="POST /scheduler/daily-review")
    return {
        "status":       "accepted",
        "message":      f"Daily review started for {_syms(tickers)} on {target}.",
        "tickers":      _syms(tickers),
        "review_date":  target.isoformat(),
        "monitor":      "/scheduler/status",
    }


# ---------------------------------------------------------------------------
# POST /scheduler/backfill
# ---------------------------------------------------------------------------

@router.post(
    "/backfill",
    status_code=202,
    summary="Run daily reviews for every past trading day in the current month",
)
async def trigger_backfill(
    background_tasks: BackgroundTasks,
    ticker: str | None = Query(default=None, description="NSE ticker. Omit for all managed tickers (all sectors)."),
    month: str | None = Query(default=None, description="YYYY-MM. Backfill that month instead of the current one (reviews run against that month's envelope)."),
    skip_existing: bool = Query(default=False, description="Skip ticker+date pairs that already have a feedback entry (recovery mode — never overwrites same-day reviews)."),
    _owner: dict = Depends(require_owner),
) -> dict:
    """
    Catch up the RL feedback loop from the start of this month up to yesterday.

    Run this once after POST /scheduler/forecast to give the RL system its
    first set of real feedback entries and kick off weight learning.

    Example: today is May 15. Backfill runs reviews for May 1, 2, 5, 6, 7, 8, 9, 12, 13, 14.
    Days with no envelope forecast row (NSE holidays) are silently skipped.

    Pass ?month=YYYY-MM to recover a PAST month (e.g. after a dead scheduler):
    reviews load that month's envelope and land in that month's feedback log.
    """
    tickers = _resolve_tickers(ticker)
    try:
        trading_days = _trading_days_for_backfill(month)
    except (ValueError, IndexError):
        raise HTTPException(status_code=422, detail=f"Invalid month {month!r} — expected YYYY-MM.")

    if not trading_days:
        return {
            "status":  "skipped",
            "message": "No past trading days found in the requested window.",
            "tickers": tickers,
        }

    background_tasks.add_task(_review_task, tickers, trading_days, skip_existing,
                              trigger="POST /scheduler/backfill")
    return {
        "status":          "accepted",
        "message":         f"Backfill started: {len(trading_days)} trading days × {len(tickers)} tickers.",
        "tickers":         _syms(tickers),
        "trading_days":    [d.isoformat() for d in trading_days],
        "total_reviews":   len(trading_days) * len(tickers),
        "skip_existing":   skip_existing,
        "monitor":         "/scheduler/status",
    }


# ---------------------------------------------------------------------------
# GET /scheduler/status
# ---------------------------------------------------------------------------

@router.get("/status", summary="Full RL state for all configured tickers")
async def scheduler_status(
    _owner: dict = Depends(require_owner),
) -> dict:
    """
    Shows per-ticker RL state so you can verify the loop is running correctly.

    Reading the output:
      - envelope.exists = False   → run POST /scheduler/forecast first
      - feedback_log.entries = 0  → run POST /scheduler/backfill
      - weight_memory.version = 0 → RL not learned yet (needs ≥3 feedback entries)
      - weight_memory.rl_active   → True when UI analyses use learned weights
    """
    from core.intelligence.rl.stores.prediction_store import PredictionStore

    ticker_states = []
    for entry in _resolve_tickers(None):
        ticker, sector = entry["sym"], entry.get("sector", _SECTOR)
        try:
            store    = PredictionStore(ticker, sector=sector)
            cycle_id = store.current_cycle_id()
            env      = store.load_envelope(cycle_id)
            fb_log   = store.load_feedback_log(cycle_id)
            wm       = store.load_weight_memory()
            ledger   = store.load_learning_ledger()

            entries       = fb_log.entries if fb_log else []
            direction_hits = sum(1 for e in entries if e.direction_correct)
            accuracy_pct  = round(direction_hits / len(entries) * 100, 1) if entries else None

            # Top weight drifts vs base (to see what RL learned)
            weight_drifts: dict[str, float] = {}
            if wm and wm.current_weights and wm.base_weights:
                for agent in wm.current_weights:
                    drift = round(wm.current_weights[agent] - wm.base_weights.get(agent, 0), 4)
                    if abs(drift) >= 0.001:
                        weight_drifts[agent] = drift

            ticker_states.append({
                "ticker":   ticker,
                "sector":   sector,
                "cycle_id": cycle_id,
                "envelope": {
                    "exists":        env is not None,
                    "horizon_days":  len(env.daily_forecasts) if env else 0,
                    "base_close":    round(env.base_close, 2) if env else None,
                    "weight_ver":    env.weight_version_used if env else 0,
                },
                "feedback_log": {
                    "entries":           len(entries),
                    "direction_accuracy": f"{accuracy_pct}%" if accuracy_pct is not None else "n/a",
                    "last_date":         entries[-1].date if entries else None,
                },
                "weight_memory": {
                    "rl_active":     wm is not None and wm.weight_version > 0,
                    "version":       wm.weight_version if wm else 0,
                    "weight_drifts": weight_drifts,
                },
                "learning_ledger": {
                    "lessons":       len(ledger.lessons) if ledger else 0,
                    "top_misses":    dict(sorted(
                        (ledger.miss_counter or {}).items(), key=lambda x: -x[1]
                    )[:3]) if ledger else {},
                },
            })
        except Exception as exc:
            logger.warning("[scheduler_api] Status check failed for %s: %s", ticker, exc)
            ticker_states.append({"ticker": ticker, "status": "error", "detail": str(exc)})

    rl_active = sum(1 for t in ticker_states if t.get("weight_memory", {}).get("rl_active", False))
    total_feedback = sum(t.get("feedback_log", {}).get("entries", 0) for t in ticker_states)

    from services.data.stores.job_outcomes import load_job_outcomes
    from services.data.stores.analysis_failures import failed_count_today
    from services.scheduler.python.job_runs import JOB_IDS

    # SA-036: every job id, with its last run or null when none is recorded
    # (a job switched off, or not due since the outcome contract shipped).
    # Entries the view holds for other names follow.
    view = load_job_outcomes()
    last_runs = {job_id: view.get(job_id) for job_id in JOB_IDS}
    last_runs.update({k: v for k, v in view.items() if k not in last_runs})

    # SA-035 step A: the latest provider balance reading, read from
    # telemetry.db only (never a live call): unknown stays null, never 0.
    from core.ops.provider_budget import budget_status

    return {
        "scheduler_key_configured": bool(os.getenv("SCHEDULER_KEY")),
        "last_runs":                last_runs,   # AUD-090d, SA-036
        "provider_budget":          budget_status(),   # SA-035
        # CLEAN-005: analyses that scored nothing today (IST); each stock was
        # skipped by its caller. The slot the legacy-pool fallback count had.
        "analyses_failed_today":    failed_count_today(),

        "rl_active_tickers":        rl_active,
        "total_tickers":            len(ticker_states),
        "total_feedback_entries":   total_feedback,
        "summary":                  (
            "✓ RL active — learned weights in use" if rl_active > 0
            else "⚠ No RL yet — run POST /scheduler/forecast then POST /scheduler/backfill"
        ),
        "tickers": ticker_states,
    }
