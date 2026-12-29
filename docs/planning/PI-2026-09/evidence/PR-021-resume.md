# PR-021 resume (decision path; store, dated reader and shadow block only)

**Done:** on `story/PR-021`, `cc0b6a6a`: code of steps 1 to 4, read whole on 30 Dec. 115 tests passed on `44db1853`; the last commit (renamed companies,
an empty old list) adds 6 cases that **have not run**. Nothing uncommitted. Facts and choices: [receipt](PR-021-implementation.md), "Self-review" and "Build sheet".

**Next step** (merge main first if its code moved), then `review_required`:

1. **Run** `tests/unit/test_reported_financials{,_store,_shadow}_pr021.py` when no suite or push test runs (the paper's planting may hold the lock:
   `touch /home/coder/project/paper/experiment/planting.pause`, remove it after). The renamed-company and empty-list cases must fail on `44db1853`'s `shadow.py`.
2. **Documents** (text: "Build sheet"), beside the search shadow's lines: `CODEBASE.md` (1054, 1081, settings near 803); `docs/TECHNICAL_DESIGN.md` (a part
   after "### Search shadow", 658; settings 348; records 384); `docs/modules/M2-data.md` (174, 202, 244, 268, section 7), `M11-measurement.md` (206, 235, 308),
   `M12-operations.md` (341); `docs/TEAM_TESTING_GUIDE.md` (after 119); EDGE-ROADMAP's row (122). Print only these lines: the files are long.
3. **Map:** `tools/architecture_map/model/curated/`: `modules/M02-data.yaml` (M2.4), `M03-research.yaml` (41), `M11-measurement.yaml` (M11.4), `stores.yaml`,
   `atlas/M2.yaml` (a `feeds-` passage), `atlas/M11.yaml` (295). Then `generate.py` and the Atlas build (not beside a suite).
4. **Watch `PR-021-W1`**: `config/milestones.yaml` and a STATE row, as PR-024's (`470051cf`): two weeks of rows; coverage, block size, failures, agreement
   with today's text.
5. `proof main..HEAD`, packet, the suite in the clean copy (`autopilot.sh suite start`).

**Opus check:** none owed (Opus wrote it); the fresh review is.
