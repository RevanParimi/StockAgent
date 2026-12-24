# HARNESS-33 resume (24 Dec, 1224-1754-p13)

**Done:** built, Opus-checked, findings fixed. Harness half pushed (`f93f8ae`), live. StockAgent half on
`story/HARNESS-33` (`4f068d40`, `39ef3d22`, `93ff40c4`). Nothing uncommitted. The Opus check is not owed again.
The first suite (on `39ef3d22`) failed only on a stale `model.json`; `93ff40c4` regenerates it.

**Running:** `autopilot/runs/harness33-suite.sh` (detached, log `.log` beside it): it holds `paper/experiment/planting.pause`,
waits for the suite lock, runs `proof main..93ff40c4`, then `suite start 93ff40c4`; it writes
`autopilot/runs/harness33-suite.done` when it ends, saying how, and removes the pause.

**Next:**
1. Remove `waits_for_run` from the row. Read the `.done` file and `.log`; put the proof's line in the receipt.
   `autopilot.sh suite result 93ff40c4` (3: still running). No `.done` and no starter process
   (`pgrep -af harness33-suite`): remove a left `planting.pause`, then start it again.
2. On a pass only: `git diff --name-only 93ff40c4...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'`
   (empty on 24 Dec 17:55). Lists a file: merge main into the branch and run proof and suite again.
3. Merge `story/HARNESS-33` into main, row `done`, receipt's suite line and its "Not finished" line, HANDOFF,
   delete this file, `scripts/docs/archive_done_tasks.py`.

Receipt: `HARNESS-33.md`. No fresh review (light lane).
