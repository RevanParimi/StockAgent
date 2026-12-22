# PAPER-2 resume (autopilot 1222-1320-p4, 22 Dec 19:50 IST)

**Done** ([PAPER-2.md](PAPER-2.md) phases 5 to 7): 10 items planted, `plant.py` ended; the reviews run, 8 of 40 recorded at 19:46, all ok.
Amendment 2 drafted (`paper/prereg/AMENDMENT-2-draft.md`; its [FILL] parts wait for the pilot).

**Running:** tmux `-L replay` session `q1` = `reviews.py run` **on account a**, log `~/work/q/q.log`. Count: rows with an `arm` in
`paper/experiment/ledger.jsonl` (review rows have no `kind`). No full suite beside it.

**Owner, 22 Dec (chat):** reviewers and judge are 5.6; reviews on account a, "just make sure you are not overstepping on account b autopilot run";
tokens by kind and model are the measure, dollars only in the final statistics; no spend caps of our own.

**Next:**
1. Wait on the driver's PID (`pgrep -f 'run.py run$'`), in the background. It starts no review from 23:10 to 06:20.
2. When it stops for the night: set PAPER-2 `blocked` ("reviews paused; a phase after 06:20 sets it in_progress and takes it first") and end the
   phase, so b takes stories. After 06:20 start it again: `tmux -L replay new-session -d -s q1 'cd ~/work/q && CLAUDE_CONFIG_DIR=/home/coder/.claude
   <StockAgent>/.stockai/bin/python run.py run >> q.log 2>&1'`. After a usage limit on a: the same, once it resets.
3. After 40: score (`expt.rule_score`; the judge has no runner yet: build it), fill amendment 2, PAPER-3's estimate in tokens.

**Beside it:** the bug hunt has ended; BACKLOG B-314 says which findings are checked. After the paper.

No failing tests.
