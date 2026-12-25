# PR-025 resume (26 Dec 00:10, autopilot 1225-2246-p35; context budget)

**State:** step 1 built and committed on `story/PR-025` = `f995fdd1`, not merged, not pushed. Nothing uncommitted. Details,
decisions and the first Opus check: [PR-025-implementation.md](PR-025-implementation.md).

**Running:** full suite on `f995fdd1` in the clean copy since 26 Dec 00:08.

**Next, in order:**
1. Remove `waits_for_run` from the STATE row. `autopilot.sh suite result f995fdd1e0a86a8dad7e16b834eac139c78b656a`.
2. **Owed:** an Opus `checker` on the fixes (`git diff 915e80f4..f995fdd1`, packet BASE `915e80f4`, on the branch). A fix after
   it means a new commit, proof and suite.
3. Passed and clean: if `main`'s code moved (FIX-074 may have merged), merge `main` in and run on that commit. Merge into `main`.
4. With the merge: watch `PR-025-W1` (STATE and `config/milestones.yaml`; read about 11 Jan, `second_run.summarise(second_run.load())`;
   then put `discovery_weekly` in `push_window.py` back to 120). CLAUDE.md §3: Saturday's `14:10-17:05` becomes `14:50-17:05`.
5. Story stays open for the card's steps 2 to 4 (only if the finding is "needed"): record that in its STATE row, with
   `waits_for_run` `look_at` 2027-01-11.
