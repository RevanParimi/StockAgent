# PAPER-3 resume (25 Dec 2026)

**Done:** the planting's busy-box stop is fixed (receipt, "Phase 2"); three checks voided and queued again.
**Running:** `tmux -L replay` session `plant`, log `paper/experiment/runs/plant-main.log`; account a. Restarted 25 Dec 14:53.
**Look of 28 Dec 07:13:** 35 of 60 (look-ahead slowest, 3 of 10), 9 in 24 hours, 2 `box-stop` rows: daytime suites need not give way.
**Next step (look 29 Dec 07:30, or when `paper/experiment/planting.done` is there):**

1. In `paper/experiment/`: `plant.py status` (the StockAgent venv), `cat planting.done`, the log's tail, `tmux -L replay ls`.
2. Session gone or done file written: read why and fix. After "in a row" or "unclear", first write the ledger's resume row:
   `<venv python> -c "import plant, expt; expt.resume(plant.append_row, '<why>')"`. A `planting.pause` left behind: remove
   it. Then: `tmux -L replay new-session -d -s plant -c <that folder> '<venv python> plant.py keep >> runs/plant-main.log 2>&1'`
3. Still planting: set `waits_for_run.look_at` to the next day and take the next story. Write down the survivors gained
   since 26 (4 to 10 a day: 31 Dec to 5 Jan) and the number of `box-stop` rows. Until
   the planting ends a story's full suite runs 20:30-06:20 where it can wait, and every phase removes its
   `planting.pause`; under 8 in a day, the queue's daytime suites give way to the planting.
4. At 10 survivors in every class: the key's hash (`expt.key_hash` over the M items' key rows), add it to
   `paper/prereg/AMENDMENT-3-draft.md` with the box-stop count, for the owner to file; then wire `reviews.py` and `score.py`.

**Decisions:** light lane; a plant in the guard runs under the unplanted guard; no new spend stop.
**Files:** [PAPER-3.md](PAPER-3.md); `plant.py` (`held_by_others`, `drive`, `keep`), `tests/test_plant.py` (end).
**Failing tests:** none.
