# SA-029 resume (23 Dec 2026, after phase 5, `1223-1658-p8`)

**Done:** all code, tests, the map and the documents, parked on `story/SA-029` (`6343e2f9`, main `2ff49494` merged in). **The full suite, `proof`,
the self-review of the whole diff and the manifest have not been done.**

**Read next:** [the receipt](SA-029-implementation.md), "Phase 5"; for the design, "Phase 2" and "Phase 3" win over the build sheet.

**Files to open for the self-review** (`git diff main...story/SA-029`)
- `core/ops/background_owner.py`, `core/ops/readiness.py` (whole)
- `services/api/server.py`, from "The background work" to the end of `lifespan`, and `/ready`
- `core/ops/status.py` `_background`; `core/delivery/ops_alerts.py` from "SA-029"; `job_runs.py` `run_recorded`; `Dockerfile` last line
- `docs/TECHNICAL_DESIGN.md` section 3 "Runtime"; `docs/modules/M12-status-runbook.md`

**Failing tests:** none known (story, map and node logic files pass; the suite has not run).

**Exact next step:** `git checkout story/SA-029`, `git merge main`; start `.stockai/bin/python scripts/ci/guarded_suite.py` in the background and
self-review the whole diff meanwhile, with the two questions in "Phase 5"; a fix means a new suite run. A change to KT needs the Atlas rebuilt
(`npm run build` in `tools/architecture_map/atlas`). Then `autopilot.sh proof main..HEAD`, manifest and digest in the receipt, `review_required`.
