# PR-021 resume (decision path; store, dated reader and shadow block only)

**Done:** on `story/PR-021`, commit `743137cf` (main of 29 Dec is merged in): the code of steps 1 to 4. In `services/data/financials/`: `filings.py`,
`store.py`, `yahoo.py`, `block.py`, `shadow.py`; two lists and a size limit in `nse_disclosures.py`; a thread name in `search_shadow.py`; settings
`REPORTED_FINANCIALS_*`; `_shadow_reported_financials` in `base_orchestrator.py`. Choices that differ from the design: [receipt](PR-021-implementation.md), "Built, 29 Dec".
**No pytest has run on any of it**; only `analysis_data/pr021/smoke.py` (30 companies, no network) and a read of the code. Nothing uncommitted.

**Next step**, on the branch (merge main first if its code moved). Before a test: `touch paper/experiment/planting.pause`, wait for the suite lock, remove the file after.

1. `tests/conftest.py`: an autouse fixture that sets `REPORTED_FINANCIALS_ENABLED` false (else analysis tests start the thread and ask NSE).
   `tests/unit/shared/test_sector_benchmark_sa010.py:239`: its stub needs `_shadow_reported_financials`.
2. Run `tests/unit/test_reported_financials_pr021.py`; fix what fails.
3. Write the tests the receipt lists under "Tests owed" (invariant first); Yahoo fixture: `tests/fixtures/financials/yahoo_statements.json`.
4. Shorten the block's "Not given" list: it names each period and is over half the text.
5. The records the receipt's "Records owed" lists, map and pages, proof, packet, self-review of the whole diff, suite; then `review_required`.

**Failing tests:** unknown. **Opus check:** none owed (Opus wrote it); the fresh review is.
