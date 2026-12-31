# HARNESS-38 resume (31 Dec, autopilot 1231-1241-p20)

**Done:** tested and Opus-checked, "fit to merge" ([receipt](HARNESS-38.md)). Branch `harness-38` of agent-harness at `cdf900e` (not merged,
not pushed). The whole suite from a `/tmp` worktree: 77 failures that plain `main` has too, all by location. No worktree left.

**Next, when no suite runs** (`autopilot.sh pushing`, `suite status`):
1. Live box.sh still `6464d866c75d`? (else redo the edit of `harness-ui/run/box.sh.harness38`, `f79b0a8829e8`, on the new one).
2. In `~/project/autopilot`: `git merge harness-38` (`main` was `f8c66ff`), then **at once**
   `mv ../harness-ui/run/box.sh.harness38 ../harness-ui/run/box.sh` (never edit it in place).
3. There, from `tests/`: `python3 -B -m unittest test_harness38 test_behaviour test_pretool_secretscan test_token2 test_harness34 test_decide`.
   All must pass, `test_harness38` with 11 tests and no skip. A failure: `git revert` / restore box.sh and fix.
4. `git push` agent-harness (`autopilot.sh check` first). Then the story is done: receipt line "accepted without a fresh-session review",
   STATE `done`, delete this file, run `scripts/docs/archive_done_tasks.py`.
5. Tell the owner: the runner marks a push behind any guarded run only from its next start.
