# FIX-006 — resume

**Done:** the sweep (no route falls back to the owner; nothing to fix) and its test, commit `0c1ebbb8` on
`story/FIX-006`. No product code. Receipt: [FIX-006.md](FIX-006.md). Light lane.

**Owed, in order:** (1) when `flock -n ~/work/q/l true` succeeds, one suite can serve this and HARNESS-30: on
`story/HARNESS-30` run `git merge main`, then `git merge story/FIX-006`, then
`.stockai/bin/python scripts/ci/guarded_suite.py`; (2) self-review the diff (one test file), merge to main;
(3) mark done, `production_verification` `not_applicable`, delete this file. No watch: nothing deploys.

**File:** `tests/unit/api/test_no_route_falls_back_to_the_owner_fix006.py`. No failing tests.
