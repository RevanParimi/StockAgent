# HARNESS-18 — The general guards move into the harness repository; StockAgent keeps a pinned copy

Priority: **P2** · Scope: **planned**, after HARNESS-13 and before HARNESS-14 · Estimate: **5 points** (provisional) · Lane: **light**
(checks and CI; no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 14 Dec 2026, on the reviewed harness design ("Ya let's finalize"). Design: `/home/coder/project/devops-product/docs/harness-package-design-v2.md`, "AH-3". Where that file and this card differ, this card wins. The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

A second product needs the memory guard and the record checks, and they live inside StockAgent. HARNESS-14 may change no harness code except adapters.

## What to build

1. Move to the harness: `guarded_suite.py`, `check_github_ci.py`, `check_handoff_size.py`, `check_watches.py`, `check_lock.py`, with their tests; paths come from
   `harness.toml` (HARNESS-10).
2. The memory guard takes any test command, since SplitFamilia runs `npm test`. Its lock stays the box's: one heavy suite at a time.
3. **StockAgent keeps a pinned copy in its own tree**, with the version and a hash, in place of installing from GitHub in CI. CI then needs no network fetch and
   no secret ("No job uses a secret", `ci.yml`), and nothing breaks on the day the harness repository goes private.
4. StockAgent's own rules stay there: `check_deletions.py`, `check_broad_except.py`, `guard_forced_memory.py`.

## Done when

- StockAgent's full suite and CI are green through the copy, with the same commands as before.
- A test fails when the copy differs from its pinned hash; a missing guard fails CI, it never skips.
- The memory guard stops an invented non-Python command that goes over the limit.
- The way back is a revert of one StockAgent commit.
