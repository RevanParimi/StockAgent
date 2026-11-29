# ATLAS-1 — The Atlas's clickable mockup, its design spec and DESIGN.md v2

Priority: **P1** · Scope: **owner decision** of 2026-11-29 ("your recommendation looks good, go
ahead and create tasks, approved"; the owner: "put planning and design as priority and then
code") · Estimate: **3 points** · Lane: **light** (a developer documentation page; nothing the
app runs, ships or reads; no buy, sell, size or grade)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: none. Profit-path
step: **none directly**; it makes the system learnable for new developers and for the owner.

## The Atlas, shared by ATLAS-1 to ATLAS-9

The approved design is [ATLAS-BRAINSTORM.md](../../../architecture-map/ATLAS-BRAINSTORM.md),
sections 5 to 12. The owner chose every recommendation of its section 11 on 29 Nov 2026:

1. **Direction:** the Atlas mix: the Tree (home), the Book (one chapter per module and
   sub-module), the Stories (scroll-driven explainers) and "Ask the Atlas" on every page.
2. **Look:** a light, warm "atlas" theme first; dark as an option. 2D only (SVG and HTML).
3. **The guide:** tier 0 (offline retrieval plus checked answers) and tier 2 (a context packet
   for Claude Code) first. Tier 1 (a live model) waits for the owner's word: it spends.
4. **The 3D map:** retired once the owner has seen the finished Atlas (ATLAS-9).

Rules for every ATLAS card: one self-contained page, `docs/architecture-map/atlas.html`, that
works offline by double-click and sends nothing anywhere; built from `docs/architecture-map/model.json`
(the existing generator and `check.py` stay the source of truth); no production data in the
page; keyboard, touch and "reduce motion" work (`UI-CHECKLIST.md`); text must fit in CI's wider
font (FIX-035, B-66); browser tests only through `scripts/ci/guarded_suite.py`.

## Why

The owner, 29 Nov 2026, on the 3D map: "looks good at first impression but it looks more
artificial ... not something easy to understand for new developers." The owner also said: "I
don't understand how it looks", so the look must be shown, not described, before most code.

## What it does

1. **A clickable mockup**, static and throwaway, at `docs/architecture-map/atlas-mockup/`: the
   Tree home with M4's branch unfolding into its five leaves; the M4.1 chapter (section 6 of the
   brainstorm) with its live logic tree; the first three stops of "One stock's life"; and an
   "Ask the Atlas" box answering two real questions about M4 (tier 0, hand-wired). Real content
   from model.json; drawn in the proposed light theme and in dark.
2. **Screenshots for the owner's phone** (deviceScaleFactor 2): the Tree, the unfolded branch,
   the chapter, a Story stop, the guide; light and dark. Commit them in
   `docs/architecture-map/atlas-mockup/shots/` and list them in the summary.
3. **The design spec**, `docs/architecture-map/ATLAS-SPEC.md`: the page's parts and URLs (deep
   links like `#/book/M4.1`), the tree layout rule, the chapter template, the format of the new
   written content (why, worked example, check yourself, asked questions) and where it lives
   under `tools/architecture_map/model/curated/`, the tier-0 index and its tests, the toolchain
   (reuse the viewer's Vite single-file build unless the spec shows a reason not to), and what
   ATLAS-2 to ATLAS-9 each build.
4. **DESIGN.md v2:** the light theme's tokens beside the dark ones, type scale, the tree's
   drawing rules, motion rules. The 3D map's rules stay until ATLAS-9.
5. **A tool-radar note:** borrow a few of taste-skill's layout and type rules in DESIGN.md (no
   install); web-design-guidelines' checks are already in UI-CHECKLIST.md.

## Acceptance

- The mockup opens offline by double-click; the screenshots exist and show real model content.
- ATLAS-SPEC.md covers every item of step 3; DESIGN.md v2 has both themes.
- An Opus subagent check of the spec and the mockup (protocol: Sonnet builds, Opus checks).
- The summary sends the owner one push naming the screenshots folder. The next card starts
  without waiting (the owner approved on 29 Nov); the owner can redirect at any time.
