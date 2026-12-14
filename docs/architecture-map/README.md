# The architecture map

Developer documentation: nothing here ships in the app, and the app reads none of it.

| File | What it is |
|---|---|
| [atlas.html](atlas.html) | The Atlas, which replaces the map (ATLAS-2 on): the product as a tree and a book. One self-contained file; [how to open and rebuild it](#the-atlas). Generated; never edit it. |
| [index.html](index.html) | The map (3D, or flat on a phone and without WebGL): one self-contained file. Open it by double click. It works offline and asks for nothing from the network. Generated; never edit it. |
| [TREES.md](TREES.md) | The same content as text trees (generated). |
| `model.json` | The model both are drawn from (generated). |
| [DESIGN.md](DESIGN.md) | The map's own design rules. A new visual element goes here first. |
| [UI-CHECKLIST.md](UI-CHECKLIST.md) | The interface checklist each map story passes. |
| [ATLAS-SPEC.md](ATLAS-SPEC.md) | The design of the Atlas, which replaces the 3D map (ATLAS-2 to ATLAS-9). Its look is DESIGN.md section 11. |
| [walkthrough-2026-11-26.md](walkthrough-2026-11-26.md) | A dated reading copy of the walkthrough. |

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

**Rebuild it** after a change to the model's curated files, a setting's default or a job (the
same changes that rebuild the map below), after a Python file moves or goes (the Atlas links to
files, and a test fails on a link that leads nowhere), or after a change to
`tools/architecture_map/atlas/`, `atlas.yaml`, a written file of `curated/atlas/`, a section of
the [technical design](../TECHNICAL_DESIGN.md) that a written source cites (the guide searches
it) or the viewer's `lib/flow.js` (the Atlas draws its flowcharts with it):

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
next rebuild, as on the map). `npm run test:frontend:atlas` at the repository root runs
`tests/frontend/atlas.test.mjs` (the built page in Chromium, offline: the tree, every chapter
against the model, every link, search, deep links, keyboard, both themes, reduced motion, every
part's logic tree and flowchart, the written sections empty and filled, and no overflow at 320,
390, 1280 and 2200 px in a wider font) and `atlas_logic.test.mjs` (addresses, search, what a
chapter holds, the tiers, the trees against TREES.md, the written parts' guard, colours and
contrast, the rebuild check, and the guide: its 40 golden questions, near misses and packet; no
build packages).

## Open the map

Open `docs/architecture-map/index.html` in any current Chrome, Firefox, Edge or Safari. A browser
that draws WebGL shows the 3D map. Without WebGL, if the 3D view fails, or on a window 760 px wide
or less (a phone), it shows the [flat map](#the-flat-map-and-phones) of the same model.

What you see: the three heights are what people see, the product flowing left to right, and storage;
the platform is the frame under the product; measurement and operations sit on a ring outside it.
Moving dots show which way each flow runs. Click a module (or choose it in the legend on the left):
it opens into its parts, and the panel on the right shows how a part decides as a flowchart
(diamond: a decision; pill: a start or an outcome; dashed box: a list of details).

**Manager** shows the logic, stores, jobs and flows in plain words. **Developer** adds files,
functions, routes and settings, each with the repository default and, where
[KT section 1](../TECHNICAL_DESIGN.md#1-reading-the-evidence) states one, the production value
with its source and date. The header says which commit the map was read from.

## Watch it work

Three things play step by step in a bar under the world, with Back, Next, Play or Pause, a speed
(1×, 2×, 4×) and Close (`Esc`):

- **The clock** (`5`): a ring of the day around the product, with a bead for every time a scheduled
  job runs: daily on the inner ring, weekly in the middle, monthly and yearly outside. At each time
  the job's parts light up and dots run along the flows it drives. The panel names the job, its
  trigger and the switches that gate it, and lists the whole day. The slider jumps to a time.
  What lights up is what a run can reach; a quiet day or a switch inside the job can stop earlier.
  Shared plumbing (the model client, config) is not lit, and only the flows the map draws can run:
  a job that sends alerts lights Delivery even where no flow leads there.
- **Trace a stock**: one stock's life, from Saturday's deep dive to the Sunday scorecard, with
  each step's path lit.
- **Tour**: eight stops through the product. A manager who opens the map without a link to a part
  starts here; `Esc` leaves it. Autoplay never starts by itself.

Their addresses can be shared: `index.html#p=clock&s=16`, `#p=trace&s=6`, `#p=tour&s=1`.

## The flat map and phones

One drawing of the same model: the planes as bands from top to bottom, each module at its column,
the outside parties beside them, the stores under them. It has the same legend, panel, search,
player and deep links as the 3D map, and nothing in it moves.

- Choose a card (or a module in the legend) to open it. What it touches stays bright, the rest
  fades, its flows brighten, and its parts are listed under the drawing.
- `1` to `4` change what stands out: flows, flows without storage, planes, or storage. `5`, Trace a
  stock and the Tour light each step on the drawing.
- `+` and `−`, or the buttons above the drawing, change its size; a wider drawing scrolls.
- In the code galaxy each card counts its module's files; a card holds the shared files.
- On a phone the player stands above the map, and opening something moves to its panel.

## The code galaxy

In the **Developer** view, **Code galaxy** (`G`) shows the code as it is: one dot for each Python
file under `core/`, `services/`, `src/backend/` and `scripts/`, and a line for each import between
two of them. A dot's size grows with the file's lines and its colour is its module's. Each module's
files gather in a ball that stands where the module stands in the world; files that belong to no one
module have a ball of their own. A file that many modules import sits on the side facing them, and
one imported by six or more other modules has a ring and its name.

- Choose a module in the legend (or **Shared files**) to light its files; the panel counts what they
  import from outside and what imports them, and lists them, largest first.
- Click a dot, a name or a listed file, or search a file by its name (`/`), for its panel: path,
  lines, the part it belongs to, what it imports and what imports it, each a link.
- The galaxy and the world share what is chosen: **Show in the world** opens the file's part, and
  in the developer view a part's panel links to its code. The world's panel lists each part's files
  as links into the galaxy.
- Views `1` to `4` and `R` frame the galaxy; `5` leaves it for the clock; `Esc` closes the panel,
  then the galaxy. Without WebGL the panels still list every file.

Imports are read from `import` statements. A file loaded by name at run time, and a script someone
runs, may show as imported by nothing. The galaxy holds the files and line counts of the page's last
rebuild (the header's `Code inspected`).

Addresses: `index.html#g` is the galaxy, `#g&m=M5` lights a module's files and
`#g&f=core/portfolio/advisor.py` opens a file.

## Keys

| Key | What it does |
|---|---|
| `1` `2` `3` `4` | Front, top, side and below views (see DESIGN.md for what each answers) |
| `5` | The clock |
| `G` | The code galaxy (developer view) |
| `R` | Reset the view |
| `/` | Search modules, parts, stores, jobs, settings, functions and files |
| `P` | Pause or resume motion (3D view; the flat map does not move) |
| `← → ↑ ↓` and `+ −` | Turn and zoom the 3D view, once it has the focus (Tab to it); on the flat map `+ −` change its size and the arrows scroll it |
| `Shift` + arrows | Move the 3D view sideways, once it has the focus |
| `Esc` | Close the dialog, then the clock, trace or tour, then the panel, then the galaxy |
| `?` | The list of keys |

A part has its own address, so a document or a chat can point into the map: `index.html#m=M5.2`
opens the advisor's flowchart; add `&v=dev` for the developer view.

## Keep it true

The model is generated from the code and from the curated files in
`tools/architecture_map/model/curated/`. After a code change run

```text
python tools/architecture_map/model/generate.py
```

and commit what it writes; the CI guard (`check.py`) fails otherwise. What the clock lights for
each job is `lights` and `flows` in `curated/jobs.yaml`; the trace and the tour are
`curated/trace.yaml`. The guard fails on a job without them and on a step that names something the
map lacks; whether a job really drives those flows is checked by reading its code.

In a tree, a line may start with `>` (follows the line above), `?` (a decision), `?!` (a decision
whose result ends the path) or `!` (an outcome): `tools/architecture_map/model/tree.py` describes
them. TREES.md shows the text without the marks.

## Rebuild the map

The page holds a copy of the model, taken when it was built. After a change to the model or to the
viewer (`tools/architecture_map/viewer/`):

```text
cd tools/architecture_map/viewer
npm ci          # pinned versions; install scripts are not run (.npmrc)
npm run build   # writes docs/architecture-map/index.html
```

A test fails when the committed page was not built from the committed viewer source, and when its
copy of the model's modules, logic, flows, stores, jobs, settings, production values, trace or
tour differs from `model.json`: rebuild after such a change. File lists, line counts, routes and
the commit shown in the header (`Code inspected`) are only as new as the last rebuild. The Atlas
holds a copy too: [rebuild it](#the-atlas) at the same time.

## Tests

`npm run test:frontend` at the repository root runs `tests/frontend/architecture_map.test.mjs`
(the built page in Chromium with software WebGL, opened from disk with the network off),
`architecture_map_galaxy.test.mjs` (the code galaxy, the same way),
`architecture_map_flat.test.mjs` (the flat map without WebGL and on a phone, every part's panel)
and `architecture_map_logic.test.mjs` (layout, flowchart rules, what each step and choice lights,
the clock ring, the galaxy's balls and dots, the flat map's places and states, colours and
contrast, the rebuild check). None needs the viewer's own packages.
