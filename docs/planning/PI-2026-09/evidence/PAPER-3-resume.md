# PAPER-3 resume (30 Dec 2026, phase 1230-1934-p1: read only, no code yet)

**Planting ended** 30 Dec 10:41: segment spent, **59 of 60** (look-ahead 9, others 10); 123 attempts (59 survivor, 44 no site,
20 caught), 3 voided and rechecked, 5 `box-stop` rows; 33 changes (1 item 15, 2: 10, 3: 8). No session or pause file left.

**Next, in `paper/experiment/`** (tests first: StockAgent venv, `-m pytest tests -q -p no:cacheprovider`; then the Opus check):
1. Check each `runs/items/M*.json` patch against the ledger; `expt.key_hash` over `key/M01..M59.json`; keep it in `key-main.sha256`.
2. `../prereg/AMENDMENT-3-draft.md`: the hash, the numbers above, 316 reviews, second sample 48 of 236; make `AMENDMENT-3-PASTE.txt`;
   the owner files it (then `AMENDMENT-3-FILED`).
3. `reviews.py`: M items + C01..C20 (`draw.json` controls, check against `expt.order`; patch `git diff --binary parent commit`,
   `plant.card_of`); `expt.STOP_USD`, `expt.MARKER3`, refuse a changed key hash; preflight once per item (copies are 1.2 GB);
   a `keep` like `plant.keep` with `reviews.pause` and `reviews.done`; at the end `score.void`, rerun.
4. `score.py`: the judge on the run's account (fixed 'a' ends 4 Jan); `report` by segment; main results: H1-H3 also first-round
   only, verdict-only catch, controls not accepted by arm, refused until complete. Later: reproduce controls' findings blind.

**Do not edit:** `expt.py` (filed hash, unchanged today), `second_check.py`, `live.py`'s prompts.
**Reviews and pushes:** a review holds the suite lock 06:20-23:10, so a daytime push or suite gets exit 6: pause for those.
**Card:** [PAPER-3.md](PAPER-3.md). **Failing tests:** none.
