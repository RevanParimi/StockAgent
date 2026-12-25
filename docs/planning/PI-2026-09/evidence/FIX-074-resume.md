# FIX-074 resume (autopilot 1225-2215-p33, 25 Dec 2026)

**Done:** `main` (with FIX-073) merged into `story/FIX-074`, now `e946b387`; map and both pages made again; proof, guards and related tests
pass; the whole diff self-reviewed. Not pushed, nothing uncommitted. **Decisions, production counts, results:** [FIX-074.md](FIX-074.md).

**Running:** its full suite, in the clean copy, since 25 Dec 22:37 IST.

**Next:**
1. Remove `waits_for_run` from the STATE row. `autopilot.sh suite result e946b387ba1307256dc14d680013c18139890efc` (3: still running).
2. **Passed:** write the counts in the receipt, status `review_required`, records on `main`. The session that takes it up built none of
   this story: it may do the fresh review at once, after FIX-073's example. It reads the diff and the code, not this file.
3. **Failed:** read the output it names. A memory stop at 2,400 MB is not the story's fault by itself (FIX-073's peaked at 2,387): run it
   again. A failing test: fix on the branch, a new commit, proof, guards and a new suite.
4. If the code of `main` moved meanwhile (receipt's branch line, `git diff --name-only`), merge it in and run on that commit.

**Files:** `core/portfolio/advisor.py` (`switch_base`, `evaluate_switch_candidates`), `exit_shadow.py` (`holding_score`), `pipeline.py`,
`src/backend/shared/schemas/portfolio.py` (`origin_score`); `tests/unit/test_switch_like_with_like_fix074.py`.

**On acceptance:** a watch `FIX-074-W1` (STATE and `config/milestones.yaml`): from the first review after the deploy, rows hold
`origin_score`, and a SWITCH taken has a gap of 0.15 or more to it. Delete this file.
