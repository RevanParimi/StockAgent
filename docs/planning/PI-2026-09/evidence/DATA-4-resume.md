# DATA-4 resume (decision path, Opus; autopilot 1231-1153-p17, 31 Dec)

**Built, tested near the change, replayed and proven. Not run in the full suite, not reviewed.** All on `story/DATA-4`, `68f11900` (pushed; main's
code has not moved since `8b0a1357`, merged in). Nothing uncommitted. Design and results: [the build sheet](DATA-4-implementation.md), sections 8 and 9.

**Decisions**
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` are unchanged.
- An idea shelved before this keeps no run ("" = not known) until its re-dive.
- The watch judges a trade by its verdict, not by `basis`, and reads a stock's archived analyses too.
- `versions` is taken out of the four member routes; the ids and `basis` may show (a digest repeats them).
- Three older tests compare two runs byte for byte: they hold the new id and time still, nothing else.

**Failing tests:** none known. 164 of 517 test files ran; the rest have not.

**Next, in this order**
1. Main goes first. Its push under way (`autopilot.sh pushing`) or done: `autopilot.sh suite start 68f11900` (it waits for a push under
   way), record `waits_for_run`, hand over. Main unpushed, no push running and the window open before 13:30: start no suite, end the
   phase with the box free, so the runner pushes. If main's code moved first, merge main into the branch and use that commit. A test outside the 164 that compares two runs' files may fail as the three
   did: hold the id and time still there, never loosen the comparison.
2. On a pass: status `review_required`. A fresh session reviews it. No Opus check is owed (Opus builds).
3. At acceptance: the registry and STATE rows of `DATA-4-W1` (check `trade_leads_to_analysis`, 10 trading days).
