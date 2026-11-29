# ATLAS-3 — The Atlas: live logic trees and the full chapter template

Priority: **P1** · Scope: **owner decision** of 2026-11-29 (approved; see ATLAS-1) · Estimate:
**3 points** · Lane: **light** (a developer documentation page; nothing the app runs)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: **ATLAS-2**. Read
ATLAS-1's section "The Atlas, shared by ATLAS-1 to ATLAS-9" first.

## What it does

1. **Live logic trees** for all 52 sub-modules, from each sub-module's `logic` in model.json:
   the owner's ASCII-tree form (same characters and indentation) made foldable; conditions and
   outcomes coloured; decision branches marked; a toggle draws the same tree as a flowchart.
   Hovering a branch that names code shows `file::function`.
2. **The full chapter template** of ATLAS-SPEC.md, with empty-but-labelled slots for the three
   written parts (why it exists, worked example, check yourself) and the asked questions, read
   from the curated content files ATLAS-4 to ATLAS-6 fill.
3. A guard: a written part that names a file, function, setting or job must name one that
   exists in model.json, or the build fails.

## Acceptance

- Every sub-module's chapter shows its whole logic tree; folding, the flowchart toggle and
  keyboard navigation pass browser tests under the memory guard.
- The reference guard has a failing-case test. Opus subagent check of the diff.
