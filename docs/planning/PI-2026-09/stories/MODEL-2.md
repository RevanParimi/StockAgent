# MODEL-2 — Bench for the move to Opus 5.6 and Sonnet 5.6

Priority: **P2** · Scope: **planned**, after the paper order and EFF-50 · Estimate: **3 points** (provisional) · Lane: **light** (harness
benches in scratch copies; no app code, no buy, sell, size, grade, ledger or access change). More than one phase.

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 22 Dec 2026 ("pin both to 5.6. And the bench and
Queue it"), filed by autopilot 1222-0811-p9 (records only; nothing built or run). Design: agent-harness `docs/MODEL-BENCH.md`.

## What is true

- Both models are pinned to 5.6 since 22 Dec (both accounts' settings; CLAUDE.md section 9) and their prices are in the harness's table.
  This bench does not decide the pins; it decides the check's effort and says how 5.6 builds against 5.5.
- HARNESS-20's 16 planted faults were all caught by both arms, so they cannot tell two good checkers apart.

## What to build and run, in order

1. **A harder set of faults first:** subtler plants, and defects a check or a review really missed (from the receipts and the backlog).
   A set that every arm passes proves nothing: say how many of its faults the present check misses.
2. **Checker:** Opus 5.6 at High against Opus 5.6 at xhigh, only the effort changed. High passes only if it catches **every** fault
   that xhigh catches.
3. **Builder:** 5.6 against 5.5 on the 8 stories of `bench_tasks`, after step 2.

## Done when

- The pass rule and the cost estimate of each step are written before its first paid run and **have gone to the owner**; a paid run
  stops at 3x its estimate.
- Each step's report says passed or failed against its rule. The check's effort stays `xhigh` until step 2 passes.
- New harness code has its tests (`autopilot.sh proof` for a fix).

## The exam (added 30 Dec 2026)

The StockAgent model exam ([EXAM-1](EXAM-1.md), [EXAM-2](EXAM-2.md)) can be used in place of this bench's own small set.
