# FIX-094 resume (fresh review, autopilot 1227-1556-p17, 27 Dec 2026): changes requested

**State:** `story/FIX-094` at `9b6e12fd` (holds `c4ccceed`, so FIX-083 to 090). Local, nothing uncommitted. Not accepted: [review](FIX-094-review.md), finding 1.

**The fault:** NSE's own list for a stock, asked without dates, stops at its 20 newest rows (TCS: from 25 May 2022). `corp_actions.rows_to_sell` takes any row as a full answer, so a holding bought before those rows is sold without its older bonuses.

**Next, in order:**
1. `cp analysis_data/fix094/rev/test_rr_fix094.py tests/unit/`, run it on `9b6e12fd` (it was never run): F1's three cases should fail. Take it out after.
2. Put the failing cases in `tests/unit/test_old_purchase_date_fix094.py`, with an NSE that cuts an undated own list at 20 rows; commit them first.
3. Fix `rows_to_sell` and `known_rows_of` (`corporate_action_list.py`): ask for the stock from 1 Jan 1995 to today (`corporate_events.read_corp_actions` takes no dates yet). Measure a fund first (GOLDBEES, NIFTYBEES). An answer that does not reach the first purchase refuses the sale.
   Leave the evening sync's reading alone (B-395).
4. Correct TECHNICAL_DESIGN ("When the market's list does not answer a hand sale"), M5, the Atlas passage `m56-exdate`.
5. `bash analysis_data/checks/check_story.sh 094 c4ccceed tests/unit/test_old_purchase_date_fix094.py`, the planting paused (`paper/experiment/planting.pause`, removed after). Then another fresh review.

**Tonight's suite is not this story's:** from 20:30 it runs on `c4ccceed` ([steps](FIX-087-resume.md)).

**Failing tests:** none known on the branch; F1 not run.
