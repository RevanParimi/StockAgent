# SA-029 resume (23 Dec 2026, after phase 6, `1223-1708-p9`)

**Done:** everything the implementation owes. `story/SA-029`, `3b010ad7`: self-review of the whole diff, full suite, `proof`, manifest and digest.
Status `review_required`.

**Next step: the fresh review**, by a session that built none of it (phases 1 to 6 did: `1223-1617-p4` to `1223-1708-p9`). It reads the diff
and the code itself, not this file: `git diff dc081e12 3b010ad7`. Verdict in `evidence/SA-029-review.md`.

**At acceptance:** merge to main; KT section 12's row; the watches in [the receipt](SA-029-implementation.md), "Phase 5", "Still to do", point 4
(STATE and `config/milestones.yaml`); B-138's trigger is met; this file goes.

**If changes are requested, open:**
- `core/ops/background_owner.py`, `core/ops/readiness.py` (whole)
- `services/api/server.py`, from "The background work" to the end of `lifespan`, and `/ready`
- `core/ops/status.py` `_background`; `core/delivery/ops_alerts.py` from "SA-029"; `job_runs.py` `run_recorded`; `Dockerfile` last line

**Failing tests:** none. A change to KT needs the Atlas rebuilt (`npm run build` in `tools/architecture_map/atlas`).
