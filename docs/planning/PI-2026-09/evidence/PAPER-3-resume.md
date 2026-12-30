# PAPER-3 resume (30 Dec 2026, autopilot 1230-1946-p3: driver Opus-checked; waits for the owner to file amendment 3)

**Done** (in `paper/`, no git): 59 items; `key-main.sha256` = `54299384…72d3b0`; `reviews.py` (main run, `keep`, controls)
and `score.py` (judge, `results`, `controls`/`control`) checked by Opus, its findings fixed with tests; 503 tests pass.
`prereg/AMENDMENT-3-PASTE.txt` made. No review has run; nothing paid.

**Next, when the owner says amendment 3 is filed:**
1. Compare the hash in the OSF text with `key-main.sha256`, then create `experiment/AMENDMENT-3-FILED`.
2. Start `reviews.py keep` (docstring; tests: StockAgent venv, `-m pytest tests -q -p no:cacheprovider`). It holds the
   suite lock by day: make `experiment/reviews.pause` before a suite, push, test or browser, remove it after.
   Waiting phase: `reviews.done`, and also check the process still lives (a kill -9 or restart writes nothing).
3. After all reviews: `score.py judge`, `second`, `agreement`; `score.py controls`, then a fresh Opus session that
   reviewed and judged nothing reproduces each and records `control ID ...` (amendment 3 section 4); then `results`.

Registered end: 11 Jan. **Do not edit:** `expt.py`, `second_check.py`, `live.py`'s prompts. **Card:** [PAPER-3.md](PAPER-3.md).
**Failing tests:** none.
