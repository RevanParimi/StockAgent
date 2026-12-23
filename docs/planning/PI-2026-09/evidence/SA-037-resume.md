# SA-037 resume (23 Dec 2026, after phase 6, `1223-1906-p16`)

**Done:** everything the implementation owes. `story/SA-037`, `c83d039e`: self-review of the whole diff, full suite, `proof`, manifest and digest.
Status `review_required`.

**Next step: the fresh review**, by a session that built none of it (phases 1 to 6 did: `1223-1816-p11b` to `1223-1906-p16`). It reads the diff and the code itself, not this
file: `git diff 83020823 c83d039e`. Verdict in `evidence/SA-037-review.md`. Known limits, for it to weigh: receipt, "Phase 5" (4) and "Phase 6" (1).

**At acceptance:** merge to main; KT section 12's row; the watch `SA-037-W1` (receipt, end of "Phase 5") in STATE and `config/milestones.yaml`; this file goes. The watch paths are set in
Railway only after the push that carries the story is live.

**If changes are requested, open:**
- `services/scheduler/python/catch_up.py` (whole)
- `core/ops/background_owner.py`: `_inherit`, `_seen_well`, `_gap`, `_may_start`, `_write`
- `scheduler.py::start`; `server.py::_start_background_work`, `_wait_for_the_review`; `ops_alerts.py::_missed_notices`; `core/discovery/screen.py::screened_on`

**Failing tests:** none. A change to KT needs the Atlas rebuilt (`npm run build` in `tools/architecture_map/atlas`).
