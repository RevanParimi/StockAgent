# FIX-079 resume (autopilot 1225-1605-p14, 25 Dec 2026)

**Done:** the code read, the design. **No code, no test; nothing uncommitted.** `story/FIX-079` is made from `story/FIX-075`
(`c22b7ec6`) and has no commit of its own. **Build sheet, decisions, test list:** [FIX-079.md](FIX-079.md).

**Decided:** an action counts when its ex-date is on or before the day of the close in use. The screen applies it to a copy; the sale
books it under the lock. No list from NSE: the screen shows the stored count, the sale is refused (503).

**Files (lines on `story/FIX-075`):** `services/data/fetchers/corporate_action_list.py` 150-240; `core/portfolio/corp_actions.py`
295-392, 412-538; `services/api/routes/portfolio_api.py` (same as `main`) 286-330, 457-525, 704-750, 824-855, 924-932;
`core/delivery/weekly.py` 41-57, 219-250; `src/frontend/prototypes/portfolio.jsx` 1057-1072; `tests/conftest.py` (`_no_corporate_action_list`).

**Next, in order:**
1. `git switch story/FIX-079`. If FIX-075 changed since `c22b7ec6` or is on `main`, bring that in first.
2. Write the receipt's first two tests, see them fail, then build 1 to 5 of the sheet.
3. Guides (case 07-AK), M5, TECHNICAL_DESIGN, map (`generate.py`, both page builds; pause the planting first, HANDOFF).
4. Proof (against FIX-075's commit until that is on `main`), guards and suite after FIX-078's; then a fresh review.

**With FIX-077 in:** ask the list from `holding.first_bought`, not `buy_date`; add a test with an older lot.

**On acceptance:** a watch `FIX-079-W1`: on the first ex-date of a held bonus or split, the screen after 15:30 shows the new count.
