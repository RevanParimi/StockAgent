"""
services/scheduler/python/review_runs.py
========================================
The daily review's run record, whoever ran it (SA-036 step D).

The 16:30 job (`scheduler._daily_review_job`) is recorded by the job wrapper
(job_runs.RecordedJob). A review run by hand records itself here, as a run
of the same job id with no scheduled time:

- POST /scheduler/daily-review and POST /scheduler/backfill
  (scheduler_api._review_task), which also run the portfolio pipeline for
  their last date;
- the startup self-heal (server._self_heal_rl), which runs no pipeline.

Each date such a run reviewed is one `rl_daily_review` run: a history row in
telemetry.db whose note names who ran it, and SA-004's record of that
session. When the last-run view holds the same session, the rerun merges
into it: the tickers it reviewed are counted again (a feedback entry from
either run stands), the others keep their standing outcome. A rerun of an
older session than the view's writes its history row only, so the next
scheduled run still finds the latest session to merge with.

The after-run hooks (SA-042's witness, SA-034's checks) are for scheduled
runs; a manual run does not call them.

Nothing here raises: recording a rerun must not break the rerun.
"""
from __future__ import annotations

import logging
from datetime import date

from core.intelligence.rl.workflows import review_outcomes as ro
from services.data.stores.job_outcomes import (
    FAILED,
    OK,
    PARTIAL,
    SKIPPED_BY_GATE,
    record_job_run,
)
from services.scheduler.python.job_runs import outcome

logger = logging.getLogger(__name__)

REVIEW_JOB_ID = "rl_daily_review"
SCHEDULED = "scheduled"

# SA-004's own status word as a job run's status. empty means every managed
# ticker is disabled: the owner's list stopped it.
REVIEW_RUN_STATUS = {"ok": OK, "partial": PARTIAL, "failed": FAILED,
                     "empty": SKIPPED_BY_GATE}


def previous_review_record() -> dict | None:
    """The last daily-review record from the last-run view, for SA-004's
    same-session merge: SA-036's entry keeps it under `detail`; a record
    written before SA-036 sits under the old key, `daily_review`. None when
    there is none or the view cannot be read."""
    try:
        from services.data.stores.job_outcomes import load_job_outcomes
        view = load_job_outcomes()
        entry = view.get(REVIEW_JOB_ID)
        if isinstance(entry, dict) and isinstance(entry.get("detail"), dict):
            return entry["detail"]
        legacy = view.get("daily_review")
        return legacy if isinstance(legacy, dict) else None
    except Exception as exc:
        logger.warning("[review_runs] Could not read the previous review outcome: %s", exc)
        return None


def count_review_cohort(date_iso: str, required: list[str], outcomes: dict,
                        excluded: list[str], duplicates: list[str],
                        previous: object, *, carry_unattempted: bool = False,
                        label: str = "Daily review") -> tuple[dict, str]:
    """SA-004's cohort record and missing-detail line, and the summary log
    line. Raises only on an earlier record it cannot merge; with
    previous=None it reads nothing from a file."""
    record = ro.summarize(date_iso, required, outcomes, excluded=excluded,
                          duplicates=duplicates, previous=previous,
                          carry_unattempted=carry_unattempted)
    detail = ro.missing_detail(record)
    logger.log(
        logging.INFO if record["cohort_complete"] else logging.WARNING,
        "[Scheduler] %s %s: %d/%d required outcomes (completed %d, degraded %d); "
        "skipped %d, data_gated %d, failed %d; attempted %d over %d run(s), retried %d; "
        "excluded %d, duplicates %d%s",
        label, date_iso, record["produced"], record["required"], record["completed"],
        record["degraded"], record["skipped"], record["data_gated"], record["failed"],
        record["attempted"], record["runs"], len(record["retried"]),
        len(record["excluded"]), len(record["duplicates"]),
        f" — missing: {detail}" if detail else "",
    )
    return record, detail


def review_outcome(record: dict, detail: str, pipeline: str, *, trigger: str = SCHEDULED,
                   pipeline_error: str = "", pipeline_shortfall: str = "",
                   **fields) -> dict:
    """The run's outcome for the job contract: SA-004's status word mapped
    to the four, the counts, a note naming what is missing and what the
    pipeline left undone, and the SA-004 record (with `fields`) as detail.
    A manual run's note starts with who ran it."""
    job_record = {
        **ro.with_pipeline(record, pipeline),
        "trigger": trigger,
        "pipeline_error": pipeline_error,
        "pipeline_shortfall": pipeline_shortfall,
        **fields,
    }
    status = REVIEW_RUN_STATUS.get(job_record["status"], FAILED)
    pipeline_note = ""
    if pipeline not in ("completed", "disabled", ro.PIPELINE_NOT_RUN):
        why = pipeline_error or pipeline_shortfall
        pipeline_note = f"pipeline {pipeline}" + (f": {why}" if why else "")
    if job_record["status"] == "empty":
        notes = ["every managed ticker is disabled"]
    else:
        notes = [f"missing: {detail}" if detail else "", pipeline_note]
    if trigger != SCHEDULED:
        notes.insert(0, f"manual: {trigger}")
    return outcome(
        status,
        expected={"reviews": record["required"]},
        produced={"reviews": record["produced"]},
        note="; ".join(n for n in notes if n) or None,
        detail=job_record,
    )


def _older_than(date_iso: str, other: object) -> bool:
    """True when `date_iso` is a session before `other`, an ISO date."""
    try:
        return date.fromisoformat(date_iso) < date.fromisoformat(str(other))
    except (TypeError, ValueError):
        return False


def record_manual_reviews(trigger: str, started_at: str,
                          by_date: dict[str, dict[str, ro.ReviewOutcome]], *,
                          pipeline_date: str | None = None,
                          pipeline: str = ro.PIPELINE_NOT_RUN,
                          pipeline_error: str = "",
                          pipeline_shortfall: str = "") -> list[dict]:
    """Record each date a manual run reviewed (`by_date`: review date ->
    {ticker: outcome}, only the tickers it reviewed) as one rl_daily_review
    run, oldest first. `pipeline` is the post-review pipeline's status for
    `pipeline_date`; the run's other dates did not run it. Returns the
    records written. Never raises."""
    recorded: list[dict] = []
    for date_iso in sorted(by_date):
        try:
            outcomes = by_date[date_iso]
            if not outcomes:
                continue
            previous = previous_review_record()
            same = isinstance(previous, dict) and previous.get("review_date") == date_iso
            earlier = previous.get("by_ticker") if same else None
            cohort = [s for s, v in earlier.items() if isinstance(v, dict)] \
                if isinstance(earlier, dict) else []
            required = list(dict.fromkeys([*cohort, *outcomes]))
            keep = {k: previous.get(k) if same and isinstance(previous.get(k), list) else []
                    for k in ("excluded", "duplicates")}
            label = f"Daily review ({trigger})"
            try:
                record, detail = count_review_cohort(
                    date_iso, required, outcomes, keep["excluded"], keep["duplicates"],
                    previous if same else None, carry_unattempted=True, label=label)
            except Exception as exc:
                logger.warning(
                    "[review_runs] Could not merge the earlier run's record for %s (%s: %s); "
                    "counting this run alone", date_iso, type(exc).__name__, exc)
                record, detail = count_review_cohort(
                    date_iso, list(outcomes), outcomes, [], [], None, label=label)
            ran_pipeline = date_iso == pipeline_date
            result = review_outcome(
                record, detail, pipeline if ran_pipeline else ro.PIPELINE_NOT_RUN,
                trigger=trigger,
                pipeline_error=pipeline_error if ran_pipeline else "",
                pipeline_shortfall=pipeline_shortfall if ran_pipeline else "")
            view_date = previous.get("review_date") if isinstance(previous, dict) else None
            recorded.append(record_job_run(
                REVIEW_JOB_ID, status=result["status"], started_at=started_at,
                scheduled_for=None, expected=result["expected"],
                produced=result["produced"], note=result["note"],
                detail=result["detail"], update_view=not _older_than(date_iso, view_date)))
        except Exception as exc:
            logger.warning("[review_runs] %s's reviews of %s not recorded (non-fatal): %s",
                           trigger, date_iso, exc)
    return recorded


__all__ = ["REVIEW_JOB_ID", "REVIEW_RUN_STATUS", "SCHEDULED", "count_review_cohort",
           "previous_review_record", "record_manual_reviews", "review_outcome"]
