# PAPER-2 resume (autopilot 1222-1320-p4, Sonnet 5.6, 22 Dec 17:31 IST)

**Done** ([PAPER-2.md](PAPER-2.md) phases 5, 6): `plant.py`, `reviews.py`, digests removed in `live.py`; 316 tests green. Amendment 2 draft written
(`paper/prereg/AMENDMENT-2-draft.md`, [FILL] parts wait for the pilot).

**Owner, 22 Dec (chat):** "use only 5.6 ... Always prioritize latest versions" (reviewers and judge 5.6; CLAUDE.md section 9, B-313). The reviews
run **on account a** ("On A", its limit was reset; resets again Thu 24 Dec), "just make sure you are not overstepping on account b autopilot run".

**Running:** tmux `-L replay` session `planting` = `plant.py run` (account b), 8 of 10 survivors at 17:31. Wait on its PID; no full suite beside it.

**Next:**
1. At 10 survivors, once no `-L replay` session is left: `mkdir -p ~/work/q; ln -sf <experiment>/reviews.py ~/work/q/run.py`, then tmux `-L replay`
   session `q1`: `cd ~/work/q && CLAUDE_CONFIG_DIR=/home/coder/.claude <StockAgent>/.stockai/bin/python run.py run >> q.log 2>&1` (neutral names).
   Wait for it in this phase (reviews 06:20-23:10), so no b story runs beside them.
2. At 23:10: set PAPER-2 `blocked` ("reviews paused; a phase after 06:20 sets it in_progress and takes it first") and end the phase, so b takes
   stories overnight. Reviews are only ever started by a PAPER-2 phase.
3. After 40 reviews: scoring (`expt.rule_score`; the judge for undecided has no runner yet), fill amendment 2, PAPER-3's estimate.

No failing tests.

**Also (owner "Go", 22 Dec 19:25):** a read-only bug hunt on account a (tmux `-L audit`, Opus 5.6, $15 now): buy path and position size, report
`/home/coder/project/audit/money-logic-2026-12-22.md`, session id `audit/session-id`. After 23:10 continue it (`claude -p --resume`), then file
its findings in BACKLOG.
