"""
Compass Phase B — paper-lane runner (spec §6.3).

Every active shelf idea gets a PAPER envelope (virtual position, real
forecasts) under the ISOLATED store root, and a WEEKLY paper review — the
same duel machinery that scores real holdings, minus every learning write
(run_daily_review(paper=True) hard-disables those — Task 12).

Cadence rule (spec §6.3.4): weekly, driven by the Saturday discovery job.
Envelopes self-heal at month rollover: ensure_paper_envelope() regenerates
when the current cycle's envelope is missing.
"""
from __future__ import annotations

import logging
import math
from datetime import date, datetime, timedelta

from core.config import settings
from backend.shared.pipeline.no_analysis import AnalysisUnavailable
from backend.shared.schemas.discovery import ShelfIdea
from core.discovery.shelf import ShelfStore
from core.intelligence.rl.nse_calendar import is_trading_day, now_ist, session_close_at
from core.intelligence.rl.stores.prediction_store import PredictionStore
from core.intelligence.rl.workflows.daily_review import run_daily_review
from core.intelligence.rl.workflows.generate_forecast import generate_forecast

logger = logging.getLogger(__name__)


# FIX-048: how long after the 15:30 IST close a session's official close is
# taken as published: 19:00 IST, when the bhavcopy sync runs (the end-of-day
# data settles about 18:30). Before that a part-day or unconfirmed price could
# pass as the close.
_CLOSE_SETTLES = timedelta(hours=3, minutes=30)


def _last_closed_session(on: date, now: datetime) -> date:
    """The latest trading day, on or before `on`, whose close had settled at
    `now` (an aware time)."""
    d = on
    while not is_trading_day(d) or now < session_close_at(d) + _CLOSE_SETTLES:
        d -= timedelta(days=1)
    return d


def ensure_paper_envelope(idea: ShelfIdea) -> str:
    """Generate the current cycle's paper envelope if missing. Returns the
    cycle_id. Raises on generation failure (caller treats per-idea failures
    as non-fatal)."""
    store = PredictionStore(
        idea.symbol, sector=idea.sector,
        base_dir=settings.PAPER_PREDICTION_DATA_DIR,
    )
    cycle_id = store.current_cycle_id()
    existing = store.load_envelope(cycle_id)
    base = getattr(existing, "base_close", None) if existing else None
    poisoned = isinstance(base, float) and not math.isfinite(base)
    if existing is None or poisoned:
        if poisoned:
            # A NaN yfinance close once got saved as base_close=nan (RISHABH
            # 2026-07-18); every forecast row was nan. Regenerate, don't review.
            logger.warning("[paper_lane] %s envelope has invalid base_close=%s — regenerating",
                           idea.symbol, base)
        else:
            logger.info("[paper_lane] generating paper envelope for %s (%s)",
                        idea.symbol, cycle_id)
        env = generate_forecast(idea.symbol, sector=idea.sector, paper=True)
        return env.cycle_id
    return cycle_id


def run_paper_reviews(on: date, now: datetime | None = None) -> dict:
    """Weekly paper review of every ACTIVE shelf idea for the most recent
    session, on or before `on`, that has closed by `now` (default: the IST
    clock when this stage starts). Non-fatal per idea.

    FIX-065: the result also counts the active ideas (`active`) and names
    those not due (`not_due`: an idea added after the session, whose envelope
    starts at the next one). The ideas due are `reviewed` + `failed`; the
    weekly job reports the shortfall. Example, 12 Dec 2026: 44 active, 2
    added that day (not due), 14 reviewed, 28 failed: 14 of 42 due."""
    store = ShelfStore()
    shelf = store.load()
    review_date = _last_closed_session(on, now or now_ist())

    reviewed: list[str] = []
    failed: list[str] = []
    skipped: list[str] = []
    not_due: list[str] = []
    active = 0

    for idea in shelf.ideas:
        if idea.status != "active":
            continue
        active += 1
        if idea.last_paper_review == review_date.isoformat():
            skipped.append(idea.symbol)
            continue
        try:
            idea.paper_cycle_id = ensure_paper_envelope(idea)
            summary = run_daily_review(
                idea.symbol, review_date, sector=idea.sector, paper=True,
            )
            status = summary.get("status")
            if status == "completed":
                idea.last_paper_review = review_date.isoformat()
                reviewed.append(idea.symbol)
            elif status == "no_forecast_row":
                not_due.append(idea.symbol)     # its envelope starts after the session
            else:
                failed.append(idea.symbol)
        except AnalysisUnavailable:
            failed.append(idea.symbol)  # CLEAN-005: logged and counted by the orchestrator
        except Exception as exc:
            logger.warning("[paper_lane] paper review failed for %s (non-fatal): %s",
                           idea.symbol, exc)
            failed.append(idea.symbol)

    store.save(shelf)
    result = {"reviewed": reviewed, "failed": failed, "skipped": skipped,
              "not_due": not_due, "active": active,
              "review_date": review_date.isoformat()}
    logger.info("[paper_lane] weekly paper reviews: %s", result)
    return result
