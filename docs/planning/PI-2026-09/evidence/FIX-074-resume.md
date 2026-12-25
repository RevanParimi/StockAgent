# FIX-074 resume (autopilot 1225-1242-p4, 25 Dec 2026)

**Done:** code, tests, documents and map, committed on `story/FIX-074` (`79b360ba`). Nothing uncommitted. Failing tests: none known;
the proof and the full suite have not been run.
**Decisions, production counts, results:** [FIX-074.md](FIX-074.md).

**Files:** `core/portfolio/advisor.py` (`switch_base`, `evaluate_switch_candidates`), `exit_shadow.py` (`holding_score`),
`pipeline.py` (after the top-up check; `capture_switch_evaluations`), `src/backend/shared/schemas/portfolio.py` (`origin_score`);
`tests/unit/test_switch_like_with_like_fix074.py`.

**Next, after FIX-073's suite (from 25 Dec 20:30 IST; the test lock is the paper's until then), in order:**
1. Remove `waits_for_run` from the STATE row. No suite has started: its `done_file` is the one the run below will write.
2. If main's code moved (FIX-073 merged), merge main into the branch: both change `advisor.py`, `schemas/portfolio.py`, the guides and the
   map. Run `generate.py` and both page builds again; guide case 07-AG follows FIX-073's 07-AF. The commit is then a new one.
3. Read the documents' diff once more. On the branch: `autopilot.sh proof main..story/FIX-074`, then the guards. Back to main.
4. `autopilot.sh suite start <commit>`; put the `waits_for_run` it prints in the row.
5. Suite passed: complete the receipt, status `review_required`, records on main. A session that built none of it reviews.

**On acceptance:** a watch `FIX-074-W1` (STATE and `config/milestones.yaml`): from the first review after the deploy, rows hold
`origin_score`, and a SWITCH taken has a gap of 0.15 or more to it. Delete this file.
