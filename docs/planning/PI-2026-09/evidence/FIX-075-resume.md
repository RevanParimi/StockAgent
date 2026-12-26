# FIX-075 resume (autopilot 1226-1258-p2, 26 Dec 2026)

**State:** the [fresh review](FIX-075-review.md)'s changes are made: `story/FIX-075` at `9ad2a98c`, not merged, not pushed, nothing
uncommitted. Tests, proof and the eight guards pass on it ([receipt](FIX-075.md), "Session 5"). **Owed: the full suite, then a new fresh
review.**

**Decided:** NSE's whole-market list answers only for a stock it names, by any row in a year at least (`corp_actions.py::_rows_of`,
`corporate_action_list.py::actions_between`); a fund, the index units and an SME stock wait. Not read: NSE's `mf` and `sme` lists.

**Next, in order:**
1. From 20:30 IST (the paper's planting has the box by day), checkout on `main`: `autopilot.sh suite start 9ad2a98c`; put the
   `waits_for_run` it prints in this story's STATE row. If main's code moved since `1a59b52a`, merge main in first, make the map and both
   pages again, and run proof and guards on that commit.
2. On a pass (`autopilot.sh suite result 9ad2a98c`): status `review_required`. A **new** fresh session reviews from `REVIEW.md`.
3. `story/FIX-076`, 079, 080, 084, 086 and 087 are built on this story and take `9ad2a98c` in. Each that reads the list itself must decide
   what "no row" means there: 076 (`core/audit/price_basis.py`), 079 (`known_rows`, `pending_actions`), 084 (`entry_basis.py`, `_convert`).

**Failing tests:** none. **On acceptance:** a watch `FIX-075-W1`: no holding reads `ACTIONS_UNREAD` on a day a list answered for it; the
first day one does, the job reads `partial` and nothing of it was sold.
