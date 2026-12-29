# PR-021 resume (decision path; store, dated reader and shadow block only)

**Done:** on `story/PR-021`, `44db1853`: code and tests of steps 1 to 4. 115 tests in `tests/unit/test_reported_financials{,_store,_shadow}_pr021.py` pass,
232 with their neighbours (30 Dec 00:10). Code and choices: [receipt](PR-021-implementation.md), "Built" and "Tested". Nothing uncommitted.

**Next step** (merge main first if its code moved), then `review_required`:

1. **Documents**, each beside what it says of the search shadow: `CODEBASE.md` (rows near 803 and 1081); `docs/TECHNICAL_DESIGN.md` (a part after
   "### Search shadow", line 657; settings, 348; stored data, 384); `docs/modules/M2-data.md` (174, 202, 268 and "How it fails"), `M11-measurement.md`
   (235, 308), `M12-operations.md` (341); `docs/TEAM_TESTING_GUIDE.md` (112); EDGE-ROADMAP's row (121).
2. **Map:** `tools/architecture_map/model/curated/`: `modules/M02-data.yaml` M2.4 (files, code, config, logic), `stores.yaml` (`data/financials/`), a
   passage in `atlas/M2.yaml` and `atlas/M11.yaml:295`. Then `generate.py` and the Atlas build (no build beside a suite).
3. **Watch `PR-021-W1`** on the branch: `config/milestones.yaml` and a STATE row, as PR-024's (`470051cf`): two weeks of rows; coverage, block size,
   agreement with today's text.
4. The receipt's "Open for the builder": what NSE's 3 requests a second leave for a dive during a first fill.
5. Self-review of the whole diff (`main...story/PR-021`), `proof main..HEAD`, packet, the suite in the clean copy (`autopilot.sh suite start`).

**Failing tests:** none known; the full suite has not run. **Opus check:** none owed (Opus wrote it); the fresh review is.
