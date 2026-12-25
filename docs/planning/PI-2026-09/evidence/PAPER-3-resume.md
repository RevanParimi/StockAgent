# PAPER-3 resume (24 Dec 2026)

**Done:** `paper/experiment/plant.py` has the main run (`run --main`, `keep`); the planting runs in the background.
**Running:** `tmux -L replay` session `plant`, log `paper/experiment/runs/plant-main.log`; account a.
**Looked 25 Dec 07:30:** alive; main run 15 attempts, 7 of 60 survivors (swallowed-error 3, boundary-unit 0, the other
four 1 each).
**Next step (look 26 Dec 07:30, or when `paper/experiment/planting.done` is there):**

1. In `paper/experiment/`: `plant.py status` (the StockAgent venv), `cat planting.done`, the log's tail, `tmux -L replay ls`.
2. Session gone or done file written: read why and fix. After "failed in a row" or "unclear", first write the ledger's
   resume row: `<venv python> -c "import plant, expt; expt.resume(plant.append_row, '<why>')"`. A `planting.pause` left
   behind: remove it. Then start again:
   `tmux -L replay new-session -d -s plant -c <that folder> '<venv python> plant.py keep >> runs/plant-main.log 2>&1'`
3. Still planting: set `waits_for_run.look_at` to the next day and take the next story.
   **Pace (owner's inbox, 25 Dec 12:10):** 12 of 60 at 25 Dec 12:00, about 10 a day, so about 30 Dec. Write down the
   survivors gained since. Until the planting ends a story's full suite runs 20:30-06:20 where it can wait, and every
   phase removes its `planting.pause`; under 8 in a day, the queue's daytime suites give way to the planting.
4. At 10 survivors in every class: the key's hash (`expt.key_hash` over the M items' key rows), amendment 3 text for the
   owner to file on OSF (state the guard change, receipt), then wire `reviews.py` and `score.py` (receipt, "Still to do").

**Decisions:** light lane; a plant in the guard runs under the unplanted guard; no new spend stop.
**Files:** [PAPER-3.md](PAPER-3.md); `plant.py` (`runner_of`, `keep`, `main`), `tests/test_plant.py` (end).
**Failing tests:** none.
