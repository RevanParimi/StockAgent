# CI-1 resume (light; autopilot 1231-0850-p2, 31 Dec 09:00)

**Code written; nothing run, not Opus-checked, not committed.** A story suite held the box, then the context budget.
FIX-098's review goes first (it needs a clean tree).

Restore (both on `main`; `git stash list` shows the message):
- StockAgent: `git stash pop` of "CI-1 code, untested, 31 Dec" (11 files)
- `/home/coder/project/autopilot`: "CI-1 harness half, untested, 31 Dec" (6 files: `goals.py`, the trial step in
  `prepush-suite.sh`, `evening.py`, docs, 2 tests). Stashed so no untested code runs at 18:30 or in a push.

Built:
- `ci.yml`: Python `pytest -n 4` on the absolute `tests` path; a matrix job per browser group (screens, member,
  figures, atlas, ui); `ci-trial/**` triggers.
- `tests/hermetic.py`: under xdist a worker's out-of-test network call would have passed; now handed to the main process.
- `tests/ci_annotations.py`: a `CI counts` notice. `check_github_ci.py --branch`. `scripts/ci/ci_trial.py` (start, box, report).

Decisions: xdist, not 4 parts; browser split by group, finer than the card's three (the screens step alone took 397 s);
`pytest-xdist==3.8.0`; goals.py lives in the harness (it reuses the triage's log reader).

Next:
1. Pop both. `pip install pytest-xdist==3.8.0` into `.stockai`. Run the two CI test files, `test_ci_annotations_fix051`,
   harness `test_goals`, `test_tidy`, `test_evening`, `test_harness10`, `test_harness34`, `test_box_events`, `test_scan_secrets`.
2. Opus check, one packet per repo; guarded suite; commit; `autopilot.sh proof`.
3. Push the commit to `ci-trial/first`; read job times and counts from GitHub (`check_github_ci.py --branch`).
4. The card's trial then runs by itself on the next 10 pushes; give the row a watch or `waits_for_run` then.
