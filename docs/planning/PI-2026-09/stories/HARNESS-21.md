# HARNESS-21 — Every bench token shows in the harness log

Priority: **P2** · Scope: **planned**, after EFF-50 · Estimate: **2 points** (provisional) · Lane: **light** (the autopilot's own
repository; no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 17 Dec 2026 ("Ya sure"). The other
half of that line (re-cost the 72-run plan, cut tokens by design) is EFF-50's next step, not this card.

## Why

EFF-50's bench sessions run in scratch project folders, so `harness.db` and `autopilot.sh status` do not see them:
trials of $24 on 17 Dec (Opus, 20-25M tokens a trial; the owner's session's figures) were missing.

## Done when

- Bench sessions are collected as kind `bench` (also the ones already run whose transcripts remain), once each.
- `autopilot.sh status` counts them. A test that fails without the change.
