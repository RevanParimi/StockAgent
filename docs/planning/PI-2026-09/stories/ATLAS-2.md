# ATLAS-2 — The Atlas: the Tree and the Book's shell, from the model

Priority: **P1** · Scope: **owner decision** of 2026-11-29 (approved; see ATLAS-1) · Estimate:
**5 points** · Lane: **light** (a developer documentation page; nothing the app runs)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: **ATLAS-1** (its spec
and DESIGN.md v2). Read ATLAS-1's section "The Atlas, shared by ATLAS-1 to ATLAS-9" first.

## What it does

1. The real page, `docs/architecture-map/atlas.html`, built by `tools/architecture_map/atlas/`
   (or where ATLAS-SPEC.md says) from model.json, by one command beside the 3D viewer's build.
2. **The Tree:** 12 branches, 52 leaves, laid out by ATLAS-SPEC's rule; data "sap" moving along
   `model.flows`; click a branch to unfold it (the rest fades); click a leaf to open its chapter.
3. **The Book's shell:** the outline tree on the left with "you are here"; a chapter pane with
   the generated sections (summary, when it runs, reads and writes, settings with defaults and
   production values, code links); a tree thumbnail top right; deep links (`#/book/M4.1`).
4. Manager and developer voices; light and dark themes; search (Ctrl-K) over modules,
   sub-modules, files, settings, jobs and routes.

## Acceptance

- Every module and sub-module in model.json has a reachable chapter; a test fails when one is
  missing or a link is broken. The map's guard (`check.py`) still passes.
- Browser tests (keyboard, deep links, unfold, search, both themes, reduce motion) pass under the
  memory guard, in CI's font too. Screenshots of the Tree and one chapter in the summary.
- Opus subagent check of the diff.
