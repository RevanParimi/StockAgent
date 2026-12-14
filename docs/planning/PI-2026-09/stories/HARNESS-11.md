# HARNESS-11 — `decide.py`: facts in, one action out, tested on real past cases

Priority: **P2** · Scope: **planned**, after HARNESS-10 · Estimate: **5 points** (provisional) · Lane: **light**
(a harness change in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026 (2 of 5). The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

The goal (owner, 14 Dec 2026): the autopilot runs any product, not only StockAgent. Change the working harness in small steps; no rewrite from zero. The brief (`/home/coder/project/devops-product/docs/HARNESS-PACKAGE-BRIEF.md`) holds the whole plan; the idea: separate deciding from doing. `run_phase` in `autopilot.sh` mixes both today. Order: after HARNESS-5 to HARNESS-9 (they change the same files), then 10, 11, 12, 13, 14, one at a time.

## What to build

`decide.py` and its tests, one per real past case: usage limit, auth error, box restart, permission prompt, idle turn, phase DONE / BLOCKED / NEEDS_OPUS, held push, closed window. No tmux, git, clock or files inside it. **Not wired in.**

## Done when

Each case returns what the bash runner does; any case where bash is judged wrong is listed in the receipt, not silently changed.
