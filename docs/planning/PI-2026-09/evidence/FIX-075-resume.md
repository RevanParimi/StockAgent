# FIX-075 resume (autopilot 1226-0121-p38, 26 Dec 2026)

**State:** `story/FIX-075` at `6d3bafce`, nothing uncommitted. [Receipt](FIX-075.md): the rule, the choices, the limits.
- `d1c276b4`: `main` with FIX-073 and FIX-074 merged in. By hand: `advisor.decide`'s docstring, `plain_words.NOTE_ORDER`
  (`ACTIONS_UNREAD` before `ALREADY_TRIMMED`), CODEBASE, the testing guide. The code files' story changes are otherwise unchanged.
- `3a50e81f`, `6d3bafce`: two new tests in `test_corp_actions_unread_fix075.py` (an unread day does not re-arm a TRIM; a dividend
  from the market's list is credited once). **Neither has been run**, nor has any test on the merged code: a suite was running.
- The code diff was read again whole by this session: no finding.

**The two map pages on the branch are `main`'s, not rebuilt.**

**Next, in order:**
1. Merge `main` in (it has PR-025, `8ae47ad9`): expect conflicts in the map, CODEBASE and the testing guide only. Run `generate.py`, then
   `npm ci && npm run build` in `tools/architecture_map/viewer` and `atlas`; commit.
2. Run the story's tests and those of the files it changes (`test_exit_fix018`, `_fix016`, `test_trim_once_fix073`,
   `test_switch_like_with_like_fix074`, the corporate-action and pipeline tests), the map's guard and logic tests.
3. `autopilot.sh proof main..story/FIX-075`, then the guards.
4. `git switch main`, `autopilot.sh suite start <commit>`; give the STATE row its `waits_for_run` as printed.
5. On a pass: status `review_required`, a fresh session reviews from `REVIEW.md`.

**On acceptance:** a watch `FIX-075-W1`: no holding reads `ACTIONS_UNREAD` on a day a list answered; the first day one does, the job
reads `partial` and nothing of it was sold.
