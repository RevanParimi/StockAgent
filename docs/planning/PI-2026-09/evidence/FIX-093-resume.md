# FIX-093 resume (autopilot 1227-0209-p28, 27 Dec 2026)

**Done:** code, tests and documents, on `story/FIX-093`, `5026675e` (main `aacc6030` in it), not pushed, nothing uncommitted.
**No test was run:** FIX-079's suite held the box. Why and what was measured: [FIX-093.md](FIX-093.md).

**This session:** `pledges.py::_from_filings` leaves out one filing that breaks the reader and reads the others;
`tests/unit/test_pledge_reads_fix093.py` (new) with the fixture `shp_indusindbk_20260930.xml`;
`test_disclosures_pr011.py::guard_env` patched; TECHNICAL_DESIGN, M6-discovery, DELETIONS, the testing guide's 06-AC,
BACKLOG B-160 (story branch), `milestones.yaml`, the Atlas `M6.yaml` and `M06-discovery.yaml`.

**Next, on the branch, when no suite runs (merge `main` in first):**
1. Run the new file; a failure may be the test's own mistake (never run). Least sure: the three job tests' baseline and the 28-day notice.
2. Run also: `test_disclosures_pr011.py`, `test_surveillance_sector_fix011.py`, `test_discovery_universe_guards.py`,
   `test_discovery_screen.py`, `test_insider_signal_fix070.py`, `test_scheduler_discovery_job.py`, `test_price_view_fix034.py`,
   `test_missed_risers.py`, `test_screen_cut_pr041.py`, `tests/unit/ops/`.
3. `tools/architecture_map/model/generate.py`, then both pages (`npm ci && npm run build` in `viewer` and `atlas`); commit.
4. Self-review of the whole diff (`git diff main...story/FIX-093`), proof `main..story/FIX-093`, the CI guards.
5. Suite in the clean copy; receipt; status `review_required`; then a fresh review. **Live by Sat 2 Jan 12:30.**

**Decided:** see the receipt. **Failing tests:** unknown, none run.
