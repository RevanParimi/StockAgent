# HARNESS-9 — After 3 failed tries at the same problem, stop and ask the owner

Priority: **P2** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light**
(a harness feature in the separate autopilot repository (no app code, no buy, sell, size, grade, ledger or access change)).

Status lives in [STATE.json](../STATE.json), not this card. Origin: The owner's inbox, 14 Dec 2026 (4 of 5). Filed 14 Dec 2026.
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a
row, a secret or a log line from the harness.

**When:** after the planned work.

## Why

## What to build

After 3 failed tries at the same problem, the phase stops and asks the owner, with a recommended option. Count tries **per error**,
not identical calls: the log shows no identical-call loop, and waiting for a long job must not count.

Tests on an invented log: three failures of one error stop; three different errors do not; a long wait does not count; a fix
that passes resets the count.

## Done when

The rule is code (a hook or the runner), its tests pass, and the stop's message names the error and the recommended option.
## What to build

After 3 failed tries at the same problem, the phase stops and asks the owner, with a recommended option. Count tries **per error**,
not identical calls: the log shows no identical-call loop, and waiting for a long job must not count.

Tests on an invented log: three failures of one error stop; three different errors do not; a long wait does not count; a fix
that passes resets the count.

## Done when

The rule is code (a hook or the runner), its tests pass, and the stop's message names the error and the recommended option.
