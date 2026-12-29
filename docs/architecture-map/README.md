# The architecture map

Developer documentation: nothing here ships in the app, and the app reads none of it.

| File | What it is |
|---|---|
| [atlas.html](atlas.html) | **Open this one.** The Atlas: the product as a tree and a book. One self-contained file; [how to open and rebuild it](#the-atlas). Generated; never edit it. |
| [TREES.md](TREES.md) | The same content as text trees (generated). |
| `model.json` | The model both are drawn from (generated). |
| [DESIGN.md](DESIGN.md) | The Atlas's design rules. A new visual element goes here first. |
| [UI-CHECKLIST.md](UI-CHECKLIST.md) | The interface checklist each map story passes. |
| [ATLAS-SPEC.md](ATLAS-SPEC.md) | The design of the Atlas (ATLAS-2 to ATLAS-9). Its look is DESIGN.md section 11. |
| [walkthrough-2026-11-26.md](walkthrough-2026-11-26.md) | A dated reading copy of the walkthrough. |

The 3D map (MAP-002 to MAP-006) was retired by ATLAS-9 on 29 Dec 2026; git history keeps it.

## The Atlas

Open `docs/architecture-map/atlas.html` in any current browser. It works offline, asks for
nothing from the network and keeps only your theme and reading voice, in that browser. Its design
is [ATLAS-SPEC.md](ATLAS-SPEC.md) and DESIGN.md section 11. What it holds today:

- **The Tree:** the 12 modules as branches and their 53 parts as leaves, with data moving along
  the flows. Choose a branch to unfold it; choose a leaf to read its chapter.
- **The Book:** a chapter for each module and part: when it runs (a clock for each time a job
  runs, and the jobs of other parts that reach it), the stores it reads and writes, its settings
  with the repository default and, where KT section 1 states one, the production value, and, in
  the **Developer** voice, its functions, files and routes.
- **How it decides** (each part): its live logic tree. Lines fold (`Fold all`, `Unfold all`;
  the arrow keys move and fold), a mark says which line is a decision or an outcome, **Copy as
  text** gives TREES.md's own form, and **Flowchart** draws the same nodes as boxes and arrows.
  A line or box that names code shows `file::function` on hover and on focus; the line's
  **‹/› code** button opens it in the tree.
- **The written parts** (why a part exists, a worked example, questions to check yourself,
  asked questions) are written for all 12 modules and their 53 parts (ATLAS-4 to ATLAS-6, and
  SA-041 for M12.6), in `tools/architecture_map/model/curated/atlas/<module>.yaml`; a part added
  later shows a
  labelled empty slot until it is written.
- **Stories** (the header's link): one made-up stock's life, a day on the clock, and the rules
  that decide money. Scroll, or use Back and Next: the tree beside the stops lights what each is
  about.
- **Overlays** on the Tree: where money is decided; the day (move the sun, and the parts whose
  jobs start then light up); follow a stock, with a seed that moves from part to part.
- **Glossary:** conviction, envelope, shelf, regime, band and invalidation show their one
  definition on hover, focus or a tap.
- **Ask** (the header's link, and each chapter's section 7): a part's asked questions as chips,
  and your own question. A written question typed word for word gets its checked answer; anything
  else gets the three best passages with their sources, labelled as passages, or "not covered".
  It finds words, not meaning, and often misses ([how often](ATLAS-SPEC.md#as-built-atlas-7)).
  No model writes an answer and nothing is sent. **Ask Claude Code** copies the part's files,
  functions, settings and jobs with your question, to paste into Claude Code in the repository
  ([how it works](ATLAS-SPEC.md#as-built-atlas-7)).
- **Search** (`Ctrl K`, or the Search button): modules, parts, settings, jobs, routes and files.
  `Enter` opens the first result; the arrows move through them.

Every view has an address (`atlas.html#/book/M4.1/settings`; `?v=dev` for the developer voice),
so a document or a chat can point into it. Its tiers (which branch stands at what height, and
which parts are the fruit), the money rules and the glossary are
`tools/architecture_map/model/curated/atlas.yaml`: a line new in any part's logic tree stops the
build until the money list takes account of it (only one new under a listed rule passes: it joins
that rule in the Story).

**Rebuild it** after a change to the model's curated files, a setting's default or a job, after a
Python file moves or goes (the Atlas links to files, and a test fails on a link that leads
nowhere), or after a change to `tools/architecture_map/atlas/`, `atlas.yaml`, a written file of `curated/atlas/`, or a section
of the [technical design](../TECHNICAL_DESIGN.md) that a written source cites (the guide searches
it):

```text
cd tools/architecture_map/atlas
npm ci          # pinned versions; install scripts are not run (.npmrc)
npm run build   # writes docs/architecture-map/atlas.html
```

The build stops when `atlas.yaml` does not place every module in exactly one tier, or when a
written part names, in a source, in backticks or in words that look like code, a file,
function, setting or job that is not there
([the rules](ATLAS-SPEC.md#5-the-written-content); a test says so too, after the code moves away
from what is written). A test fails when the committed page was not built from the committed source, and when its copy of the model
differs from `model.json` (new files, line counts, routes and the commit it shows wait for the
next rebuild). `npm run test:frontend:atlas` at the repository root runs
`tests/frontend/atlas.test.mjs` (the built page in Chromium, offline: the tree, every chapter
against the model, every link, search, deep links, keyboard, both themes, reduced motion, every
part's logic tree and flowchart, the written sections empty and filled, and no overflow at 320,
390, 1280 and 2200 px in a wider font), `atlas_flow.test.mjs` (how a logic tree becomes a
flowchart: its boxes and arrows, no word lost, the money path in the order of the code) and
`atlas_logic.test.mjs` (addresses, search, what a chapter holds, the tiers, the trees against TREES.md, the written parts' guard, colours and
contrast, the rebuild check, and the guide: its 40 golden questions, near misses and packet; no
build packages).

## Keep it true

The model is generated from the code and from the curated files in
`tools/architecture_map/model/curated/`. After a code change run

```text
python tools/architecture_map/model/generate.py
```

and commit what it writes; the CI guard (`check.py`) fails otherwise. What each job
reaches is `lights` and `flows` in `curated/jobs.yaml`; one stock's life and the guided tour are
`curated/trace.yaml`. The guard fails on a job without them and on a step that names something the
map lacks; whether a job really drives those flows is checked by reading its code.

In a tree, a line may start with `>` (follows the line above), `?` (a decision), `?!` (a decision
whose result ends the path) or `!` (an outcome): `tools/architecture_map/model/tree.py` describes
them. TREES.md shows the text without the marks.
