# HARNESS-30 — Cut needless waiting

Priority: **P2** · Scope: **planned**, before PR-032 · Lane: **light** (harness tooling; no buy, sell, size or grade).
Status lives in [STATE.json](../STATE.json). Origin: the owner's inbox, 23 Dec 2026 ("Ya go ahead").

## What it does (the owner's four parts)

1. Commits that hold **only documents** (`docs/`, and `.md` files at the root) wait and go out with the next code
   push; they go alone from 04:45 IST that night, or once one is 20 h old. The full suite still runs on the exact commit pushed.
2. A phase starts its checker **beside** the full suite, not after it. The checker only reads; a fix after either
   means a new suite run (`autopilot/protocol.md`).
3. A phase **never sits watching** a background bench, pilot or review run: it marks the story `waits_for_run` and ends.
4. STATE tells a dependency (`depends_on`) from the owner's order (`comes_after`). When the story in front cannot
   run, one that only comes after it may go ahead. The paper still goes first whenever it can run.

No test, review or guard gets weaker.

## Checked before building

HARNESS-27 and HARNESS-28 name nothing of PAPER-3 that they need: their cards gate them on their own paper evidence
and on the owner's estimate for any paid run. "After the paper" was the owner's order (22 Dec), so it is now
`comes_after`.

## Waiting, before and after

Before (15 Dec 00:00 to 23 Dec 06:50 IST, 88 phases; `devops-product/docs/PARALLEL-RESEARCH.md`, a first pass, not
reviewed): a test run 14.3 h (0.16 h a phase), a checker 8.4 h (0.10 h a phase), other gaps over 3 minutes 25.3 h.
8 of the last 15 pushes then held only documents. After: watch `HARNESS-30-W1`.
