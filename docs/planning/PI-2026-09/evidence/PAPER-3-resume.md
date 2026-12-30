# PAPER-3 resume (30 Dec 2026, phase 1230-1938-p2: driver built, handed over at the context budget)

**Done** (in `paper/experiment/`, which has no git): 59 items match the ledger; `key-main.sha256` = `54299384…72d3b0`;
`reviews.py` main run (`run --main`, `keep`, controls C01..C20: 316 slots read on the real files, nothing paid);
`score.py` (judge on the run's account, `report --segment`, `results`). 488 tests pass.

**Next, in order:**
1. **Opus check still owed** (Sonnet wrote the code): agent `checker`, opus, xhigh. It reads `runs/paper3-driver.diff`
   (before/after of reviews.py and score.py), `tests/test_reviews_main.py`, the end of `tests/test_score.py`
   (from "PAPER-3:"), plus the live files. Tests: StockAgent venv, `-m pytest tests -q -p no:cacheprovider`.
2. `../prereg/AMENDMENT-3-draft.md`: add the full hash, 59 of 60 (look-ahead 9, others 10), 123 attempts (59 survivor,
   44 no site, 20 caught), 3 voided and rechecked, 5 box-stops, 33 changes, 316 reviews, second sample 48 of 236 (2b still
   says 48 of 240). Make `AMENDMENT-3-PASTE.txt` (plain text, as amendment 2's). Send it; **the owner files it on OSF**
   (then `AMENDMENT-3-FILED`). Urgent: the registered end is 11 Jan.
3. Start `reviews.py keep` (see its docstring). It holds the suite lock 06:20-23:10: `reviews.pause` for a suite or push.
4. After all reviews: `score.py judge`, `second`, `agreement`, `results`; then reproduce the controls' findings blind.

**Do not edit:** `expt.py`, `second_check.py`, `live.py`'s prompts. **Card:** [PAPER-3.md](PAPER-3.md). **Failing tests:** none.
