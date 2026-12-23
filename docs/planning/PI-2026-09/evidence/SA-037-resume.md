# SA-037 resume (23 Dec 2026, after phase 1, `1223-1816-p11b`)

**Done:** lane named (decision path), code and Railway's pages read, design written. **No code, no branch, nothing uncommitted.**

**Read next:** [the receipt](SA-037-implementation.md), whole. Its build sheet (A to H) stands in for the card.

**Decisions**
- Missed = due inside the gap since the scheduler was last seen running, with no start on record. No record: nothing is run.
- A due time is started once, checked and set in `background_owner.job_started` before the job runs.
- The missed run is started by APScheduler itself (`next_run_time` set back before `start()`), not by a second runner.
- Run: critical jobs, the guest book, discovery; inside their own grace, same IST day. Otherwise the owner is told.
- The outbox does not stop a second brief (its key hashes the text).
- `railway.json`: watch patterns only; no health check, no draining time.

**Files to open**
- `core/ops/background_owner.py`: 150-165 job hooks, 182-222 fields, 306-412 `_own`, `_judge`, scheduler, 426-480 `_job`, `_write`
- `services/scheduler/python/job_runs.py`: `latest_fire_time`, `run_recorded`
- `services/scheduler/python/scheduler.py`: 738-747 `_add_job`, 2119-2150 `start`, `alive`
- `services/api/server.py`: 126-262 self-heal, 405-440 scheduler and background work
- `core/delivery/ops_alerts.py`: 322-387; `core/delivery/brief.py`: 1927-1975
- `tests/unit/test_job_runs_sa036.py`, `tests/unit/ops/test_background_owner*_sa029.py`

**Failing tests:** none; none written.

**Exact next step:** `git checkout -b story/SA-037`; write the decision tests of part F, see them fail, build A and B; then C, D, E, the
process test, G; suite with proof, self-review, `review_required`.
