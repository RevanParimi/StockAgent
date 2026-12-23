# MODEL-1 resume (23 Dec 2026, after phase 4)

**Done:** every part is judged ([MODEL-1.md](MODEL-1.md), "Phase 4"). Fast, `advisor.narrate_model` and `events.model` move to 1214.
Reasoning (mimo) and bulk (v4-flash) stay. Change no gate after a result. All of it is built and committed on `story/MODEL-1`
(`3f9ac10a`), map and both pages included. Nothing is uncommitted.

**Next step:**
1. `git checkout story/MODEL-1`, `git merge main` (records only). If the merge brings code, run `generate.py` and build both pages.
2. The full suite through the guard, in the background. Then `autopilot.sh proof main..HEAD`, not while the suite runs.
3. Self-review the whole diff, `git diff main...story/MODEL-1`: `scripts/tier_replay.py` (all), `config.yaml:14-52` and `:62-75`,
   `base.py:31,46-53`, `ui_data.py:3467`, the two `*_model1.py` test files, `config/decision_changes.yaml` (end), M1, M7.
4. Receipt, STATE `review_required` on main. The branch is merged only after a fresh review.
5. Delete `/tmp/model1` in production: a copy of the app and its data, all judged. The rows are in `analysis_data/model1/`.
   The safety rail wants a backup receipt.

**Do not run** `pytest tests/unit -k map`: it takes in the browser suite, outside the guard. Pick files by name.

**Failing tests:** none known.
