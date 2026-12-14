# HARNESS-10 — `harness.toml` per product, read by autopilot.sh in place of fixed values

Priority: **P2** · Scope: **planned**, after HARNESS-9 · Estimate: **3 points** (provisional) · Lane: **light**
(a harness change in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026 (1 of 5). The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

The goal (owner, 14 Dec 2026): the autopilot runs any product, not only StockAgent. Change the working harness in small steps; no rewrite from zero. The brief (`/home/coder/project/devops-product/docs/HARNESS-PACKAGE-BRIEF.md`) holds the whole plan; the idea: separate deciding from doing. `run_phase` in `autopilot.sh` mixes both today. Order: after HARNESS-5 to HARNESS-9 (they change the same files), then 10, 11, 12, 13, 14, one at a time.

## What to build

`harness.toml` in the product's own repository: paths, timezone, tracker, suite command, push window, hold story. `autopilot.sh` reads it instead of fixed values (Python's `tomllib`, standard library only, in a small `config.py`). A missing or bad file stops the start with a clear message.

**First thing, in the owner's own words:** record in `devops-product/docs/ARCH-STATE.md` that this brief takes the place of D0 ("rewrite as a new product, shadow, cut over") and of the AH-1 to AH-8 list (owner, 14 Dec 2026, on the five steps: "all the steps are okay to proceed to task creations").

## Done when

The existing tests pass; the generated phase script and prompt are byte-identical to before for the same inputs (a test compares them); a missing or bad file stops the start with a clear message (tests).

## Added 14 Dec 2026 (the reviewed design, `devops-product/docs/harness-package-design-v2.md`)

- The push window carries its exceptions too: never on the 1st of the month, on Mondays not 03:00-04:00.
- The suite command is the memory guard (`scripts/ci/guarded_suite.py`), never bare `pytest`.
- A `state` folder is a setting, its value today's folder. Code and live state (`logs/harness.db`, `runs/`, `flags/`, `INBOX.md`) share one folder now;
  nothing moves in this card.
