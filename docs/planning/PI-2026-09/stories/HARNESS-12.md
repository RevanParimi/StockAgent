# HARNESS-12 — `decide.py` runs beside the bash runner and only logs

Priority: **P2** · Scope: **planned**, after HARNESS-11 · Estimate: **2 points** (provisional) · Lane: **light**
(a harness change in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026 (3 of 5). The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

The goal (owner, 14 Dec 2026): the autopilot runs any product, not only StockAgent. Change the working harness in small steps; no rewrite from zero. The brief (`/home/coder/project/devops-product/docs/HARNESS-PACKAGE-BRIEF.md`) holds the whole plan; the idea: separate deciding from doing. `run_phase` in `autopilot.sh` mixes both today. Order: after HARNESS-5 to HARNESS-9 (they change the same files), then 10, 11, 12, 13, 14, one at a time.

## What to build

`decide.py` runs beside the bash runner and only logs its action next to the one bash took. A failure in it never affects the runner.

## Done when

At least 5 nights with phases, and every difference between the two explained in the receipt.
