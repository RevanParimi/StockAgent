# SA-037 resume (23 Dec 2026, after phase 3, `1223-1829-p13`)

**Done:** parts A to D, parked as `b3ceba31` on `story/SA-037`; nothing uncommitted. **The full suite has not run on it.**

**Read:** the receipt's ["Phase 3"](SA-037-implementation.md#phase-3-parts-a-to-d-built) (built, differences, owed) and "Phase 2" point 1 (part E). Not the build sheet.

**Decisions:** a due time starts once; every doubt ends in "not run, told"; APScheduler itself starts the missed run; the watch paths become a setting of the
Railway service (expected; read the page first), never `railway.json`.

**Files**
- `services/scheduler/python/catch_up.py`, whole
- `core/ops/background_owner.py`: `Gap`, `gap`, `_inherit`, `_seen_well`, `_may_start`, `_write`
- for step 1: `tests/fixtures/background_owner_app.py`, `tests/unit/ops/test_background_owner_process_sa029.py`

**Failing tests:** none known. The map's guard and the pages' tests will fail until step 3.

**Exact next step:** `git checkout story/SA-037 && git merge main`, then
1. the process test (the tick through `run_recorded`, the start through `catch_up.prepare`): a job due in the gap runs once, a cut one never again;
2. part E: Railway's page, then the paths, a test that every `COPY` source of the Dockerfile is on the list, and the health check lines in the M12 status
   runbook and `SA-029-W2`;
3. documents (build sheet, G), the map, both pages, the watch `SA-037-W1`;
4. the full suite through the guard, `autopilot.sh proof main..HEAD`, a self-review of the whole diff, `review_required`.

**Test time:** `test_no_hour_is_green_while_a_critical_job_is_missing` (31 s) makes `test_ops_status_sa041.py` slow: run it beside the others.
