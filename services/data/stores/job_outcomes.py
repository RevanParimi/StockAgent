"""
services/data/stores/job_outcomes.py
=====================================
The one outcome contract for scheduled jobs (SA-036; AUD-090d before it).

Every scheduled job run is recorded twice by `record_job_run`:

- a history row in telemetry.db's `job_runs` table, on the volume, which
  survives redeploys (log_store.log_job_run);
- the last-run view, data/scheduler_job_outcomes.json, one entry per job id,
  which GET /scheduler/status serves. A FILE (not process memory) because the
  scheduler thread and the status route live in different uvicorn workers.

A run's status is one of four words:

    ok               the job did what it was due to do
    partial          it finished but produced less than expected
                     (the IPO refresh read 0 of 5 bid ladders)
    failed           it raised, or produced nothing it was due to produce
    skipped_by_gate  a switch, the trading calendar or an empty list told it
                     to do nothing

`expected` and `produced` are small dicts of counts named by their unit
({"reviews": 16} against {"reviews": 13}). `detail` holds the job's own
fields and goes to the view only. A failed run with no detail of its own
(a job that raised) keeps the earlier run's detail in the view, marked with
`detail_from`, the start of the run it came from (SA-036 step D, the step A
review's L1): the daily review's next run of the same session merges with it.

Writes never raise: outcome telemetry must not take down the job it
describes. The view is written atomically (AUD-057 util).
"""
from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

_OUTCOMES_PATH = Path("data") / "scheduler_job_outcomes.json"

OK = "ok"
PARTIAL = "partial"
FAILED = "failed"
SKIPPED_BY_GATE = "skipped_by_gate"
STATUSES = (OK, PARTIAL, FAILED, SKIPPED_BY_GATE)

# A view key written before SA-036 under another name than its job id. The
# first SA-036 write of the job drops it, so the view keeps one entry per job.
LEGACY_VIEW_KEYS = {"rl_daily_review": "daily_review"}

_NOTE_LIMIT = 300

# One read-modify-write of the view at a time: the scheduler's thread pool
# can finish two jobs together, and the later write must not drop the
# earlier one's entry. SA-036 step D: a manual review rerun may write from
# the API-only worker, another process, so the file lock guards it too.
_view_lock = threading.Lock()
_FILE_LOCK_TIMEOUT = 10        # seconds; past it the view is not written (logged)


def load_job_outcomes() -> dict:
    """{job_id: last run} from the view — empty dict when absent/corrupt."""
    try:
        data = json.loads(_OUTCOMES_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def deploy_identity() -> tuple[str | None, str | None]:
    """Railway's deployment id and git commit for this process; None off
    Railway (both are Railway-provided variables, docs.railway.com,
    "Railway-provided variables")."""
    return (os.environ.get("RAILWAY_DEPLOYMENT_ID") or None,
            os.environ.get("RAILWAY_GIT_COMMIT_SHA") or None)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _counts_json(counts: object) -> str | None:
    if counts is None:
        return None
    try:
        return json.dumps(counts, sort_keys=True, default=str)
    except Exception:  # swallow-ok: counts that are not JSON are kept as their text
        return json.dumps(str(counts))


def record_job_run(
    job_id: str,
    *,
    status: str,
    started_at: str,
    finished_at: str | None = None,
    scheduled_for: str | None = None,
    expected: dict | None = None,
    produced: dict | None = None,
    error_type: str | None = None,
    note: str | None = None,
    detail: dict | None = None,
    update_view: bool = True,
) -> dict:
    """Record one job run: the history row, then the last-run view. Never
    raises; returns the record (without `detail`) for the after-run hooks.

    The two writes are independent: a dead telemetry.db still updates the
    view, and an unwritable view still leaves the history row.
    update_view=False writes the history row only: a manual rerun of an
    older review session than the view holds (review_runs).
    """
    deploy_id, git_sha = deploy_identity()
    record = {
        "job_id": job_id,
        "status": status,
        "scheduled_for": scheduled_for,
        "started_at": started_at,
        "finished_at": finished_at or _now(),
        "expected": expected,
        "produced": produced,
        "error_type": error_type,
        "note": (str(note)[:_NOTE_LIMIT] if note else None),
        "deploy_id": deploy_id,
        "git_sha": git_sha,
    }
    try:
        from services.data.stores.log_store import log_job_run
        log_job_run(**{**record, "expected": _counts_json(expected),
                       "produced": _counts_json(produced)})
    except Exception as exc:
        logger.warning("[job_outcomes] history row for %s failed (non-fatal): %s", job_id, exc)
    if not update_view:
        return record
    try:
        from filelock import FileLock

        from core.utils.atomic_io import atomic_write_text
        entry = {**record, "detail": detail or {}}
        _OUTCOMES_PATH.parent.mkdir(parents=True, exist_ok=True)
        with _view_lock, FileLock(f"{_OUTCOMES_PATH}.lock", timeout=_FILE_LOCK_TIMEOUT):
            data = load_job_outcomes()
            legacy = data.pop(LEGACY_VIEW_KEYS.get(job_id, ""), None)
            if status == FAILED and not detail:
                entry.update(_earlier_detail(data.get(job_id), legacy))
            data[job_id] = entry
            # default=str: a job's detail may carry a date or a set.
            atomic_write_text(_OUTCOMES_PATH, json.dumps(data, indent=2, default=str))
    except Exception as exc:
        logger.warning("[job_outcomes] last-run view for %s failed (non-fatal): %s", job_id, exc)
    return record


def _earlier_detail(earlier: object, legacy: object) -> dict:
    """The detail a failed run without its own keeps: the earlier entry's
    (and the run it came from), else a record under the job's pre-contract
    key. {} when there is none."""
    if isinstance(earlier, dict) and isinstance(earlier.get("detail"), dict) and earlier["detail"]:
        return {"detail": earlier["detail"],
                "detail_from": earlier.get("detail_from") or earlier.get("started_at")}
    if isinstance(legacy, dict) and legacy:
        return {"detail": legacy, "detail_from": legacy.get("finished_at")}
    return {}
