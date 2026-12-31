# DATA-4 resume (decision path, Opus; autopilot 1231-1138-p16, 31 Dec)

**Built, tested near the change and replayed. Not proven, not run in the full suite, not reviewed.** All on `story/DATA-4`,
`a9e1658a` (pushed; main at `8b0a1357` is merged in). Nothing uncommitted.
Design: [the build sheet](DATA-4-implementation.md); section 8 has the results.

**Decisions**
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` are unchanged.
- An idea shelved before this keeps no run ("" = not known) until its re-dive.
- The watch judges a trade by its verdict, not by `basis`, and reads a stock's archived analyses too.
- `versions` is taken out of the four member routes; the ids and `basis` may show (a digest repeats them).
- Three older tests compare two runs byte for byte: they hold the new id and time still, nothing else.

**Failing tests:** none known. 164 of 517 test files ran; the rest have not.

**Next, in this order**
1. `autopilot.sh proof main..story/DATA-4` (not while a suite or a push runs).
2. Main goes first: between 12:05 and 13:30 IST on 31 Dec start no suite of this story before main's push has ended
   (`autopilot.sh pushing`).
3. `autopilot.sh suite start a9e1658a`, record `waits_for_run`, hand over. A test outside the 164 that compares two runs' files may
   fail as the three did: hold the id and time still there, never loosen the comparison.
4. On a pass: status `review_required`. A fresh session reviews it. No Opus check is owed (Opus builds).
5. At acceptance: the registry and STATE rows of `DATA-4-W1` (check `trade_leads_to_analysis`, 10 trading days).
