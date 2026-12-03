# ATLAS-8 — receipt: the Atlas's Stories, overlays and glossary

Lane: **light** (a developer documentation page under `docs/architecture-map` and
`tools/architecture_map`, its test files, documents and planning records; nothing the app runs,
ships or reads; no buy, sell, size or grade, no ledger arithmetic and no one's access to account
data). **Accepted without a fresh-session review.** Card: [ATLAS-8](../stories/ATLAS-8.md).
Profit-path step: none directly; it makes the system learnable.

## Phase (3 Dec 2026)

Autopilot `1203-1021-p3`, code-server, from 10:21 IST; **Sonnet 5.5 built; an Opus subagent
(xhigh) checked the diff** (the card; owner, 24 Nov). Base **`a940e8f`** (ATLAS-7's commit, two
ahead of `origin/main` = `125b673`, whose CI was already recorded green). The box check read
"nothing new". No production read, write, variable, flag or job; no model, search or other paid
call by the product; no download.

**The phase was cut at 11:25 IST** (account b reached its weekly limit; the owner stopped the run
and started the autopilot on account a) after the work, the Opus check, its fixes and these
records were staged, before the guards and the full suite. **Autopilot `1203-1125-p1` (Opus 5.5,
account a) finished it:** the box check "nothing new"; the staged tree unchanged; the Atlas page
rebuilt from its source byte for byte the same (sha256 `4704ddb9…5265`); the guards and the full
suite below; then this receipt's figures and the commit.

## What was built

| Part | Where |
|---|---|
| **Three Stories** (`#/story`, `#/story/<id>/<stop>`): a compact tree that stays on screen beside or above the stops and lights each one; scroll, Back and Next pick the stop; the stop is in the address | `atlas/src/lib/story.js`, `src/ui/story.js` |
| **"Where money is decided"**: 70 decision-path rules of 25 parts in six groups, picked by hand; the build refuses the list unless every branch of a ruled part is a rule or an aside with why, every other part says why it holds none, and each counts the lines it passes over, so a line new in any tree stops the build (one new under a rule joins it) | `money` in `model/curated/atlas.yaml`, `src/lib/money.js` |
| **Overlays** on the home tree: money (the full tree, lit), the day (a range input of 48 half hours), follow a stock (the trace with a seed) | `src/ui/overlay.js`, `src/lib/route.js`, `src/ui/tree.js` |
| **Glossary**: conviction, envelope, shelf, regime, band, invalidation; each definition's source checked by the build; shown on hover, focus and tap | `glossary` in `atlas.yaml`, `src/lib/glossary.js`, `src/ui/glossary.js` |
| Shared drawing: the compact tree, lit branches and parts, flows with arrowheads, the seed | `src/ui/tree.js`, `src/lib/geometry.js`, `src/styles.css` |

**Fixed in passing (a fault in the built page before this story):** a logic tree's line under a
decision carried the same CSS class as the unfolded branch's view (`.branch`), so every "How it
decides" had 16 px gaps around those lines. The view's rules now name `div.branch`.

## Decisions

- "Decision-path rule" is AGENTS.md's definition, so the Story holds grading and account access
  as well as buying, selling and sizing.
- The money list is curated by hand, with a build guard, because the model's trees carry no mark
  for it.
- "A day on the clock" has a stop for every time of every job (a job with three times is there
  three times), the daily ones first by the clock, then weekly, then monthly and yearly.
- The day overlay moves by half hours and starts at 16:30; it lights a job's own part, and lists
  what a run can reach in words.
- "Follow a stock" is a stepper with its own address; its seed moves only when the reader moves
  it, and jumps with reduced motion. No glow (DESIGN.md: no gradients or glow): a ring.
- Added `#/story`, a list of the three, so the header's Stories link has a page.

## The Opus check

Read-only on the repository; Node and Chromium probes offline; no Python suite, production or
network; told the box's limit (1,000 processes and threads; any test of its own under 100). It
ran the Node logic tests and the Atlas's browser tests and verified the six definitions against
the code (all true). Verdict: **accept after fixes**.

| # | Finding | Done |
|---|---|---|
| 1 | Medium: the money list's guard missed a new line in any of the parts with no rule, and under asides that were not headings; the README and both leads overclaimed. Reproduced | **Fixed**: every aside says how many lines stand `under` it and every part in `none` how many `lines` its tree has; tests add a line under each and see the build refuse. Leads, README and the spec's limits say "picked by hand" and what is not noticed (a line reworded in place) |
| 2 | A definition opened by a tap could not be closed where a tap focuses nothing (some phone browsers) | **Fixed**: a press elsewhere closes it; test |
| 3 | Scrolling could not reach the last stop on a tall screen | **Fixed**: the foot of the page is the last stop, and the room under it grows with the screen; tests at 1080 × 1920 and 1280 × 2400 |
| 4 | The sticky tree was taller than a low screen (740 × 400, 844 × 390) | **Fixed**: drawn lower on a low, wide screen, and it stays only where it fits (else scrolls away); test over seven sizes and a resize |
| 5 | A glossary word marked in another sense ("conviction streak", "Veto shelf", an IPO's band) | **Fixed**: an entry lists the phrases not to mark; the band's definition says other bands are named where they stand |
| 6 | Judgement calls: M3.1's "no dimension scored" and M7.1's event date set aside; M11.4's reason contradicted its tree; the forecast filed under grading | **Fixed**: both are rules, the reason says which buy reads the shadow, the group is "forecasts are made and calls are graded" |
| 7 | The developer voice escaped the colon of a time in the address | **Fixed**; tests |
| 8 | Latent: two voiced paragraphs in one section would mark a word twice | A voiced block other than a span now keeps its own set; the rest is **BACKLOG B-201** (no written text is voiced) |
| — | Understatements in three definitions; test gaps (a tap, the developer voice, leaving at once, the browser's Back, a tall screen, weekly and calendar order, a rule's lines, the wider font in keyboard tests); a stem rule the spec wrongly named | **Fixed**: definitions corrected, a test for each gap, the sentence removed |

**The fixes were not checked by Opus again** (one check a phase); each has a test.

## Tests and guards

- **Atlas tests, on the final page:** `node --test --test-concurrency=1
  tests/frontend/atlas.test.mjs tests/frontend/atlas_logic.test.mjs` **126 of 126** (65 logic,
  61 in Chromium, offline). New: each Story's stops against its model source; the money list's
  and glossary's refusals; lit branches and parts at every stop and overlay against the model;
  Back, Next, scrolling and the address; keyboard (also in a wider font) with nothing focused
  under the sticky tree; motion with Pause and none with "reduce motion"; the glossary; the fit
  tests now open every Story and overlay.
- **Guards, all exit 0:** broad-except (132 grandfathered), deletions (44 listed), watches
  (54 open), the map matches the code, KT docs (no errors), `archive_done_tasks.py --check`.
- **Full suite through the memory guard, on the final tree** (index `27659ec7`, 11:27 to 11:48
  IST): **PASS**. Main step 9,155 passed, 5 skipped, 1 xfailed (7 min 20 s, peak anon 1,347 MB);
  browser step 62 passed (14 min 28 s, peak anon 1,840 MB; it runs the Atlas's files); no process
  left behind; anon 879 MB before, 828 MB after; the box check read "nothing new" after. After
  it, only this receipt and STATE's history line changed.
- **Screens:** looked at on a 390 px phone (a Story, the three overlays, the glossary), 320 px in
  a wider font, 844 × 390, and 1280 px light and dark; five were sent to the owner. The
  pictures are not committed.

## Not done, and limits

- Not checked: Firefox, Safari, a real touch screen, a screen reader.
- Which line of a tree is decision-path was judged by hand. A line reworded in place (after a
  rule's or an aside's first words, or in a part with no rule) is not noticed; a new line under a
  listed rule joins it.
- The glossary marks a word by its letters: another sense nobody listed under `not` is marked
  too.

## Manifest

Base **`a940e8f`**. One commit holds the work and these records.

- **New:** `tools/architecture_map/atlas/src/lib/{story,money,glossary}.js`,
  `src/ui/{story,overlay,glossary}.js`, this receipt.
- **Changed:** `tools/architecture_map/atlas/{index.html,vite.config.mjs}`,
  `src/{main.js,styles.css}`, `src/lib/{geometry,route,written}.js`,
  `src/ui/{branch,chapter,logic,tree}.js`, `tools/architecture_map/model/curated/atlas.yaml`,
  `docs/architecture-map/{atlas.html,ATLAS-SPEC.md,DESIGN.md,README.md}`,
  `tests/frontend/{atlas.test.mjs,atlas_logic.test.mjs}`, `tests/TEST_DOCUMENTATION.md`,
  `CODEBASE.md`, `docs/planning/PI-2026-09/{HANDOFF,HANDOFF-archive,BACKLOG}.md`,
  `{STATE,STATE-tasks-archive}.json`.

**Diff digest** (sha256 of `git diff --cached --binary a940e8f` without this receipt):
`4c2c5efd1efb9477b97b693de5ed54d032e232bf67d71b59a96ab70f65bbd769`.
