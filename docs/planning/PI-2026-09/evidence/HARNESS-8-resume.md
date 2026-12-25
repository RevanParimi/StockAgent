# HARNESS-8 resume (autopilot 1225-0901-p13, 25 Dec 09:12, Sonnet; handed over at the context budget)

**Built, not committed**, in `/home/coder/project/autopilot` on `main` (the live folder; `tools/` there is not ours):
`autopilot.sh` (`estimate_story` before `run_phase`, its one call, a line under each phase in `status`), `est_record.py`
(`shown`, `--show ID`), `tests/test_harness8.py` (new), `tests/test_decide.py` (one stand-in), `README.md`,
`docs/ESTIMATOR.md`. The running runner keeps the old code; `status` and the next start use the new one.

**Tests:** new ones seen red without the change (11 failed, "no config" passes both ways). After it: 203 tests of
test_harness8, est_record, decide, token2, box_events, harness12: 8 failed (run_phase called `next_story`, no
stand-in). Fixed by moving the story choice into `estimate_story`; then harness8, decide, harness12: 70 of 70.
The other three files have **not** run since that fix.

**Owed, in this order**
1. **Opus check** (`checker`, xhigh) with a packet from the autopilot folder, BASE `HEAD`, this story's card.
2. The harness's whole suite (28 min, no timeout under 40; `python3 -B -m unittest discover -s tests`), behind the
   suite lock: `touch paper/experiment/planting.pause`, `flock ~/.cache/stockagent-guarded-suite.lock`, remove after.
3. Try the real config once: `estimate_story`'s two commands (log, then `--show HARNESS-8`). On a scratch copy of
   the data the record took 12 s and the collect 3 s.
4. Commit and push agent-harness (`HARNESS-8: ...`), receipt `evidence/HARNESS-8.md`, mark done (no spending limit:
   owner, 22 Dec; the screens are SCR-12R). Delete this file.

**Decisions:** estimate shown in the log, `runs/<id>.estimate` and `status`, not in the session's prompt; a failed or
slow step never holds a phase; default config `devops-product/estimator/data/config.json`, else nothing runs.
