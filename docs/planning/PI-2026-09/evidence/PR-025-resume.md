# PR-025 resume (autopilot 1226-0111-p37, 26 Dec)

**State:** `story/PR-025` = `b9b39b48`, `main` merged in; proof, guards and the second Opus check done
([receipt](PR-025-implementation.md)). Not merged. Full suite started 01:16 in the clean copy.

**Next, in order** (remove `waits_for_run` first):
1. `autopilot.sh suite result b9b39b48c5fc4b5f11a9956b2ab7cfa9554d282b`: only exit 0 passes.
2. If main's code moved since (`git diff --name-only b9b39b48...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'`
   lists a file), merge `main` in and run the suite on that commit first.
3. Merge into `main`. Watch `PR-025-W1` (STATE and `config/milestones.yaml`): first look 3 Jan (under 15 compared:
   raise `second_run_days` to 21 before 16 Jan), read about 11 Jan, `second_run.summarise(second_run.load())`; then put
   `discovery_weekly` in `push_window.py` back to 120. CLAUDE.md §3: Saturday's `14:10-17:05` becomes `14:50-17:05`.
   Run `check_watches.py`.
4. Story stays open for the card's steps 2 to 4 (only if the finding is "needed"): record that in its STATE row, with
   `waits_for_run` `look_at` 2027-01-11.
