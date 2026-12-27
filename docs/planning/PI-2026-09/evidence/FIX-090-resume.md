# FIX-090 resume (autopilot 1227-1244-p11, 27 Dec 2026; built by 1225-2151-p31)

**State:** built on `story/FIX-090`, tip `f3eb17d6`, not pushed, nothing uncommitted. Decision path. `story/FIX-089` (`fe9d75c9`: FIX-083 to 089
and `main`) is in (`c75e689c`). `f3eb17d6` adds what FIX-077 made necessary: a purchase merged into a held stock arrives at its own shares.
The story's file: 49 pass; on the code before, 11 fail. Detail: [FIX-090.md](FIX-090.md), "Session 4".

**Not run yet:** planted faults, map and pages, the other test files, node tests, guards, proof, full suite.

**Next, in order:**
1. `git checkout story/FIX-090`. Hold the planting: `echo x > /home/coder/project/paper/experiment/planting.pause`, and take the file out at the end.
2. In the background: `bash analysis_data/checks/check_story.sh 090 fe9d75c9 tests/unit/test_money_in_is_not_a_gain_fix090.py` (about 20 minutes
   once the box is free). Its inputs are ready in `analysis_data/fix090/`: `mut.py` (19 faults, never run: one no test catches needs a test,
   or a reason why it changes nothing), `files.txt` (106 files), `msg_c.txt` (names session 1227-1244-p11: put your own).
3. Self-review `git diff fe9d75c9..story/FIX-090` whole, then set the story `review_required`, with the commit.
4. A fresh session reviews it. If it accepts before 20:30, the night's one suite runs on its commit instead of `fe9d75c9`
   ([steps](FIX-087-resume.md)).

**Code:** `core/portfolio/results.py` (`arrived_shares`, `capital_flows`, `money_in`), `autopilot.py` (`record_value_point`), `loss_limit.py`
(`for_run`), `corp_actions.py` (`apply_actions_to_holding`: `applied_at`), `src/backend/shared/schemas/portfolio.py` (`AppliedCorpAction`).

**Failing tests:** none known.
