# PAPER-2 resume (autopilot 1222-1947-p5, 22 Dec 21:20 IST)

**Done** ([PAPER-2.md](PAPER-2.md) phases 5 to 7): 10 items planted; reviews 15 of 40 recorded by 20:46, all ok, then account a's limit
(reset 21:50). Amendment 2 drafted (`paper/prereg/AMENDMENT-2-draft.md`; its [FILL] parts wait for the pilot).

**Running by itself:** tmux `-L replay` session `q1`, not tied to a phase: waits until 21:52, then `reviews.py run` **on account a**, log
`~/work/q/q.log`. It starts no review from 23:10 to 06:20 and then goes on. Count: rows with an `arm` in `paper/experiment/ledger.jsonl`.
It holds the one-suite lock while a review runs.

**Owner, 22 Dec:** reviewers and judge are 5.6; reviews on account a, "just make sure you are not overstepping on account b autopilot run";
tokens by kind and model are the measure; no spend caps of our own. Account b works beside the reviews ("Ya then go ahead").

**Next (first phase that starts after 06:20):**
1. Set PAPER-2 `in_progress` and take it first. If the driver is not running (`tmux -L replay ls`; `q.log` says why), start it:
   `tmux -L replay new-session -d -s q1 'cd ~/work/q && CLAUDE_CONFIG_DIR=/home/coder/.claude <StockAgent>/.stockai/bin/python run.py run >> q.log 2>&1'`.
   After a usage limit on a: the same, once it resets.
2. After 40: score (`expt.rule_score`; the judge has no runner yet: build it), fill amendment 2, PAPER-3's estimate in tokens.

**Beside it:** the bug hunt has ended; BACKLOG B-314 says which findings are checked. After the paper. No failing tests.
