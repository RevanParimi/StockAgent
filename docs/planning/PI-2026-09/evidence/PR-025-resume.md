# PR-025 resume (26 Dec 01:15; state by autopilot 1225-2246-p35, suite result by 1226-0009-p36)

**State:** step 1 built and committed on `story/PR-025` = `f995fdd1`, not merged, not pushed. Nothing uncommitted. Details,
decisions and the first Opus check: [PR-025-implementation.md](PR-025-implementation.md).

**Suite:** passed on `f995fdd1`, 26 Dec 01:02 (11,531 and 62). `main` has moved since: FIX-074 merged as `400e3a7a`.

**Next, in order:**
1. Merge `main` into `story/PR-025`, run `generate.py` and both page builds, commit; `autopilot.sh proof main..story/PR-025`; the guards.
2. **Owed:** an Opus `checker` on the fixes (`git diff 915e80f4..f995fdd1`) and the merge, on the branch. It reads only. A fix after it
   means a new commit, proof and suite.
3. `git switch main`, `autopilot.sh suite start <commit>` beside the checker; `waits_for_run` in STATE. Passed and clean: merge into `main`.
4. With the merge: watch `PR-025-W1` (STATE and `config/milestones.yaml`; read about 11 Jan, `second_run.summarise(second_run.load())`;
   then put `discovery_weekly` in `push_window.py` back to 120). CLAUDE.md §3: Saturday's `14:10-17:05` becomes `14:50-17:05`.
5. Story stays open for the card's steps 2 to 4 (only if the finding is "needed"): record that in its STATE row, with
   `waits_for_run` `look_at` 2027-01-11.
