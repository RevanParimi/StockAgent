# PAPER-2 resume (autopilot 1223-0650-p7, 23 Dec 07:10 IST)

**Done** ([PAPER-2.md](PAPER-2.md) phase 8): 24 of 40 reviews at 07:06; `experiment/score.py` built and Opus-checked twice; amendment 2 sections 3, 4
and item j filled.

**Running by itself:** `tmux -L replay`: `q1` the review driver (account a, pauses 23:10 to 06:20); `q2` (`~/work/q/t.sh`) waits for it, then `void`
(P07-C), re-runs that slot, judges, writes `~/work/q/s.report`. Logs `~/work/q/q.log`, `s.log`.

**Next step** (once `s.log` ends with "done"):
1. Read `s.report` (no result by arm). Need: `reviews.done` 40, `scores.scored` 40, no `tokens_unread`/`tokens_mismatch`.
2. Short of 40 (a limit on a): after its reset, from `~/work/q`: `tmux -L replay new-session -d -s q2 'cd ~/work/q && bash t.sh'` once no `q1`/`q2` runs.
3. Fill `paper/prereg/AMENDMENT-2-draft.md` [FILL]s from the report, and `sha256sum experiment/expt.py`; PAPER-3's estimate in tokens.
4. "Needs you": the owner posts amendment 2. Then accept in a fresh read (card's light lane).

No failing tests (354 pass).
