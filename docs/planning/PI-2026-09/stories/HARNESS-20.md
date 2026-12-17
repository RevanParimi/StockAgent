# HARNESS-20 — The Opus check costs fewer tokens and catches the same

Priority: **P1** · Scope: **planned**, after EFF-50 · Estimate: **3 points** (provisional) · Lane: **light** (the harness's workflow;
no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 17 Dec 2026 ("Ya sure").

## Why (measured; re-scoped 17 Dec by the owner's inbox line, "analyse rather than assumption")

Source: `autopilot/analysis/check-cost-2026-12-17.md` (76 Opus checks since 7 Dec, read-only; not committed). Checks cost
$229 against $131 for the builds they checked (1.75x). The check's own output is 52% of its spend (thinking at `xhigh`
37%), reading tool results 29%, its fixed start 17%. **The first inbox line is corrected:** repeated reads inside one check
are only 0.5% of check spend (whole-file first reads 10%). A costlier check did not find more (76 checks).

## Levers (share of check spend, estimates from the replayed call sequences; not additive)

1. A prepared packet (diff, changed files, test list) and a rule to batch reads: 9-14% from batching, 20-28% packet floor.
2. A lean subagent start (tools, skill and MCP lists): 4-14%.
3. Fewer and shorter whole-file reads: 2-10%.
4. No idle over 4 minutes in a check (checks write 5-minute cache): 2.2% overall, 9% on 17 Dec.
5. Less thinking (effort below `xhigh`): each 25% cut is 9-10%. **Needs the owner's word:** the Opus check stays at
   `xhigh` (CLAUDE.md section 7, TOKEN-1).

Not worth it: dedup inside one session (0.5%), cap and restart (3.8% at best, costs more if anything is read again).
Skipping checks on docs-only diffs saves 5.7% and removes the figure checks.

## Done when

- Each lever applied is first **proven on the EFF-50 planted faults**: same catch rate (parity first); a saving that loses
  a finding is not taken. Proof runs on those faults are bench runs: they wait on EFF-50's hold (the owner goes over the
  about $380 estimate in a chat first).
- Tokens per check measured before and after on the same diffs.
