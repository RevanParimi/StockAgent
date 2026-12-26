# FIX-073 — fresh-session review

**Verdict: accepted.** Reviewed by autopilot `1225-2200-p32` (Opus 5.6 at xhigh, Fri 25 Dec 2026, from 22:01 IST), a **fresh session**
that built none of it (built and checked by `1225-1200-p2`, `1225-1236-p3`, `1225-2009-p26`). Lane: decision path (what is sold).

## Input verified

- `story/FIX-073` at `3d4f6266`, two commits on `5a23f509`. `git diff main...story/FIX-073 | sha256sum` = `fed60d85…`, as the receipt says.
  27 files, +637 −73. `main` had moved by documents only, so the reviewed code is the merged code. Merged as `c29acd64`.
- Full suite on `3d4f6266` in its clean copy, 21:06 to 22:07: 11,505 passed, 5 skipped, 1 xfailed (main); 62 passed (browser).

## Contract checked

One TRIM sells 25%; the next waits for a review at which the rule found no reason (`trim_rule` `clear`). "Confidence fell" is each
row still ahead at the close less the same row at issue, averaged. Read in full: the code and test diff, `build_signals`, `decide`,
`gated_decide`, the advice loop of `pipeline.py`, `_execute_sells`, `execute_advice` up to the deployment step,
`_revise_remaining_forecasts`, `add_holding`, the CSV import, `_successor_holding`, the plain words. Read as a diff: the guides, the
design, M5 and the curated map. Not read: the generated map files.

Traced: a holding with no close is not advised, so its mark stays; a run for an earlier day returns before the mark can change; the
deployment step works on a copy that keeps the mark; an added lot merges into the holding and keeps it; `portfolio.json` stores the
whole model; the one writer of row confidence records every change, and a re-forecast builds new rows, so "as issued" is right.

## Adversarial check (reviewer's own, `analysis_data/fix073/test_review_adversarial_fix073.py`, git-ignored)

65 sessions over July to September 2026, 8 random histories: real monthly forecasts, the real daily revision, the data gate enforcing,
random closes around +25%, identity holds, missing forecasts, one 1:1 bonus. The expected sales come from a count that keeps its own
copy of each row at issue and at each close and never calls the changed code. All 8 agree on every day: 60 sales, each wait ended
only by a clear review. A first run disagreed on 4 because the check left the data gate in `record` mode, where an identity hold is
noted and not applied; that was the check's fault, not the story's.

## Tests

- The two test files: 103 passed. 14 faults planted one at a time: 13 caught. The 14th (the ADD rule looked at while the reason to
  trim lasts) changes no verdict, since a TRIM outranks an ADD; planted so that it does change one, it is caught.
- Guards on `3d4f6266`: lock file, broad except, KT documents, map, watches, deletions, handoff size pass. The proof was not run
  again (session 3's, same commit).

## Findings

| # | Severity | Finding | Disposition |
|---|---|---|---|
| 1 | low | Late in a month nearly every forecast row is cut by more than 0.05, so a holding above +25% is trimmed about once a month for a reason that says little about the stock | Already B-361; the card asks for this reading. PR-048's choice 2 (drop TRIM) would end it |

No critical, high or medium finding.

## Not exercised

Production: no TRIM has ever fired there (read 25 Dec, receipt). Not repeated here.

## Production verification

Watch `FIX-073-W1`, after the deploy that carries `c29acd64`: new advice rows carry `trim_rule`; the first TRIM is one sale, and later
rows with the reason still there read HOLD with `ALREADY_TRIMMED`.
