# FIX-090 resume (autopilot 1227-1302-p12, 27 Dec 2026; built by 1225-2151-p31 and 1227-1244-p11)

**State:** `review_required`. `story/FIX-090`, tip `853d4d63`, on `story/FIX-089` (`fe9d75c9`: FIX-083 to 089 and `main`). Not pushed, nothing
uncommitted. Every check passes on that commit but the full suite, which was not started: the paper's planting has the box until 20:30.
Self-reviewed whole. Detail: [FIX-090.md](FIX-090.md), "Session 5".

**Next, in order:**
1. A fresh session reviews `git diff fe9d75c9..853d4d63` from the code and `REVIEW.md`, not from this file. A test or a browser needs the box: hold the
   planting (`echo x > /home/coder/project/paper/experiment/planting.pause`, take it out at the end) and wait for the lock.
2. Accepted before 20:30 IST: the night's one suite runs on this commit instead of `fe9d75c9` ([steps](FIX-087-resume.md)), and `waits_for_run` in the
   rows of FIX-083 to 089 names it. Accepted later: its own suite, after that merge.
3. Changes: a new commit, `bash analysis_data/checks/check_story.sh 090 fe9d75c9 tests/unit/test_money_in_is_not_a_gain_fix090.py` in the background
   (inputs in `analysis_data/fix090/`; put your own session in `msg_c.txt`), and a look by a session that did not make them.

**Code:** `core/portfolio/results.py` (`arrived_shares`, `capital_flows`, `money_in`), `autopilot.py` (`record_value_point`), `loss_limit.py`
(`for_run`), `corp_actions.py` (`apply_actions_to_holding`: `applied_at`), `src/backend/shared/schemas/portfolio.py` (`AppliedCorpAction`).

**Known and left:** B-376, B-393. **Failing tests:** none.
