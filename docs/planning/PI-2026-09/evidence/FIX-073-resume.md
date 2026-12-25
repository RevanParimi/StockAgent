# FIX-073 resume (autopilot 1225-2009-p26, 25 Dec 2026)

**Done:** code, tests, documents, map, two self-reviews, the proof and the guards, all on `story/FIX-073` (`3d4f6266`). Nothing
uncommitted. Failing tests: none known. **Running:** the full suite on that commit, in its clean copy, since 25 Dec 21:06.
**Decisions, production counts, results:** [FIX-073.md](FIX-073.md).

**Files:** `core/portfolio/advisor.py` (`issued_confidence`, `build_signals`, `decide`), `autopilot.py` (`_rearm_trims`,
`_execute_sells`, `execute_advice`), `src/backend/shared/schemas/portfolio.py`; `tests/unit/test_trim_once_fix073.py`,
`test_issue_time_fix031.py`.

**Next, in order:**
1. Remove `waits_for_run` from the STATE row. `autopilot.sh suite result 3d4f626688b4cbfebdaaea268e0ed00d3d105fc6`: only exit 0 is a pass.
2. **Passed:** put the suite's counts in the receipt ("Owed" goes), status `review_required`, `next_task` FIX-073, records on main. A
   session that built none of it reviews (not 1225-1200-p2, 1225-1236-p3 or 1225-2009-p26).
3. **Not passed:** read its log (`autopilot/runs/suite/<commit>.log`), fix on the branch, then proof, guards and suite again on the new
   commit.
4. If main's code moved meanwhile (the push at night does not move it; a merged story does), merge main in before it is called done
   (`model.json`: run `generate.py`, both page builds) and run the suite on that commit.

**On acceptance:** a watch `FIX-073-W1` (STATE and `config/milestones.yaml`): the first TRIM in production is one sale, and later rows
read HOLD with `ALREADY_TRIMMED`. The last line of guide 07-AF. Delete this file.
