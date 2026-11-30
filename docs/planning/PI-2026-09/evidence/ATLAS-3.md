# ATLAS-3 — receipt: the Atlas's live logic trees, the chapter template and the writing's guard

Lane: **light** (a developer documentation page under `docs/architecture-map` and its build under
`tools/architecture_map`; nothing the app runs, ships or reads; no buy, sell, size or grade, no
ledger arithmetic and no one's access to account data). **Accepted without a fresh-session
review.** Card: [ATLAS-3](../stories/ATLAS-3.md). Profit-path step: none directly; it makes the
system learnable.

## Phase (30 Nov to 1 Dec 2026)

Autopilot `1130-2335-p5`, code-server, from about 23:35 IST on 30 Nov into 1 Dec; **Sonnet 5.5
built, an Opus subagent (xhigh) checked** (owner, 24 Nov). Base **`7fb6bea`** (8 commits ahead of
`origin/main` = `a1fab4c`; CI there was already recorded green in HANDOFF). The box check read
"nothing new". No production read, write, deploy, variable, flag or job; no model, search or other
paid call by the product. Downloads: the pinned build package `elkjs` 0.12.1 from npm (the version
the 3D viewer ships; `npm audit`: 0) and, into the scratch folder only, Debian's DejaVu fonts to
draw as GitHub's runner does.

## What was built

| Part | Where |
|---|---|
| **The live logic tree** in each of the 52 parts' chapters, from `model.json`'s `logic`: the owner's indentation with CSS guides (dashed to a decision's branch), folds, Fold all and Unfold all, arrow keys, the marks Then, If, Stops here and Outcome in words and colour, **Copy as text** (TREES.md's own form; a selected box where the browser refuses the clipboard) | `tools/architecture_map/atlas/src/{lib,ui}/logic.js` |
| **Which code a line names** (`file::function`): its own part's by any name, another part's only by a name that is no ordinary word. Pointing at the line shows it without catching the pointer; the **‹/› code** button makes it followable on hover or focus; a click opens it inside the tree; Escape puts it away | `lib/logic.js::namedCode`, `ui/logic.js` |
| **The flowchart** toggle: the 3D viewer's `buildFlow` (imported from `viewer/src/lib/flow.js`), laid out by ELK, drawn when first asked for; Smaller, Larger, Fit, 100%; a box that names code takes the focus and shows its names | `ui/flowchart.js` |
| **The whole chapter template** (why, tree, worked example, when, reads and writes, settings, code, check yourself, ask), each written part a labelled empty slot until written; written parts render in both voices, answers hidden, sources linked, "Checked by … against …" | `ui/{chapter,written}.js` |
| **The loader and the guard** of `curated/atlas/<module>.yaml`: the file's shape; every source, name in backticks and plain word that looks like code must be in the model or the code ([rules](../../../architecture-map/ATLAS-SPEC.md#5-the-written-content)); the build stops on a fault, and the logic tests run it again on the built page against today's model and code | `lib/written.js`, `scripts/written-parts.mjs`, `vite.config.mjs`; the folder's `README.md` |
| Records and docs | ATLAS-SPEC (as built; ATLAS-9 first moves `flow.js` into the Atlas), DESIGN.md section 11 (components), the map README, CODEBASE.md, TEST_DOCUMENTATION |

The page is **1.75 MB** (it was 297 KB), most of it ELK. No chapter is written yet: ATLAS-4 to
ATLAS-6 write them.

## Choices made while building

- Flowcharts reuse the viewer's `buildFlow` by import, so there is one copy. Its fingerprint is
  part of the page's; ATLAS-9 must move it before removing the viewer. The ELK layout is the
  Atlas's own (its fonts and styles differ from the viewer's).
- Text in boxes is measured by the same SVG that draws it, with `text-rendering:
  geometricPrecision`: a canvas read up to 6% short in CI's font, and hinting moved widths with
  the zoom. Found by running the tests in DejaVu.
- The guard also accepts, in backticks, a store path, another file the model lists, or a path
  from the repository's top that exists (never a dot-file or a path outside it).
- **A plain word that does not look like code is not checked** (a `snake_case` word may be a
  value). The spec says so and asks for backticks.
- The tree's fold and drawing choices are not in the address: a deep link opens the tree,
  unfolded.

## The Opus check (subagent, xhigh)

Verdict **accept after fixes**: 2 medium, 3 low, some nits. It ran both Atlas test files in both
fonts, probed the guard, rebuilt a mirror (byte-identical to the committed page), and probed the
page. It found no markup injection (a `<script>` in a written YAML shows as text), no request and
no console error, and no crash from 13 odd YAML shapes.

| # | Finding | Done |
|---|---|---|
| M1 | The guard missed code named in plain words (`compute_nothing_at_all()`, `job nightly_gone_job`, a gone class name, `./core/gone.py`), though the READMEs said every name was checked | Plain calls, class-like names, `job x` and `./` paths are checked; products' names and Python's errors listed; the READMEs and spec now say exactly what is checked |
| M2 | A line's hint covered the next line's fold and took its click (reproduced in M1.1 and M4.3); Escape needed the focus in the row | A hint shown by pointing at the line lets the pointer through; the button makes it followable; a click opens it inside the tree; Escape works anywhere |
| L1 | Legitimate writing refused (`docs.python.org`, `logging.warning`, a store path or `model.json` in backticks, ``file.py::func()``) | All pass now; a dotted word counts as a setting only with an underscore or three parts |
| L2 | The regex definition finder accepted names from docstrings and refused tuple, annotated and class-held names | Rewritten: strings and comments removed, indentation read, byte-order mark stripped (the first measurement showed 5 of 366 files start with one). **Checked against Python's `ast` on all 366 model files: none of the 6,699 names the map's check accepts is missed; its 66 extra names are all tuple assignments** |
| L3 | The "arrows join boxes" test passed with no arrows; nothing proved the build runs the guard | Boxes and arrows are counted against `buildFlow` for every chart; the build's step is its own module, tested with a bad, an unreadable and a wrongly named file |
| Nits | A failed draw left `data-failed` after a good retry; a bad table head made odd row messages; a bare number got no "quote it" | Fixed |

**These fixes were not sent back to Opus** (no re-check, to spare the weekly quota). Their
evidence is the tests below and the planted faults. Fixing M2 also showed that a rule on
`:focus-visible` dropped the focus on Tab to the hint's link; `:focus-within` replaced it, and
the keyboard test holds it.

## Tests that were made to fail

Each fault was planted alone, the page rebuilt where needed, and the matching test failed; each
file was restored and checked by SHA-256. **Before the review (11):** wrong tree guide; backtick
check off; an indented assignment counted; tables not searched; folding hides nothing; arrow keys
ignoring modifiers; hint only on hover; the chart dropping list lines; hinted text metrics (CI
font); a slot missing; written text as markup. **After it (8):** the hint catching clicks; an
opened hint covering; Escape needing the focus in the row; no arrows; plain calls unchecked;
plain class names unchecked; strings read as code; the build ignoring faults.

**The build itself:** a good `M4.yaml` (ATLAS-1's checked writing) built; a source naming a
function that is not there stopped it ("`close_verifier.py` defines no `_compare_gone`");
unreadable YAML stopped it; a written file changed without a rebuild failed the staleness test.
That writing also passes the final guard unchanged. The files were removed and the page restored.

## Tests and guards

- Atlas: **69 of 69** (28 browser, 41 logic), with this box's fonts and with DejaVu in place of
  every named font. Every view fits 320, 390, 1280 and 2200 px, in a wider letter spacing too.
- The map: generator and guard tests **200 passed** (through the memory guard); its logic tests
  **82 of 82**.
- Guards: the map matches the code; broad-except OK (new files staged first); deletions OK;
  watches OK; KT docs no errors.
- **Full suite through the memory guard** (00:33 to 00:55 IST on 1 Dec, on the staged work and
  records; nothing changed after it but this receipt): **PASS**. Main step 8,967 passed, 5
  skipped, 1 expected failure (peak anon 1,224 MB); browser step **62 passed**, the Atlas's two
  files among them (peak anon 1,724 MB, in the map's browser test); 0 failed; no process left
  running. Anon 820 MB before, 749 MB after. The box check read "nothing new".

## UI-CHECKLIST (for what this story added)

| Items | Result |
|---|---|
| K1, K2, K4, K5 | Passed: the tree's keys, tab order and rings tested; Escape; modifiers ignored; headings in order; the sticky bar test walks the tree |
| K3 | Not applicable: no new dialog |
| P1, P2, P4, P5, P6 | Passed: 24 px floor tested with the tree and chart; a hint never blocks a click (tested); nothing is shown only on hover; zoom on; hover, pressed and focus states |
| P3 | Not applicable: no drag; the chart scrolls natively |
| N1 to N4 | Passed: `how` and the written sections have addresses; Tree or Flowchart and folds are view state, not in the address; buttons act and links go; a chart that fails says to use the tree |
| M1 to M4 | Not applicable: nothing new moves |
| T1, T2, T3, T5, T6 | Passed: "Drawing the flowchart…"; wraps or scrolls (tested at 320 px); empty slots in words; `translate="no"` on code; h2 then h3 |
| T4 | Not applicable: no new compared numbers beyond written tables (they use tabular figures) |
| A1 to A3, A5 | Passed: native buttons, `details`, `textarea`; names on folds, buttons and charts; copy and drawing status announced; marks are words |
| A4 | Not applicable: no 3D view (the chart's text equivalent is the tree) |
| C1 to C3 | Passed: colour tokens only, contrast floors tested; the textarea sets its colours |
| L1, L3, L4, L5 | Passed: no sideways scroll (tested); a loading line; the chart scrolls alone (`overscroll-behavior: contain`); phone, laptop, wide |
| L2 | Passed (unchanged) |
| F1 to F3 | Not applicable: no new field |
| O1 to O3 | Passed: no request, no console error (every browser test); a chart is laid out when first asked for |

Not checked: Firefox, Safari, a real touch screen, a screen reader, and GitHub's runner itself (its
font was stood in for; CI is read after the push).

## Screenshots

Phone (390 px, twice the pixels), sent to the owner's app, kept in the ignored
`analysis_data/atlas-3/shots/`: M4.1's live tree and its flowchart.

## Manifest

Base **`7fb6bea`**. One commit holds the work and these records (AGENTS.md step 4).

- **New:** `tools/architecture_map/atlas/scripts/written-parts.mjs`,
  `tools/architecture_map/atlas/src/{lib/{logic,written}.js,ui/{flowchart,logic,written}.js}`,
  `tools/architecture_map/model/curated/atlas/README.md`.
- **Changed:** `docs/architecture-map/atlas.html` (generated), `tools/architecture_map/atlas/{package.json,package-lock.json,vite.config.mjs,scripts/source-hash.mjs,src/{main.js,styles.css,lib/route.js,ui/chapter.js}}`,
  `tests/frontend/{atlas,atlas_logic}.test.mjs`, `tests/TEST_DOCUMENTATION.md`, `CODEBASE.md`,
  `docs/architecture-map/{ATLAS-SPEC.md,DESIGN.md,README.md}`.
- **Planning records:** `docs/planning/PI-2026-09/{HANDOFF.md,HANDOFF-archive.md,STATE.json,STATE-tasks-archive.json,evidence/ATLAS-3.md (new)}`.

**Diff digest** (sha256 of `git diff --cached --binary 7fb6bea` without this receipt):
`470c0bc6201a34d47b9c514b1665addb17910e2a3107c34cf27e05d9058839b2`.

## Production

Not deployed by this story and nothing for the app to run: developer documentation only. No watch
(`production_verification`: not applicable). The commit waits with the others for the next push
window (2 Dec 00:10 IST); CI is then read with `scripts/ci/check_github_ci.py`.
