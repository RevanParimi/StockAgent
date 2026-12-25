# FIX-075 resume (autopilot 1225-1306-p6, 25 Dec 2026)

**Done:** built on `story/FIX-075` at `c22b7ec6` (one commit on `main`, not pushed); nothing uncommitted. Code, 42 new test cases,
documents, map and both pages. The code diff was read whole by the building session. [Receipt](FIX-075.md): the rule, the choices,
what differs from the build sheet, the limits.

**Decided:** NSE's whole-market list stands in for a failed read, live twice, then as stored on or after the review session; a list with
no row in its last two months is a failed one. No list: HOLD, note `ACTIONS_UNREAD`, every verdict, either gate mode; no index trade.

**Files:** `services/data/fetchers/corporate_action_list.py` (end), `core/portfolio/corp_actions.py` (`positions_unread`,
`sync_corp_actions`), `pipeline.py`, `advisor.py` (`_left_alone`), `autopilot.py` (`_Index`), `exit_shadow.py`, `narrator.py`,
`plain_words.py`, `review_outcomes.py`, `schemas/portfolio.py`.

**Next, in order (after FIX-073's and FIX-074's, from 25 Dec 20:30 IST):**
1. FIX-073 and FIX-074 change `advisor.py`, `pipeline.py`, `exit_shadow.py`, `plain_words.py`, `schemas/portfolio.py` and the map too.
   If either is on `main` by then, merge `main` into this branch first, rerun `generate.py` and both page builds, commit.
2. `autopilot.sh proof main..story/FIX-075`, then the guards.
3. `git switch main`, `autopilot.sh suite start <commit>`; put its `waits_for_run` in STATE.
4. On a pass: status `review_required`, a fresh session reviews from `REVIEW.md`.

**On acceptance:** a watch `FIX-075-W1`: no holding reads `ACTIONS_UNREAD` on a day a list answered; the first day one does, the job
reads `partial` and nothing of it was sold.
