# PAPER-2 resume (after autopilot 1221-2228-p1, Sonnet, handed over at the context budget)

**Done, outside git in `/home/coder/project/paper/`:** `experiment/live.py`, `netguard.py`, `tests/test_live.py` (the live review session; trials of arm A and D worked, $0.27 and
$0.42, under 2 min each); `prereg/AMENDMENT-1b-draft.md` and `pool-list-2026-12-21.txt` (ready to file). **Found:** OSF version 3 holds the SEED only; draft rules 1-7 (pool, reuse,
stops) are NOT filed. `AMENDMENT-1-FILED` NOT created; no draw. Receipt: [PAPER-2.md](PAPER-2.md) (16 findings of the Opus check, what is fixed).

**State:** 30 new tests (written first, failing on the old code) cover the findings. Fixed already: `netguard.py` (node -e, npm local scripts allowed, narrower inline rule, any
layer's refusal counts) and helpers in `live.py` (`take_lock`, `held_signals`, `advisor_calls`, advisor and ReportFindings denied, NODE_USE_ENV_PROXY, TooLong on timeout, rename-safe patch).

**Exact next step: finish `run_review` in `live.py` (~line 263), then run `tests/test_live.py` until green (~90 tests):**
1. use the `take_lock()` helper (a busy lock raises `expt.LimitReached` before the try); close the lock in its own try/finally;
2. cleanup inside `with held_signals() as seen:`, then `held_signals.raise_if(seen)`; on `SystemExit` append `{item, arm, usd, folder}` to `RUNS/killed.jsonl`;
3. `calls < 1` (not 3); `advisor_calls(paths) > 0` -> why 'advisor tool used'; reachable tool -> why 'a net or connector tool...'; record `row['tools']`;
4. `br.Ended` 'api failure'/'usage limit', or 'crash'/'stalled' with 0 calls: `row['limit']=True` (not a try).
Then a second Opus check (checker, xhigh) of the new diff, and a Haiku probe that `advisor` is gone from the tool list. Then PAPER-2 waits for the owner to **file amendment 1b**;
after that: create `experiment/AMENDMENT-1-FILED`, draw the pilot, plant, survivor-check, 40 pilot reviews, amendment 2.
