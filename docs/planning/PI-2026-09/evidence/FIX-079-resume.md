# FIX-079 resume (autopilot 1225-1611-p15, 25 Dec 2026)

**Done:** the code and 45 tests, committed on `story/FIX-079` as `cd01ea61` (on top of FIX-075's `c22b7ec6`; not pushed). Nothing
uncommitted. What was built, where it differs from the sheet, test results: [FIX-079.md](FIX-079.md), "Built".

**Decided:** shares are counted on the day of the close in use. The screen gets a copy; the sale books under the lock. No list from
NSE: the screen shows the stored count, the sale is refused (503).

**Files (on the branch):** `corporate_action_list.py` (`_falls_short`, `known_actions` to the end); `core/portfolio/corp_actions.py`
(`book_actions` to `counted_at`, `sync_corp_actions` phase 2); `portfolio_api.py` (`_marks`, `_counted`, `_marked_holdings`,
`delete_holding`, `get_performance`, `get_buys`); `core/delivery/weekly.py`; `portfolio.jsx` (`remove`);
`tests/unit/test_ex_date_count_fix079.py`.

**Failing tests:** none known.

**Next, in order (pause the planting before tests or page builds, HANDOFF):**
1. `git switch story/FIX-079`; self-review `git diff c22b7ec6`; plant faults; a test of the alert's text.
2. Guides (case 07-AK), M5, TECHNICAL_DESIGN, CODEBASE; map (`generate.py`, both page builds). Commit; back to `main`.
3. After FIX-078's checks: proof (against `c22b7ec6` until FIX-075 is on `main`), guards, full suite; then a fresh review.

**With FIX-077 in:** `_bought_on` in `corp_actions.py` must use `holding.first_bought`; add a test with an older lot.

**On acceptance:** a watch `FIX-079-W1`: on the first ex-date of a held bonus or split, the screen after 15:30 shows the new count.
