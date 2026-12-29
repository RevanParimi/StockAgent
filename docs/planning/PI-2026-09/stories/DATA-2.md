# DATA-2 — The bridge: every night, logs become daily metrics

Priority: **P2** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **light: it only reads the logs; fresh review because later removals rest on it**. Status lives in
[STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Measured facts and sources: [the research](../evidence/DATA-RESEARCH-2026-12-29.md).

**Goal.** A question about any day, one year on, is answered from one small table in milliseconds, without the raw log.
**Cost.** Two phases (estimate). About a minute at night, no new server, no memory between runs.
**Worth it.** Yes, before DATA-3: raw rows may only go once their counts are kept. Phases ask one row in place of reading logs.

## What to build

- `metrics.db` (SQLite): `day, source, name, labels, count, sum, p50, p95, max`. Labels come from a fixed list; no stock-by-user pairs.
- One nightly step reads the day that closed from `telemetry.db`, the run logs, the request log and DATA-1's sizes.
- A closed day is written once and never recounted after its raw rows are gone (the known fault of such designs).
- `scripts/ops/metrics.py <name> <days>`: the one way a phase or the owner's page asks.
- Backfill from the raw rows that still exist (`llm_calls` go back to 2 July 2026).

## Done when

- For 7 past days each metric equals the same count made on the raw rows, exactly. A night run twice changes nothing.
- A night that fails is named by the 06:30 check and is filled in the next night.
- No reader of a live decision reads `metrics.db`.
