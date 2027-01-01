# DATA-3 resume (2 Jan 2027, autopilot 0102-0227-p8: step 2 begun, handed over at the context budget)

Lane: decision path, then a fresh review. Branch **`story/DATA-3-step2`** (base `73beb1c9`), commit `b2a73d6d`; nothing uncommitted.
Detail: [build sheet](DATA-3-implementation.md), last section ("Step 2, phase 1"): measurements, decisions, design, tests.

**Done:** B-429 (a), `services/data/stores/metrics_cards.py` `_table`, three tests in `tests/unit/ops/test_metrics_bridge_data2.py`; proven.

**Decided:** only `telemetry.db` `request_attempts` moves (about 20 MB a month). The learning's files, `score_history_archive` (0.13 MB) and the
console stay.

## Next, in order

1. If it is 4 Jan or later, read `DATA-3-W1` first; a fault in step 1 goes before this.
2. `git switch story/DATA-3-step2`; merge main if its code moved. Write the sheet's tests in `tests/unit/ops/test_history_data3.py`, see
   them fail, then build in `services/data/stores/history.py` (`Moved`, `_night`, `_leave`, `history`), `scripts/ops/run_cost.py`
   (`run_report`) and `core/portfolio/provenance.py` (`_calls`). Few test rounds: the three-tries guard counts the red one.
3. The replay on `~/work/data3/copy/restored` (`~/work/data3/part.py` shows how); time the removal on 130,000 rows.
4. Documents with it: the sheet's "With it" (B-431 included); BACKLOG: B-429 (a) fixed, (b)'s new trigger, one entry for the learning's files.
5. Map, Atlas, guards, self-review of `main...story/DATA-3-step2`, `proof`, the suite in the clean copy, then `review_required`.
