# FIX-085 resume (autopilot 1225-1912-p23, 25 Dec 2026)

**Done:** built, self-reviewed, documented; map regenerated. On `story/FIX-085`, not pushed: `df94d89a`, from `main` (`848076a7`).
Nothing uncommitted. What was measured and built, and the points for the reviewer: [FIX-085.md](FIX-085.md).

**Files (on the branch):** `src/backend/sectors/registry.py` (`key_for`), `core/portfolio/store.py` (`import_csv`),
`services/api/routes/portfolio_api.py` (`_resolve_sector`); `tests/unit/test_import_sector_fix085.py`; `docs/AUTOPILOT_GUIDE.md`,
`CODEBASE.md`, `README.md`, `docs/TEAM_TESTING_GUIDE.md` (case 07-AP); the map's generated files.

**Failing tests:** none known; the map's page test (`test_viewer_browser_map002.py`) gave no result, and needs the pages built. The full suite has not run.

**Next, in the queue's turn, after FIX-084 (pause the planting first, HANDOFF):**
1. Merge `main` in. Tried against FIX-077, 079, 080 and 084: no code conflict, only the testing guide (keep both rows) and the map's
   generated files. Run `generate.py`, then build both pages (`npm ci && npm run build` in
   `viewer` and in `atlas`); commit.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**On acceptance:** no watch: production has no imported row to read. Close on the tests and the deploy.
