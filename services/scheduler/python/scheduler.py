"""
services/scheduler/python/scheduler.py
=======================================
BackgroundScheduler host for all automated RL jobs.

Runs as a background thread inside the FastAPI process — started from
server.py lifespan and stopped cleanly on shutdown.  Works on any cloud
platform (Railway, AWS, GCP, local) without a separate process or service.

Three scheduled jobs
--------------------
1. rl_daily_review       — Mon–Fri 4:30 pm IST (FEEDBACK_CRON, IST-native fields)
                           Runs the 8-step RL feedback loop for all tickers,
                           then event-triggers the Compass portfolio pipeline
                           (advisor → autopilot → digest, AUD-043).
                           Requires a prediction envelope to exist (created by job 2).

2. rl_monthly_forecast   — 1st of every month 9:00 am IST (03:30 UTC)
                           Generates a fresh 30-day prediction envelope for all tickers.
                           Also the job that makes RL weights improve each month.

3. rl_calendar_update    — Dec 31 at 11:00 pm IST (17:30 UTC)
                           Fetches NSE holidays for the coming year from the official
                           NSE API (yfinance fallback, then fixed-holidays fallback).
                           Writes data/nse_holidays.json and hot-reloads the calendar.
                           `partial` when only the fixed holidays were written.

Public API
----------
AutomobileScheduler()
    .start(gap) → starts the BackgroundScheduler (non-blocking); a job that fell
                  due in the gap before it is caught up or told (SA-037)
    .stop()     → graceful shutdown (called from FastAPI lifespan on exit)
    .run_now(tickers?)    → immediate on-demand run (for testing / manual override)
    .status()   → dict with scheduler state and DB stats
"""

from __future__ import annotations

import concurrent.futures as _cf
import logging
from datetime import date, timedelta
from pathlib import Path

from backend.shared.config.settings.loader import cfg
from backend.shared.pipeline.no_analysis import AnalysisUnavailable
from core.audit.outcomes import grade_due
from core.audit.reasons import judge_due, mail_section as reasons_mail_section
from core.audit.report import build_report as build_audit_report
from core.audit.report import render_section as render_audit_section
from core.audit.thresholds import emit_breaches, evaluate_breaches, readings
from core.config import settings
from core.ops.background_owner import Gap
from services.scheduler.python import catch_up
from services.scheduler.python.job_runs import (
    FAILED,
    OK,
    PARTIAL,
    by_count,
    failed,
    outcome,
    skipped,
)
# SA-036: the daily review's run record (status words, the earlier record of
# the same session, the cohort count) is shared with the manual reruns
# (step D).
from services.scheduler.python.review_runs import (
    count_review_cohort as _count_review_cohort,
    previous_review_record as _previous_review_record,
    review_outcome as _review_outcome,
)

logger = logging.getLogger(__name__)

_SEP = "=" * 65

# Where the nightly audit run summary lands, for the watchdog to read.
# Module-level so tests can redirect it — writing to the real data/ dir from
# a test run would pollute the working tree and, worse, feed the watchdog
# fabricated numbers.
_AUDIT_SUMMARY_PATH = Path("data") / "audit_last_run.json"


def _job_banner(label: str, done: bool = False) -> None:
    """Emit a visual separator so each scheduled job is easy to spot in Railway logs."""
    if done:
        logger.info("%s  DONE: %s  %s", _SEP, label, _SEP)
    else:
        logger.info(_SEP)
        logger.info("  JOB START: %s", label)
        logger.info(_SEP)


def _count(value) -> int:
    """How many a funnel stage reports, as an integer (FIX-047). A stage may give its
    symbols as a list, tuple, set or dict (shelf `added`, paper `reviewed`) or a plain
    number; `None` is none. int() of a list raises, and the job's record then said
    `failed` and paged "job crashed" for a run that had finished."""
    if value is None:
        return 0
    if isinstance(value, (list, tuple, set, frozenset, dict)):
        return len(value)
    return int(value or 0)


def _paper_review_count(paper: dict | None) -> dict:
    """FIX-065: the weekly paper review's reviews against the ideas due.

    Due are the ideas reviewed or failed (gated or raised); an idea already
    reviewed for the session (a re-run) or added after it is not due. The
    shortfall is large when at least 3 were missed and more than a tenth of
    those due. Example, 12 Dec 2026: 14 reviewed, 28 failed, 2 not due, 44
    active: 14 of 42, 28 missed, large."""
    paper = paper or {}
    reviewed = _count(paper.get("reviewed"))
    due = reviewed + _count(paper.get("failed"))
    missed = due - reviewed
    return {
        "reviewed": reviewed, "due": due, "missed": missed,
        "short": missed >= 3 and missed * 10 > due,
        "review_date": str(paper.get("review_date") or "?"),
        "line": (f"paper review {paper.get('review_date') or '?'}: {reviewed} of {due} due "
                 f"reviewed ({_count(paper.get('active'))} active, "
                 f"{_count(paper.get('not_due'))} not due)"),
    }


def _alert_paper_shortfall(paper: dict) -> None:
    """FIX-065: tell the owner when the weekly paper review missed many ideas
    due (the zero-output alert when it reviewed none). Never raises."""
    try:
        from core.delivery.ops_alerts import alert_job_partial_output, alert_job_zero_output
        detail = (f"{paper['missed']} ideas due for the {paper['review_date']} paper review "
                  "were gated or failed; see the discovery_weekly job's note")
        alert = alert_job_zero_output if paper["reviewed"] == 0 else alert_job_partial_output
        alert("discovery_paper_reviews", produced=paper["reviewed"], expected=paper["due"],
              detail=detail)
    except Exception as exc:
        logger.warning("[Scheduler] paper review shortfall alert failed (non-fatal): %s", exc)


def _active_tickers() -> list[str]:
    """Read enabled tickers from managed_tickers.json; fall back to settings."""
    try:
        from services.api.log_buffer import get_active_tickers
        tickers = get_active_tickers()
        if tickers:
            # Filter out any non-string or blank entries before returning
            invalid = [t for t in tickers if not isinstance(t, str) or not t.strip()]
            if invalid:
                logger.warning("[scheduler] Removed invalid ticker entries: %s", invalid)
                tickers = [t for t in tickers if isinstance(t, str) and t.strip()]
            if tickers:
                return tickers
    except Exception as exc:
        logger.warning("[scheduler] Could not load tickers from managed_tickers.json: %s", exc, exc_info=True)

    tickers = list(settings.SCHEDULER_TICKERS)
    logger.info(
        "[scheduler] _active_tickers() fell back to SCHEDULER_TICKERS env var: %s", tickers
    )

    if not tickers:
        logger.warning(
            "[scheduler] _active_tickers() resolved to empty list — "
            "no analysis will run this cycle. Check SCHEDULER_TICKERS in .env."
        )
    else:
        invalid = [t for t in tickers if not isinstance(t, str) or not t.strip()]
        if invalid:
            logger.warning("[scheduler] Removed invalid ticker entries: %s", invalid)
            tickers = [t for t in tickers if isinstance(t, str) and t.strip()]

    return tickers


from services.api.log_buffer import get_active_tickers_with_sector, get_disabled_tickers


def _sector_lookup() -> dict[str, str]:
    """sym -> sector from managed_tickers.json — works for ANY sector,
    including generic-graph ones (Compass Phase B). Empty dict on failure."""
    try:
        return {
            e["sym"]: e.get("sector", "automobile")
            for e in get_active_tickers_with_sector()
        }
    except Exception as exc:
        logger.warning("[scheduler] _sector_lookup failed: %s", exc)
        return {}


class AutomobileScheduler:
    """
    BackgroundScheduler wrapper for all RL automation jobs.
    start() is non-blocking — the scheduler runs in a daemon thread.
    """

    def __init__(self) -> None:
        self._scheduler = self._build_scheduler()

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def _build_scheduler(self):
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.cron import CronTrigger
        except ImportError:
            raise ImportError(
                "APScheduler not installed. Add apscheduler>=3.10.0 to requirements.txt"
            )

        scheduler = BackgroundScheduler(timezone="Asia/Kolkata")

        # AUD-084 rider: anything that still escapes a job function (the
        # harvest-TimeoutError class) must page a human, not just vanish
        # into the apscheduler error log.
        try:
            from apscheduler.events import EVENT_JOB_ERROR
            scheduler.add_listener(self._on_job_error, EVENT_JOB_ERROR)
        except Exception as exc:
            logger.warning("[Scheduler] could not register error listener: %s", exc)

        # ── Job 1: Daily RL review (FEEDBACK_CRON — IST-native fields, named days) ──
        fb_parts = settings.FEEDBACK_CRON.split()
        if len(fb_parts) == 5:
            fb_minute, fb_hour, fb_day, fb_month, fb_dow = fb_parts
            self._add_job(
                scheduler,
                func=self._daily_review_job,
                trigger=CronTrigger(
                    minute=fb_minute, hour=fb_hour,
                    day=fb_day,       month=fb_month,
                    day_of_week=fb_dow, timezone="Asia/Kolkata",
                ),
                id="rl_daily_review",
                name="RL daily feedback review",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Daily review job: cron='%s'", settings.FEEDBACK_CRON)
        else:
            logger.warning(
                "[Scheduler] Invalid FEEDBACK_CRON '%s' — daily review NOT scheduled",
                settings.FEEDBACK_CRON,
            )

        # ── Job 2: Monthly forecast (1st of month 9:00 am IST = 03:30 UTC) ──
        self._add_job(
            scheduler,
            func=self._monthly_forecast_job,
            trigger=CronTrigger(
                day=1, hour=9, minute=0, timezone="Asia/Kolkata",
            ),
            id="rl_monthly_forecast",
            name="RL monthly forecast generation",
            misfire_grace_time=7200,  # 2h grace (market opens at 9:15 am)
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Monthly forecast job: 1st of month at 9:00 am IST")

        # ── Job 3: Dec 31 calendar update (11:00 pm IST = 17:30 UTC) ─────────
        self._add_job(
            scheduler,
            func=self._calendar_update_job,
            trigger=CronTrigger(
                month=12, day=31, hour=23, minute=0, timezone="Asia/Kolkata",
            ),
            id="rl_calendar_update",
            name="NSE holiday calendar update",
            misfire_grace_time=3600,
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Calendar update job: Dec 31 at 11:00 pm IST")

        # ── Jobs 5 + 6: Macro news background feed ───────────────────────────
        try:
            from backend.shared.config import settings as _macro_cfg
            macro_enabled = getattr(_macro_cfg, "MACRO_NEWS_ENABLED", True)
        except Exception:
            macro_enabled = True

        if macro_enabled:
            # Job 5: Market-hours run — 9:00, 12:00, 15:00 IST weekdays
            # Covers real-time Nifty/market news during NSE trading session.
            self._add_job(
                scheduler,
                func=self._macro_market_news_job,
                trigger=CronTrigger(
                    hour="9,12,15", minute=0,
                    day_of_week="mon-fri",
                    timezone="Asia/Kolkata",
                ),
                id="macro_market_news",
                name="Macro news — market hours (9/12/15 IST)",
                misfire_grace_time=1800,   # 30min grace — market moves wait for no one
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Macro market-hours news job: 9:00/12:00/15:00 IST weekdays")

            # Job 6: Daily policy/RBI run — 7:30 IST weekdays
            # Covers overnight policy decisions and top-headlines before market open.
            self._add_job(
                scheduler,
                func=self._macro_daily_news_job,
                trigger=CronTrigger(
                    hour=7, minute=30,
                    day_of_week="mon-fri",
                    timezone="Asia/Kolkata",
                ),
                id="macro_daily_news",
                name="Macro news — daily policy/RBI (7:30 IST)",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Macro daily news job: 7:30 IST weekdays")
        else:
            logger.info("[Scheduler] Macro news feed disabled (MACRO_NEWS_ENABLED=false)")

        # ── Job 7: Weekly ledger cleanup (Monday 3:30 am IST) ────────────────
        self._add_job(
            scheduler,
            func=self._ledger_cleanup_job,
            trigger=CronTrigger(
                day_of_week="mon",
                hour=3,
                minute=30,
                timezone="Asia/Kolkata",
            ),
            id="ledger_cleanup_weekly",
            name="Ledger stale-lesson cleanup (weekly)",
            misfire_grace_time=3600,
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Ledger cleanup job: Mondays at 3:30 am IST")

        # ── Job 8: Monthly scorecard (1st of month 2:00 am IST) ──────────────
        if getattr(settings, "SCORECARD_ENABLED", True):
            self._add_job(
                scheduler,
                func=self._scorecard_monthly_job,
                trigger=CronTrigger(
                    day=1, hour=2, minute=0, timezone="Asia/Kolkata",
                ),
                id="scorecard_monthly",
                name="Monthly audit and learning report",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Monthly audit and learning report: 1st of month at 2:00 am IST")
        else:
            logger.info("[Scheduler] Monthly audit and learning report disabled (SCORECARD_ENABLED=false)")

        # ── Job 9: Weekly event ingestion (Saturday 10:00 am IST) ────────────
        if getattr(settings, "RL_EVENT_INGEST_ENABLED", True):
            self._add_job(
                scheduler,
                func=self._event_ingest_job,
                trigger=CronTrigger(
                    day_of_week="sat", hour=10, minute=0, timezone="Asia/Kolkata",
                ),
                id="event_ingest_weekly",
                name="Weekly dossier event ingestion",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Event ingest job: Saturdays at 10:00 am IST")
        else:
            logger.info("[Scheduler] Event ingest job disabled (RL_EVENT_INGEST_ENABLED=false)")

        # ── Job 9b: Weekly research loop (Saturday 11:00 am IST) ─────────────
        # One hour after event ingestion, so questions raised by that morning's
        # filings ingestion are immediately researchable.
        if getattr(settings, "RL_RESEARCH_LOOP_ENABLED", True):
            self._add_job(
                scheduler,
                func=self._research_loop_job,
                trigger=CronTrigger(
                    day_of_week="sat", hour=11, minute=0, timezone="Asia/Kolkata",
                ),
                id="research_loop_weekly",
                name="Weekly dossier open-question research",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Research loop job: Saturdays at 11:00 am IST")
        else:
            logger.info("[Scheduler] Research loop job disabled (RL_RESEARCH_LOOP_ENABLED=false)")

        # ── Job 10: Pre-open shock check (08:45 IST weekdays, before 09:15 open) ──
        self._add_job(
            scheduler,
            func=self._preopen_shock_check_job,
            trigger=CronTrigger(
                day_of_week="mon-fri", hour=8, minute=45, timezone="Asia/Kolkata",
            ),
            id="preopen_shock_check",
            name="Pre-open shock check (Living Envelope)",
            misfire_grace_time=900,   # 15min grace — must finish well before 09:15 open
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Pre-open shock check job: 8:45 am IST weekdays")

        # ── Job 10b: Company-event feed (Mon–Fri 08:15 + 18:30 IST) ─────────
        # Before the 08:45 pre-open check, and after the close and the 16:30
        # review. The job skips NSE holidays. Store only (core/events).
        if getattr(settings, "EVENTS_ENABLED", False):
            for slot, hhmm in (("am", settings.EVENTS_MORNING), ("pm", settings.EVENTS_EVENING)):
                try:
                    hour, minute = (int(part) for part in str(hhmm).split(":"))
                    self._add_job(
                        scheduler,
                        func=self._company_events_job,
                        args=[slot],
                        trigger=CronTrigger(day_of_week="mon-fri", hour=hour, minute=minute,
                                            timezone="Asia/Kolkata"),
                        id=f"company_events_{slot}",
                        name=f"Company-event feed ({slot})",
                        misfire_grace_time=1800,
                        coalesce=True,
                        replace_existing=True,
                    )
                except ValueError as exc:
                    logger.warning("[Scheduler] Invalid events time %r — company_events_%s "
                                   "NOT scheduled: %s", hhmm, slot, exc)
            logger.info("[Scheduler] Company-event feed jobs: %s and %s IST weekdays",
                        settings.EVENTS_MORNING, settings.EVENTS_EVENING)
        else:
            logger.info("[Scheduler] Company-event feed disabled (EVENTS_ENABLED=false)")

        # ── Job 11: Daily bhavcopy sync (19:00 IST weekdays — EOD data settles ~18:30) ──
        if getattr(settings, "DISCOVERY_ENABLED", False):
            self._add_job(
                scheduler,
                func=self._bhavcopy_sync_job,
                trigger=CronTrigger(
                    day_of_week="mon-fri", hour=19, minute=0, timezone="Asia/Kolkata",
                ),
                id="bhavcopy_daily_sync",
                name="Daily bhavcopy EOD cache sync",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Bhavcopy sync job: weekdays at 7:00 pm IST")
        else:
            logger.info("[Scheduler] Bhavcopy sync job disabled (DISCOVERY_ENABLED=false)")

        # ── Job 12: Weekly discovery funnel (Sat 12:30 IST — after event-ingest
        # 10:00 and research-loop 11:00, so the week's filings are digested first) ──
        if getattr(settings, "DISCOVERY_ENABLED", False):
            self._add_job(
                scheduler,
                func=self._discovery_weekly_job,
                trigger=CronTrigger(
                    day_of_week="sat", hour=12, minute=30, timezone="Asia/Kolkata",
                ),
                id="discovery_weekly",
                name="Weekly discovery funnel (screen + deep-dives + shelf + paper)",
                misfire_grace_time=7200,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Discovery job: Saturdays at 12:30 pm IST")
        else:
            logger.info("[Scheduler] Discovery job disabled (DISCOVERY_ENABLED=false)")

        # ── Job 13: Morning brief (Mon-Fri 08:50 IST — right after the 08:45
        # pre-open shock check, before the 09:15 open; spec §7 M4) ───────────
        if getattr(settings, "DELIVERY_ENABLED", False):
            self._add_job(
                scheduler,
                func=self._morning_brief_job,
                trigger=CronTrigger(
                    day_of_week="mon-fri", hour=8, minute=50, timezone="Asia/Kolkata",
                ),
                id="morning_brief",
                name="Morning brief (M4 proactive delivery)",
                misfire_grace_time=1800,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Morning brief job: weekdays at 8:50 am IST")

            # ── Job 14: Weekly review + index watch (Sun 18:00 IST) ─────────
            self._add_job(
                scheduler,
                func=self._weekly_review_job,
                trigger=CronTrigger(
                    day_of_week="sun", hour=18, minute=0, timezone="Asia/Kolkata",
                ),
                id="weekly_review",
                name="Weekly portfolio review + index watch (M4)",
                misfire_grace_time=7200,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Weekly review job: Sundays at 6:00 pm IST")
        else:
            logger.info("[Scheduler] Delivery jobs disabled (DELIVERY_ENABLED=false)")

        # ── Job 15: Nightly data backup (23:30 IST daily — AUD-088, SA-007) ─
        # Always on: the local rotation under data/backups/ is free. Each
        # archive is restore-drilled; a passing one goes off-site encrypted
        # when BACKUP_OFFSITE_TARGET is configured. Nothing is emailed.
        self._add_job(
            scheduler,
            func=self._backup_job,
            trigger=CronTrigger(hour=23, minute=30, timezone="Asia/Kolkata"),
            id="data_backup_nightly",
            name="Nightly data backup (zip + drill + off-site)",
            misfire_grace_time=3600,
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Backup job: daily at 11:30 pm IST")

        # ── Job 16: Atlas Universe recompute (23:00 IST daily — Atlas C4) ───
        # Reads atlas.db user_instruments, writes only aggregate demand/cadence
        # back to instruments. Runs before the backup so the archive captures
        # the recomputed universe. Dormant no-op until ATLAS_ENABLED is set.
        self._add_job(
            scheduler,
            func=self._universe_recompute_job,
            trigger=CronTrigger(hour=23, minute=0, timezone="Asia/Kolkata"),
            id="atlas_universe_recompute",
            name="Atlas Universe recompute (demand tiers)",
            misfire_grace_time=3600,
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Universe recompute job: daily at 11:00 pm IST")

        # ── Job 17: Atlas cost-by-user rollup (23:15 IST daily — Atlas C8 BP4) ─
        # Buckets the day's llm_calls cost by user_id (NULL = shared brain) into
        # cost_by_user_day. Dormant no-op until ATLAS_ENABLED. Runs between the
        # universe recompute (23:00) and the backup (23:30).
        self._add_job(
            scheduler,
            func=self._cost_rollup_job,
            trigger=CronTrigger(hour=23, minute=15, timezone="Asia/Kolkata"),
            id="atlas_cost_rollup",
            name="Atlas cost-by-user rollup (BP4)",
            misfire_grace_time=3600,
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Cost rollup job: daily at 11:15 pm IST")

        # ── Job 18: Atlas retention prune (23:20 IST daily — Atlas C9) ──────
        # Bounds ticker_verdicts / outbox / value_history / sessions; all caps
        # via cfg(), None = keep-all. Dormant no-op until ATLAS_ENABLED.
        self._add_job(
            scheduler,
            func=self._retention_job,
            trigger=CronTrigger(hour=23, minute=20, timezone="Asia/Kolkata"),
            id="atlas_retention",
            name="Atlas retention prune (bounded stores)",
            misfire_grace_time=3600,
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Retention prune job: daily at 11:20 pm IST")

        # ── Verification layer: nightly grading + breach check (23:45 IST) ──
        # After atlas_retention so the day's ledgers have settled. Read-only
        # over the learning stack — it can never contaminate a validation run.
        if cfg("audit.enabled", fallback=True):
            self._add_job(
                scheduler,
                func=self._audit_nightly_job,
                trigger=CronTrigger(hour=23, minute=45, timezone="Asia/Kolkata"),
                id="audit_nightly",
                name="Nightly advice-outcome grading + breach check",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Audit job: nightly at 11:45 pm IST")
        else:
            logger.info("[Scheduler] Audit job disabled (audit.enabled=false)")

        # ── IPO calendar + bid ladder (PI Prospect P0) ──────────────────────
        # Twice daily: 08:00 catches issues that opened this morning, 17:45
        # runs after NSE's ~17:00 bid update so the evening brief and the
        # weekly digest read same-day demand. 17:45 (not 18:00) is deliberate:
        # weekly_review also fires at 18:00 Sunday with no ordering between the
        # two jobs, so this refresh must land strictly before it or the Sunday
        # digest is a coin flip between the fresh cache and the 08:00 one
        # (PI Prospect P2). The weekly discovery cycle also calls
        # refresh_ipo_cache(); that stays, and is idempotent.
        if cfg("ipo.enabled", fallback=True):
            # Every slot field reads its settings constant (each cfg()'d once in
            # base.py off the SAME ipo.* key) rather than a second direct cfg()
            # call here — a settings constant this branch declares must actually
            # be the thing production code reads, not a value only a test
            # exercises. M4 applied that to the minute; IPO_REFRESH_HOUR_LIVE was
            # left behind and stayed declared-but-unread, its only reader the
            # scheduler test, until this change brought the hours into line.
            for slot, hour, minute in (
                ("am", settings.IPO_REFRESH_HOUR, 0),
                ("pm", settings.IPO_REFRESH_HOUR_LIVE,
                 settings.IPO_REFRESH_MINUTE_LIVE),
            ):
                self._add_job(
                    scheduler,
                    func=self._ipo_refresh_job,
                    trigger=CronTrigger(hour=hour, minute=minute,
                                        timezone="Asia/Kolkata"),
                    id=f"ipo_refresh_{slot}",
                    name=f"IPO calendar + bid ladder refresh ({slot})",
                    misfire_grace_time=3600,
                    coalesce=True,
                    replace_existing=True,
                )
            logger.info(
                "[Scheduler] IPO refresh: daily at %s:00 and %s:%02d IST",
                settings.IPO_REFRESH_HOUR,
                settings.IPO_REFRESH_HOUR_LIVE,
                settings.IPO_REFRESH_MINUTE_LIVE)
        else:
            logger.info("[Scheduler] IPO refresh disabled (ipo.enabled=false)")

        # ── IPO deep dive (PI Prospect P3, IPO-4a) ──────────────────────────
        # Daily at 19:00 IST, after the 17:45 live refresh has captured the
        # evening book. Two slots from one cache read: issues closing tomorrow
        # get the full research + extraction, issues that have closed but not
        # listed are re-read from cache so the verdict store gets the
        # post-close row the visibility gate is measured on. Writes only —
        # nothing it produces reaches a surface until IPO-5b passes its gate.
        # Shares 19:00 with bhavcopy_daily_sync on weekdays; no common store.
        if cfg("ipo.enabled", fallback=True):
            self._add_job(
                scheduler,
                func=self._ipo_deep_dive_job,
                trigger=CronTrigger(hour=settings.IPO_DEEP_DIVE_HOUR,
                                    minute=settings.IPO_DEEP_DIVE_MINUTE,
                                    timezone="Asia/Kolkata"),
                id="ipo_deep_dive",
                name="IPO T-1 deep dive + post-close re-read (P3, dark)",
                misfire_grace_time=3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] IPO deep dive: daily at %s:%02d IST",
                        settings.IPO_DEEP_DIVE_HOUR, settings.IPO_DEEP_DIVE_MINUTE)

        # ── Operational watchdog (06:30 IST daily) ──────────────────────────
        # Deliberately early and NOT in the 23:xx cluster: a "your window is
        # open today" notice delivered at 23:45 has already wasted the day it
        # is announcing. 06:30 on a Saturday leaves the whole weekend to act.
        if cfg("watchdog.enabled", fallback=True):
            self._add_job(
                scheduler,
                func=self._watchdog_job,
                trigger=CronTrigger(hour=int(cfg("watchdog.hour", fallback=6)),
                                    minute=int(cfg("watchdog.minute", fallback=30)),
                                    timezone="Asia/Kolkata"),
                id="ops_watchdog",
                name="Operational watchdog (milestones + invariants)",
                misfire_grace_time=6 * 3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Watchdog job: daily at 6:30 am IST")

            # ── Production watch report (Sun 20:00 IST, PR-034) ─────────────
            # After the 18:00 weekly review and the 19:00 IPO deep dive. One
            # message to the owner on every open watch of a deployed story;
            # a violation does not wait for it (the 06:30 run alerts it).
            self._add_job(
                scheduler,
                func=self._watch_report_job,
                trigger=CronTrigger(day_of_week="sun", hour=20, minute=0,
                                    timezone="Asia/Kolkata"),
                id="watch_report",
                name="Production watch report (PR-034)",
                misfire_grace_time=3 * 3600,      # late is fine, but still on Sunday
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Watch report job: Sundays at 8:00 pm IST")
        else:
            logger.info("[Scheduler] Watchdog job disabled (watchdog.enabled=false)")

        # ── Guest books' day (Mon–Fri 20:00 IST, FRESH-1) ───────────────────
        # After the main book's 16:30 run, the 18:30 events and the 19:00 close
        # file, before the 23:00 jobs. No switch: with no guest book it is a
        # gate (services/scheduler/python/guest_book.py).
        self._add_job(
            scheduler,
            func=self._guest_book_job,
            trigger=CronTrigger(day_of_week="mon-fri", hour=20, minute=0,
                                timezone="Asia/Kolkata"),
            id="guest_book_daily",
            name="Guest books: reviews and trades (FRESH-1)",
            misfire_grace_time=3600,
            coalesce=True,
            replace_existing=True,
        )
        logger.info("[Scheduler] Guest book job: Mon-Fri at 8:00 pm IST")

        # ── Provider balance read (06:25 IST daily, SA-035 steps A and C) ───
        # OpenRouter's GET /key with the normal key (what is left under the
        # key's limit) and Serper's GET /account (its credits), recorded in
        # telemetry.db.budget_readings; one owner notice a day per provider
        # when it runs low. One attempt, 10 s each, in this job's own thread:
        # nothing in the pipeline waits on it. Before the 06:30 watchdog, which
        # will read it (SA-034), and early enough to top up before the day's
        # model calls and searches.
        if cfg("provider_budget.enabled", fallback=True):
            self._add_job(
                scheduler,
                func=self._provider_budget_job,
                trigger=CronTrigger(hour=int(cfg("provider_budget.hour", fallback=6)),
                                    minute=int(cfg("provider_budget.minute", fallback=25)),
                                    timezone="Asia/Kolkata"),
                id="provider_budget_read",
                name="Provider balance read (OpenRouter and Serper, SA-035)",
                misfire_grace_time=6 * 3600,
                coalesce=True,
                replace_existing=True,
            )
            logger.info("[Scheduler] Provider balance read: daily at 6:25 am IST")
        else:
            logger.info("[Scheduler] Provider balance read disabled "
                        "(provider_budget.enabled=false)")

        return scheduler

    @staticmethod
    def _add_job(scheduler, *, func, trigger, id, misfire_grace_time, **kwargs) -> None:
        """Register one job, wrapped so every run records its outcome (SA-036).
        The only call to the scheduler's add_job: a job registered any other
        way would run unrecorded, and test_job_runs_sa036.py fails on it."""
        from services.scheduler.python.job_runs import RecordedJob
        scheduler.add_job(
            func=RecordedJob(id, func, trigger, misfire_grace_time),
            trigger=trigger, id=id, misfire_grace_time=misfire_grace_time, **kwargs,
        )

    def _on_job_error(self, event) -> None:
        """EVENT_JOB_ERROR hook — one critical ops alert per crashed job run
        (AUD-084 rider). Never raises: alerting must not hurt the scheduler."""
        job_id = str(getattr(event, "job_id", "unknown"))
        exc = getattr(event, "exception", None)
        logger.error("[Scheduler] Job %s CRASHED: %r", job_id, exc)
        try:
            from core.delivery.ops_alerts import alert_job_crashed
            alert_job_crashed(job_id, repr(exc))
        except Exception as alert_exc:
            logger.warning("[Scheduler] crash alert failed (non-fatal): %s", alert_exc)

    # ------------------------------------------------------------------
    # Job implementations
    # ------------------------------------------------------------------

    def _bhavcopy_sync_job(self) -> dict:
        """Top up the EOD market cache with the last week's trading days.
        days_back=7 self-heals transient NSE outages. Then NSE's
        corporate-action list for every stored session (FIX-034: the price
        view converts splits and bonuses with it, so the weekday review's
        watchlist levels read a list as fresh as the prices). Then FIX-101:
        the settled close of every held stock is kept, so no screen waits for
        it. Non-fatal by construction. SA-036:
        failed when the sync raised; partial when a day, the action list or
        the stored closes could not be done."""
        from services.data.fetchers.bhavcopy import sync_recent
        from services.data.fetchers.corporate_action_list import refresh_action_list

        _job_banner("Daily Bhavcopy Sync")
        result: dict | None = None
        listed: dict | None = None
        error: Exception | None = None
        try:
            result = sync_recent(days_back=7)
            logger.info(
                "[Scheduler] Bhavcopy sync — synced=%d skipped=%d failed=%s pruned=%d",
                result["synced"], result["skipped"], result["failed"], result["pruned"],
            )
        except Exception as exc:
            error = exc
            logger.error("[Scheduler] Bhavcopy sync FAILED: %s", exc, exc_info=True)
        try:
            listed = refresh_action_list()
            logger.info("[Scheduler] Corporate-action list — fresh=%s rows=%s from=%s to=%s%s",
                        listed["fresh"], listed["rows"], listed["from"], listed["to"],
                        f" error={listed['error']}" if listed["error"] else "")
        except Exception as exc:
            error = error or exc
            logger.error("[Scheduler] Corporate-action list FAILED: %s", exc, exc_info=True)
        closes: dict = {}
        stored_error = ""
        try:                                       # FIX-101
            from services.api.routes.portfolio_api import store_held_closes
            closes = store_held_closes()
            logger.info("[Scheduler] Held closes — session=%s held=%d stored=%d",
                        closes["session"], closes["held"], closes["stored"])
        except Exception as exc:
            error = error or exc
            stored_error = f"held closes not stored: {type(exc).__name__}"
            logger.error("[Scheduler] Held closes FAILED: %s", exc, exc_info=True)
        _job_banner("Daily Bhavcopy Sync", done=True)

        days_failed = [str(d) for d in (result or {}).get("failed") or []]
        list_error = (str(listed.get("error") or "") if listed is not None
                      else f"raised {type(error).__name__}")
        if result is None:
            status = FAILED
        elif days_failed or list_error or stored_error:
            status = PARTIAL
        else:
            status = OK
        notes = [f"sync raised: {error}" if result is None else "",
                 f"days not synced: {', '.join(days_failed)}" if days_failed else "",
                 f"corporate-action list: {list_error}" if list_error else "",
                 stored_error,
                 f"held stocks without a settled close: {closes['unread']}"
                 if closes.get("unread") else ""]
        return outcome(
            status,
            produced={"days_synced": int((result or {}).get("synced") or 0),
                      "days_failed": len(days_failed),
                      "action_rows": int((listed or {}).get("rows") or 0),
                      "held_closes": int(closes.get("stored") or 0)},
            error_type=type(error).__name__ if error else None,
            note="; ".join(n for n in notes if n) or None,
            sync=result, action_list=listed,
        )

    def _discovery_weekly_job(self) -> dict:
        """Weekly discovery funnel (spec §6): non-fatal by construction —
        run_discovery_cycle() contains every stage failure. SA-036: failed
        when it raised or dived nothing it screened; partial when a stage
        reported an error, (FIX-070) the screen ranked without a signal, which
        the note names with its reason, or (FIX-093) NSE's pledge table gave no
        row for the whole shortlist."""
        from core.discovery import run_discovery_cycle
        from core.discovery.pledges import table_fault
        from core.discovery.sector_naming import counts_line
        from core.discovery.signals import dark_lines

        _job_banner("Weekly Discovery Funnel")
        try:
            result = run_discovery_cycle()
            logger.info(
                "[Scheduler] Discovery — universe=%s candidates=%s dives=%s "
                "shelf_added=%s paper_reviewed=%s dark=%s dark_checks=%s "
                "sectors=[%s] errors=%s",
                result.get("universe_size"), result.get("candidates"),
                result.get("deep_dives"), (result.get("shelf") or {}).get("added"),
                (result.get("paper") or {}).get("reviewed"),
                result.get("dark_signals"), result.get("dark_checks"),
                counts_line(result.get("sectors")), result.get("errors"),
            )
            # FIX-026: each stock whose sector key is not cleanly named.
            sectors = result.get("sectors") or {}
            for kind in ("generic", "unnamed", "invalid", "disputed", "kept"):
                if sectors.get(kind):
                    logger.info("[Scheduler] Discovery sectors %s: %s", kind, sectors[kind])
            if sectors.get("no_yahoo"):
                logger.info("[Scheduler] Discovery sectors no Yahoo labels: %s",
                            sectors["no_yahoo"])
            # PR-032: the week's lens coverage; names the next lens to write.
            try:
                from services.data.context.lenses import coverage_line
                logger.info("[Scheduler] Discovery lenses: %s",
                            coverage_line(result.get("lenses")))
            except Exception as exc:
                logger.warning("[Scheduler] Discovery lens line failed (non-fatal): %s", exc)
            try:
                from core.delivery.ops_alerts import alert_job_zero_output
                alert_job_zero_output(
                    "discovery_deep_dives",
                    produced=int(result.get("deep_dives") or 0),
                    expected=int(result.get("candidates") or 0),
                )
            except Exception:
                pass
        except Exception as exc:
            logger.error("[Scheduler] Discovery FAILED: %s", exc, exc_info=True)
            _job_banner("Weekly Discovery Funnel", done=True)
            return failed(exc)
        _job_banner("Weekly Discovery Funnel", done=True)

        candidates = int(result.get("candidates") or 0)
        dives = int(result.get("deep_dives") or 0)
        errors = [str(e) for e in result.get("errors") or []]
        dark = dark_lines(result.get("dark_signals"), result.get("dark_checks"))
        pledges = table_fault(result.get("dark_checks"))
        paper = _paper_review_count(result.get("paper"))
        notes = (errors + ([f"screen ranked without {', '.join(dark)}"] if dark else [])
                 + ([f"promoter pledges: {pledges}"] if pledges else [])
                 + ([paper["line"]] if paper["missed"] else []))
        if paper["short"]:
            _alert_paper_shortfall(paper)
        if candidates and not dives:
            status = FAILED
        elif errors or dark or pledges or paper["short"]:
            status = PARTIAL
        else:
            status = OK
        return outcome(
            status,
            expected={"paper_reviewed": paper["due"]},
            produced={"candidates": candidates, "deep_dives": dives,
                      "shelf_added": _count((result.get("shelf") or {}).get("added")),
                      "paper_reviewed": paper["reviewed"]},
            note=("no deep dive of the week's candidates" if status == FAILED
                  else "; ".join(notes) or None),
            universe_size=result.get("universe_size"), errors=errors,
        )

    def _ipo_refresh_job(self) -> dict:
        """IPO calendar + bid-ladder refresh (PI Prospect P0). Never raises:
        refresh_ipo_cache() contains its own failures and keeps a stale cache
        rather than emptying one. SA-036: failed when NSE's lists could not be
        read (the stale cache stands); partial when an open issue's bid ladder
        could not be (the 23 Sep 17:45 run read 0 of 5)."""
        from services.data.fetchers.ipo import refresh_ipo_cache

        _job_banner("IPO Refresh")
        try:
            result = refresh_ipo_cache()
            ladders = result.get("ladders") or {}
            logger.info(
                "[Scheduler] IPO refresh — current=%d upcoming=%d past=%d degraded=%s "
                "ladders=%s/%s",
                len(result.get("current", [])), len(result.get("upcoming", [])),
                len(result.get("past", [])), result.get("degraded"),
                ladders.get("fetched", 0), ladders.get("attempted", 0),
            )
        except Exception as exc:
            logger.error("[Scheduler] IPO refresh FAILED: %s", exc, exc_info=True)
            _job_banner("IPO Refresh", done=True)
            return failed(exc)
        _job_banner("IPO Refresh", done=True)

        lists = {name: len(result.get(name) or []) for name in ("current", "upcoming", "past")}
        if result.get("degraded"):
            return outcome(FAILED, note="NSE's IPO lists could not be read; the stale cache "
                                        "stands", lists=lists)
        attempted = int(ladders.get("attempted") or 0)
        fetched = int(ladders.get("fetched") or 0)
        status = PARTIAL if fetched < attempted else OK
        return outcome(
            status, expected={"ladders": attempted}, produced={"ladders": fetched},
            note=f"bid ladders {fetched} of {attempted}" if status == PARTIAL else None,
            lists=lists, ladders_enabled=bool(ladders.get("enabled", True)),
        )

    def _ipo_deep_dive_job(self) -> dict:
        """IPO T-1 deep dive + post-close re-read (PI Prospect P3, IPO-4a).
        Never raises: run_deep_dive_sweep() contains every stage failure and
        returns a summary either way. SA-036: an issue is produced when its
        verdict is stored (written now, or already there); an issue over the
        sweep's cap is not due. FIX-063: a closed issue whose final book NSE
        did not give is asked for again the next evening, so a run with only
        those left is partial, never failed."""
        from core.ipo.deep_dive import run_deep_dive_sweep

        _job_banner("IPO Deep Dive")
        try:
            result = run_deep_dive_sweep()
            logger.info(
                "[Scheduler] IPO deep dive — on=%s enabled=%s candidates=%d analysed=%d "
                "written=%d deduped=%d unread=%d no_final_book=%d errors=%d over_cap=%s "
                "skipped=%s pruned=%d",
                result.get("on"), result.get("enabled"), result.get("candidates", 0),
                result.get("analysed", 0), result.get("written", 0), result.get("deduped", 0),
                result.get("unread", 0), result.get("no_final_book", 0),
                result.get("errors", 0), result.get("over_cap"),
                result.get("skipped"), result.get("pruned", 0),
            )
        except Exception as exc:
            logger.error("[Scheduler] IPO deep dive FAILED: %s", exc, exc_info=True)
            _job_banner("IPO Deep Dive", done=True)
            return failed(exc)
        _job_banner("IPO Deep Dive", done=True)

        # The per-issue detail stays in the log.
        detail = {"on": result.get("on"), "enabled": result.get("enabled"),
                  **{k: int(result.get(k) or 0) for k in
                     ("candidates", "analysed", "written", "deduped", "unread",
                      "no_final_book", "errors")},
                  "over_cap": list(result.get("over_cap") or [])}
        if result.get("enabled") is False:
            return skipped("IPO_DEEP_DIVE_ENABLED is off", **detail)
        if result.get("error"):
            return outcome(FAILED, note=f"the sweep failed: {result['error']}", **detail)
        due = max(detail["candidates"] - len(detail["over_cap"]), 0)
        stored = detail["written"] + detail["deduped"]
        status = by_count(due, stored)
        if status == FAILED and detail["no_final_book"] == due:
            status = PARTIAL
        return outcome(
            status, expected={"issues": due}, produced={"issues": stored},
            note=(f"{detail['errors']} error(s), {detail['unread']} unread, "
                  f"{detail['no_final_book']} without a final book" if status != OK else None),
            **detail,
        )

    def _morning_brief_job(self) -> dict:
        """Morning brief (spec §7): run_morning_brief() never raises and skips
        non-trading days internally. SA-036: one brief due per active user."""
        from core.delivery.brief import run_morning_brief

        _job_banner("Morning Brief")
        try:
            result = run_morning_brief()
            logger.info("[Scheduler] Morning brief — %s", result)
        except Exception as exc:
            logger.error("[Scheduler] Morning brief FAILED: %s", exc, exc_info=True)
            _job_banner("Morning Brief", done=True)
            return failed(exc)
        _job_banner("Morning Brief", done=True)
        if result.get("status") == "not_trading_day":
            return skipped("not a trading day")
        due, built = int(result.get("users_due") or 0), int(result.get("users") or 0)
        produced = {"briefs": built}
        if result.get("queued"):          # FIX-058: waiting in the outbox, not sent
            produced["queued"] = int(result["queued"])
        return outcome(by_count(due, built), expected={"briefs": due},
                       produced=produced, date=result.get("date"))

    def _weekly_review_job(self) -> dict:
        """Weekly review + index-constituent diff (spec §7 / §10 Phase C).
        SA-036: one review due per active user; partial when an index could
        not be read."""
        from core.delivery.index_watch import run_index_watch
        from core.delivery.weekly import run_weekly_review

        _job_banner("Weekly Review + Index Watch")
        idx: dict | None = None
        idx_error: Exception | None = None
        try:
            idx = run_index_watch()
            logger.info("[Scheduler] Index watch — %s", idx)
        except Exception as exc:
            idx_error = exc
            logger.error("[Scheduler] Index watch FAILED: %s", exc, exc_info=True)
        try:
            result = run_weekly_review()
            logger.info("[Scheduler] Weekly review — %s", result)
        except Exception as exc:
            logger.error("[Scheduler] Weekly review FAILED: %s", exc, exc_info=True)
            _job_banner("Weekly Review + Index Watch", done=True)
            return failed(exc, index_watch=idx)
        _job_banner("Weekly Review + Index Watch", done=True)

        due, built = int(result.get("users_due") or 0), int(result.get("users") or 0)
        status = by_count(due, built)
        degraded = list((idx or {}).get("degraded") or [])
        index_note = (f"index watch raised {type(idx_error).__name__}" if idx is None
                      else f"indices not read: {', '.join(degraded)}" if degraded else "")
        if status == OK and index_note:
            status = PARTIAL
        produced = {"reviews": built}
        if result.get("queued"):          # FIX-058: waiting in the outbox, not sent
            produced["queued"] = int(result["queued"])
        return outcome(
            status, expected={"reviews": due}, produced=produced,
            error_type=type(idx_error).__name__ if idx_error else None,
            note=index_note or None, index_watch=idx, date=result.get("date"),
        )

    def _daily_review_job(self) -> dict:
        """
        Review the previous trading session for all configured tickers.
        Holiday-aware (AUD-051): the day after a weekday NSE holiday reviews
        the last real session, not the holiday. The harvest has an aggregate
        budget (300 s x tickers); if it expires, the finished reviews stand,
        stragglers are logged, and the pipeline below still runs (AUD-084 —
        a slow day must not kill the trading day).
        After the reviews, the Compass portfolio pipeline runs event-triggered
        (AUD-043) — advisor → autopilot → value point → digest.

        SA-004: every required ticker gets exactly one outcome (completed,
        degraded, data_gated, skipped or failed; see review_outcomes). Only a
        review that wrote its feedback entry is output, so a missing input, a
        gate stop, an exception or an unfinished review leaves the cohort
        incomplete, and the zero- and partial-output alerts see it.
        """
        from core.intelligence.rl.workflows import review_outcomes as ro
        from core.intelligence.rl.workflows.daily_review import run_daily_review
        from core.intelligence.rl.nse_calendar import now_ist, trading_days_ago

        review_date = trading_days_ago(now_ist().date(), 1)
        date_iso = review_date.isoformat()

        # SA-004: the required cohort is each enabled ticker once. A duplicate
        # managed entry used to review the same session twice and count twice.
        ticker_entries: list[dict] = []
        duplicates: list[str] = []
        seen: set[str] = set()
        for entry in get_active_tickers_with_sector():
            key = str(entry["sym"]).strip().upper()
            if key in seen:
                duplicates.append(entry["sym"])
                continue
            seen.add(key)
            ticker_entries.append(entry)
        try:
            excluded = get_disabled_tickers()
        except Exception as exc:
            logger.warning("[Scheduler] Could not list disabled tickers: %s", exc)
            excluded = []

        _job_banner(f"RL Daily Review — {date_iso} ({len(ticker_entries)} tickers)")
        logger.info(
            "[Scheduler] Active tickers for this run: %s",
            [e["sym"] for e in ticker_entries],
        )
        if duplicates:
            logger.warning("[Scheduler] Duplicate managed tickers, reviewed once: %s", duplicates)

        max_w = getattr(settings, "RL_SCHEDULER_MAX_WORKERS", 1)
        logger.info("[Scheduler] Running with max_workers=%d", max_w)

        def _review_one(entry: dict) -> tuple[str, str, dict | None, Exception | None]:
            t = entry["sym"]
            s = entry.get("sector", "automobile")
            try:
                result = run_daily_review(t, review_date, sector=s)
                return t, s, result, None
            except Exception as exc:
                return t, s, None, exc

        # SA-004: one outcome per required ticker, keyed by the entry's symbol.
        outcomes: dict[str, ro.ReviewOutcome] = {}
        stragglers: list[str] = []         # still running at the budget
        not_started: list[str] = []        # cancelled at the budget (SA-004 review I2)
        # F5: how many reviews actually saw company news. Reviews that early-return
        # (no envelope / no actual close) never reach the news fetch and report no
        # flag — they count as neither, so the ratio stays honest.
        news_fetched = 0
        news_blind = 0
        # F2: of the blind reviews, how many were given market-wide macro context
        # instead of nothing. Separates "rescued" from "truly context-less" for
        # the 20-trading-day miss-taxonomy comparison.
        news_macro_rescued = 0

        def _harvest(future, entry: dict) -> None:
            nonlocal news_fetched, news_blind, news_macro_rescued
            sym = entry["sym"]
            try:
                ticker, sector, summary, err = future.result()
            except Exception as exc:          # cancelled, or _review_one broke
                outcomes[sym] = ro.classify(sym, date_iso, None, exc)
                logger.error("[Scheduler] Unexpected error in daily review for %s: %s",
                             sym, exc, exc_info=exc)
                return
            outcome = ro.classify(sym, date_iso, summary, err)
            outcomes[sym] = outcome
            if err is not None:
                logger.error("[Scheduler] Daily review FAILED for %s: %s", ticker, err, exc_info=err)
                return
            if not isinstance(summary, dict):
                logger.error("[Scheduler] Daily review for %s — %s", ticker, outcome.reason)
                return
            news_flag = summary.get("news_available")
            if news_flag is True:
                news_fetched += 1
            elif news_flag is False:
                news_blind += 1
            if summary.get("macro_fallback_used") is True:
                news_macro_rescued += 1
            logger.info(
                "[Scheduler] %s %s sector=%s — outcome=%s status=%s direction=%s "
                "lessons=%s weights=v%s",
                ticker, review_date, sector, outcome.outcome,
                summary.get("status"),
                summary.get("direction_correct"),
                summary.get("lessons_added"),
                summary.get("weight_version"),
            )

        # AUD-084: the old "3-minute per-ticker timeout" was fiction —
        # as_completed only ever yields FINISHED futures, so result(timeout=)
        # never blocked. The only real cap is the aggregate as_completed budget,
        # and its TimeoutError rises from the GENERATOR, outside the old inner
        # try — on Tue 2026-07-14 it escaped, skipping the alerts and the
        # portfolio pipeline (13 reviews saved, 0 trades, zero alerts).
        # Contain it: harvest what finished, log the stragglers, always fall
        # through to the alert + pipeline tail. shutdown(wait=False) releases
        # this thread; a straggler finishing later still persists its review.
        executor = _cf.ThreadPoolExecutor(max_workers=max_w)
        try:
            futures = {
                executor.submit(_review_one, entry): entry
                for entry in ticker_entries
            }
            try:
                for future in _cf.as_completed(futures, timeout=300 * max(len(ticker_entries), 1)):
                    try:
                        _harvest(future, futures[future])
                    except Exception as exc:
                        logger.error("[Scheduler] Unexpected error in daily review: %s", exc, exc_info=True)
            except _cf.TimeoutError:
                # SA-004: a review that finished after the last yield still
                # counts; one still running is a timeout, not an absence.
                # SA-004 review I2: one not yet started is cancelled here, so
                # it never runs or writes; it reads `not started`, while a
                # running straggler (`timeout`) may still write later.
                for f, e in futures.items():
                    if e["sym"] in outcomes:
                        continue
                    if f.cancel():
                        not_started.append(e["sym"])
                        outcomes[e["sym"]] = ro.not_started(e["sym"])
                    elif f.done():
                        try:
                            _harvest(f, e)
                        except Exception as exc:
                            logger.error("[Scheduler] Unexpected error in daily review: %s",
                                         exc, exc_info=True)
                    else:
                        stragglers.append(e["sym"])
                        outcomes[e["sym"]] = ro.timed_out(e["sym"])
                logger.error(
                    "[Scheduler] Daily review harvest budget exhausted — %d still running "
                    "(may still write): %s; %d not started (cancelled): %s; continuing with "
                    "%d harvested reviews (AUD-084)",
                    len(stragglers), stragglers, len(not_started), not_started,
                    len(outcomes) - len(stragglers) - len(not_started),
                )
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        # F5: one aggregate line per run — the pre-fix baseline for the news
        # query work and the only place the blind rate is visible at a glance.
        logger.info(
            "[Scheduler] news_context: %d fetched / %d blind of %d reviewed "
            "(%d macro-rescued)",
            news_fetched, news_blind, news_fetched + news_blind, news_macro_rescued,
        )

        # SA-004: count the cohort. A second run for the same session (the day
        # after a weekday holiday) merges with the first rather than replacing it.
        # SA-036 (SA-004 review F1): the earlier record is read from a file, so
        # a record this code cannot merge must not stop the alerts and the
        # portfolio pipeline below. It is then counted as this run alone.
        required_syms = [e["sym"] for e in ticker_entries]
        try:
            record, detail = _count_review_cohort(
                date_iso, required_syms, outcomes, excluded, duplicates,
                previous=_previous_review_record())
        except Exception as exc:
            logger.warning(
                "[Scheduler] Could not merge the earlier run's record for %s (%s: %s); "
                "counting this run alone", date_iso, type(exc).__name__, exc)
            record, detail = _count_review_cohort(
                date_iso, required_syms, outcomes, excluded, duplicates, previous=None)

        try:
            # AUD-039: "all reviews failed but the job logged complete" must page.
            # SA-004: produced is the reviews that wrote feedback, not the calls
            # that returned.
            from core.delivery.ops_alerts import alert_job_zero_output
            alert_job_zero_output("daily_review", produced=record["produced"],
                                  expected=record["required"], detail=detail)
        except Exception:
            pass
        try:
            # AUD-090b: a partial day (13/16 on Tue 7/14) was invisible.
            from core.delivery.ops_alerts import alert_job_partial_output
            alert_job_partial_output("daily_review", produced=record["produced"],
                                     expected=record["required"], detail=detail)
        except Exception:
            pass

        # Compass: advisor + autopilot + digest run EVENT-TRIGGERED on review
        # completion (AUD-043 — this hook existed only on the HTTP path before;
        # the scheduled job never traded). Non-fatal: a pipeline failure must
        # never mark the reviews themselves as failed.
        pipeline = "failed"
        pipeline_error = ""
        pipeline_shortfall = ""
        try:
            from core.portfolio.pipeline import run_post_review_pipeline
            pipeline_result = run_post_review_pipeline(review_date)
            # SA-004: returning is not success; a malformed result is not ok.
            # SA-036 step D: a completed run that left holdings unadvised, or
            # a user's autopilot or value point undone, is partial.
            pipeline = ro.pipeline_status(pipeline_result)
            pipeline_shortfall = ro.pipeline_shortfall(pipeline_result)
            if pipeline == "malformed":
                pipeline_error = f"malformed result: {str(pipeline_result)[:200]}"
                logger.error("[Scheduler] Post-review portfolio pipeline returned a %s",
                             pipeline_error)
            elif pipeline_shortfall:
                logger.warning("[Scheduler] Post-review portfolio pipeline partial: %s",
                               pipeline_shortfall)
            else:
                logger.info("[Scheduler] Post-review portfolio pipeline: %s", pipeline_result)
        except Exception as exc:
            pipeline_error = str(exc)[:300]
            logger.error(
                "[Scheduler] Post-review portfolio pipeline FAILED (non-fatal): %s",
                exc, exc_info=True,
            )

        _job_banner("RL Daily Review", done=True)

        # AUD-090d / SA-036: the run's outcome; the wrapper records it for
        # GET /scheduler/status and the job_runs history. The record keeps
        # SA-004's own status word (empty when every ticker is disabled).
        return _review_outcome(
            record, detail, pipeline,
            pipeline_error=pipeline_error,
            pipeline_shortfall=pipeline_shortfall,
            stragglers=stragglers,
            not_started=not_started,
            news_fetched=news_fetched,     # F5 sensing telemetry
            news_blind=news_blind,
            news_macro_rescued=news_macro_rescued,   # F2 attribution telemetry
        )

    def _guest_book_job(self) -> dict:
        """FRESH-1: the guest books' reviews, forecasts and trades, apart from
        the main book's (guest_book.py). Skipped when there is no guest book."""
        from services.scheduler.python.guest_book import run_guest_book_day
        return run_guest_book_day()

    def _monthly_forecast_job(self) -> dict:
        """
        Generate fresh 30-day prediction envelopes on the 1st of each month.
        Runs the full 9-agent analysis per ticker — takes ~2 min/ticker.

        SA-036 (SA-003 review F1): the outcome names each withheld ticker. A
        ticker is withheld when its analysis abstained (the decision gate) or
        produced nothing (CLEAN-005); it has no envelope until next month's
        run or a restart's self-heal, so its reviews skip and its ADDs stay
        blocked meanwhile.
        """
        from core.intelligence.rl.workflows.generate_forecast import (
            InsufficientDataError,
            generate_forecast,
        )

        today = date.today()
        ticker_entries = get_active_tickers_with_sector()
        _job_banner(f"RL Monthly Forecast — {today.year}-{today.month:02d} ({len(ticker_entries)} tickers)")
        logger.info(
            "[Scheduler] Active tickers for this run: %s",
            [e["sym"] for e in ticker_entries],
        )
        built: list[str] = []
        withheld: list[str] = []
        failures: dict[str, str] = {}
        for entry in ticker_entries:
            ticker = entry["sym"]
            sector = entry.get("sector", "automobile")
            logger.info("[Scheduler] Generating forecast for %s (sector=%s) ...", ticker, sector)
            try:
                env = generate_forecast(ticker, sector=sector)
                built.append(ticker)
                logger.info(
                    "[Scheduler] Forecast OK: %s sector=%s cycle=%s horizon=%dd base=₹%.2f weights=v%d",
                    ticker, sector, env.cycle_id, len(env.daily_forecasts),
                    env.base_close, env.weight_version_used,
                )
            except AnalysisUnavailable:
                withheld.append(ticker)
                continue    # CLEAN-005: no envelope; logged and counted by the orchestrator
            except InsufficientDataError as exc:
                withheld.append(ticker)    # SA-003: the gate withheld it; logged below
                logger.error(
                    "[Scheduler] Monthly forecast FAILED for %s: %s", ticker, exc, exc_info=True
                )
            except Exception as exc:
                failures[ticker] = type(exc).__name__
                logger.error(
                    "[Scheduler] Monthly forecast FAILED for %s: %s", ticker, exc, exc_info=True
                )
        _job_banner("RL Monthly Forecast", done=True)

        if not ticker_entries:
            return skipped("no enabled ticker", month=f"{today.year}-{today.month:02d}")
        notes = [f"withheld: {', '.join(withheld)}" if withheld else "",
                 "failed: " + ", ".join(f"{t} ({e})" for t, e in failures.items())
                 if failures else ""]
        return outcome(
            by_count(len(ticker_entries), len(built)),
            expected={"envelopes": len(ticker_entries)}, produced={"envelopes": len(built)},
            error_type=next(iter(failures.values()), None),
            note="; ".join(n for n in notes if n) or None,
            month=f"{today.year}-{today.month:02d}", withheld=withheld, failed=failures,
        )

    def _calendar_update_job(self) -> dict:
        """Fetch NSE holidays for next year and hot-reload the calendar."""
        _job_banner("NSE Calendar Update (Dec 31 annual)")
        try:
            from core.intelligence.rl.calendar_updater import run_dec31_update
            shortfall = run_dec31_update()
            logger.info("[Scheduler] Calendar update complete")
        except Exception as exc:
            logger.error("[Scheduler] Calendar update FAILED: %s", exc, exc_info=True)
            _job_banner("NSE Calendar Update", done=True)
            return failed(exc)
        _job_banner("NSE Calendar Update", done=True)
        return outcome(PARTIAL if shortfall else OK, note=shortfall)

    def _macro_market_news_job(self) -> dict:
        """
        Macro news — market-hours run (9:00 / 12:00 / 15:00 IST weekdays).
        Queries Serper /news for real-time Nifty/market developments.
        Non-fatal: errors are logged but never crash the scheduler.
        """
        _job_banner("Macro News — Market Hours (9/12/15 IST)")
        try:
            from services.background.macro_news_fetcher import MacroNewsFetcher
            result = MacroNewsFetcher().fetch_and_review("market_hours")
            logger.info(
                "[Scheduler] Macro market-hours done — new_entries=%d iterations=%d",
                result.get("new_entries", 0), result.get("iterations", 0),
            )
        except Exception as exc:
            logger.error("[Scheduler] Macro market-hours FAILED: %s", exc, exc_info=True)
            _job_banner("Macro News — Market Hours", done=True)
            return failed(exc)
        _job_banner("Macro News — Market Hours", done=True)
        # A quiet market adds nothing new; that is not a shortfall.
        return outcome(OK, produced={"new_entries": int(result.get("new_entries") or 0)},
                       iterations=result.get("iterations"))

    def _macro_daily_news_job(self) -> dict:
        """
        Macro news — daily pre-market run (7:30 IST weekdays).
        Queries policy/RBI Serper news + NewsAPI top-headlines.
        Non-fatal: errors are logged but never crash the scheduler.
        """
        _job_banner("Macro News — Daily Policy/RBI (7:30 IST)")
        try:
            from services.background.macro_news_fetcher import MacroNewsFetcher
            result = MacroNewsFetcher().fetch_and_review("daily")
            logger.info(
                "[Scheduler] Macro daily done — new_entries=%d iterations=%d",
                result.get("new_entries", 0), result.get("iterations", 0),
            )
        except Exception as exc:
            logger.error("[Scheduler] Macro daily FAILED: %s", exc, exc_info=True)
            _job_banner("Macro News — Daily Policy/RBI", done=True)
            return failed(exc)
        _job_banner("Macro News — Daily Policy/RBI", done=True)
        return outcome(OK, produced={"new_entries": int(result.get("new_entries") or 0)},
                       iterations=result.get("iterations"))

    def _backup_job(self) -> dict:
        """Job 15 — nightly data/ backup (AUD-088, SA-007). Archive-creation
        and restore-drill failures raise so the EVENT_JOB_ERROR listener pages
        a human (SA-036's wrapper records them as failed first); a missing
        off-site copy only warns, and the watchdog's backup_recoverable check
        reports it. SA-036: partial when an off-site target is configured and
        the copy was not confirmed (with no target the local archive is the
        whole job), and partial when a file could not be archived (step C:
        a bad database is left out and named; every other file is in)."""
        from services.data.backup import run_backup_job
        from services.data.offsite import config_from_settings
        from services.data.stores import history
        from services.data.stores.store_sizes import record_store_sizes
        summary: dict = {}
        try:
            summary = run_backup_job()
        finally:
            # DATA-3: nothing leaves the volume unless this night's copy is confirmed off-site.
            history.run(backup_confirmed=bool(summary.get("offsite_confirmed")))
            record_store_sizes()        # DATA-1: after the rotation, also when the backup failed
        logger.info("[Scheduler] nightly backup done: offsite=%s bytes=%d",
                    summary.get("offsite_confirmed"), summary.get("bytes", 0))
        try:
            target = bool(config_from_settings().target)
        except Exception as exc:
            logger.warning("[Scheduler] off-site target unknown (non-fatal): %s", exc)
            target = True       # unknown: do not call a missing copy fine
        offsite = bool(summary.get("offsite_confirmed"))
        left_out = [e.get("path") for e in (summary.get("not_archived") or [])
                    if isinstance(e, dict)]
        notes = []
        if left_out:
            notes.append(f"not archived: {', '.join(map(str, left_out[:5]))}"
                         + (f" and {len(left_out) - 5} more" if len(left_out) > 5 else ""))
        if target and not offsite:
            notes.append(f"no confirmed off-site copy: {summary.get('offsite_reason')}")
        status = PARTIAL if notes else OK
        return outcome(
            status,
            produced={"archives": 1, "offsite_copies": int(offsite),
                      "files_not_archived": len(left_out)},
            note="; ".join(notes) or None,
            offsite_target=target, **summary,
        )

    def _universe_recompute_job(self) -> dict:
        """Job 16 — Atlas Universe recompute (C4). No-op unless ATLAS_ENABLED;
        recompute_universe() is hot-path safe (never raises)."""
        from core.portfolio.universe import recompute_universe
        result = recompute_universe()
        logger.info("[Scheduler] universe recompute: %s", result)
        if result.get("status") == "disabled":
            return skipped("ATLAS_ENABLED is off")
        if result.get("status") != "ok":
            return outcome(FAILED, note=str(result.get("error") or result)[:300])
        return outcome(OK, produced={"instruments": int(result.get("instruments") or 0)},
                       detail=result)

    def _cost_rollup_job(self) -> dict:
        """Job 17 — Atlas cost-by-user rollup (C8, BP4). Dormant unless
        ATLAS_ENABLED; rollup_cost_by_user_day() is hot-path safe (never raises)."""
        from services.data.stores import atlas_store
        if not atlas_store.enabled():
            return skipped("ATLAS_ENABLED is off")
        from services.data.stores.log_store import rollup_cost_by_user_day
        result = rollup_cost_by_user_day()
        logger.info("[Scheduler] cost rollup: %s", result)
        if not result.get("day"):
            return outcome(FAILED, note="telemetry.db could not be opened")
        return outcome(OK, produced={"buckets": int(result.get("buckets") or 0)},
                       day=result.get("day"))

    def _retention_job(self) -> dict:
        """Job 18 — Atlas retention prune (C9). No-op unless ATLAS_ENABLED;
        run_retention() is hot-path safe (never raises). SA-036: partial when
        a store's prune failed."""
        from core.portfolio.retention import run_retention
        result = run_retention()
        logger.info("[Scheduler] retention prune: %s", result)
        if result.get("skipped"):
            return skipped(f"{result['skipped']}")
        broken = sorted(name for name, value in result.items() if value == "error")
        return outcome(PARTIAL if broken else OK,
                       note=f"prune failed: {', '.join(broken)}" if broken else None,
                       detail=result)

    def _ledger_cleanup_job(self) -> dict:
        """
        Downgrade stale single-ticker market-wide/sector-wide lessons weekly.
        Runs Monday at 3:30 am IST — well before any market activity.
        Non-fatal: failures per ticker are logged but never crash the scheduler.
        """
        from core.intelligence.rl.stores.ledger_propagator import (
            archive_stale_lessons,
            downgrade_stale_lessons,
        )
        from core.intelligence.rl.stores.prediction_store import PredictionStore

        sectors = _sector_lookup()

        tickers = _active_tickers()
        _job_banner(f"Weekly Ledger Cleanup — {len(tickers)} tickers")
        cleaned = 0
        lessons_modified = 0
        failures: dict[str, str] = {}
        for ticker in tickers:
            try:
                sector = sectors.get(ticker, "automobile")
                store = PredictionStore(ticker, sector=sector)
                ticker_ledger, sector_ledger, market_ledger = store.load_all_ledgers()

                n_market = downgrade_stale_lessons(market_ledger)
                n_sector = downgrade_stale_lessons(sector_ledger)
                # Also downgrade the ticker's own ledger — its lessons have only 1
                # contributing ticker by definition, so stale ones are eligible.
                n_ticker = downgrade_stale_lessons(ticker_ledger)

                # P3-16: Sync scope downgrades back to the ticker's own ledger.
                # When a shared lesson is downgraded, the ticker's own copy of the
                # same lesson (matched by pattern) must be updated too, otherwise
                # the ticker ledger and shared ledger are out of sync.
                shared_scope: dict[str, str] = {}
                for sl in sector_ledger.lessons:
                    shared_scope[sl.pattern] = sl.scope
                for ml in market_ledger.lessons:
                    shared_scope[ml.pattern] = ml.scope  # market takes precedence
                _rank = {"stock_specific": 0, "sector_wide": 1, "market_wide": 2}
                for tl in ticker_ledger.lessons:
                    new_scope = shared_scope.get(tl.pattern)
                    if new_scope and _rank.get(new_scope, 0) < _rank.get(tl.scope, 0):
                        logger.info(
                            "[Scheduler] %s: syncing lesson %s scope %s → %s "
                            "(shared ledger downgrade)",
                            ticker, tl.lesson_id, tl.scope, new_scope,
                        )
                        tl.scope = new_scope
                        n_ticker += 1

                # RL Intelligence Phase, Component 3 — archive stale, invalidated
                # lessons from the ticker's own ledger to its cold store.
                # Non-fatal per ticker: a failure here must never block the
                # scope-downgrade saves above.
                n_archived = 0
                try:
                    n_archived = archive_stale_lessons(
                        ticker_ledger, store._archived_lessons_path()
                    )
                    if n_archived:
                        n_ticker += n_archived
                except Exception as exc:
                    logger.warning(
                        "[Scheduler] Lesson archival failed for %s (non-fatal): %s",
                        ticker, exc, exc_info=True,
                    )

                if n_market:
                    store.save_market_ledger(market_ledger)
                if n_sector:
                    store.save_sector_ledger(sector_ledger)
                if n_ticker:
                    store.save_learning_ledger(ticker_ledger)

                total_modified = n_market + n_sector + n_ticker
                lessons_modified += total_modified
                if total_modified:
                    logger.info(
                        "[Scheduler] Ledger cleanup %s: %d lessons modified "
                        "(market=%d, sector=%d, ticker=%d, archived=%d)",
                        ticker, total_modified, n_market, n_sector, n_ticker, n_archived,
                    )

                # Weekly dossier distillation (knowledge layer) — same cadence as
                # stale-lesson cleanup; non-fatal per ticker.
                try:
                    from core.config import settings as _settings
                    if getattr(_settings, "RL_DOSSIER_ENABLED", True):
                        from core.intelligence.rl.agents.dossier_curator import distill_dossier
                        dossier = store.load_dossier()
                        if dossier is not None:
                            store.save_dossier(distill_dossier(dossier))
                            logger.info("[Scheduler] Distilled dossier for %s", ticker)
                except Exception as exc:
                    logger.warning("[Scheduler] Dossier distillation failed for %s: %s", ticker, exc)
                cleaned += 1
            except Exception as exc:
                failures[ticker] = type(exc).__name__
                logger.warning("[Scheduler] Ledger cleanup failed for %s: %s", ticker, exc, exc_info=True)
        _job_banner("Weekly Ledger Cleanup", done=True)
        if not tickers:
            return skipped("no enabled ticker")
        return outcome(
            by_count(len(tickers), cleaned),
            expected={"tickers": len(tickers)},
            produced={"tickers": cleaned, "lessons_modified": lessons_modified},
            error_type=next(iter(failures.values()), None),
            note=("failed: " + ", ".join(f"{t} ({e})" for t, e in failures.items())
                  if failures else None),
            failed=failures,
        )

    def _audit_nightly_job(self) -> dict:
        """Grade matured calls, then check the breach rules.

        Never raises: the auditor must not be able to take down the scheduler
        it shares a process with. SA-036: failed when grading raised; partial
        when a matured call could not be priced or the breach check raised.
        """
        from datetime import date as _d
        _job_banner("Audit — nightly grading")
        try:
            summary = grade_due(_d.today())
            logger.info("[Scheduler] audit graded %s row(s): %s; size-matched: %s",
                        summary.get("graded"), summary.get("lanes"), summary.get("size"))
            # The auditor is itself watched (design section 8.1). "Expected" is
            # the rows that SHOULD have graded — matured and attempted — so a
            # run where prices are failing surfaces as a partial output rather
            # than as a quietly smaller report. Rows not yet matured are not
            # counted: they are not a failure.
            from core.delivery.ops_alerts import alert_job_partial_output
            produced = int(summary.get("graded", 0))
            expected = produced + int(summary.get("skipped_unpriceable", 0))
            alert_job_partial_output("audit_nightly", produced, expected)

            # Persist the run summary so the watchdog can tell "graded nothing
            # because there was nothing to do" from "graded nothing because it
            # is broken". alert_job_partial_output cannot: it returns early
            # when expected == 0, and on 2026-08-07 graded=0 AND
            # skipped_unpriceable=0, so the 0/119 run raised no alert at all.
            try:
                from core.audit.store import AuditOutcomeStore
                from core.utils.atomic_io import atomic_write_json
                atomic_write_json(_AUDIT_SUMMARY_PATH, {
                    "date": _d.today().isoformat(),
                    "graded": produced,
                    "already_present": int(summary.get("already_present", 0)),
                    "skipped_unpriceable": int(summary.get("skipped_unpriceable", 0)),
                    "pending_rows": len(AuditOutcomeStore().load_all()),
                }, indent=None)
            except Exception as exc:
                logger.warning("[Scheduler] audit summary persist failed: %s", exc)
        except Exception as exc:
            logger.warning("[Scheduler] audit grading failed: %s", exc, exc_info=True)
            _job_banner("Audit — nightly grading", done=True)
            return failed(exc)

        breach_error: Exception | None = None
        breaches: list = []
        try:
            report = build_audit_report()
            breaches = evaluate_breaches(report)
            if breaches:
                logger.warning("[Scheduler] audit breaches: %s",
                               [b["rule"] for b in breaches])
            else:
                logger.info("[Scheduler] audit verdict %s — no breaches",
                            report.get("verdict"))
            # every night, breaches or not: one that ended is told too (ALERT-1)
            emit_breaches(breaches, readings(report))
        except Exception as exc:
            breach_error = exc
            logger.warning("[Scheduler] audit breach check failed: %s", exc, exc_info=True)
        # LEARN-1: then the written reasons of each sale and BUY dive are
        # judged. A record only: it changes neither the grades nor this
        # job's result.
        try:
            judged = judge_due(_d.today())
            logger.info("[Scheduler] reasons judged: %s", judged)
        except Exception as exc:
            logger.warning("[Scheduler] reason judging failed (non-fatal): %s", exc,
                           exc_info=True)
        _job_banner("Audit — nightly grading", done=True)

        status = by_count(expected, produced)
        if breach_error is not None and status == OK:
            status = PARTIAL
        notes = [f"{expected - produced} matured call(s) could not be priced"
                 if produced < expected else "",
                 f"breach check raised {type(breach_error).__name__}" if breach_error else ""]
        return outcome(
            status, expected={"graded": expected}, produced={"graded": produced},
            error_type=type(breach_error).__name__ if breach_error else None,
            note="; ".join(n for n in notes if n) or None,
            already_present=int(summary.get("already_present", 0)),
            breaches=[b.get("rule") for b in breaches if isinstance(b, dict)],
        )

    def _watchdog_job(self) -> dict:
        """Evaluate milestones + invariants and notify on transitions.

        Never raises: the watchdog must not take down the scheduler it shares
        a process with.
        """
        _job_banner("Operational watchdog")
        try:                    # DATA-2: before the checks, so that they see last night
            from core.ops.metrics_bridge import run_bridge
            run_bridge()
        except Exception as exc:
            logger.warning("[Scheduler] metrics bridge failed (the check names it): %s", exc)
        try:
            from core.ops.watchdog.runner import run_watchdog
            out = run_watchdog()
            logger.info("[Scheduler] watchdog evaluated=%s notified=%s levels=%s",
                        out["evaluated"], out["notified"], out["levels"])
        except Exception as exc:
            logger.error("[Scheduler] watchdog FAILED: %s", exc, exc_info=True)
            _job_banner("Operational watchdog", done=True)
            return failed(exc)
        self._tell_witness_status()
        _job_banner("Operational watchdog", done=True)
        produced = {"evaluated": int(out.get("evaluated") or 0),
                    "notified": int(out.get("notified") or 0)}
        if out.get("heartbeat") == "failed":      # FIX-057: Sunday's own message
            return outcome(PARTIAL, expected={"heartbeat": 1},
                           produced={**produced, "heartbeat": 0},
                           note="the Sunday heartbeat could not be sent",
                           levels=out.get("levels"))
        return outcome(OK, produced=produced, levels=out.get("levels"))

    @staticmethod
    def _tell_witness_status() -> None:
        """SA-041: ping the witness's status check unless the verdict is RED.
        A verdict that cannot be worked out is not pinged: silence is what
        tells the owner. Never raises."""
        try:
            from core.ops import status, witness
            if not (witness.ping_key() and status.enabled()):
                return
            verdict = status.build_status(running="ops_watchdog")["verdict"]
            logger.info("[Scheduler] ops status: %s", verdict)
            if verdict != status.RED:
                witness.status_not_red(verdict)
        except Exception as exc:
            logger.warning("[Scheduler] ops status not worked out (non-fatal): %s",
                           type(exc).__name__)

    def _provider_budget_job(self) -> dict:
        """SA-035 steps A and C: read what OpenRouter and Serper have left,
        record it, warn the owner when one runs low. Never raises. A dark read
        (failed, timed out, malformed, no key) is unknown, never 0: the run is
        failed when no balance was read, and partial when only some were or
        one was not stored."""
        _job_banner("Provider balance read")
        try:
            from core.ops.provider_budget import run_budget_read, run_serper_read
            reads = {"openrouter": run_budget_read()}
            if cfg("provider_budget.serper.enabled", fallback=True):
                reads["serper"] = run_serper_read()
        except Exception as exc:
            logger.error("[Scheduler] provider balance read FAILED: %s", exc, exc_info=True)
            _job_banner("Provider balance read", done=True)
            return failed(exc)
        _job_banner("Provider balance read", done=True)
        notes, error_type, read_ok, stored = [], None, 0, 0
        for name, out in reads.items():
            if out.get("status") != "ok":
                error_type = error_type or out.get("error_type")
                notes.append(f"{name} balance unknown ({out.get('error_type')}), not 0")
                continue
            read_ok += 1
            if out.get("stored"):
                stored += 1
            else:
                notes.append(f"{name} reading not stored")
            if name == "openrouter" and out.get("remaining") is None:
                notes.append("openrouter: the key has no limit, remaining unknown")
            if out.get("notice"):
                notes.append(f"{name} {out['notice']} notice")
        status = FAILED if not read_ok else OK if stored == len(reads) else PARTIAL
        keep = ("status", "error_type", "remaining", "limit", "spend_per_day",
                "runway_days", "notice", "notified")
        return outcome(status, expected={"readings": len(reads)},
                       produced={"readings": stored}, error_type=error_type,
                       note="; ".join(notes) or None,
                       **{name: {k: out.get(k) for k in keep} for name, out in reads.items()})

    def _watch_report_job(self) -> dict:
        """PR-034: the Sunday report on every open production watch, to the
        owner only. Never raises, like the watchdog. SA-036: partial when
        there were watches to report and the report was neither delivered nor
        queued (FIX-058: the counts say which)."""
        _job_banner("Production watch report")
        try:
            from core.ops.watchdog.report import run_watch_report
            out = run_watch_report()
            logger.info("[Scheduler] watch report listed=%s delivered=%s queued=%s counts=%s",
                        out["listed"], out["delivered"], out.get("queued"), out["counts"])
        except Exception as exc:
            logger.error("[Scheduler] watch report FAILED: %s", exc, exc_info=True)
            _job_banner("Production watch report", done=True)
            return failed(exc)
        _job_banner("Production watch report", done=True)
        listed, delivered = int(out.get("listed") or 0), bool(out.get("delivered"))
        queued = bool(out.get("queued"))
        status = PARTIAL if listed and not (delivered or queued) else OK
        produced = {"watches": listed, "delivered": int(delivered)}
        if queued:
            produced["queued"] = 1
        return outcome(status, produced=produced,
                       note="the report was not delivered" if status == PARTIAL else None,
                       counts=out.get("counts"))

    def _scorecard_monthly_job(self) -> dict:
        """
        Build + persist the previous month's RL scorecard (agent vs control
        LLM vs naive baselines, spec 2026-06-12). Runs on the 1st of every
        month at 2:00 am IST — by then the previous month is fully closed
        out (the last daily review already ran).
        Non-fatal: any failure is logged and the scheduler continues.
        SA-036: failed when the scorecard was not saved; partial when the
        Learning Evidence report was not built or its email not accepted.
        CLEAN-003: with rl.learning_diagnostics_enabled off, neither is built
        and the money-side audit is mailed alone.
        """
        if not settings.RL_LEARNING_DIAGNOSTICS_ENABLED:
            return self._monthly_audit_mail()
        from core.intelligence.rl.eval.scorecard import (
            build_scorecard,
            save_scorecard,
            _previous_month,
        )

        today = date.today()
        current_month = f"{today.year}-{today.month:02d}"
        month = _previous_month(current_month)

        _job_banner(f"Monthly Scorecard — {month}")
        scorecard_error: Exception | None = None
        evidence_error: Exception | None = None
        sent = False
        verdict = None
        try:
            sc = build_scorecard(month)
            path = save_scorecard(sc)
            logger.info("[Scheduler] Scorecard for %s saved to %s", month, path)
        except Exception as exc:
            scorecard_error = exc
            logger.warning("[Scheduler] Monthly scorecard build failed for %s: %s", month, exc, exc_info=True)

        # Learning Evidence Report (self-ablation experiment, design 2026-07-19):
        # did the adaptive layer beat frozen-base weights this month? Emailed so
        # the verdict (INERT / BENEFICIAL / HARMFUL / UNPROVEN) is seen, not
        # just archived. Failure here never breaks the scorecard job.
        try:
            from core.intelligence.rl.eval.learning_evidence import (
                build_learning_evidence,
                render_report,
                save_report,
            )
            from core.delivery.channels import send_email

            report = build_learning_evidence([month])
            verdict = report.get("verdict")
            json_path, _txt_path = save_report(report)
            logger.info(
                "[Scheduler] Learning evidence for %s: %s — saved to %s",
                month, report["verdict"], json_path,
            )
            body = render_report(report)
            # Verification layer (2026-08-07): the money-side auditor rides the
            # same envelope — one monthly report, not two. A failure here must
            # never cost us the Learning Evidence email.
            try:
                body += render_audit_section(build_audit_report())
                body += reasons_mail_section()
            except Exception as audit_exc:
                logger.warning("[Scheduler] audit section failed (non-fatal): %s",
                               audit_exc)
            sent = send_email(
                subject=f"[StockAgent] Learning Evidence {month}: {report['verdict']}",
                body=body,
            )
            if not sent:
                # SA-006: a direct send has no outbox row, retry or dead letter;
                # this line is the only trace. The channel logged the reason.
                logger.warning(
                    "[Scheduler] Learning Evidence email for %s was NOT accepted by "
                    "the email transport (see the [delivery] line for the reason); "
                    "the report is saved at %s", month, json_path)
        except Exception as exc:
            evidence_error = exc
            logger.warning(
                "[Scheduler] Learning evidence build failed for %s: %s", month, exc, exc_info=True
            )
        _job_banner(f"Monthly Scorecard — {month}", done=True)
        if scorecard_error is not None:
            return failed(scorecard_error, month=month, evidence_verdict=verdict)
        status = OK if evidence_error is None and sent else PARTIAL
        note = (f"the Learning Evidence report raised {type(evidence_error).__name__}"
                if evidence_error is not None
                else "the Learning Evidence email was not accepted" if not sent else None)
        return outcome(
            status, produced={"scorecards": 1, "evidence_emails": int(bool(sent))},
            error_type=type(evidence_error).__name__ if evidence_error else None,
            note=note, month=month, evidence_verdict=verdict,
        )

    def _monthly_audit_mail(self) -> dict:
        """
        The money-side audit alone (CLEAN-003), sent monthly. It covers every
        graded call to date, so it names the day it is sent, not a month.
        failed when the report cannot be built; partial when the mail is not
        accepted.
        """
        from core.delivery.channels import send_email

        today = date.today().isoformat()
        _job_banner(f"Monthly Audit — {today}")
        try:
            report = build_audit_report()
            sent = send_email(
                subject=f"[StockAgent] Monthly audit, record to date {today}: {report['verdict']}",
                body=render_audit_section(report) + reasons_mail_section(),
            )
        except Exception as exc:
            logger.warning("[Scheduler] Monthly audit of %s failed: %s", today, exc, exc_info=True)
            _job_banner(f"Monthly Audit — {today}", done=True)
            return failed(exc)
        if not sent:
            # SA-006: a direct send has no outbox row, retry or dead letter.
            logger.warning("[Scheduler] Monthly audit email of %s was NOT accepted by the "
                           "email transport (see the [delivery] line for the reason)", today)
        _job_banner(f"Monthly Audit — {today}", done=True)
        return outcome(
            OK if sent else PARTIAL, produced={"audit_emails": int(bool(sent))},
            note=None if sent else "the audit email was not accepted",
        )

    def _event_ingest_job(self) -> dict:
        """
        Weekly NSE event-driven dossier ingestion (spec 2026-06-12, section 6).
        Runs Saturdays at 10:00 am IST — after Friday's filings have settled.
        Gated on RL_EVENT_INGEST_ENABLED; non-fatal per ticker (mirrors
        `_ledger_cleanup_job`'s loop style).
        """
        from core.intelligence.rl.agents.event_ingestor import EventIngestor

        if not getattr(settings, "RL_EVENT_INGEST_ENABLED", True):
            return skipped("RL_EVENT_INGEST_ENABLED is off")

        sectors = _sector_lookup()

        tickers = _active_tickers()
        _job_banner(f"Weekly Event Ingestion — {len(tickers)} tickers")
        total = 0
        done_tickers = 0
        failures: dict[str, str] = {}
        for ticker in tickers:
            try:
                sector = sectors.get(ticker, "automobile")
                count = EventIngestor().run(ticker, sector)
                total += count
                done_tickers += 1
                logger.info(
                    "[Scheduler] Event ingest %s sector=%s — ingested=%d", ticker, sector, count,
                )
            except Exception as exc:
                failures[ticker] = type(exc).__name__
                logger.warning("[Scheduler] Event ingest failed for %s: %s", ticker, exc, exc_info=True)
        logger.info("[Scheduler] Weekly event ingestion complete — total ingested=%d", total)
        try:
            # AUD-039: a genuinely quiet week can produce 0 too — one deduped
            # push beats the silent 100%-LLM-failure day (2026-07-11).
            from core.delivery.ops_alerts import alert_job_zero_output
            alert_job_zero_output("event_ingestion", produced=total, expected=len(tickers))
        except Exception:
            pass
        _job_banner("Weekly Event Ingestion", done=True)
        if not tickers:
            return skipped("no enabled ticker")
        # A quiet week ingests nothing new; a ticker that raised is the shortfall.
        return outcome(
            by_count(len(tickers), done_tickers),
            expected={"tickers": len(tickers)},
            produced={"tickers": done_tickers, "events": total},
            error_type=next(iter(failures.values()), None),
            note=("failed: " + ", ".join(f"{t} ({e})" for t, e in failures.items())
                  if failures else None),
            failed=failures,
        )

    def _research_loop_job(self) -> dict:
        """
        Weekly active research of dossier open_questions (spec 2026-06-13,
        section 5). Runs Saturdays at 11:00 am IST — one hour after event
        ingestion, so freshly-raised questions are immediately researchable.
        Gated on RL_RESEARCH_LOOP_ENABLED; non-fatal per ticker (mirrors
        `_event_ingest_job`'s loop style).
        """
        from core.intelligence.rl.agents.question_researcher import QuestionResearcher

        if not getattr(settings, "RL_RESEARCH_LOOP_ENABLED", True):
            return skipped("RL_RESEARCH_LOOP_ENABLED is off")

        sectors = _sector_lookup()

        tickers = _active_tickers()
        _job_banner(f"Weekly Research Loop — {len(tickers)} tickers")
        answered = expired = 0
        done_tickers = 0
        failures: dict[str, str] = {}
        for ticker in tickers:
            try:
                sector = sectors.get(ticker, "automobile")
                result = QuestionResearcher().run(ticker, sector)
                answered += result.get("answered", 0)
                expired += result.get("expired", 0)
                done_tickers += 1
                logger.info(
                    "[Scheduler] Research %s sector=%s — selected=%d answered=%d "
                    "partial=%d expired=%d", ticker, sector,
                    result.get("selected", 0), result.get("answered", 0),
                    result.get("partial", 0), result.get("expired", 0),
                )
            except Exception as exc:
                failures[ticker] = type(exc).__name__
                logger.warning("[Scheduler] Research loop failed for %s: %s", ticker, exc, exc_info=True)
        logger.info(
            "[Scheduler] Weekly research loop complete — answered=%d expired=%d",
            answered, expired)
        _job_banner("Weekly Research Loop", done=True)
        if not tickers:
            return skipped("no enabled ticker")
        return outcome(
            by_count(len(tickers), done_tickers),
            expected={"tickers": len(tickers)},
            produced={"tickers": done_tickers, "answered": answered, "expired": expired},
            error_type=next(iter(failures.values()), None),
            note=("failed: " + ", ".join(f"{t} ({e})" for t, e in failures.items())
                  if failures else None),
            failed=failures,
        )

    def _company_events_job(self, slot: str) -> dict:
        """
        Company-event feed run: NSE filings and company news for every held,
        watched and shelf stock, typed and stored (core/events). Weekdays at
        08:15 and 18:30 IST; skips NSE holidays. run_event_feed never raises,
        so this job is non-fatal by construction. SA-036: the feed's own
        status (ok, partial, failed) is the run's; its switch and a holiday
        are gates.
        """
        from core.events.feed import run_event_feed
        from core.intelligence.rl.nse_calendar import is_trading_day, now_ist

        today = now_ist().date()
        if not is_trading_day(today):
            logger.info("[Scheduler] Company events %s skipped: %s is not a trading day",
                        slot, today)
            return skipped(f"{today} is not a trading day")
        _job_banner(f"Company Events ({slot})")
        rec = run_event_feed(slot)
        _job_banner(f"Company Events ({slot})", done=True)
        detail = dict(
            status=rec.get("status"),
            symbols_tracked=rec.get("symbols_tracked"),
            symbols_used=rec.get("symbols_used"),
            symbols_over_cap=rec.get("symbols_over_cap"),
            identity_skipped=len(rec.get("identity_skipped") or {}),
            news_queries_used=rec.get("news_queries_used"),
            news_run_budget=rec.get("news_run_budget"),
            news_failed=len(rec.get("news_failed") or {}),
            items_new=rec.get("items_new"),
            events_stored=rec.get("events_stored"),
            llm_calls=rec.get("llm_calls"),
            llm_failed=rec.get("llm_failed"),
            ingest=rec.get("ingest"),
            error=rec.get("error"),
        )
        feed_status = rec.get("status")
        if feed_status == "disabled":
            return skipped("the event feed is switched off", detail=detail)
        status = {"ok": OK, "partial": PARTIAL}.get(feed_status, FAILED)
        return outcome(
            status,
            produced={"symbols": int(rec.get("symbols_used") or 0),
                      "events": int(rec.get("events_stored") or 0)},
            note=(str(rec.get("error") or f"feed status {feed_status!r}")
                  if status == FAILED else None),
            detail=detail,
        )

    def _preopen_shock_check_job(self) -> dict:
        """
        Pre-open sanity check (Living Envelope, RL Phase 2.5, Component 3).
        Runs weekdays at 08:45 IST — before the 09:15 am NSE open.

        Market-level: one Serper search + one FAST-tier LLM call total
        (NOT per ticker). Gated internally by RL_PREOPEN_CHECK_ENABLED;
        run_preopen_check() never raises, so this job is non-fatal by
        construction.
        """
        from core.intelligence.rl.workflows.preopen_check import run_preopen_check

        _job_banner("Pre-open Shock Check")
        try:
            result = run_preopen_check()
            if result.get("skipped"):
                logger.info("[Scheduler] Pre-open check skipped: %s", result["skipped"])
            else:
                logger.info(
                    "[Scheduler] Pre-open check — severity=%.2f direction=%s "
                    "flagged=%s reforecasts=%s",
                    result.get("severity", 0.0), result.get("direction", "neutral"),
                    result.get("flagged", []), result.get("reforecasts", []),
                )
                if result.get("reforecasts"):
                    try:
                        from datetime import date as _date
                        from core.delivery.alerts import AlertEvent, emit_alerts_broadcast
                        emit_alerts_broadcast(   # AUD-015
                            [AlertEvent(
                                date=_date.today().isoformat(),
                                kind="preopen_reforecast", symbol=t,
                                message=f"overnight shock re-forecast "
                                        f"(severity {result.get('severity', 0.0):.2f}, "
                                        f"{result.get('direction', 'neutral')})",
                                severity="critical")
                             for t in result["reforecasts"]],
                            title="Pre-open shock re-forecasts",
                        )
                    except Exception as exc:
                        logger.warning(
                            "[Scheduler] preopen alert emit failed (non-fatal): %s", exc)
        except Exception as exc:
            logger.error("[Scheduler] Pre-open shock check FAILED: %s", exc, exc_info=True)
            _job_banner("Pre-open Shock Check", done=True)
            return failed(exc)
        _job_banner("Pre-open Shock Check", done=True)
        if result.get("skipped"):
            return skipped(str(result["skipped"]))
        return outcome(
            OK,
            produced={"flagged": len(result.get("flagged") or []),
                      "reforecasts": len(result.get("reforecasts") or [])},
            severity=result.get("severity"), direction=result.get("direction"),
        )

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def start(self, gap: Gap | None = None) -> None:
        """
        Start the BackgroundScheduler daemon thread.
        Non-blocking — returns immediately; jobs fire at their scheduled times.
        `gap`: the time before this in which no scheduler ran; None: not known,
        and the jobs count from now (SA-037, catch_up.py).
        """
        if not settings.SCHEDULER_ENABLED:
            logger.warning(
                "[Scheduler] SCHEDULER_ENABLED=false — set it to true to activate. "
                "Jobs will NOT run."
            )
            return
        if not settings.SCHEDULER_CATCH_UP_ENABLED:
            gap = None
        missed = []
        if gap is not None:
            try:
                missed = catch_up.prepare(self._scheduler, gap)
            except Exception as exc:
                logger.error("[Scheduler] The catch-up failed, what was missed is not run: %s",
                             exc, exc_info=True)
        try:
            self._scheduler.start()
            logger.info("[Scheduler] BackgroundScheduler started — %d jobs registered", len(self._scheduler.get_jobs()))
        except Exception as exc:
            logger.error("[Scheduler] Failed to start: %s", exc, exc_info=True)
            return
        if gap is not None:
            try:
                catch_up.tell(missed, gap)
            except Exception as exc:
                logger.error("[Scheduler] What was missed is not told: %s", exc, exc_info=True)

    def stop(self) -> None:
        """Gracefully shut down the scheduler (called on server exit)."""
        try:
            if self._scheduler.running:
                self._scheduler.shutdown(wait=False)
                logger.info("[Scheduler] Stopped cleanly")
        except Exception as exc:
            logger.warning("[Scheduler] Stop error (non-fatal): %s", exc)

    def alive(self) -> bool:
        """Do jobs still start? The scheduler runs, and so does the one thread
        that starts them: APScheduler goes on saying "running" when that
        thread has died (SA-029)."""
        thread = getattr(self._scheduler, "_thread", None)
        return bool(self._scheduler.running and thread is not None and thread.is_alive())

    def run_now(self, tickers: list[str] | None = None) -> None:
        """Manually trigger an immediate analysis run (testing / ops override)."""
        from core.pipeline.orchestrator import AutomobileAgentOrchestrator
        tickers_to_run = tickers or _active_tickers()
        orch = AutomobileAgentOrchestrator()
        for ticker in tickers_to_run:
            try:
                report = orch.analyse(ticker)
                logger.info(
                    "[Scheduler] run_now %s — verdict=%s score=%.3f",
                    ticker, report.verdict, report.final_score,
                )
            except AnalysisUnavailable:
                continue    # CLEAN-005: logged and counted by the orchestrator
            except Exception as exc:
                logger.error("[Scheduler] run_now FAILED for %s: %s", ticker, exc)

    def status(self) -> dict:
        """Return a status dict for health checks and the /scheduler/status endpoint."""
        from services.data.stores.score_store import ScoreStore
        store = ScoreStore()
        jobs = self._scheduler.get_jobs() if self._scheduler else []
        return {
            "enabled":          settings.SCHEDULER_ENABLED,
            "running":          self._scheduler.running if self._scheduler else False,
            "feedback_cron":    settings.FEEDBACK_CRON,
            "tickers":          _active_tickers(),
            "db_total_runs":    store.total_runs(),
            "db_ticker_count":  store.ticker_count(),
            "jobs": [
                {
                    "id":      j.id,
                    "name":    j.name,
                    "next_run": j.next_run_time.isoformat() if j.next_run_time else None,
                }
                for j in jobs
            ],
        }


def registered_triggers() -> dict[str, object]:
    """job id -> the trigger the scheduler gives it, for every job this
    configuration registers; a job its switch leaves out is absent (SA-041).
    Builds a scheduler and never starts it, so no thread and no job runs."""
    built = AutomobileScheduler()._scheduler
    logger.info("[Scheduler] job times read for the status report; no scheduler was started")
    return {job.id: job.trigger for job in built.get_jobs()}
