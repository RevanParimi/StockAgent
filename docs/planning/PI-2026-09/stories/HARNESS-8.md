# HARNESS-8 — A cost estimate and a limit per story

Priority: **P2** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **light**
(a harness feature in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: The owner's inbox, 14 Dec 2026 (3 of 5; after HARNESS-7). Filed 14 Dec 2026.
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a
row, a secret or a log line from the harness.

**When:** after the planned work; after HARNESS-7.

**Widened (owner, 24 Dec 2026):** an estimator of tokens and hours for a requirement; the design is `devops-product/docs/ESTIMATOR.md`
(outside this repository). Account b's second lane builds it (STATE `blocked_reason`); no spending limit is built (owner, 22 Dec).

## Why

`logs/harness.db` already prices calls, subagents included; nothing estimates before a start or stops a story.
## What to build

1. An estimate before a story starts, shown with the story (from the median and p90 of accepted stories).
2. A limit per story: suggested start $25 or 4 phases (from 5 Dec the median accepted story was about $10, p90 about $21, at
   API prices). Past the limit the run stops and asks the owner, with a recommended option.
3. Big planned stories (SA-036, PR-012) can be given a higher limit up front, recorded in STATE.
4. Tests on an invented log: under, at and over the limit; a raised limit; the stop's message.

## Done when

A story over its limit stops and asks; the estimate is shown at the start; the tests pass.
