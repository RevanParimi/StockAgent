# FIX-094 resume (autopilot 1227-1456-p16, 27 Dec 2026)

**State:** built, every check but the full suite passes, waits for a fresh-session review. `story/FIX-094` at `9b6e12fd` holds `c4ccceed` (FIX-083 to 090). Local, not pushed, nothing uncommitted.

**Next, in order:**
1. A fresh session (not 1227-1436-p15 or 1227-1456-p16) reviews `git diff c4ccceed..9b6e12fd` from the card, the diff and the code, not from this file. Verdict in `evidence/FIX-094-review.md`.
2. The box by day: `touch /home/coder/project/paper/experiment/planting.pause`, take the suite lock, remove the file after. `bash analysis_data/checks/check_story.sh 094 c4ccceed tests/unit/test_old_purchase_date_fix094.py` runs every check again if code changes. The 3D map's browser test
   can pass its 900 s limit on a loaded box; `analysis_data/fix094/finish.sh` (it names the commit it expects) runs it alone, then the rest.
3. From 20:30 IST, one suite: on `9b6e12fd` if it is accepted by then (it holds FIX-083 to 090 too), else on `c4ccceed`. Then the steps of [FIX-087-resume.md](FIX-087-resume.md). On another commit than `c4ccceed`, the rows of FIX-083 to 090 need its `waits_for_run` file.

**Files:** `corporate_action_list.py` (`_LISTED_SINCE`, `_lists_rows_to`, `actions_between`, `known_actions`, `known_rows_of`, `_ask_once`), `corp_actions.py` (`rows_to_sell`, `_rows_since`), `portfolio_api.py` (`delete_holding`).

**Known and left:** B-394. **Failing tests:** none.
