# PR-021 resume (decision path; store, dated reader and shadow block only)

**Done:** the measurement and design in [the receipt](PR-021-implementation.md) (read its **p35** parts: they replace the older words), and step 1
on `story/PR-021`, commit `44047a6c`: `services/data/financials/filings.py` (`listings`, `parse_filing`), 15 cut-down real filings with NSE's list
rows in `tests/fixtures/financials/`, and `tests/unit/test_reported_financials_pr021.py`. **These tests have never been run.** Run as a
script over 84 saved filings, 83 gave rows. Nothing uncommitted.

**Next step:** if PR-024's suite has ended, its fresh review goes first. Then, with no suite running, on `story/PR-021`:

1. Run that test file; fix what fails.
2. `store.py` (rows, `as_known_on`, `coverage`), the invariant test first: no row published after D, over random D and every fixture.
3. `results_filings` and `integrated_results` in `services/data/fetchers/nse_disclosures.py` (`_get`, line 62), and a size limit argument on
   `fetch_document` (line 123): 12 MB here.
4. `shadow.py`, after `services/data/fetchers/search_shadow.py:480-621`; queue it beside `_shadow_company_search` in
   `src/backend/shared/pipeline/base_orchestrator.py:762`; settings beside `SEARCH_SHADOW_*` in `settings/base.py:249`. Yahoo rows here.
5. The records the receipt lists, then map, pages, proof, packet, suite.

**Data (this box, outside git):** `analysis_data/pr021/m30/` (documents and lists), `renamed/` (three renamed companies), `yf30.json`.

**Failing tests:** unknown, none run. **Opus check:** none owed (Opus wrote it).
