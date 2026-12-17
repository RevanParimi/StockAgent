# HARNESS-20 — The Opus check costs fewer tokens and catches the same

Priority: **P1** · Scope: **planned**, after EFF-50 · Estimate: **3 points** (provisional) · Lane: **light** (the harness's workflow;
no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 17 Dec 2026 ("Ya sure").

## Why (figures from the inbox line, read by the owner's session from `harness.db`; re-read them first)

On 17 Dec the Opus check subagents cost $29 against the Sonnet builds' $15: no context budget (peaks 242K and 283K
in phases p4 and p7) and whole files read again and again (`replay.py` 9 times, `bench.py` 8, `EFF-50.md` 5).

## What to build (by design, not by pacing)

The check starts from the diff, reads line ranges, carries the builder's context budget, and is not run on a
documents-only phase.

## Done when

- Tokens per check measured before and after on the same diffs.
- **Same catch rate** (parity first): the findings the earlier checks made on those diffs are still found; a saving
  that loses a finding is not taken.
