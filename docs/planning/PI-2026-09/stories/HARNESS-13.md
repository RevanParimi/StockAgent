# HARNESS-13 — The Python runner takes over behind one switch, with a fresh review

Priority: **P2** · Scope: **planned**, after HARNESS-12 · Estimate: **8 points** (provisional) · Lane: **light, with a fresh review (it carries out pushes of main)**
(a harness change in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026 (4 of 5). The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

The goal (owner, 14 Dec 2026): the autopilot runs any product, not only StockAgent. Change the working harness in small steps; no rewrite from zero. The brief (`/home/coder/project/devops-product/docs/HARNESS-PACKAGE-BRIEF.md`) holds the whole plan; the idea: separate deciding from doing. `run_phase` in `autopilot.sh` mixes both today. Order: after HARNESS-5 to HARNESS-9 (they change the same files), then 10, 11, 12, 13, 14, one at a time.

## What to build

`runner.py` collects facts, calls `decide`, carries out the action, logs. It takes over behind one switch; bash stays as the way back. Covers start, retry, hold, the push waiter and alerts.

## Done when

A dry run with a fake `claude` passes every HARNESS-11 case; then 5 clean nights; switching back is tested. **Needs a fresh review: this code pushes main** (the owner's pushes and the runner's window push must still work, HARNESS-5).

## Added 14 Dec 2026

8 points is too big for one go. Build it in two parts, each with its own commit and check: first the phase loop (start, retry, hold, alerts), then the
push waiter, which keeps HARNESS-16's clean copy.
