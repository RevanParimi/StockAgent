# PR-021 resume (decision path; store, dated reader and shadow block only)

**Done:** the card's 30-stock measurement and the full design with a figure table and seven traps, in
[the receipt](PR-021-implementation.md) ("Measured", "What NSE gives", "Design"). **No code, no branch, no test yet.**
Nothing uncommitted.

**Decisions:** NSE first, Yahoo only for whole periods NSE lacks and known from the day we read it; net profit includes minorities;
only quarters and years are stored; the fill and the record run on a daemon thread after an analysis, with no new job.

**Next step:** if PR-024's suite has ended, its fresh review goes first. Then branch `story/PR-021` from main and write in this order:

1. `services/data/financials/filings.py` with its tests on real documents: `analysis_data/pr021/m30/` (this box, outside git; cut each
   to the facts a test needs). `analysis_data/pr021/tags.py '<file glob>' '<tag regex>'` prints a document's facts.
2. `store.py` (rows, `as_known_on`, `coverage`), the invariant test first.
3. `results_filings` and `integrated_results` in `services/data/fetchers/nse_disclosures.py` (`_get`, line 62), and a size limit argument on
   `fetch_document` (line 123).
4. `shadow.py`, after `services/data/fetchers/search_shadow.py:480-621`; queue it beside `_shadow_company_search` in
   `src/backend/shared/pipeline/base_orchestrator.py:762`; settings beside `SEARCH_SHADOW_*` in `settings/base.py:249`.
5. The records the receipt lists, then map, pages, proof, packet, suite.

**Failing tests:** none written. **Opus check:** none owed (Opus wrote the design).
