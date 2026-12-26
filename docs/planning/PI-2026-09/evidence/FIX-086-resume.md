# FIX-086 resume (autopilot 1225-1950-p25, 25 Dec 2026)

**Done:** built, self-reviewed, documented; the map's model regenerated. On `story/FIX-086` (from `story/FIX-079`, `460cf3ce`), not pushed,
tip `188c8d63`. Nothing uncommitted. The rule, decisions, tests and points for the reviewer: [FIX-086.md](FIX-086.md).

**Files (on the branch):** `services/api/routes/portfolio_api.py` (`_daily_file_in`, `_newest_close`, `_sale_close`, `_entry_close` and their
callers); `tests/unit/test_hand_trade_close_fix086.py`, four older test files with the clock pinned; the documents (case 07-AQ).

**Failing tests:** none known. Not run: the full suite, the map's page test. The Atlas page is older than the technical design until built.

**Next, in the queue's turn, after FIX-085 (pause the planting first, HANDOFF):**
1. Merge `main` in (FIX-079 accepted first). `portfolio_api.py` merges by itself with each of FIX-073 to 085. Conflicts: the testing guide,
   `CODEBASE.md` (073, 074, 078) and `M5-portfolio.md` (078, 084), keep both sides' rows; the map's generated files.
   **With FIX-080 in,** two of its tests fail until `_add` in `test_close_on_its_own_basis_fix080.py` sets its clock (tried, passes):
   `screen.mp.setattr(nse_calendar, "now_ist", lambda: datetime(2026, 10, 26, 16, 30, tzinfo=nse_calendar.IST))`.
   Run `generate.py`, build both pages (`npm ci && npm run build` in `viewer` and in `atlas`); commit.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**On acceptance:** no watch: production has one hand sale in all. After the deploy, case 07-AQ in a test account.

**FIX-079 changed (`8dde0da8`, 26 Dec):** `known_rows` returns (rows, {symbol: why unread}), and NSE's whole-market list never holds a fund or an SME
stock (`known_rows_of` asks for one).
