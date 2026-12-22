# PR-027 resume (in progress, light; base 0aebce2f)

**Done:** built, documented, mapped; Opus check of the first diff, all 7 findings fixed;
25 new tests pass; broad-except, KT docs and map guards pass. Uncommitted on `main`
(`git status`; untracked: `core/portfolio/together.py`, `tests/unit/test_together_pr027.py`).
Detail: `PR-027-implementation.md`.

**Files:** `together.py` (`flags`, `_candidates`, `_is_past`, `write_day`, the two texts);
`pipeline.py` (step before 3.6; `together_prices` before the user loop); `results.py`
(`together_rows`, two lines after Breadth); `store.py` (two methods).

**Decisions:** see the receipt. A candidate is judged by its own group.

**Failing tests:** none known.

**Next, in order:**
1. Self-review the whole story diff (`git add -N` the two new files to see them).
2. Opus check of the fixes (owed: the first check ran before them). Packet as the protocol says,
   then `git reset -q --` the two files.
3. Full suite, `guarded_suite.py`, in the background (the paper's tmux `q1` may hold the lock).
4. Accept: one commit, code and records (STATE `done`, watches `PR-027-W1` and `R1` in STATE and
   `config/milestones.yaml`, HANDOFF, receipt "accepted without a fresh-session review"), delete
   this file, `archive_done_tasks.py`.
