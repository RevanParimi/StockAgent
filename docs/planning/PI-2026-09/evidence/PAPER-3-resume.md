# PAPER-3 resume (25 Dec 2026)

**Done:** the planting's busy-box stop is fixed (receipt, "Phase 2"); three checks voided and queued again.
**Running:** `tmux -L replay` session `plant`, log `paper/experiment/runs/plant-main.log`; **account b** since 29 Dec 12:59
(the owner; ledger as it was: `archive/paper-2026-12-29/before-account-b/`).
**Look of 29 Dec 12:56:** 51 of 60 (left: look-ahead 6, stale-price 3), 4 `box-stop` rows; at most about 30 attempts were left.
**Next step (look 30 Dec 07:30, or when `paper/experiment/planting.done` is there):**

1. In `paper/experiment/`: `plant.py status` (the StockAgent venv), `cat planting.done`, the log's tail, `tmux -L replay ls`.
2. Session gone or done file written: read why and fix. After "in a row" or "unclear", first write the ledger's resume row:
   `<venv python> -c "import plant, expt; expt.resume(plant.append_row, '<why>')"`. A `planting.pause` left behind: remove
   it. Then: `tmux -L replay new-session -d -s plant -c <that folder> 'env CLAUDE_CONFIG_DIR=/home/coder/.claude-b <venv python> plant.py keep >> runs/plant-main.log 2>&1'`
3. Still planting: set `waits_for_run.look_at` to the next day, write down survivors and `box-stop` rows, take the next story. Every phase
   removes its own `planting.pause`; under 8 in a day, daytime suites give way to the planting.
4. At 10 survivors in every class, or no attempt left (registered; say the number in amendment 3): the key's hash (`expt.key_hash` over the M items' key rows), add it to
   `paper/prereg/AMENDMENT-3-draft.md` with the box-stop count, for the owner to file; then wire `reviews.py` and `score.py`.

**Decisions:** light lane; a plant in the guard runs under the unplanted guard; no new spend stop.
**Files:** [PAPER-3.md](PAPER-3.md); `plant.py` (`held_by_others`, `drive`, `keep`), `tests/test_plant.py` (end).
**Failing tests:** none.
