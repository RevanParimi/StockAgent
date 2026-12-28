# FIX-083: fresh-session review

**Verdict: accepted at `bca263f0`, and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`** (not started: the paper's planting has the box until 20:30 IST; it may be a later commit of
the chain, such as FIX-084's, so that one suite covers both). Until then the story stays open and `main` does not hold it. No finding blocks it. Reviewed by autopilot `1227-0724-p1` (Opus 5.6 at xhigh,
27 Dec 2026), a **fresh session** that built none of it. An earlier fresh review (`1227-0617-p40`) read the change and stopped at its context budget with no verdict; this one read it again and ran the
checks. Lane: decision path (what is bought).

## Input verified

- The story as built: `git diff fe517257..40bc1892`, 22 files, +399 −37. `main` (with FIX-082 and FIX-092) was merged in as `d3f0053d`; only the map's generated files conflicted, and the map and both pages were made again.
  The story's product lines are the same before and after (compared by hash).
- `057ff6ae` adds this review's three test cases and corrects one sentence in `loss_limit.py`'s note; no rule changes. `git diff main...bca263f0`: sha256 `3205cbb80242515f` (first 16).
- Read: the diff but the generated files; `deployment.py`, `autopilot.py` (sales, buys, top-ups, deployment, `execute_advice`), `state.py`, `exit_shadow.py` (benchmark, `switch_buy_lands`), `pipeline.py` around the
  four callers, `parking.py`'s target and trades, `plain_words.py`, `explain.py`, the ADD rule, the daily review's regime step.

## What was checked

- **The sale never waits for the answer.** Sales are made first; the label's reader catches a missing, damaged or half-written file, so the question cannot fail the run.
- **Two switches on one closed day** each name their own idea and their own money on their own sale.
- **Units parked in the index** pay for no switch: with no regime they are kept; in a crisis parking's own rule sells them, once.
- **Day by day with the sticky label:** a crisis on Thursday 9 July and calm readings after it: SWITCH is closed on the 9th, 10th and 13th and opens on the 14th, the third calm day.
- **Every label:** a SWITCH and deployment stand still on the same days, on the shipped settings.
- **Planted faults:** the builder's 13 and 3 of this review's, all caught by the story's own file.

## The builder's three questions

1. **Another path that opens a position on such a day: none.** Deployment is closed by its target, parking buys nothing, a top-up is held by the advisor. Nothing else calls the executor.
2. **An older day reviewed after a newer one** has no label, so its SWITCH buys nothing: right, and the same as deployment. A book that ran the newer day refuses such a run anyway.
3. **Is the suite's calm default too kind? No.** With it switched off, 38 tests of the 48 files that touch a SWITCH fail, each only because no regime is recorded; every one is about another rule (band, caps, costs, identity,
   the analysis's time, cases). A test that names a regime, or keeps a regime file of its own, still meets the rule.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Test | The story's file did not check two switches on one day, nor parked units | Added, `057ff6ae` |
| Low | `loss_limit.py`'s note said a switch's purchase and a top-up go on "on a MACRO_CRISIS day"; neither does | Corrected, `057ff6ae` |
| Low | On a crisis day a sale is graded against the Nifty though its money waits in cash (both of production's books). Older than this story; the receipt's "the row says cash" holds only for a book without deployment | [BACKLOG](../BACKLOG.md) B-389 |
| Low | An account without the autopilot is still told to move the money on such a day | B-371, the builder's |

## Commands and results

- `bash analysis_data/fix083/rev/go083.sh`, 07:30 to 07:37 IST, exit 0: the reviewer's cases 12 passed; the story's file 29; 103 test files 4,518; 148 page tests; both pages built; the eight guards; proof of
  `main..story/FIX-083` "1 fix(es) … 0 not proven".
- `analysis_data/fix083/rev/out/off083.sh`: the 48 SWITCH files with the calm default off, 38 failed and 2,534 passed, read above. Output, git-ignored, in the same folder.

**Not exercised:** the full suite; production (the builder's read of 160 review days, none of them closed, stands).

## Production verification (once live)

Watch `FIX-083-W1`, read-only, first look Sun 31 Jan 2027, deadline Wed 30 Jun 2027: on a day recorded MACRO_CRISIS or without a regime, a SWITCH's sale has no BUY of the same advice, and its note says
"buy leg skipped" with the market regime. Fail: a FIX card.
