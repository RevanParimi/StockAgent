# FIX-073 resume (autopilot 1225-1236-p3, 25 Dec 2026)

**Done:** code, tests, documents, map and the self-review, committed on `story/FIX-073` (`3d4f6266`). Nothing uncommitted. Failing
tests: none known; the proof, the guards on that commit and the full suite have not been run.
**Decisions, production counts, results:** [FIX-073.md](FIX-073.md).

**Files:** `core/portfolio/advisor.py` (`issued_confidence`, `build_signals`, `decide`), `autopilot.py` (`_rearm_trims`,
`_execute_sells`, `execute_advice`), `src/backend/shared/schemas/portfolio.py`; `tests/unit/test_trim_once_fix073.py`,
`test_issue_time_fix031.py`.

**Next, from 20:30 IST (the test lock is the paper's until then), in order:**
1. Remove `waits_for_run` from the STATE row. No suite has started: its `done_file` is the one the run below will write.
2. The planting may still be on its last item: wait for the lock. If main's code moved, merge main into the branch first
   (`model.json`: run `generate.py` again); the commit is then a new one.
3. On the branch: `autopilot.sh proof main..story/FIX-073`, then the guards. Back to main.
4. `autopilot.sh suite start <commit>`; put the `waits_for_run` it prints in the row.
5. Suite passed: complete the receipt, status `review_required`, records on main. A session that built none of it reviews.

**On acceptance:** a watch `FIX-073-W1` (STATE and `config/milestones.yaml`): the first TRIM in production is one sale, and later rows
read HOLD with `ALREADY_TRIMMED`. The last line of guide 07-AF. Delete this file.
