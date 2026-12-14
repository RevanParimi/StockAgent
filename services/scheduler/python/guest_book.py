"""
services/scheduler/python/guest_book.py
=======================================
FRESH-1: the guest books' own evening (`guest_book_daily`, 20:00 IST, Mon-Fri).

A guest book (core/portfolio/books.py) trades by the main book's rules and must
not change what the main book buys or sells, so it is not part of the 16:30
run: this job does its day apart, after the main book's has ended, and records
and alerts under its own name. With no guest book it is a gate and opens
nothing; the marker file is the only switch.

The evening, for the session the main book reviewed today:

1. the main book's run of today must have ended, however it ended. If it has
   not (still running, or killed by a deploy) nothing runs and the job reads
   `failed`: a lost trading day of the book is not a healthy skip;
2. company events of the stocks only a guest holds (not on a market holiday,
   as the main feed);
3. the daily review of each guest stock the main book's reviews do not cover
   every day, once a session, in the guest's stores (guest_lane.py);
4. this month's forecast where one is missing. After the reviews: a forecast
   made tonight starts at the next session, so tonight's review cannot use it.
   A new stock is therefore "not due" for its first evenings;
5. advice, trades, value point and digest (run_post_review_pipeline), always:
   a guest with no stock yet buys its first here.

Reviews and forecasts share `portfolio.guest_review_budget_minutes`; past it
none starts and the trades still run. Each runs alone, one after another, and
one that fails leaves the others. Nothing in the records names a user.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

from backend.shared.pipeline.no_analysis import AnalysisUnavailable
from core.config import settings
from core.intelligence.rl.workflows import review_outcomes as ro
from services.scheduler.python.job_runs import FAILED, OK, PARTIAL, outcome, skipped
from services.scheduler.python.review_runs import REVIEW_JOB_ID

logger = logging.getLogger(__name__)

JOB_ID = "guest_book_daily"
NOT_STARTED = "not started"
# A review that needs a forecast the stock does not have yet, or whose forecast
# starts after the session: expected of a new stock, not a shortfall.
_NOT_DUE = ("no_envelope", "no_forecast_row")


def _clock() -> float:
    return time.monotonic()


def _ist_day(stamp: object) -> date | None:
    """The IST date of a recorded time (UTC when it names no zone)."""
    from core.intelligence.rl.nse_calendar import IST
    try:
        at = datetime.fromisoformat(str(stamp))
    except ValueError:
        return None
    return (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).astimezone(IST).date()


def main_book_finished(today: date, session: date) -> bool:
    """Whether the main book's run of `today` has ended, trades included.

    A run is recorded when it ends, so either of these says so:
    - the history has a scheduled run due today, whatever its status;
    - the last-run view has a run that ended today, reviewed `session` and ran
      the pipeline (a rerun by hand, or the scheduled one when the history
      cannot be read).
    Not enough: a deploy's self-heal (it runs no pipeline), and yesterday's run
    of the same session after a weekday holiday."""
    from services.data.stores import job_outcomes, log_store
    if any(r.get("scheduled_for") and _ist_day(r["scheduled_for"]) == today
           for r in log_store.job_run_rows(REVIEW_JOB_ID)):
        return True
    entry = job_outcomes.load_job_outcomes().get(REVIEW_JOB_ID)
    if not isinstance(entry, dict) or entry.get("detail_from"):
        return False            # detail_from: a crashed run's entry carries an earlier run's detail
    detail = entry.get("detail") if isinstance(entry.get("detail"), dict) else {}
    return (_ist_day(entry.get("finished_at")) == today
            and detail.get("review_date") == session.isoformat()
            and detail.get("pipeline_status") not in (None, ro.PIPELINE_NOT_RUN))


def _read_events(today: date) -> str:
    """The guest feed's run; what it left unread, or ''."""
    from core.events import feed
    from core.intelligence.rl.nse_calendar import is_trading_day
    if not is_trading_day(today):
        return ""
    try:
        status = feed.run_guest_event_feed().get("status")
    except Exception as exc:
        logger.error("[guest_book] company events failed: %s", exc, exc_info=True)
        return f"company events failed ({type(exc).__name__})"
    return f"company events {status}" if status in ("failed", "partial") else ""


def _already_reviewed(symbol: str, sector: str, session: date) -> bool:
    """The guest's feedback log has the session: in its month's file, or in the
    month before's, whose forecast can reach into the next."""
    from services.data.verdict_store import VerdictStore
    store = VerdictStore(symbol, sector=sector, guest=True)
    for day in (session, session.replace(day=1) - timedelta(days=1)):
        log = store.load_feedback_log(store.cycle_id_for(day))
        if log is not None and log.get_entry(session.isoformat()) is not None:
            return True
    return False


def _review(stocks: dict[str, str], session: date, out_of_time: Callable[[], bool]) -> dict:
    """Each stock's review of the session, one after another."""
    from core.intelligence.rl.workflows.daily_review import run_daily_review
    done: dict = {"reviewed": [], "already_reviewed": [], "not_due": [], "missed": {}}
    for symbol, sector in stocks.items():
        summary, error = None, None
        try:
            if _already_reviewed(symbol, sector, session):
                done["already_reviewed"].append(symbol)
                continue
            if out_of_time():
                done["missed"][symbol] = NOT_STARTED
                continue
            summary = run_daily_review(symbol, session, sector=sector, guest=True)
        except Exception as exc:
            error = exc
            logger.error("[guest_book] daily review FAILED for %s: %s", symbol, exc, exc_info=True)
        result = ro.classify(symbol, session.isoformat(), summary, error)
        if result.outcome in ro.WROTE_FEEDBACK:
            done["reviewed"].append(symbol)
        elif result.reason in _NOT_DUE:
            done["not_due"].append(symbol)
        else:
            done["missed"][symbol] = result.reason
    return done


def _forecast(stocks: dict[str, str], today: date, out_of_time: Callable[[], bool]) -> dict:
    """This month's forecast for each stock that has none. One that could not
    be made is tried again the next evening."""
    from core.intelligence.rl.workflows.generate_forecast import (
        InsufficientDataError, generate_forecast)
    from services.data.verdict_store import VerdictStore
    done: dict = {"made": [], "missed": {}}
    for symbol, sector in stocks.items():
        try:
            store = VerdictStore(symbol, sector=sector, guest=True)
            if store.load_envelope(store.cycle_id_for(today)) is not None:
                continue
            if out_of_time():
                done["missed"][symbol] = NOT_STARTED
                continue
            generate_forecast(symbol, sector=sector, guest=True)
            done["made"].append(symbol)
        except AnalysisUnavailable:         # logged and counted by the orchestrator
            done["missed"][symbol] = "withheld: no analysis"
        except InsufficientDataError as exc:
            done["missed"][symbol] = "withheld: data gate"
            logger.error("[guest_book] forecast withheld for %s: %s", symbol, exc)
        except Exception as exc:
            done["missed"][symbol] = f"exception: {type(exc).__name__}"
            logger.error("[guest_book] forecast FAILED for %s: %s", symbol, exc, exc_info=True)
    return done


def _trade(session: date) -> tuple[str, str]:
    """The guests' pipeline: (status word, what it left undone or why it failed)."""
    from core.portfolio.pipeline import run_post_review_pipeline
    try:
        result = run_post_review_pipeline(session, guests=True)
    except Exception as exc:
        logger.error("[guest_book] portfolio pipeline FAILED: %s", exc, exc_info=True)
        return FAILED, str(exc) or type(exc).__name__
    status = ro.pipeline_status(result)
    if status == "malformed":
        logger.error("[guest_book] portfolio pipeline returned a malformed result: %s",
                     str(result)[:200])
        return status, str(result)[:200]
    return status, ro.pipeline_shortfall(result)


def _named(what: str, due: int, missed: dict[str, str]) -> str:
    """'reviews 2 of 3 (S01: exception: ValueError)', or '' when none is missing."""
    if not missed:
        return ""
    return (f"{what} {due - len(missed)} of {due} ("
            + ", ".join(f"{s}: {why}" for s, why in missed.items()) + ")")


def _alert(written: int, due: int, detail: str) -> None:
    """The main review's two alerts under this job's name. A part-day alerts
    only when at least 3 and over a tenth were missed (FIX-065's rule)."""
    from core.delivery.ops_alerts import alert_job_partial_output, alert_job_zero_output
    alert_job_zero_output(JOB_ID, produced=written, expected=due, detail=detail)
    missed = due - written
    if missed >= 3 and missed * 10 > due:
        alert_job_partial_output(JOB_ID, produced=written, expected=due, detail=detail)


def run_guest_book_day() -> dict:
    """The evening described above; returns the run's outcome (job_runs.py)."""
    from core.intelligence.rl.nse_calendar import now_ist, trading_days_ago
    from core.portfolio import books
    from core.portfolio.store import active_user_ids

    if not books.guests_of(active_user_ids()):
        return skipped("no guest book")
    today = now_ist().date()
    session = trading_days_ago(today, 1)
    if not main_book_finished(today, session):
        why = (f"the main book's run of {today} has not ended: nothing reviewed or traded "
               f"for the session of {session}")
        logger.error("[guest_book] %s", why)
        return outcome(FAILED, error_type="MainBookNotFinished", note=why,
                       review_date=session.isoformat())

    ends = _clock() + settings.GUEST_REVIEW_BUDGET_MINUTES * 60

    def out_of_time() -> bool:
        return _clock() >= ends

    events = _read_events(today)
    covered = books.main_reviews_daily()
    stocks = {s: sector for s, sector in books.guest_holdings().items() if s not in covered}
    reviews = _review(stocks, session, out_of_time)
    forecasts = _forecast(stocks, today, out_of_time)
    pipeline, undone = _trade(session)

    written, missed = len(reviews["reviewed"]), reviews["missed"]
    due, wanted = written + len(missed), len(forecasts["made"]) + len(forecasts["missed"])
    short_reviews = _named("reviews", due, missed)
    _alert(written, due, short_reviews)

    broken = pipeline in (FAILED, "malformed")
    trades = f"pipeline {pipeline}: {undone}" if broken or undone else ""
    notes = [trades, short_reviews, _named("forecasts", wanted, forecasts["missed"]), events]
    note = "; ".join(n for n in notes if n) or None
    status = (FAILED if broken or (due and not written) else PARTIAL if note else OK)
    logger.info("[guest_book] session %s: %d of %d reviews, %d not due, %d already done; "
                "%d of %d forecasts; pipeline %s; %s", session, written, due,
                len(reviews["not_due"]), len(reviews["already_reviewed"]),
                len(forecasts["made"]), wanted, pipeline, status)
    return outcome(
        status, expected={"reviews": due, "forecasts": wanted},
        produced={"reviews": written, "forecasts": len(forecasts["made"])}, note=note,
        review_date=session.isoformat(), **reviews, forecasts=forecasts,
        pipeline_status=pipeline, events=events)
