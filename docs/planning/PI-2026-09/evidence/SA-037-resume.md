# SA-037 resume (23 Dec 2026, after phase 2, `1223-1824-p12`)

**Done:** design, checked against the code. **No code, no branch, nothing uncommitted.** Two phases went into reading: do not read it all again.

**Read:** [the receipt](SA-037-implementation.md), whole. Its phase 2 section wins over the build sheet.

**Decisions:** a due time starts once (`background_owner.job_started`, checked before the job runs); APScheduler itself starts the missed run
(`get_job(id).modify(next_run_time=due)` before `start()`, proven); no record = nothing run; no start once the app is stopping; a critical run cut
by a deploy is told; `railway.json` is out (Railway stops reading it on 1 Jan 2027), part E goes last.

**Open only these**
- `core/ops/background_owner.py`, whole (A)
- `services/scheduler/python/job_runs.py`: 122-140, 183-212 (A)
- `services/scheduler/python/scheduler.py`: 2119-2150 `start` (C)
- `services/api/server.py`: 126-200 self-heal, 405-425 scheduler (C, D)
- `core/delivery/ops_alerts.py`: 322-387 (C)
- `src/backend/shared/config/settings/base.py`: 175, 314; `config.yaml`: 156-167
- `tests/unit/ops/test_background_owner_sa029.py`: 1-110 (helpers)
- later, for the process test: `tests/fixtures/background_owner_app.py`

Not needed: APScheduler's source, `weekly.py`, `discovery/`, SA-029's other tests.

**Failing tests:** none; none written.

**Exact next step:** `git checkout -b story/SA-037`; write `tests/unit/test_catch_up_sa037.py` (decision, part F) and the owner's `gap` and `job_started`
tests, see them fail, build A and B, commit on the branch. Then C, D, the process test, E, G; suite with proof, self-review, `review_required`.
