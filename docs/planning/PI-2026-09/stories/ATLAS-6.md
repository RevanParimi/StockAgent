# ATLAS-6 — The Atlas's writing: M9 Delivery, M10 Interface, M11 Measurement and M12 Operations (18 sub-modules)

Priority: **P1** · Scope: **owner decision** of 2026-11-29 (approved; see ATLAS-1) · Estimate:
**3 points** · Lane: **light** (documentation; nothing the app runs)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: **ATLAS-3** and **MOD-9 to MOD-12** (the module deep dives, its main source). Read
ATLAS-1's section "The Atlas, shared by ATLAS-1 to ATLAS-9" first.

## What it does

For each module and sub-module of M9 Delivery, M10 Interface, M11 Measurement and M12 Operations (18 sub-modules), write in the curated content format of ATLAS-SPEC.md:

1. **Why it exists:** two or three plain sentences, with what would go wrong without it.
2. **A worked example:** one real-looking case with numbers, traced through the logic tree
   (a real stock and date where the code allows it; made-up numbers marked as such).
3. **Check yourself:** three questions with hidden answers.
4. **Asked questions:** five to ten questions a new developer would ask, each answered from the
   code, KT (TECHNICAL_DESIGN.md), CODEBASE.md and TREES.md, each answer citing its source
   (file::function, setting, job or KT section).

Plain words (the owner reads them too); manager and developer versions where they differ.
Style: well-formatted text, crisp and simple; a tree only where structure or branching is the
point (owner, 29 Nov 2026; docs/modules/README.md).
Production values only from KT section 1.

## Acceptance

- Every listed sub-module has all four parts; the reference guard of ATLAS-3 passes.
- An Opus subagent checks every answer against the code and marks each "checked"; wrong ones are
  fixed before the commit.
- Screenshots of two finished chapters in the summary.
