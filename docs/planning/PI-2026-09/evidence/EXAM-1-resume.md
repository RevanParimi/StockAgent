# EXAM-1 resume (light; private `/home/coder/project/exam`, own git, never pushed)

Accepted without a fresh-session review (light).

## State (31 Dec 08:35; **exam code NOT committed**, base `2ecbf2f`)

- Logic 102, 715 ready, 98 exam tests pass; Opus checked twice, all fixed with tests.
- `mine/sit.py` (right and empty answer of coding and bug fixing) **still runs**: 73 of 143 at 08:30 (tmux `-L exam`, session `sit`,
  rows `mine/out/sit.jsonl`, log `~/work/exam/sit.log`). Slow because it waits for other sessions' guarded tests, not broken.
- **Two bad rows, one cause:** FIX-025 (right answer 0) and FIX-029 (held 593 of 595) both miss
  `test_no_entry_of_its_own_on_a_dark_day_holds_the_add` and `..._and_no_regime_recorded_...` in `test_analysis_time_fix024.py` of that
  time: its `_next_day_signals` builds on `date.today()`. FIX-044 mended it later, so main is not affected.

## Next

1. **Those two:** read why the day matters (31 Dec is a month's last day), then either drop such tests from `must_pass` and `held` or
   fix the copy's clock: a mark must not depend on the day of the sitting. Look for other questions with `date.today()` tests.
2. **Opus check of the second round's fixes, still owed** (`sit.py` `untouched`, `to_sit`, `row_of`; `by_hand.py`
   `same_question`, `_words`; `logic.py` merge; `made_calls.py`), then commit the exam folder.
3. Read the run: `python3 mine/selfcheck.py`; no row with `error`; FIX-079, 084, 083, 034, PR-007 hold at least 788, 110,
   50, 56, 107 (079: 788, 034: 56 so far). After a change to `sit.py` that alters a mark, run its ids again (`sit.py CLONE OUT ID`).
4. Decide: diagnosis, planning and gap marks need EXAM-2's two judges. Proposal: close EXAM-1 on the other five and record that.
5. Fingerprints. Optional: more real review faults (9), keys for 8 older changes, `facts` close to a specification.
