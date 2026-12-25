# FIX-073 resume (autopilot 1225-1200-p2, 25 Dec 12:40 IST)

**Done:** code, tests, documents and map, committed on `story/FIX-073` (`8c3945c6`). Nothing uncommitted. Failing tests: none known.
**Decisions, production counts, results:** [FIX-073.md](FIX-073.md).

**Files:** `core/portfolio/advisor.py` (`issued_confidence`, `build_signals`, `decide`), `autopilot.py` (`_rearm_trims`,
`_execute_sells`, `execute_advice`), `src/backend/shared/schemas/portfolio.py` (`Holding.trimmed_on`; `AdviceRecord.trim_rule`,
`trimmed_on`), `identity_reconcile.py`, `narrator.py`, `plain_words.py`, `explain.py`; `tests/unit/test_trim_once_fix073.py`,
`test_issue_time_fix031.py`.

**Next, in order:**
1. `touch /home/coder/project/paper/experiment/planting.pause`, wait for the suite lock (up to 35 min); remove the file after.
2. On the branch: read the whole diff (self-review).
3. Line numbers of `advisor.py` and `autopilot.py` cited in `docs/modules/M5-portfolio.md` (17 lines) were not checked; the code moved.
   Correct them there and wherever else they are cited.
4. `autopilot.sh proof main..story/FIX-073`, the guards, then back to main and `autopilot.sh suite start <commit>`; record
   `waits_for_run` as it prints.
5. Suite passed: complete the receipt, status `review_required`, records on main. A session that did not build it reviews.

**On acceptance:** a watch `FIX-073-W1` (STATE and `config/milestones.yaml`): the first TRIM in production is one sale, and later rows
read HOLD with `ALREADY_TRIMMED`. The last line of guide 07-AF. Delete this file.
