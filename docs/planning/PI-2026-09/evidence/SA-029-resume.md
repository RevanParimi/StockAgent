# SA-029 resume (23 Dec 2026, after phase 1, `1223-1617-p4`)

**Done:** lane named (decision path), code, production settings and Railway's documents read, design written.
**No code written, nothing uncommitted, no branch yet.**

**Read next:** [the receipt](SA-029-implementation.md), whole: "What is true today" and the build sheet, parts A to G. It
replaces the card.

**Decisions**
- A standby worker tries the lock every 5 s; the lock is held until its process is gone, never released alive.
- A dead or unstarted scheduler is rebuilt inside the owner, with growing waits.
- `/ready` is 503 only while starting, stopping or with unusable storage; the background state is a field.
- The Railway healthcheck is prepared as text, not switched on, and no `railway.json` is committed: Railway goes on
  checking after a deploy and restarts the app, which could cut the 16:30 review.
- Catching up a missed job stays SA-037's.

**Files to open**
- `services/api/server.py`: 78-90 scheduler getter, 332-358 calendar, 366-485 lock and lifespan, 537-545 `/health`
- `services/scheduler/python/scheduler.py`: 188-215, 2119-2143 start and stop
- `services/scheduler/python/job_runs.py`: `run_recorded`
- `core/ops/status.py`: `_section`, `build_status`; `core/delivery/ops_alerts.py`: `alert_job_crashed`
- `core/delivery/outbox.py`: 453-487; `tests/conftest.py`: 315-330

**Failing tests:** none; none written.

**Exact next step:** `git checkout -b story/SA-029`; write the process-level test of part F (SIGKILL the owner under
`uvicorn --workers 2`), see it fail, then build part A. Then B, C, D, G; suite, guards, proof, self-review,
`review_required`.
