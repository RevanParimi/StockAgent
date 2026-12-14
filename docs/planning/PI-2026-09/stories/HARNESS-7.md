# HARNESS-7 — `token_report.py` reads HARNESS-UI-1 and PORT-UI-1 as UI-1

Priority: **P2** · Scope: **planned** · Estimate: **1 points** (provisional) · Lane: **light**
(a harness report in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: The owner's inbox, 14 Dec 2026 (5 of 5; do this before HARNESS-8). Filed 14 Dec 2026.
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a
row, a secret or a log line from the harness.

**When:** after the planned work.

## Why

`autopilot/token_report.py` reads HARNESS-UI-1 and PORT-UI-1 as "UI-1" (its STORY pattern), so the cost per story is wrong for such
names.
## What to build

Fix the pattern so a story id is the whole id (`HARNESS-UI-1`, `PORT-UI-1`, `UI-1` are three stories), with a test that fails
without the fix (an invented log naming all three).

## Done when

The three ids are three rows; the test fails before the fix and passes after it; `autopilot.sh proof` shows it.
