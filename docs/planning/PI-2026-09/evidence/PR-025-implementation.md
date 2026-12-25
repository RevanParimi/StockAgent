# PR-025 step 1 — do two runs agree? (implementation)

Autopilot 1225-2239-p34 (code and tests) and 1225-2246-p35 (documents, map, checks, fixes), both Sonnet 5.6. Lane: **light**
(a report; no conviction, shelf or buy changes). `story/PR-025`: `915e80f4`, `f995fdd1`, `b9b39b48`. **Step 1 accepted without a fresh-session
review, 26 Dec 2026** (light lane), merged as `8ae47ad9`. Not deployed yet.

## What it does

For 14 days from the first repeat, the weekly discovery run asks up to 20 dives' analyses again (one analyst and one aggregator
call) on the identical data bundle, after the shelf and the paper reviews, and records both answers in
`data/discovery/second_runs.jsonl` (`core/discovery/second_run.py`). Nothing decides by the second answer. Read it with
`second_run.summarise(second_run.load())`.

## Decisions

- A repeat is two calls (conviction comes from the aggregator), so 20 analyses a week, not the card's "20 calls".
- A shelf flip is the shelf's own answer differing. **The finding:** under 30 pairs, too few; not needed only if verdicts differ
  for under 5% of pairs and convictions by under 0.05 on average (the card's line) **and** the shelf's answer for under 5%
  (added, stricter: the floor or the model's verdict can flip it while the verdict holds).
- `discovery_weekly` is 140 minutes in the push window (Saturday opens 14:50); put back when the 14 days end.

## Opus check (on `915e80f4`, `checker`, xhigh)

No path found where the second answer reaches a buy, sale, size, shelf or grade; lane light is right. Findings:

| # | Finding | Done |
|---|---|---|
| 1 | Medium: the second answer skipped the data gate, so a truncated answer could read as agreement | gate applied; test |
| 2 | Medium: the finding tested shelf flips, not the card's verdict flips | both required; first-shelved flips reported; tests |
| 3 | Medium: 120 minutes too short (hand-started runs took 113) | 140; window tests |
| 4 | Medium-low: an empty aggregator answer counted as 0.50 NEUTRAL | a failure, on both runs; tests |
| 5 | Low: a restart during the repeats loses the run's result line and job record | comment corrected; not moved |
| 6 | Low: tests would not catch wrong weights or a raising measurement | tests added |
| 7 | Low: three wordings | fixed |

**The fixes themselves have not had an Opus check yet: it is owed.** One repeat can still take about 24 minutes if every call
times out (the runner also asks the live app before a push).

## Tests

- Before the fixes: the new tests failed on `915e80f4` (13 of 71). After: 68 files that name this code, 2561 passed.
- Proof (`main..HEAD` on the branch): fails without the change, passes with it. Map, broad-except and KT guards pass.
- Full suite on `f995fdd1` in the clean copy, started 26 Dec 00:08: result pending. (The one on `915e80f4`'s first form was
  stopped for the fixes.)

## Changed

`core/discovery/{second_run,__init__,deep_dive}.py`, `base_orchestrator.py`, `signal_aggregator.py`, `config.yaml`,
`scripts/ci/push_window.py`, two test files, CODEBASE, TECHNICAL_DESIGN, AGENTIC_DESIGN, M6, M12 runbook, testing guide 06-AB, map.

## After FIX-074 (26 Dec, autopilot 1226-0111-p37, Sonnet 5.6)

- Merged `main` twice: `3ac75a99` (FIX-074; conflicts only in the generated map, made again, both pages rebuilt) and
  `b9b39b48` (FIX-069's test). Proof (`main..story/PR-025`): 1 proven. Guards: broad-except, deletions, handoff size,
  lock, resume, watches, KT docs, map: all pass.
- **Second Opus check** (`checker`, xhigh, reading only, no packet: the runner was testing a push): the seven fixes hold,
  the FIX-074 merge does not interact, nothing decides by the second answer; five low findings, none blocking. 1 (four
  failures could leave under 30 pairs): first look of `PR-025-W1` on 3 Jan. 2 to 5: B-378; the card got its cost line.
- Full suite on `b9b39b48` in the clean copy, started 26 Dec 01:16. (The pass on `f995fdd1`, 26 Dec 01:02, was before
  the merge: 11,531 and 62.)

## Accepted (26 Dec, autopilot 1226-0121-p38, Opus 5.6)

- Full suite on `b9b39b48` in the clean copy: **passed, 11,558 and 62**. No code had moved on `main` since that commit, so the
  result counts for the merge `8ae47ad9`.
- **Not done:** nothing is deployed yet; the first repeats come with the discovery run of Sat 2 Jan. Watch `PR-025-W1`.
- Steps 2 to 4 wait for its finding, and are built only if it says "needed".
