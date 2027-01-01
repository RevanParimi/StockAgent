# DATA-2 — The bridge: every night, logs become daily metrics

Priority: **P2** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **light: it only reads the logs; fresh review because later removals rest on it**. Status lives in
[STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Measured facts and sources: [the research](../evidence/DATA-RESEARCH-2026-12-29.md).

**Goal.** A question about any day, one year on, is answered from one small table in milliseconds, without the raw log.
**Cost.** Two phases (estimate). About a minute at night, no new server, no memory between runs.
**Worth it.** Yes, before DATA-3: raw rows may only go once their counts are kept. Phases ask one row in place of reading logs.

## What to build

- **Each store has a kind** (event, result, state, ledger, copy, text; the [modules](../evidence/DATA-MODULES-2026-12-29.md) page). The kind says how it is
  counted. One engine reads one short card for each store; the trial of 29 Dec counted 9 of production's stores right with 7 lines of cards.
- `metrics.db` (SQLite): `day, source, name, labels, count, sum, steps`. The steps are counts in bands 10% wide, of either sign, so that a month's p95 can be
  worked out; a stored p95 cannot be added up (up to 23% off). Labels come from a fixed list; no stock-by-user pairs.
- One nightly step reads the day that closed from `telemetry.db`, the run logs, the request log and DATA-1's sizes.
- A day stays open as long as its kind needs: events one night, results 450 days (longer than any grading horizon), counted on the day of the question. Raw rows may not go before their
  day is closed; a closed day is never recounted.
- **A card that reads little says so.** In the trial one card matched no row of 49,897 and gave no error. Under 95% of rows understood, or half of
  the usual number, the number is "not known", never zero.
- How long each page took, by screen, from the app itself: today only Railway's log has it.
- `scripts/ops/metrics.py <name> <days>`: the one way a phase or the owner's page asks.
- Backfill from the raw rows that still exist (`llm_calls` go back to 2 July 2026).

## Done when

- For 7 past days each metric equals the same count made on the raw rows, exactly. A night run twice changes nothing.
- A night that fails is named by the 06:30 check and is filled in the next night.
- No reader of a live decision reads `metrics.db`.
