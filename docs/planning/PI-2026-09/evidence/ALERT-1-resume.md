# ALERT-1 resume (base 7027f04; receipt ALERT-1.md has the design and the Opus findings)

**Done:** all items, B-300, the Opus check's fixes. Harness half committed and pushed (`96f1d8c`, 54 triage tests).
Product diff **uncommitted on `main`** (two new tests staged): code, tests, TECHNICAL_DESIGN, TEAM_TESTING_GUIDE
10-L, M4, M8, M11, BACKLOG (B-193, B-194, B-300), regenerated architecture map and both pages.
Passed on this diff: `tests/unit/audit` + `test_log_levels_alert1.py` (197), guards broad-except, deletions, lock.

**Next, in order:**
1. An Opus follow-up (xhigh) on what changed after the check: `core/audit/thresholds.py` (`_finite`, `ended_on`),
   the three test files in `tests/unit/audit` and `tests/unit/ops`, and harness `96f1d8c`'s ordering, fingerprint
   check and fencing (`prod_triage.py`).
2. Full suite (`scripts/ci/guarded_suite.py`, background), `check_watches`, `check_resume`, `check_handoff_size`.
3. STATE: ALERT-1 `done`, row `ALERT-1-W1` in `pending_production_checks`, the same entry in
   `config/milestones.yaml` (copy `PORT-UI-4-W1`'s shape; since and due 20 Dec, deadline 27 Dec).
   Pass: in `autopilot/triage/<date>.md` of 19 and 20 Dec no hit-rate breach with an unchanged figure (the first
   night after the deploy sends it once: no state file yet) and no error-backlog notice for issues already handled.
4. Remove this file, commit, push in the window (or leave it to the runner), read the deploy.
