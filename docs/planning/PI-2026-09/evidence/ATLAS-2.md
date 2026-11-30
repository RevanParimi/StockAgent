# ATLAS-2 — receipt: the Atlas, the Tree and the Book's shell, from the model

Lane: **light** (a developer documentation page under `docs/architecture-map` and its build under
`tools/architecture_map`; nothing the app runs, ships or reads; no buy, sell, size or grade, no
ledger arithmetic and no one's access to account data). **Accepted without a fresh-session
review.** Card: [ATLAS-2](../stories/ATLAS-2.md). Profit-path step: none directly; it makes the
system learnable.

## Phase (30 Nov 2026)

Autopilot `1130-2025-p4`, code-server, from about 20:25 IST; **Sonnet 5.5 built, an Opus subagent
(xhigh) checked** (owner, 24 Nov). Base **`18aea41`** (7 commits ahead of `origin/main` =
`a1fab4c`; CI there was already recorded green in HANDOFF). The box check read "nothing new". No
production read, write, deploy, variable, flag or job; no model, search or other paid call by the
product. The only downloads: the Atlas's three pinned build packages from npm (`npm audit`: 0),
and, into the scratch folder only, Debian's DejaVu fonts to draw as GitHub's runner does.

## What was built

| Part | Where |
|---|---|
| The page, one self-contained file (291 KB), offline, CSP `default-src 'none'`, `connect-src 'none'` | [atlas.html](../../../architecture-map/atlas.html), built by `cd tools/architecture_map/atlas && npm ci && npm run build` (Vite single file; plain DOM, no React) |
| The one fact the model lacks: each module's tier, and the fruit | `tools/architecture_map/model/curated/atlas.yaml`; the build stops unless the five tiers hold every module once and every fruit is a sub-module of one module. The Python generator is unchanged |
| The Tree: 12 branches with 52 leaf marks, wood drawn from where the labels ended up, sap along every flow between branches; a branch unfolds into its leaf cards and flows with a thumbnail; fruit and root tips open their chapters | `src/ui/tree.js`, `src/ui/branch.js` |
| The Book: a chapter for each of the 12 modules and 52 sub-modules (outline with "you are here", thumbnail), **when it runs** (a 24-hour ring for each job time, and the other parts' jobs that the model says reach it), **reads and writes** (a card a store, linking to the other parts), **settings** (default; production only where KT section 1 states it), and in the developer voice **code** (functions, files, routes, each linking into the repository); `#/book/shared` lists the files no module owns | `src/ui/chapter.js` |
| Addresses for every view and section, Back and Forward, titles, no dead end; manager and developer voices (`?v=dev`); light first, dark kept; Pause, and nothing moving under "reduce motion" | `src/main.js`, `src/lib/route.js` |
| Search (`Ctrl K` or the button) over modules, sub-modules, settings, jobs, routes and files; each result opens an address that shows it | `src/lib/search.js`, `src/ui/search.js` |
| Tests | `tests/frontend/atlas_logic.test.mjs` (25, Node alone) and `atlas.test.mjs` (18 browser tests, offline from disk); `package.json` (`test:frontend:atlas`), CI (its own step, 6 min; the browser job 60 → 65 min), the guarded suite's browser step (`test_viewer_browser_map002.py`) |
| Records the page changed | ATLAS-SPEC (as built: `#/book/shared`, the voice rule, module chapters, section 4's reaching jobs, the unbuilt `ask` and `story` addresses, tier rules, toolchain), DESIGN.md section 11 (components, flows with arrowheads), README (the Atlas, how to rebuild), CODEBASE.md, docs index, TEST_DOCUMENTATION, HANDOFF's rebuild rule |
| Removed, as ATLAS-SPEC said it would be | ATLAS-1's throwaway mockup folder, with its screenshots. Its checked M4.1 writing (ATLAS-3 and ATLAS-4 may reuse it): `git show 18aea41:docs/architecture-map/atlas-mockup/content.json`. Its three colour tests moved from the map's logic test into the Atlas's, and now read the real page's CSS |

## The Opus check (subagent, xhigh)

Verdict **accept after fixes**: 3 medium, 8 low, some nits. It rebuilt the page byte for byte,
compared the page's model with `model.json`, found no markup injection and no request, and ran the
tests then (25 and 15).

| # | Finding | Done |
|---|---|---|
| M1 | The sticky bar covered the keyboard's focus (20 of 80 stops at 390 px) | `scroll-padding-top`, cancelled for the bar itself (without that, focusing a bar button scrolled the page); a test walks Shift+Tab |
| M2 | At 320 px "Measurement" broke inside the word, and the fit test could not see it | Labels grow to their longest word and a tier wraps if it must; headings never split; the branch thumbnail floats; the fit test now fails on a split word |
| M3 | A file moved without a rebuild left a broken link that no test saw | Both test files now check each link on disk, from the page's own model. **So a moved or deleted `.py` file now needs the Atlas rebuilt** (the card's "a test fails when … a link is broken") |
| L1 | Tab after a deep link went back to the top | The section or leaf takes the focus |
| L2 | A click on the search box's own padding closed it | Only a click outside it does |
| L3 | A `?v=dev` link kept developer as the reader's choice; the spec said otherwise | Only the switch is kept; an address shows its voice, and Back and Forward restore it; spec amended |
| L4 | No test that a link reaches each chapter | Asserted for all 64 |
| L5 | Without motion a flow showed no direction | Arrowheads, in the `litline` colour |
| L6 | With reduced motion the page still spoke of "moving dots" | Said only when dots are drawn |
| L7 | The spec contradicted itself on module code; `#/book/M1/code` sent a manager to nothing | Spec reworded; the chapter says its code is in its parts |
| L8 | ATLAS-1's receipt linked to the removed mockup | Points to `18aea41` |
| Nits | Done: thumbnail order, redraw on a label's size change, a found variable shown, `translate="no"` in results, Enter while composing text. **Not done** (cosmetic): the outline does not re-fold on resize; Back, or a changed motion setting, returns to the top; a lit leaf does not fade its neighbours; a click on the open chapter in the developer voice adds a history entry; `#/tree?overlay=…` shows the plain tree |

**Found after the check, in the screenshots and the checklist:** on a phone the branch's thumbnail
stood below the text, not top right (fixed; a test measures it, and then caught a heading split
beside it); in the widest font a 150 px label spilled by 5 px (labels now have a least width, not
a fixed one); in-text links and folds had no hover or pressed state (added); nothing had been
checked past 1280 px (2200 px added).

**These later fixes were not sent back to Opus:** no re-check ran. Their evidence is the tests below.

## Tests that were made to fail

Four faults planted before the review: a broken part link and a missing "also used by" pill failed
the link and chapter tests, and dots drawn under "reduce motion" failed its test; the first
over-wide card did not take effect (a later `min-width: 0` cancelled it), and planted again it
failed the fit tests, as did an over-wide tree label. After the fixes, undoing each failed its
test: no `scroll-padding-top`, the three-abreast labels forced to a third, the search box closing
on any click, no focus on a deep link, the bar's own scroll rule removed, and
`core/intelligence/fno/fetcher.py` moved aside (both link tests, naming the rebuild). Each file
was restored and checked by SHA-256; the moved file was moved back and `git status` showed no
change.

## Tests and guards

- Atlas: **43 of 43** (25 logic, 18 browser) with this box's fonts, with DejaVu for the generic
  families, and with DejaVu also in place of the Liberation fonts. Every view (tree, 12
  branches, 64 chapters, shared) fits 320, 390, 1280 and 2200 px, in a wider letter spacing too,
  with no split word and no target under 24 px.
- The Atlas's two files through the memory guard, with DejaVu in place of every named font:
  **passed** (peak anon 1,320 MB). The other Atlas runs above ran Node directly, one file at a time.
- Focused, before the review's fixes: through the guard, `test_ci_checks_fix035.py`,
  `test_guarded_suite_ops002.py` and the map's guard and generator tests, **270 passed**; with
  Node, the map's logic tests, **82 passed** (85 less the three moved).
- Guards: the map matches the code; broad-except OK; deletions OK; watches 48, each with its STATE
  row; KT docs no errors.
- **Full suite through the memory guard** (about 23:11 to 23:33 IST, on the staged work and
  records, nothing changed after it but this receipt): **PASS**. Main step 8,967 passed, 5
  skipped, 1 expected failure (peak anon 1,271 MB); browser step **62 passed** (the Atlas's test
  is the new one; peak anon 1,714 MB, in the map's browser test); 0 failed; no process left
  running. Anon 813 MB before, 812 MB just after. The box check read "nothing new".

## UI-CHECKLIST

| Items | Result |
|---|---|
| K1, K2, K4, K5 | Passed: tests for keyboard, focus rings and the bar, search keys, skip link; one `h1` a view. `main` shows focus as a 3 px bar at its top. The only shortcut is Ctrl or ⌘ K |
| K3 | Passed: a native modal dialog; focus goes to the field; Esc and Close return it |
| P1, P2, P4, P5 | Passed: 24 px floor tested; whole cards are links; nothing is hover-only; zoom on, `touch-action: manipulation` |
| P3 | Not applicable: no drag or 3D gesture |
| P6 | Passed: hover, pressed and focus states |
| N1 to N4 | Passed: addresses and Back/Forward, titles, buttons and links, no dead end (tested) |
| M1, M2, M3 | Passed: no dot with "reduce motion"; Pause where something moves; nothing blocks input |
| M4 | Passed: no CSS transition |
| T1 to T6 | Passed: `…` and sentence case; wraps or scrolls (tested); empty states in words (tested); tabular figures; `translate="no"` on code names; heading order |
| A1 to A3, A5 | Passed: native elements; names on controls and drawings, decoration hidden; the result count and "not found" are status regions; words beside every colour |
| A4 | Not applicable: no 3D view |
| C1 to C3 | Passed: `color-scheme` and `theme-color` follow the theme; contrast floors tested; the field sets its colours. (The checklist's C1 names dark; the Atlas is light first, DESIGN.md section 11) |
| L1, L2, L4, L5 | Passed: no sideways scroll (tested); safe-area insets; the results scroll alone (`overscroll-behavior: contain`); phone, laptop and wide |
| L3 | Not applicable: nothing takes a noticeable moment |
| F1 to F3 | Passed: labelled, no autocomplete or spellcheck; Enter, arrows, count announced; the placeholder gives examples and ends with `…` |
| O1 to O3 | Passed: no request, no console error (every browser test); the search index is built when first opened |

Not checked: Firefox, Safari, a real touch screen, a screen reader, and GitHub's runner itself
(its font was stood in for as above; CI is read after the push).

## Screenshots

Phone (390 px, twice the pixels), sent to the owner's app, kept in the ignored
`analysis_data/atlas-2/shots/`: the Tree (light and dark), M4's branch, the M4.2 chapter.

## Manifest

Base **`18aea41`**. One commit holds the work and these records (AGENTS.md step 4).

- **New:** `tools/architecture_map/atlas/{.npmrc,index.html,package.json,package-lock.json,vite.config.mjs,scripts/{build,source-hash}.mjs,src/{main.js,styles.css,lib/{atlas,geometry,route,search}.js,ui/{branch,chapter,dom,motion,search,tree}.js}}`,
  `tools/architecture_map/model/curated/atlas.yaml`, `docs/architecture-map/atlas.html`
  (generated), `tests/frontend/{atlas,atlas_logic}.test.mjs`.
- **Changed:** `.github/workflows/ci.yml`, `package.json`, `CODEBASE.md`, `docs/README.md`,
  `docs/architecture-map/{ATLAS-SPEC.md,DESIGN.md,README.md}`, `tests/TEST_DOCUMENTATION.md`,
  `tests/frontend/architecture_map_logic.test.mjs`,
  `tests/unit/architecture_map/test_viewer_browser_map002.py`.
- **Removed:** `docs/architecture-map/atlas-mockup/` (16 files).
- **Planning records:** `docs/planning/PI-2026-09/{HANDOFF.md,HANDOFF-archive.md,STATE.json,STATE-tasks-archive.json,evidence/ATLAS-1.md,evidence/ATLAS-2.md (new)}`.

**Diff digest** (sha256 of `git diff --cached --binary 18aea41` without this receipt):
`7771db0ae74ed8ea25b92bbaafc7df100b5388f3954af194b1e951db85df8f64`.

## Production

Not deployed by this story and nothing for the app to run: developer documentation only. No watch
(`production_verification`: not applicable). The commit waits with the others for the next push
window (2 Dec 00:10 IST); CI is then read with `scripts/ci/check_github_ci.py`.
