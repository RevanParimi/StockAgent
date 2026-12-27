# FIX-094 resume (autopilot 1227-1436-p15, 27 Dec 2026)

**State:** in progress. `story/FIX-094` (from `c4ccceed`) holds the tests alone, `7018c6d0`; no product code yet. Local, nothing uncommitted.

**Next, in order:**
1. `git switch story/FIX-094`. Take the box (step 2) and **see the new tests fail first: they were never run**. Then write the code of the [receipt's build sheet](FIX-094.md): `corporate_action_list.py` (lines 57-71, 192-200, 235-258, 286-313, 329-371), `corp_actions.py` (477-510), `portfolio_api.py` (573-580).
2. The box: `echo x > /home/coder/project/paper/experiment/planting.pause`, take the suite lock, remove the file after. `bash analysis_data/fix094/run.sh <new name> <test files>` runs files at once under that lock:
   the new file, `test_ex_date_count_fix079`, `test_corp_actions_unread_fix075`, `test_close_on_its_own_basis_fix080`, `test_entry_basis_fix084`, `test_hand_trade_close_fix086`, `test_forecast_basis_fix078`,
   `audit/test_price_basis_fix076`, `test_price_view_fix034`.
3. The documents the sheet names. Commit as `FIX-094: ...`.
4. `analysis_data/checks/check_story.sh 094 c4ccceed tests/unit/test_old_purchase_date_fix094.py` (map, both pages, tests, guards, proof). It needs in `analysis_data/fix094/`: `mut.py` (shape: `fix090/mut.py`), `files.txt` (start from `fix090/files.txt`), `msg_c.txt`.
5. Self-review of the whole diff, receipt, status `review_required`. A fresh session reviews it.

**Decided:** floor 1 Jan 1995, measured enough; the sale alone asks the stock's own list, and an empty one is no answer; a lock of its own for it; B-394 is left.

**Failing tests:** the new file, until the code is in (expected, not seen).
