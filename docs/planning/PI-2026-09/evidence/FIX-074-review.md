# FIX-074 — fresh-session review

**Verdict: accepted.** Reviewed by autopilot `1226-0009-p36` (Opus 5.6 at xhigh, Sat 26 Dec 2026, from 00:10 IST), a **fresh session**
that built none of it (built and checked by `1225-1242-p4`, `1225-2215-p33`). Lane: decision path (what is sold and bought).

## Input verified

- `story/FIX-074` at `e946b387` (`79b360ba`, then `main` with FIX-073). `git diff main...story/FIX-074 | sha256sum` = `a12e6486…`, as the
  receipt says. 21 files, +394 −40. The merge kept the code change of `79b360ba` line for line. `main`'s code had not moved since, so the
  reviewed code is the merged code. Merged as `400e3a7a`.
- Full suite on `e946b387` in its clean copy, 25 Dec 22:37 to 23:33: 11,531 passed, 5 skipped, 1 xfailed (main); 62 passed (browser).

## Contract checked

A sold holding's money moves into an idea only when the idea's analysis score is 0.15 or more above the holding's own. Read in full: the
code and test diff, `build_signals`, `gated_decide`, `evaluate_switch_candidates`, the end of `decide`, the advice loop of `pipeline.py`,
`latest_actionable_verdict`, the score store's reads and write, the guest readers, `watchlist_idea`, the audit's switch lane and its
attribution. Read as a diff: the guides, the design, M5, the curated map. Not read: the generated pages.

Traced: an idea's conviction is an analysis's `final_score` at both of its sources (deep dive, watchlist), the figure the score history
keeps for a holding. The gap is tested in one place, for the advice, the other exit rule's shadow verdict and the recorded rows alike. A
history that cannot be read ends in `None`, so the buy is dropped and the sale stands. The audit reads the row's reason as free text, so
the new `holding_score_unknown` needs nothing there. Old rows load with no `origin_score`.

## Adversarial check (reviewer's own, `analysis_data/fix074/test_review_adversarial_fix074.py`, git-ignored)

60 random books of three holdings on one review day, through the real forecast store, score history, buy candidates, advisor, pipeline and
autopilot, the data gate enforcing: up to 8 analyses a holding (many stamped at the close or at the 22-session edge, every gate status),
up to 7 ideas, forecasts missing for some. The expected destination is worked out from the stored rows in UTC text, rupees and exact
decimals, with the 22 sessions counted by hand; it calls none of the changed code. All 60 agree: 80 holdings sold, 39 into an idea, 41 to
cash; every sale happened. In a first run 46 books failed: the check used two sector names the product does not have, so it refused those
ideas. That was the check's fault, not the story's.

## Tests

- The story's tests and those of the code around it: 416 passed.
- 16 faults planted one at a time, the original defect among them: 15 caught by the story's tests. The 16th (the reader asked for 44
  sessions instead of 22) is caught by the check above; the shared reader's own limit is pinned by FIX-016's
  `test_a_sell_counts_until_it_is_22_sessions_old`.
- All eight guards of CI pass on `e946b387`. The proof was not run again (session 2's, same commit).

## Findings

None at any severity that needs work. Two limits, both in the receipt and the guide, looked at again:

- **Idle cash:** the owner's book deploys idle cash the same evening, by its own rules and size. So a refused SWITCH can still end in the
  same idea, as an ordinary new position. The card does not cover that.
- **No forecast:** a holding with none is still compared at 0.5, whatever its analysis says (PR-048's choice 4, the owner's).

## Not exercised

Production was not read again. The receipt's figures match the stored output of session 1's probe (of 6 switches with a usable score, 4
would have been a plain EXIT).

## Production verification

Watch `FIX-074-W1`, after the deploy that carries `400e3a7a`: new comparison rows hold `origin_score`, and every SWITCH taken has a gap of
0.15 or more to it.
