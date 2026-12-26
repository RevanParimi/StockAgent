# FIX-093 resume (autopilot 1227-0159-p27, 27 Dec 2026)

**Done:** the code, on `story/FIX-093` (from `main` `95fb090f`), `e319ae20`, not pushed, nothing uncommitted. **Compiled only: no test written or run.**
Why and what was measured: [FIX-093.md](FIX-093.md).

**Code:** `core/discovery/pledges.py` (new: `judge`, `table_fault`), `guards.py`, `core/events/disclosures.py` (`pledged_from_shareholding_xbrl`),
`scheduler.py` (`_discovery_weekly_job`), `watchdog/checks.py` (`discovery_pledge_table`), `config.yaml`, `milestones.yaml`.

**Next, when no suite runs, on the branch (merge `main` in first):**
1. `tests/unit/test_pledge_reads_fix093.py`: the card's three "Done when"; parser; age limit; later quarter wins; corrupt file; NSE down (stops after 5);
   an error in the filings keeps the screen; the job's status and note; notices on 28 Dec, 2 Jan, 9 Jan and after 28 days. Fixture: trim
   `analysis_data/fix093/INDUSINDBK.xml` as `shp_maruti_20260930.xml` was, without persons' names.
2. `test_disclosures_pr011.py` `guard_env`: NOROW, FAILED and TWOROWS now ask for filings; patch `pledges._make_nse`.
3. Run also: `test_surveillance_sector_fix011.py`, `test_discovery_universe_guards.py`, `test_discovery_screen.py`, `test_insider_signal_fix070.py`,
   `test_scheduler_discovery_job.py`, `test_price_view_fix034.py`, `test_missed_risers.py`, `test_screen_cut_pr041.py`, the watchdog's tests.
4. Documents: TECHNICAL_DESIGN ("Promoter pledge", "One check per dark source", the limit on pledge rows), M6-discovery (B-160, settings,
   failures, files), CODEBASE (`data/discovery`), TEAM_TESTING_GUIDE, Atlas `M6.yaml`, BACKLOG B-160.
5. Map model, both pages, proof, guards, self-review, suite; then `review_required`. Live by Sat 2 Jan 12:30.
