# HARNESS-14 — A second small product, SplitFamilia, runs on its own `harness.toml`

Priority: **P2** · Scope: **planned**, after HARNESS-13 · Estimate: **8 points** (provisional) · Lane: **light**
(a harness change in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026 (5 of 5). The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

The goal (owner, 14 Dec 2026): the autopilot runs any product, not only StockAgent. Change the working harness in small steps; no rewrite from zero. The brief (`/home/coder/project/devops-product/docs/HARNESS-PACKAGE-BRIEF.md`) holds the whole plan; the idea: separate deciding from doing. `run_phase` in `autopilot.sh` mixes both today. Order: after HARNESS-5 to HARNESS-9 (they change the same files), then 10, 11, 12, 13, 14, one at a time.

## What to build

A second, small product runs with its own `harness.toml`. Separate tmux session, locks, ports, logs and records per product; one heavy suite at a time across the box. Prompts split into a general part and a product part. The product is SplitFamilia (owner, 14 Dec 2026: "Ya"): repo RevanParimi/SplitFamilia, Node, `npm test`, Railway, planning records in `docs/planning/`. When it starts, file the five trial tasks in SplitFamilia's own records, in this order (the owner let the session choose them: "if you think adding few tasks would be good for this agent harness purpose, go ahead"; SF-030 and SF-027 are promoted from T-07 by that word):

| # | Task | Part of the harness it tests |
|---|---|---|
| 1 | N-23: the privacy test checks the live-connection clause in sections 5 and 10. Test only | The smallest full phase: pick, change, test, commit, record |
| 2 | SF-027, automatic checks on GitHub: tests and lint (its Android build only if it is cheap) | The CI adapter: read the result, hold a push on red |
| 3 | SF-030, split an expense unequally (shares or exact amounts) | The strict lane: money logic, a branch, Opus, a fresh review, old balances unchanged |
| 4 | Alerts: an outside check of `/healthz`, and server errors, both to Discord, redacted (no names, amounts or group codes) | Deploy, health and log adapters |
| 5 | Drill, on a copy on the box, never the live app: plant one server error and one broken change | Alert, triage files one task, the fix is proven by its test; the broken change is held before a push |

Left out: SF-024 (anyone with the link could delete a group; the owner's call) and SF-025. Its rule stays: a push is a production deploy, so each push needs the owner's word (that also tests "ask, then carry on"). SplitFamilia has no alerting, no scheduled jobs and no backup code; the owner said a loss of its data does not matter.

## Done when

The five tasks finished on it, with no harness code changed except new adapters; StockAgent's nights unaffected.

## Added 14 Dec 2026

After HARNESS-18 (the guards). 8 points is too big for one go: first the separation of two products on the box and the prompt split, with StockAgent's
nights unchanged; then the five trial tasks. What comes after this card: "After HARNESS-14" in the brief.
