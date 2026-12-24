# CLEAN-003 resume (24 Dec 2026, evening)

**Resumed:** the owner said "resume CLEAN-003" on 24 Dec about 22:25 IST (inbox). STATE `in_progress`; take it before HARNESS-7.
**Done:** steps 1, 2, A; step B's light half built on `story/CLEAN-003` (`3a6a0513`, base `a28d46b2`): code, tests, documents, map,
BACKLOG B-189 and B-299.
**Failing test:** `tests/unit/intelligence/rl/test_learning_diagnostics_clean003.py::test_switching_off_changes_no_decision`.
Three tries, receipt section 3; the third failure's cause is unread. Do not assume it is the test: a review with the switch on and
off must decide the same.
**Next:** switch to the branch (merge `main` into it first), read that failure, fix it, then `autopilot.sh proof main..HEAD`, the
packet, the guarded suite with an Opus check beside it (Sonnet built it), merge to `main`, records (card step B, story `blocked` on PR-048).
**Tests:** if PAPER-3 holds the suite lock: `touch paper/experiment/planting.pause`, wait, remove it after.
