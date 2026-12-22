# PAPER-2 resume (after autopilot 1222-1257-p3, Sonnet 5.6)

**Done** ([PAPER-2.md](PAPER-2.md) "Phase 5", "Phase 6"), outside git in `/home/coder/project/paper/experiment/`: planting driver `plant.py`, reviews driver
`reviews.py`, receipts' digests removed in `live.py`. Opus checks accepted; 316 tests green.

**Running:** tmux `-L replay` session `planting` = `plant.py run`, log `runs/plant.log`, account b. It stops itself (10 survivors, $285, checks end 20:30,
sessions 23:00); after a stop start it again the same way from 06:20. One signal only to stop it. Run no full suite while it checks.

**Read first:** `plant.py status`, the last `ledger.jsonl` rows; for each `caught` read the failing test in `runs/suites/<folder>-*.log`: a housekeeping
guard is a harness fault, not a catch.

**Next:**
1. Still planting: do not start anything else; wait in the background on the driver's PID (`while kill -0 PID`), not on a pattern.
2. At 10 survivors, once no `-L replay` session is left: `mkdir -p ~/work/q; ln -sf <experiment>/reviews.py ~/work/q/run.py`, then tmux `-L replay`
   session `q1`: `cd ~/work/q && CLAUDE_CONFIG_DIR=/home/coder/.claude-b <StockAgent>/.stockai/bin/python run.py run >> q.log 2>&1` (a reviewer can list
   processes: keep the names neutral). Reviews start 06:20-23:10 IST; `reviews.py status`.
3. Amendment 2 draft (`paper/prereg/AMENDMENT-2-draft.md`, list in the receipt), PAPER-3's estimate.

No failing tests.
