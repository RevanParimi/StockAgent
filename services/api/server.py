"""
api/server.py
=============
FastAPI application — StockAgent Python API.

Startup sequence (lifespan)
---------------------------
1. Calendar first-run: if data/nse_holidays.json doesn't exist, fetch it now
   so the RL system has accurate holiday data before anything else runs.
2. RL self-heal (background thread): for each configured ticker —
     a. If no prediction envelope exists for this month → generate_forecast()
     b. If feedback entries are missing for past trading days → backfill reviews
   This makes every fresh deployment fully self-bootstrapping.
3. BackgroundScheduler start: registers the 3 recurring jobs:
     - Daily RL review       (weekdays 4:30 pm IST)
     - Monthly forecast      (1st of month 9:00 am IST)
     - Dec 31 calendar update (Dec 31 11:00 pm IST)

Steps 2 and 3 run in one worker, the owner of the background work. When it dies,
the worker that is left does them (SA-029, core/ops/background_owner.py).

Shutdown: BackgroundScheduler stopped cleanly.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import pathlib
import threading
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

_ROOT = pathlib.Path(__file__).parent.parent.parent
_SRC  = _ROOT / "src"
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from services.api import page_timing
from services.api.page_timing import PageTiming
from services.api.routes.analyse import router as analyse_router
from services.api.routes.history import router as history_router
from services.api.routes.stream import router as stream_router
from services.api.routes.ui_data import router as ui_router
from services.api.routes.scheduler_api import router as scheduler_router
from services.api.routes.analytics import router as analytics_router
from services.api.routes.portfolio_api import router as portfolio_router
from services.api.routes.discovery_api import router as discovery_router
from services.api.routes.events_api import router as events_router
from services.api.routes.delivery_api import router as delivery_router
from services.api.routes.audit_api import router as audit_router
from services.api.routes.rl_monitor import router as rl_monitor_router
from services.api.routes.auth_api import router as auth_router
from services.api.routes.ops_api import router as ops_router
from core.ops import background_owner
from core.ops.background_owner import BackgroundOwner, bind_lock
from core.ops.readiness import Readiness
from core.portfolio.store import QuarantinedPortfolioError


# E1: console format + the permanent WARNING+ archive on the volume
# (data/telemetry.db) now come from one place, shared with every standalone
# script entry point. Railway console logs rotate per-deploy; the archive
# doesn't. Idempotent, so an already-configured import (the RL workflow
# modules configure at import time) does not attach a second handler.
from services.data.stores.log_store import configure_logging

configure_logging(level=logging.INFO)

logger = logging.getLogger(__name__)

# Register in-memory ring buffer handler so all log records are capturable via /ui/logs
from services.api.log_buffer import handler as _ring_handler
from services.api.swallow_log import warn_swallowed
logging.getLogger().addHandler(_ring_handler)

# ---------------------------------------------------------------------------
# Scheduler singleton
# ---------------------------------------------------------------------------

_scheduler_instance = None

def _get_scheduler():
    global _scheduler_instance
    if _scheduler_instance is None:
        from services.scheduler.python.scheduler import AutomobileScheduler
        _scheduler_instance = AutomobileScheduler()
    return _scheduler_instance


# ---------------------------------------------------------------------------
# RL self-heal — runs in a background thread so startup isn't blocked
# ---------------------------------------------------------------------------

def _load_self_heal_checkpoint(cycle_id: str) -> set[str]:
    """Return the set of tickers already processed in this cycle's self-heal run."""
    import json as _json
    path = pathlib.Path(f"data/self_heal_checkpoint_{cycle_id}.json")
    if path.exists():
        try:
            return set(_json.loads(path.read_text(encoding="utf-8")).get("completed", []))
        except Exception as exc:
            warn_swallowed(logger, "server._load_self_heal_checkpoint", exc)
            return set()
    return set()


def _save_self_heal_checkpoint(cycle_id: str, completed: set[str]) -> None:
    """Persist the set of completed tickers so a crash resumes from where it left off."""
    import json as _json
    path = pathlib.Path("data/self_heal_checkpoint_{}.json".format(cycle_id))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_json.dumps({"completed": sorted(completed)}), encoding="utf-8")
    except Exception as exc:
        logger.warning("[startup] Could not write self-heal checkpoint: %s", exc)


def _wait_for_the_review() -> None:
    """While the daily review or the monthly forecast runs, the self-heal
    waits: side by side they would work on one stock twice (B-138). A review
    that is caught up starts together with the app (SA-037)."""
    import time
    said = False
    while background_owner.job_running("rl_daily_review", "rl_monthly_forecast"):
        if not said:
            logger.info("[startup] self-heal waits for the review or forecast that runs now")
            said = True
        time.sleep(30)


@background_owner.manual_run("self-heal")
def _self_heal_rl() -> None:
    """
    Check RL state for each ticker and fill in whatever is missing:
      - No prediction envelope for this month → run generate_forecast
      - Missing feedback entries for past trading days → run daily_review backfill

    Called once on server startup in a daemon thread.
    All errors are caught and logged — never crashes the server.
    Checkpoint file (data/self_heal_checkpoint_{cycle_id}.json) ensures a crash
    on ticker N resumes from N+1 on next redeploy rather than restarting from ticker 1.

    SA-036 step D: the reviews it runs are recorded as rl_daily_review runs,
    one per session, merged into that session's record when it is the one
    the last-run view holds (services/scheduler/python/review_runs.py).
    """
    import time
    time.sleep(10)   # Let uvicorn finish binding and log its startup banner first
    started_at = datetime.now(timezone.utc).isoformat()

    try:
        from core.config import settings
        from core.intelligence.rl.stores.prediction_store import PredictionStore
        from core.intelligence.rl.nse_calendar import is_trading_day
        from core.intelligence.rl.workflows.generate_forecast import generate_forecast
        from core.intelligence.rl.workflows.daily_review import run_daily_review
        from core.intelligence.rl.workflows import review_outcomes as ro
    except Exception as exc:
        logger.warning("[startup] RL imports failed — self-heal skipped: %s", exc)
        return
    # SA-036 step D: {review date: {ticker: outcome}} of the reviews run here.
    reviewed: dict[str, dict] = {}

    from services.api.log_buffer import get_active_tickers_with_sector
    today = date.today()
    month_start = today.replace(day=1)
    # Use a cycle_id key so the checkpoint resets each month automatically
    _cycle_key = today.strftime("%Y-%m")
    _completed: set[str] = _load_self_heal_checkpoint(_cycle_key)

    # SA-009: each ticker's own sector, the store the scheduled forecast and
    # review use. This looked in automobile/<TICKER> for every ticker and ran
    # the automobile graph into it, so each month's first deploy gave every
    # non-automobile ticker a second, wrongly-dimensioned store.
    for entry in get_active_tickers_with_sector():
        ticker, sector = entry["sym"], entry["sector"]
        if ticker in _completed:
            logger.info("[startup] %s — already processed this cycle, skipping (checkpoint)", ticker)
            continue
        _wait_for_the_review()
        try:
            store    = PredictionStore(ticker, sector=sector)
            cycle_id = store.current_cycle_id()

            # ── Step a: ensure forecast envelope exists ───────────────────
            envelope = store.load_envelope(cycle_id)
            if envelope is None:
                logger.info(
                    "[startup] No envelope for %s %s — generating (this takes ~2 min)…",
                    ticker, cycle_id,
                )
                try:
                    import time as _t
                    _t.sleep(3)   # brief stagger so yfinance isn't burst-hit for 5 tickers at once
                    envelope = generate_forecast(ticker, sector=sector)
                    logger.info(
                        "[startup] Envelope generated: %s horizon=%dd base=₹%.2f",
                        ticker, len(envelope.daily_forecasts), envelope.base_close,
                    )
                except Exception as exc:
                    logger.error("[startup] generate_forecast failed for %s: %s", ticker, exc)
                    continue   # Can't backfill without an envelope

            # ── Step b: backfill missing daily reviews ────────────────────
            fb_log = store.load_feedback_log(cycle_id)
            reviewed_dates = {e.date for e in (fb_log.entries if fb_log else [])}

            missing: list[date] = []
            d = month_start
            while d < today:
                if is_trading_day(d) and d.isoformat() not in reviewed_dates:
                    missing.append(d)
                d += timedelta(days=1)

            if missing:
                logger.info(
                    "[startup] Backfilling %d missing trading days for %s: %s … %s",
                    len(missing), ticker, missing[0].isoformat(), missing[-1].isoformat(),
                )
                for review_date in missing:
                    day = review_date.isoformat()
                    try:
                        summary = run_daily_review(ticker, review_date, sector=sector)
                        reviewed.setdefault(day, {})[ticker] = ro.classify(ticker, day, summary)
                        logger.info(
                            "[startup] Backfill %s %s — status=%s direction=%s",
                            ticker, review_date,
                            summary.get("status"), summary.get("direction_correct"),
                        )
                    except Exception as exc:
                        reviewed.setdefault(day, {})[ticker] = ro.classify(ticker, day, None, exc)
                        logger.error(
                            "[startup] Backfill FAILED %s %s: %s", ticker, review_date, exc
                        )
            else:
                logger.info("[startup] %s — feedback log up to date (%d entries)", ticker, len(reviewed_dates))

            # Mark ticker as completed and persist checkpoint
            _completed.add(ticker)
            _save_self_heal_checkpoint(_cycle_key, _completed)

        except Exception as exc:
            logger.error("[startup] Self-heal FAILED for %s: %s", ticker, exc, exc_info=True)
            # Do NOT add to _completed — next redeploy will retry this ticker

    if reviewed:
        try:
            from services.scheduler.python.review_runs import record_manual_reviews
            record_manual_reviews("startup self-heal", started_at, reviewed)
        except Exception as exc:
            logger.warning("[startup] self-heal reviews not recorded (non-fatal): %s", exc)
    logger.info("[startup] RL self-heal complete")


# ---------------------------------------------------------------------------
# Volume / data directory check — run once at startup
# ---------------------------------------------------------------------------

def _log_volume_check() -> None:
    """
    Log the absolute path of data/ and the state of managed_tickers.json.
    Confirms whether the Railway Volume is correctly mounted at /app/data.
    """
    import os, json as _json
    data_dir = pathlib.Path("data").resolve()
    mt_path  = pathlib.Path("data/managed_tickers.json").resolve()

    is_mount = os.path.ismount(str(data_dir))
    logger.info("[startup] data/ abs path  : %s", data_dir)
    logger.info("[startup] volume mounted  : %s  (os.path.ismount)", is_mount)
    from services.api.auth import is_production
    if is_production() and not is_mount:        # B-109: an INFO line reached nobody
        logger.error("[startup] production runs without its volume: what the app writes is lost "
                     "at the next deploy")

    if mt_path.exists():
        try:
            raw = _json.loads(mt_path.read_text(encoding="utf-8"))
            syms = [t.get("sym") for t in raw] if isinstance(raw, list) else []
            logger.info(
                "[startup] managed_tickers.json EXISTS — %d tickers on volume: %s",
                len(syms), syms,
            )
        except Exception as exc:
            logger.warning("[startup] managed_tickers.json unreadable: %s", exc)
    else:
        logger.warning(
            "[startup] managed_tickers.json NOT found at %s — "
            "will bootstrap from SCHEDULER_TICKERS on first load. "
            "Volume gap if this is not the very first deploy.",
            mt_path,
        )


def _log_api_usage_check() -> None:
    """
    F4 self-check: report the monthly API counter at boot.

    The counter silently reset on every redeploy for a month because nothing
    ever inspected it. Reporting it here means a lost counter shows up in the
    deploy logs on its own instead of waiting for someone to go looking.
    """
    try:
        from services.data.stores.api_usage import log_boot_state
        log_boot_state()
    except Exception as exc:
        logger.warning("[startup] api_usage boot check failed (non-fatal): %s", exc)


def _log_run_history_check() -> None:
    """
    B1 self-check: report the surviving run history at boot.

    `run_summaries.jsonl` defaulted to ephemeral `logs/` and held 13 rows after
    53 days of prod traffic. It now writes to the volume and mirrors into
    telemetry.db; reporting the counts here means a lost or un-mirrored history
    shows up in the deploy log on its own.
    """
    try:
        from services.data.stores.run_logger import log_boot_state
        log_boot_state()
    except Exception as exc:
        logger.warning("[startup] run history boot check failed (non-fatal): %s", exc)


def _log_lens_check() -> None:
    """
    PR-032: load and check the industry lens files (config/lenses) at boot,
    and say whether `lenses.enabled` is on. Files that do not load (a missing
    field, a label in two lenses, an unknown placeholder) are logged as an
    ERROR, and every bundle keeps today's wording; the server still starts,
    so the daily review and the portfolio never wait on a lens file. The
    suite loads the same files, so a broken one fails CI before a deploy.
    """
    try:
        from services.data.context.lenses import checked_lenses, startup_line
        found, why = checked_lenses()
        if found is None:
            logger.error("[startup] industry lenses: %s", startup_line())
        else:
            logger.info("[startup] industry lenses: %s", startup_line())
    except Exception as exc:
        logger.warning("[startup] lens check failed (non-fatal): %s", exc)


# ---------------------------------------------------------------------------
# Calendar first-run
# ---------------------------------------------------------------------------

def _ensure_calendar_file() -> None:
    """
    Fetch data/nse_holidays.json when it is missing OR lacks the current year
    (AUD-023: a file created by an earlier startup can predate the current
    year and would otherwise never be refreshed — the Dec-31 job only covers
    the NEXT year). Non-fatal — the hardcoded ∪ file union in nse_calendar is
    always the safety net.
    """
    import json as _json
    from datetime import date as _date

    # The file the updater writes and the calendar reads (SA-029): a path of our
    # own checked one file and refreshed another where the folder differed.
    from core.intelligence.rl.calendar_updater import _HOLIDAY_FILE as holiday_file
    if holiday_file.exists():
        try:
            data = _json.loads(holiday_file.read_text(encoding="utf-8"))
            if str(_date.today().year) in data:
                return
            logger.info("[startup] nse_holidays.json lacks %d — refreshing calendar…",
                        _date.today().year)
        except Exception as exc:
            logger.warning("[startup] nse_holidays.json unreadable (%s) — refetching", exc)
    else:
        logger.info("[startup] data/nse_holidays.json not found — running first-time calendar fetch…")
    try:
        from core.intelligence.rl.calendar_updater import update_calendar
        result = update_calendar()
        logger.info("[startup] Calendar file updated with %d years: %s", len(result), list(result.keys()))
    except Exception as exc:
        logger.warning("[startup] Calendar fetch failed (using hardcoded fallback): %s", exc)


# ---------------------------------------------------------------------------
# Lifespan — startup + shutdown
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# The background work — uvicorn runs N workers (Dockerfile: --workers 2) and the
# lifespan executes in EVERY worker process. Without a cross-process guard the
# scheduler and RL self-heal ran once per worker: every cron job fired twice
# (2× LLM spend), and concurrent tmp→rename writes raced (2026-07-02 incident:
# "[RegimeState] Failed to persist … Errno 2"). One worker binds a localhost
# port and owns the background work; the OS releases the lock when that process
# dies, and the worker that is left takes the work over (SA-029,
# core/ops/background_owner.py). The other workers serve API traffic only.
# ---------------------------------------------------------------------------

_singleton_lock_socket = None   # module-level: held for process lifetime
_background: BackgroundOwner | None = None      # this worker's part, while it serves


def _acquire_singleton_lock() -> bool:
    """True if this process now owns the background-work lock."""
    global _singleton_lock_socket
    held = bind_lock(int(os.getenv("SINGLETON_LOCK_PORT", "59321")))
    if held is None:
        return False
    _singleton_lock_socket = held
    return True


def _start_scheduler() -> None:
    """A new scheduler in this process: at start-up, at a takeover, and in
    place of one that stopped. What fell due since the last one was well is
    caught up or told; no due time starts twice (SA-037)."""
    global _scheduler_instance
    old, _scheduler_instance = _scheduler_instance, None
    if old is not None:
        old.stop()
    _get_scheduler().start(background_owner.gap())


def _scheduler_state() -> str:
    from core.config import settings
    if not settings.SCHEDULER_ENABLED:
        return background_owner.OFF
    alive = _scheduler_instance is not None and _scheduler_instance.alive()
    return background_owner.RUNNING if alive else background_owner.STOPPED


def _start_background_work(self_heal: bool) -> None:
    """Everything only one worker may run. Called once in a process: when the
    app starts, or when this worker takes the work over from one that died."""
    # A worker that waited since before 31 December has last year's holidays.
    try:
        from core.intelligence.rl.nse_calendar import reload_holidays
        reload_holidays()
    except Exception as exc:
        logger.warning("[startup] Holiday reload failed (non-fatal): %s", exc)

    try:
        _start_scheduler()
    except Exception as exc:
        logger.warning("[startup] Scheduler failed to start (non-fatal): %s", exc)

    # RL self-heal (heavy — 9-agent pipeline per ticker), in a daemon thread so
    # the server accepts requests immediately. After the scheduler: it waits for
    # a review that is caught up, which must be running by then (SA-037).
    if self_heal:
        threading.Thread(target=_self_heal_rl, name="rl-self-heal", daemon=True).start()
        logger.info("[startup] RL self-heal thread started (runs in background)")

    # Chat session TTL sweep (volume-backed store; only the owner sweeps so the
    # two workers don't race on it)
    try:
        from services.data.stores.chat_session_store import sweep_expired
        sweep_expired()
    except Exception as exc:
        logger.warning("[startup] Chat session sweep failed (non-fatal): %s", exc)

    # M0: session TTL sweep (users.db; same guard as the chat sweep above)
    try:
        from services.data.stores.user_store import sweep_expired_sessions
        swept = sweep_expired_sessions()
        if swept:
            logger.info("[startup] Swept %d expired auth sessions", swept)
    except Exception as exc:
        logger.warning("[startup] Auth session sweep failed (non-fatal): %s", exc)

    # Atlas C7 (BP2): durable-outbox drainer. Started ONLY here, by the owner,
    # so --workers 2 can never run two drainers. No-op until ATLAS_ENABLED.
    try:
        from core.delivery.outbox import start_outbox_drainer
        if start_outbox_drainer() is not None:
            logger.info("[startup] Atlas outbox drainer started")
    except Exception as exc:
        logger.warning("[startup] Outbox drainer start failed (non-fatal): %s", exc)


def _stop_background_work() -> None:
    # Only the owner ever started a scheduler; don't lazily create one in
    # API-only workers just to stop it.
    if _scheduler_instance is not None:
        logger.info("[shutdown] Stopping scheduler…")
        try:
            _scheduler_instance.stop()
        except Exception as exc:
            logger.warning("[shutdown] Scheduler stop error (non-fatal): %s", exc)
    try:                                   # Atlas C7: stop the outbox drainer
        from core.delivery.outbox import stop_outbox_drainer
        stop_outbox_drainer()
    except Exception as exc:
        warn_swallowed(logger, "server.lifespan: outbox drainer stop", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ──────────────────────────────────────────────────────────────
    logger.info("[startup] === StockAgent startup sequence ===")

    # FIX-066: production never starts with sign-in off (raises; nothing else runs)
    from services.api.auth import assert_sign_in_posture
    assert_sign_in_posture()

    # SA-025: market-data requests are counted at their libraries' transport
    from services.clients import request_attempts
    request_attempts.count_market_requests()

    # 0. Volume / data directory verification
    _log_volume_check()
    _log_api_usage_check()      # F4: monthly counter must survive redeploys
    _log_run_history_check()    # B1: run summaries must survive redeploys
    _log_lens_check()           # PR-032: the industry lens files load and are checked

    # 1. Calendar file (sync, fast — just a file check + possible HTTP call)
    _ensure_calendar_file()

    # 2. The background work: this worker's, or another's that it watches. The
    #    steps are looked up when they run, so a test can replace them.
    from core.delivery.ops_alerts import alert_background_lost
    from services.data.stores.job_outcomes import deploy_identity
    global _background
    _background = BackgroundOwner(
        acquire=lambda: _acquire_singleton_lock(),
        start_work=lambda self_heal: _start_background_work(self_heal),
        stop_work=lambda: _stop_background_work(),
        scheduler_state=lambda: _scheduler_state(),
        restart_scheduler=lambda: _start_scheduler(),
        tell=alert_background_lost, deploy=deploy_identity()[0])
    _background.start()

    logger.info("[startup] === Startup complete — accepting requests ===")

    yield  # Server is running here

    # ── Shutdown ─────────────────────────────────────────────────────────────
    _background.stop()
    page_timing.flush()                 # DATA-2: the request times still in memory
    logger.info("[shutdown] Clean shutdown complete")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="StockAgent Python API",
    description=(
        "FastAPI bridge exposing the 9-agent automobile stock analysis pipeline. "
        "Also serves the prototype UI at /app and UI data routes at /ui/*."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(PageTiming)          # DATA-2: how long each page's data took
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # Frontend is same-origin; broad allow for API clients
    allow_credentials=False,   # AUD Phase 8: '*'+credentials is a rejected combo; no route uses cookies
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(QuarantinedPortfolioError)
async def _quarantined_portfolio_handler(request, exc):
    """AUD-050: corrupt portfolio.json blocks mutations — surface as 409, not 500."""
    return JSONResponse(status_code=409, content={"detail": str(exc)})

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

app.include_router(analyse_router,   tags=["Analysis"])
app.include_router(history_router,   tags=["History"])
app.include_router(stream_router,    tags=["Streaming"])
app.include_router(ui_router,        tags=["UI"])
app.include_router(scheduler_router, tags=["Scheduler"])
app.include_router(analytics_router, tags=["Analytics"])
app.include_router(portfolio_router,  tags=["Portfolio"])
app.include_router(discovery_router,  tags=["Discovery"])
app.include_router(events_router,     tags=["Events"])
app.include_router(delivery_router,   tags=["Delivery"])
app.include_router(rl_monitor_router, tags=["RL Monitor"])
app.include_router(audit_router,     tags=["Audit"])
app.include_router(auth_router,      tags=["Auth"])
app.include_router(ops_router,       tags=["Ops"])


# NOTE: "/" is served by the SPA catch-all at the bottom of this module
# (returns the React index.html). No redirect needed.


@app.get("/health", tags=["Health"])
async def health() -> dict:
    from datetime import datetime, timezone
    return {
        "status":    "ok",
        "service":   "StockAgent Python API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _is_stopping() -> bool:
    return _background is not None and _background.stopping


def _needs_volume() -> bool:
    from services.api.auth import is_production
    return is_production()


_readiness = Readiness(stopping=_is_stopping, needs_volume=_needs_volume)


@app.get("/ready", tags=["Health"])
async def ready() -> JSONResponse:
    """Can this worker serve, and does the background work go on? 200 or 503,
    in words only (core/ops/readiness.py). While the app starts nothing
    answers at all: uvicorn accepts no connection before start-up ends."""
    code, body = await _readiness.ask()
    return JSONResponse(status_code=code, content=body, headers={"Cache-Control": "no-store"})


@app.get("/tickers", tags=["Meta"])
async def list_tickers() -> dict:
    from core.config import settings
    return {"tickers": getattr(settings, "SCHEDULER_TICKERS", [])}


# ---------------------------------------------------------------------------
# Static frontend — the prototype app, served at the site root as an
# installable PWA (manifest.json + sw.js + icons). See Dockerfile.
# ---------------------------------------------------------------------------
_DIST_CANDIDATES = [
    _ROOT / "frontend" / "prototypes",              # Docker image layout
    _ROOT / "src" / "frontend" / "prototypes",      # local layout
]
_FRONTEND_DIR = next((p for p in _DIST_CANDIDATES if (p / "index.html").exists()), None)


class _HashedFiles(StaticFiles):
    """SA-028: the client build's files, each named by a hash of its bytes."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def hashed_assets(directory: Path):
    """Serve /assets: kept for a year (a changed file has a new name), and compressed."""
    return GZipMiddleware(_HashedFiles(directory=str(directory)), minimum_size=500)


if _FRONTEND_DIR is not None:
    _FRONTEND_ROOT = _FRONTEND_DIR.resolve()
    _ASSETS_DIR = _FRONTEND_DIR / "assets"
    if _ASSETS_DIR.exists():
        app.mount("/assets", hashed_assets(_ASSETS_DIR), name="assets")

    # API namespaces: an unmatched path here is a broken contract, not a SPA
    # route (the prototype does no URL routing — src/frontend/UI_SPEC.md). Serving
    # index.html@200 for these hid 5 phantom /ui/rl/* routes for a month
    # (AUD-100) — fail loudly instead.
    _API_NAMESPACES = (
        "ui/", "api/", "scheduler/", "analytics/", "portfolio/", "discovery/",
        "events/", "delivery/", "history/", "ws/", "analyse", "ops/",
    )

    # FIX-062: the app's own files are asked about on every open. Without a
    # Cache-Control a browser keeps a file for a tenth of its age, so after a
    # deploy phones went on running the old screens. "no-cache" means "ask
    # first"; an unchanged file answers 304 with no body.
    _FRONTEND_FILES = StaticFiles(directory=str(_FRONTEND_DIR))

    def _frontend_file(path, request: Request):
        response = _FRONTEND_FILES.file_response(path, path.stat(), request.scope)
        response.headers["Cache-Control"] = "no-cache"
        return response

    # Catch-all (registered last → all API/docs routes take precedence).
    # Serves real build files (manifest.webmanifest, sw.js, icons,
    # /.well-known/assetlinks.json, etc.) and falls back to index.html.
    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str, request: Request):
        if full_path:
            candidate = (_FRONTEND_DIR / full_path).resolve()
            # Guard against path traversal outside the build dir
            if str(candidate).startswith(str(_FRONTEND_ROOT)) and candidate.is_file():
                return _frontend_file(candidate, request)
            if full_path.startswith(_API_NAMESPACES):
                from fastapi import HTTPException
                raise HTTPException(status_code=404, detail="unknown API path")
        return _frontend_file(_FRONTEND_DIR / "index.html", request)

    logger.info("[server] Serving prototype PWA from %s", _FRONTEND_DIR)
else:
    logger.warning("[server] React build not found in %s — frontend not served", _DIST_CANDIDATES)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("services.api.server:app", host="0.0.0.0", port=8001, reload=True)
