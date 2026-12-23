# SA-029 resume (23 Dec 2026, after phase 3, `1223-1635-p6`)

**Done:** parts A to D are written and wired in, parked on `story/SA-029` (`3579427a`, main `ebf6745e` merged in). The touched test
files pass one by one. **The full suite, map, documents, `proof`, checks and self-review have not run.**

**Read next:** [the receipt](SA-029-implementation.md), "Phase 3", then "Phase 2" (both win over the build sheet), parts E to G.

**Files to open**
- `core/ops/background_owner.py`, `core/ops/readiness.py` (whole)
- `services/api/server.py`: from "The background work" to the end of `lifespan`; `/ready`; `_log_volume_check`; `_ensure_calendar_file`
- `core/ops/status.py` `_background`; `core/delivery/ops_alerts.py` from "SA-029"; `job_runs.py` `run_recorded`
- `tests/unit/ops/test_background_owner_server_sa029.py`; `World.owner` in `test_ops_status_sa041.py`

**Failing tests:** none known. **Unwritten**, listed one by one in "Phase 3".

**Exact next step:** `git checkout story/SA-029`, `git merge main`; write the listed unit tests (fake lock, `clock`, calls to `check()`),
each seen red with its protection taken out; `python tools/architecture_map/model/generate.py` and both pages; part E's read of
`/proc/1/cmdline` in production (read-only); part G's documents; then suite and checks, `autopilot.sh proof main..HEAD`, self-review of
the whole diff (three sessions), `review_required`.
