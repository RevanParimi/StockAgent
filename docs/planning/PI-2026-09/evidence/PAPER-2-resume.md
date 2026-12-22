# PAPER-2 resume (after autopilot 1222-1124-p2, Sonnet 5.6)

**Done** ([PAPER-2.md](PAPER-2.md) "Phase 5"), outside git in `/home/coder/project/paper/experiment/`: review code takes the suite lock and keeps off the push window (`live.take_locks`); the planting step carries the regenerated map in the plant's commit (`plant.refresh_map`), after the first "catch" was only the map guard (row kept as `voided`). Opus checks accepted; 288 tests green.

**First item:** 539d33b7's plant re-checked: survivor, `P01` (12:56 IST), so the pipeline works end to end.

**Running:** tmux `-L replay` session `planting` = `plant.py run`, log `runs/plant.log`, account b. It stops itself (10 survivors, $285, or 20:30 checks / 23:00 sessions); after a stop start it again the same way from 06:20. One signal only to stop it. Its suite lock refuses other suites: run no full suite while it checks.

**Read first:** `plant.py status`, the last `ledger.jsonl` rows; for each `caught` look at the failing test in `runs/suites/<folder>-*.log`: a housekeeping guard is a harness fault, not a catch.

**Next:** (1) while it runs: write the reviews driver (`expt.drive` + `live.review`, plan `expt.slots` of `runs/items`, rows in `plant.load_rows/append_row`, stop $285; test first, Opus check). (2) Before any review, neutralise the diff digests in light changes' receipts, the same way for every item (receipt, "Open before the 40 reviews"). (3) `item_copy` on all 10 items, then the 40 reviews in tmux. (4) Amendment 2 draft, PAPER-3's estimate.
No failing tests.
