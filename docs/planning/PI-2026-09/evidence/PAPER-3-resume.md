# PAPER-3 resume (2 Jan 2027, autopilot 0102-1059-p6: the main run's reviews are running; waits on reviews.done)

**Done** (in `paper/`, no git): 59 items, key filed (`AMENDMENT-3-FILED`), 29 of 316 reviews. `keep` no longer gives up on a
free usage limit or a busy box ([receipt](PAPER-3.md), last section). Running: `tmux -L q1`, account b, from `~/work/q`
(`env -i ... CLAUDE_CONFIG_DIR=/home/coder/.claude-b`, then `run.py keep >> q.log 2>&1`).

**Next (on `reviews.done`, or 5 Jan 09:00):**
1. Remove `waits_for_run` from STATE's row.
2. No `reviews.done`: is `run.py keep` running, and when was the last `ran` line in `q.log`? Waiting on a limit is not a
   fault (no `ran` for a day: read the newest lines). Not running: start it again as above. Set the wait again.
3. `reviews.done`: read its line. A fault: find its cause first. All done or the end passed: `score.py judge`, `second`,
   `agreement`; `score.py controls`, then a fresh Opus session that reviewed and judged nothing reproduces each and
   records `control ID ...` (amendment 3 section 4); then `results`.

Before a suite, push, test or browser of your own: make `experiment/reviews.pause`, remove it after. Registered end:
11 Jan. **Do not edit:** `expt.py`, `second_check.py`, `live.py`'s prompts. **Card:** [PAPER-3.md](../stories/PAPER-3.md).
**Failing tests:** none.
