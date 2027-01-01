# DATA-3 resume (1 Jan 2027, autopilot 0101-1232-p14; step 1 built, replayed and documented, suite left)

**State:** all of step 1 is committed on **`story/DATA-3`, `712b1edb`** (base `0930e316`). Nothing is uncommitted. The replay on production's
data shows no difference. Tests near the change pass; the full suite and `proof` have not run.

**Read:** [the build sheet](DATA-3-implementation.md): "Phase 3", "Design" and "Left to do in step 1".

**Next step, exactly:**
1. `git checkout story/DATA-3`. Read the whole diff once (`git diff 0930e316..HEAD -- services core scripts src config.yaml config`), three
   sessions built it. Main files: `services/data/stores/history.py`, `store_classes.py`, `metrics_cards.py` (`_run_log`),
   `tests/unit/ops/test_history_data3.py`.
2. `/home/coder/project/autopilot/autopilot.sh proof main..story/DATA-3`.
3. Back on main: `autopilot.sh suite start <commit>`; write `waits_for_run` in STATE and go on with the next ready story.
4. When the suite passed on that commit: `review_required`. The fresh review is another session's.

**Box:** before tests, a suite or a browser make `/home/coder/project/paper/experiment/reviews.pause`; remove it after.

**Failing tests:** none known.

**Kept for the reviewer:** the copy of production's data in `~/work/data3`. The safety rail lets no session delete it: after the review the owner
runs one command (HANDOFF, "Waits for you").
