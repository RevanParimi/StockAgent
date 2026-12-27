# FIX-094 resume (autopilot 1227-1603-p18, 27 Dec 2026): the review's finding is fixed, the checks are left

**State:** `story/FIX-094` at `bf3c3310` (holds `c4ccceed`, so FIX-083 to 090). Local, nothing uncommitted. In progress.

**Done:** the review's finding 1. `a0118e07`: 24 more cases with an NSE that cuts a stock's own list at 20 rows. `d59ca0ad`: the fix, TECHNICAL_DESIGN, M5, guide 07-AK, the Atlas passage. `bf3c3310`: a count in a comment. Results: receipt, "After the first review".

**The change** (`corporate_action_list.py`, end: `_starts`, `_read_whole`, `known_rows_of(code, on, since)`; callers `corp_actions.rows_to_sell` and `_rows_since`): a list under 20 rows is whole; a cut one answers if it begins by the purchase; else NSE is asked with dates, and must name the newest rows too, or the sale is refused.
Dates first was not possible: NSE then has no row of a fund (GOLDBEES's split).

**Next, in order:**
1. `touch paper/experiment/planting.pause` (in the project folder), on the story branch:
   `LANES=3 bash analysis_data/checks/check_story.sh 094 c4ccceed tests/unit/test_old_purchase_date_fix094.py`, about 30 minutes, not while a suite or a push test runs; it commits the map and pages itself (`msg_c.txt` is ready). Remove the pause file after.
   `mut.py` has 35 faults, 17 of them new and never run: one missed means a missing case. The 3D browser test may hit 900 s on a loaded box: `fix094/finish.sh` shows how it was run alone.
2. Self-review `git diff c4ccceed..story/FIX-094`; the receipt's numbers; status `review_required`; then a fresh review by another session.

**Tonight's suite is not this story's:** from 20:30 it runs on `c4ccceed` ([steps](FIX-087-resume.md)).

**Failing tests:** none known.
