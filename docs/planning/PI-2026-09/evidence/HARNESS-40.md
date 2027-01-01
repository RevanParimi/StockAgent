# HARNESS-40: the end of a phase says whether its story is finished (1 Jan 2027)

**Lane: light** (harness tooling in agent-harness; no app code, nothing of a buy, sell, size or grade). Accepted without a
fresh-session review. Autopilot 0101-1323-p18, built on Sonnet 5.6, checked by Opus 5.6.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| HARNESS-40 (done) | The log and status say, beside DONE, the story and its state: finished, review owed, blocked, not finished | 320 of 640 phases ended DONE after being asked to hand over; about 250 of 315 with a readable title had not finished (estimate) | every phase end names its story's state; tests cover each ending and the readers of the line still work | built and tested; shows from the runner's next start, not yet seen in a real run |

## What the line says
`phase 5 ended: DONE · FIX-101 finished`, or `built, its fresh review is owed`, `blocked`, `NOT finished: context budget reached`,
`NOT finished (<status>)`, `no story of its own`, or `STATE gives no status for it`. The status words are unchanged. `autopilot.sh
status` (and so the status page) shows the same words.

## How the phase's real story is known (the card's question)
The phase writes its id into `runs/<id>.story` with its last word (`protocol.md`; the handover message names it too): a phase may
take another story than STATE named when it started. Where it writes none, the story at its start is shown, said to be that, and
never blamed on the context budget. It is the phase's own word: nothing checks it against its commits.

## Change
agent-harness, base `2a7357f`, commits `9f4f5d7` (test first), `b10a6d5`, `32cd6fa` (the check's findings):
`autopilot.sh` (`outcome`, its call, `status`), `protocol.md`, `context_budget.py` (the message), `docs/OPERATING.md`,
`docs/EVENT-STREAM.md`, `tests/test_harness40.py` (new), `tests/test_evening.py`, `tests/test_decide.py` (stand-ins).

## Checks
- The first 9 tests were committed first and all failed on `2a7357f`'s `autopilot.sh` and `protocol.md`, then passed. The check's
  findings got 6 more failing tests before the fix. `autopilot.sh proof` counts no file at that repository's root, so this is by hand.
- Opus check (`checker`, Opus 5.6, xhigh, from the packet): no blocker; two medium (a fallback blaming the context budget on a story
  the phase never touched; `EXAM-1 step 2` garbled) and five low, all fixed in `32cd6fa`; its second look: nothing left to fix.
- Whole harness suite on `32cd6fa` (worktree, 14:14 to 14:37 IST): 1,918 tests, 6 skipped, one failure, which expects the live
  folder; after the merge that file (29 tests) and `test_harness40.py` (13) pass there. StockAgent's diff is records only.

## Not covered
- Only a DONE end is named: NOTHING_LEFT, BLOCKED and triage ends read as before, so a count of phases must leave them out.
- The short phone answer to "status" (`answer.py`, switched off) still shows only DONE.
- `none (watch reads)` is not read as `none`, and a hyphenated word before the id is taken as the id. Neither can call a wrong story
  finished.
- The runner that ran this phase holds its old functions: the first real line comes after the next `autopilot.sh start`.
