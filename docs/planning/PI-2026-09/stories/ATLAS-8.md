# ATLAS-8 — The Atlas's Stories and overlays

Priority: **P1** · Scope: **owner decision** of 2026-11-29 (approved; see ATLAS-1) · Estimate:
**5 points** · Lane: **light** (a developer documentation page; nothing the app runs)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: **ATLAS-3** (and the
writing where a Story quotes it). Read ATLAS-1's shared section first.

## What it does

1. **Three Stories**, scroll-driven, a sticky Tree beside the text lighting each stop:
   "One stock's life" (from `model.traces`), "A day on the clock" (from `model.jobs`), "Where
   money is decided" (every decision-path rule, from the curated trees).
2. **Overlays on the Tree**, one at a time: "Where money is decided" (gold leaves), "The day"
   (drag the sun across 00:00-24:00; leaves whose jobs run then light up), "Follow a stock" (a
   glowing seed travels the tree, stop by stop).
3. **Glossary hover** for the product's words (conviction, envelope, shelf, regime, band,
   invalidation), from one curated glossary.

## Acceptance

- Each Story's stops match its model source (a test); overlays and Stories pass keyboard and
  reduce-motion browser tests under the memory guard, in CI's font too.
- Screenshots in the summary. Opus subagent check of the diff.
