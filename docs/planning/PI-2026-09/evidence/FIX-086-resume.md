# FIX-086 resume (autopilot 1225-1941-p24, 25 Dec 2026)

**Done:** designed; tests written and seen failing on the old code (23 of 37). **No product code yet.**
The rule, the build sheet and the decisions: [FIX-086.md](FIX-086.md).

**Branch:** `story/FIX-086` = `story/FIX-079` (`460cf3ce`), no commit of its own. **Uncommitted, untracked:**
`tests/unit/test_hand_trade_close_fix086.py`. Take it along: `git checkout story/FIX-086`. On `main` it fails (no FIX-079).

**Decided:** wider than the card: after 15:30 the old price is still booked until NSE lists the day, so an older close is taken only
once that session's daily file is on disk. The CSV import has the same fault. Refuse; never book Yahoo's price unchecked.

**Files to change:** `services/api/routes/portfolio_api.py`: `add_holding`, `delete_holding`, `import_csv_endpoint`, and three small
functions after `_marked_close`. `core/` and the screens need nothing.

**Failing tests:** 23 of the 37, as they should until the code is there.

**Next:**
1. Write the code by the build sheet; make the 37 pass (they have never run on new code: check an expectation before bending the code).
2. Pin the clock in the older tests that sell or add by hand (list in the receipt); run them with the clock at 11:00, 16:00, Sunday.
3. Plant faults; run the tests with `story/FIX-080` merged in, in a scratch worktree.
4. Documents: `CODEBASE.md` (507 to 511), `README.md` (397 to 400), `AUTOPILOT_GUIDE.md` (952 to 954), `M5-portfolio.md` (297),
   `UI_SPEC.md` (371, 373, 599), a testing guide case; `generate.py` for the map.
5. Commit test and code together on `story/FIX-086`; self-review. Proof, guards and suite in the queue's turn, after FIX-085's; then a
   fresh review.
