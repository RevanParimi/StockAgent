# Architecture map — design rules

Two looks live here. **Sections 1 to 10** are the 3D map's (`docs/architecture-map/index.html`);
they hold until the map is retired (ATLAS-9). **Section 11** is version 2, the Atlas's
([ATLAS-SPEC.md](ATLAS-SPEC.md)): a light "living atlas" with dark as an option.

The one look of the 3D map. Five stories build it (MAP-002 to
MAP-005); this file keeps them consistent. A story that adds a visual element adds it here first.
The format follows the DESIGN.md sections collected in VoltAgent's awesome-design-md; the content
is our own and copies no brand. The colour values below are the ones the code uses
(`tools/architecture_map/viewer/src/theme.js`); a test fails when the two disagree.

## 1. Theme and atmosphere

A quiet night-sky model of a machine: dark, spacious, calm. Light is information: what glows is
data that moves or the thing you are looking at. Everything else stays dim so the flow reads from
across a room. Dense detail lives in the flat panel, never in 3D.

- Two audiences: **manager** (plain words) and **developer** (paths, functions, settings).
- Dark only. There is no light theme.

## 2. Colour and roles

### Surfaces and ink

| Token | Value | Role |
|---|---|---|
| bg | `#0b1020` | page and scene background |
| panel | `#121a2e` | side panel, top bar, legend |
| raised | `#1b2540` | dialogs, hovered rows, tooltips |
| node | `#18213a` | flowchart box fill |
| line | `#33415f` | borders and dividers (decorative) |
| edge | `#8f9bba` | flowchart arrows and outlines that carry meaning |
| ink | `#e9eefb` | primary text |
| ink2 | `#b4bfd9` | secondary text |
| muted | `#8f9bba` | small labels, stamps |
| link | `#8ecbff` | links and deep-link targets |
| focus | `#ffd166` | keyboard focus ring, selection outline |
| yes | `#7ee2a8` | the "yes" label on a decision edge (always with the word) |

### Planes (what kind of thing)

| Token | Value | Plane |
|---|---|---|
| planeTop | `#7d6cf0` | what people see |
| planeMiddle | `#3a7bd5` | the product, flowing left to right |
| planeBase | `#6b7690` | the base frame the product rests on |
| planeStores | `#b4832f` | storage |
| planeRing | `#8a99b3` | the watchers' ring |

### Modules

Twelve colours, checked with the data-visualisation validator on the map's background: all pairs
that meet on screen (joined by a flow, in neighbouring columns of one plane, or next to each other
in the legend) differ by at least 17.9 for full colour vision and 10.1 under colour-blindness
simulation (floors: 15 and 8); every colour is at least 3:1 against the background and the panel.
Twelve colours cannot all differ from each other, so **colour never carries identity alone**:
every module also shows its ID and short name.

| Token | Value | Module |
|---|---|---|
| M1 | `#53b029` | Platform |
| M2 | `#5e7dfa` | Data |
| M3 | `#1ab2a6` | Research |
| M4 | `#236fd8` | Learning |
| M5 | `#c43d73` | Portfolio |
| M6 | `#667900` | Discovery |
| M7 | `#cc8c45` | Events |
| M8 | `#a985e5` | IPO |
| M9 | `#96a022` | Delivery |
| M10 | `#c66167` | Interface |
| M11 | `#935ede` | Measurement |
| M12 | `#ad620e` | Operations |

A module the model gains later takes `planeMiddle` until it has a token here; add one (and re-run
the validator) in the same change. In the code galaxy a file that belongs to no one module
(“shared”) takes `edge`, and every ball of files is labelled, so colour still carries nothing
alone.

## 3. Type

- Text: the system's own sans (`ui-sans-serif, system-ui, "Segoe UI", Roboto, sans-serif`). Code
  (paths, function names, setting keys): `ui-monospace, SFMono-Regular, Menlo, Consolas,
  monospace`. No web fonts: the page works offline.
- Sizes: 12 px stamps and edge labels, 13 px body of panel and flowchart, 14 px controls and
  legend, 16 px section headings, 20 px panel title. Line height 1.45.
- Headings in sentence case. Numbers in tables use tabular figures. Use `…`, not three dots.
- Code names are marked `translate="no"` so a browser translator leaves them alone.
- No long text in 3D: labels hold an ID and a short name (stores: the store's name).

## 4. Components

| Component | Look | States |
|---|---|---|
| Module block (3D) | rounded box in the module colour, edges a third of the way to white so they glow | rest: body glow 0.45; hover: 0.75; selected: 1 and a `focus` outline; unrelated to the selection: opacity 0.12 |
| Sub-module block (3D) | small box in the module colour above its module, two abreast, only while the module is selected | the selected sub-module is outlined in `focus` |
| Store block (3D) | flat `planeStores` slab | rest 0.5 opacity (Top view 0.14, Below view 0.7); touched by the selection: 0.95; unrelated: 0.12 |
| Flow tube (3D) | thin tube in the source module's colour, a cone arrowhead near the target, moving dots along it | hover or related to selection: brighter and thicker; unrelated: 0.08; flows to or from the ring: dashed |
| Storage pipe (3D) | thinner line from writer to store in the writer's colour | rest 0.32 (Top view 0.06, Below view 0.85); related to the selection: 0.85; unrelated: 0.05 |
| Planes (3D) | large translucent slabs with a name label | never highlighted |
| Flowchart box | one height (56% of the window, 240 to 640 px, resizable by its corner), the same before and after drawing; a wider chart scrolls | opens centred on its start |
| Label (HTML over 3D) | `panel` pill, 12-14 px, a 4 px bar in the module colour, ID then short name | hover: `raised`; selected: `focus` outline; unrelated: 0.25 opacity |
| Tooltip (flow) | `raised`, "from → to" then what travels | appears on hover, never the only place the fact is shown (the panel lists flows) |
| Top bar | `panel`, title and stamp left, view buttons, search, audience, motion, help right | a pressed toggle is filled `raised` with a `focus` underline and `aria-pressed` |
| Legend | the modules as links (`#m=<id>`): colour swatch, ID, short name | the selected one is marked by outline and `aria-current` |
| Panel | `panel`, 16 px padding, sections with 16 px headings; scrolls on its own | closed: the world takes the width |
| Flowchart start | pill, 2 px border in the module colour | |
| Flowchart step | rounded rectangle, 6 px radius, `node` fill, 1 px `edge` border | |
| Flowchart decision | elongated diamond (pointed left and right ends), `node` fill, 1.5 px `edge` border: a true diamond would be unreadable with a sentence inside | |
| Flowchart end | pill, 1.5 px `edge` border, filled `raised` | |
| Flowchart list | rounded rectangle with a dashed `edge` border, one bulleted line each: two or more details of one box | |
| Flowchart edges | "then": solid 1.5 px arrow; "part of": 1 px, no emphasis; edge labels ("yes", "no" or the branch's words) in 12 px on the line | |
| Dialog (search, help) | `raised`, centred, dimmed backdrop; native dialog, focus stays inside, `Esc` closes | |
| Player (the clock, trace a stock, guided tour) | a `panel` bar under the world, never over it: mode name and “n of N” (tabular), the caption, then Back, Play or Pause, Next (on the last step of a trace or tour: Finish), speed (1×, 2×, 4×) and Close ✕ | the playing button reads Pause and is pressed; Back on the first step and Next on the clock's last time are marked disabled (`aria-disabled`, so the focus stays on them) |
| Time slider (clock) | native range input, one notch for each time a job runs, labelled with the time, the day it runs on and the job's name; the first and last time at its ends | focus ring on the input; arrows, Home, End and Page keys move it |
| Lit (3D) | what the step names: module blocks at body glow 1 with their lit edges, stores and outside parties full, flows bright with dots, pipes between a lit module and a lit store | everything else: opacity 0.12 (flows 0.08); a step that names nothing dims nothing |
| Lit label | `raised`, `focus` outline; a module whose lit parts are named reads “M4 Learning · M4.2”, more than two “M5 Portfolio · 4 parts” | others 0.25 opacity; on the clock view only lit things are named |
| Clock ring (3D) | three flat circles around the product, in the base frame's plane: daily (inner), weekly (middle), monthly and yearly (outer); 00:00 at the back, running clockwise seen from above; a tick each hour, figures at 00, 06, 12 and 18; a one-line key in the view's lower left names the rings | `planeBase` lines; drawn only on the clock view |
| Job marker (3D) | a bead on its ring at its time, in its module's colour; a job that runs three times has three beads; beads at one time on one ring stand one outside the other | the current time: larger, with a `focus` ring and a radial `focus` hand across the three rings; one label, the job's time and name |
| Job panel (clock) | the panel names the job, its trigger, its gate switches (with the repository default and, where KT section 1 states it, the production value), what it does, what it lights and what flows; below, every time of the day as a list of buttons, the current one marked `aria-current` | |

### The code galaxy (MAP-004)

| Component | Look | States |
|---|---|---|
| Code galaxy button | a toggle in the top bar, developer view only (`aria-pressed`, key `G`) | pressed while the galaxy shows; the manager view has no galaxy, so changing to it returns to the world |
| File dot (3D) | one dot for each Python file in the model, in its module's colour (shared files `edge`); its area grows with its lines, with a smallest size so an empty file can still be pointed at | rest: the colour; lit: a step towards white, so it glows; unrelated: mixed towards `bg` (the look of opacity 0.12) |
| Chosen file ring (3D) | a `focus` ring facing the viewer around the chosen file's dot, drawn over the dots so it is found even behind others | one at a time |
| Bridge ring (3D) | a thin `ink2` ring facing the viewer around a file that files of six or more other modules import | gone when its file is unrelated |
| Import lines (3D) | one thin line for each import, shading from the importer's colour to the imported file's, added light so lines never hide a dot | rest: faint, fainter across modules; a lit module: lines inside it bright, lines to or from another module fainter (under half), others all but gone; a chosen file: all but gone, its own lines drawn as below |
| Chosen file's lines (3D) | solid `ink` lines to the files it imports, dashed `link` lines from the files that import it | the view's key says which is which, and the panel lists both |
| Galaxy labels | a label above each ball: the module's ID and short name, or “Shared files”; file names (with the folder for an `__init__.py`) for the bridge files, up to six of the largest files of a lit module, or, with a file chosen, that file and up to six of its largest neighbours only | as Label; a file label is smaller, in a `code` face, and opens its file |
| Galaxy key | one line in the view's lower left: what a dot, its size, a ring, a line and a colour mean; with a chosen file, what solid and dashed mean | |
| File tooltip | `raised`: the path, then its lines and module | on hover only; the panel holds the same facts |
| Code panel | for a lit module, part or the shared files: how many files and lines, what they import from other modules and what other modules import from them, then the files, largest first, as links | a part without a Python file says so |
| File panel | the file's name and path, its lines and owner, “Imports” and “Imported by” as lists of links, “Show in the world” | an empty list says so in words |

### The flat map (MAP-005)

Shown instead of the 3D view when the browser has no WebGL, when the 3D view fails, or when the
window is 760 px wide or less. It draws the same model; the legend, panel, keys, player and deep
links are the same.

| Component | Look | States |
|---|---|---|
| Flat map | one drawing (SVG) on `bg`, drawn from the model by a pure function and scaled to the width of its box; buttons Smaller, Larger and Fit above it; a wider drawing scrolls inside its box | the view keys and the tour change what is emphasised, never where anything stands |
| Band | a full-width strip with its name in `ink2` (12 px) and a thin edge in the plane's colour: What people see (top plane and the outside parties), The product, flowing left to right, The base frame, Watching it all (the ring), Storage | the side view brightens the names and edges |
| Module card | `panel` rounded rectangle, a 5 px bar in the module colour, ID and short name in `ink` (13 px); a real link | rest: 1 px `line` border; hover: `raised`; selected and lit: 2 px `focus` border, `raised`; unrelated: opacity 0.25 (as a label) |
| Outside party | a pill with a dashed `edge` border and its name | as a module card |
| Store card | rounded rectangle with a 5 px `planeStores` bar and the store's name in `ink2` (12 px); a link to the first part that writes it. On any card, a line that the reader's font would push past it is narrowed to fit, to 90% of its own width at least | rest: as drawn; unrelated, and the top view: 0.25; touched or the below view: `ink` and a `planeStores` border; lit: as a lit module card |
| Flow arrow | a curve from card to card in the source module's colour, an arrowhead at the target; dashed when it starts or ends on the ring | rest: 0.55 (a narrow map: hidden); related or lit: 1 and twice as thick; unrelated: 0.08; the below and side views: 0.1 unless lit. Its words are its tooltip and are listed in the panel |
| Store line | a thin line from a writer to the store, in the writer's colour | rest: hidden; the below view: 0.6; related or lit: 0.85 |
| Count on a card (code galaxy) | the card also says how many Python files the module has; a card for the shared files | the chosen module, or the chosen file's, is selected; others as unrelated |
| Selected module's parts | a row of links under the drawing, “Parts of M5”, one per part | the open part is marked `aria-current` |
| Flat map note | `raised`, above the drawing, one sentence saying why it is flat | `role="alert"` without WebGL or after a 3D failure, `role="status"` on a narrow window |
| Chosen card out of sight | a map wider than its box scrolls to the chosen card | |

Shape carries meaning beside colour: pill = start or end, diamond = decision, rectangle = step,
dashed rectangle = a list of details.

## 5. Layout

- Screen: top bar across; legend on the left; the world fills the middle; the panel opens on the
  right (about 40% of the width, wider with "Wider panel"). In a mode the player takes a row under
  the world; the clock also opens its job panel on the right, the trace and the tour do not.
- World: every position is computed from the model. Height = plane (top: what people see; middle:
  the product; just under it: the base frame; far below: storage). Left to right = the module's
  column in the flow. Modules sharing a plane and column step apart front to back. The top plane
  stands behind the product plane, so it does not cover the flow seen from above. Ring modules sit
  on an ellipse around the product plane. A store sits under the columns of the modules that write
  it. No hand-placed coordinates.
- A selected module is framed from the front, a little above (40° lens), with its parts.
- Camera presets, each framing the whole world for the window:
  - 1 Front (40° lens, raised): how a stock becomes a verdict, then a trade.
  - 2 Top (40°, from above): the modules and their neighbours; storage and pipes fade.
  - 3 Side (13°, almost level, from far away so the heights stay apart): the planes are labelled
    with who stands on them; module labels are hidden.
  - 4 Below (40°, from below and in front, so a module sits above the stores its pipes reach):
    stores are named, flows and the top plane fade.
  - 5 Clock (40°, high and in front): the product inside the clock ring; plane, store and unlit
    names are hidden.
- A tour stop chooses a view (front, top, side, below, clock) or flies to one module (“focus”),
  which then unfolds into its parts; a trace step is shown from the front.
- Code galaxy (MAP-004): each module's files gather in one ball. A ball stands where its module
  stands in the world (the same left to right order and height, drawn further apart) and is then
  pushed apart from the others until none touches; the shared files have a ball of their own under
  the base frame. Inside a ball, files that import each other draw together, and a file that other
  modules import is pulled to the side that faces them, so it reads as a bridge. Every position
  comes from a seeded calculation: the same on every load. The legend lists “Shared files” too.
  Keys `1` to `4` and `R` frame the galaxy from the same four sides as the world (its front view
  looks down more steeply, so that balls behind one another come apart); `5` leaves it for the
  clock. Choosing a module or a file moves no camera. `Esc` closes the panel, then the galaxy.

- Flat map (MAP-005): bands run top to bottom as the planes do. Wide: inside a band, a module
  stands at its column, left to right; modules sharing a column stack; the watchers stand beside
  the product in a dashed frame. Narrow (760 px or less): each band is a grid two abreast (the
  stores three), in column order, the watchers in a band of their own. Stores wrap in a grid under
  the modules, in the same left-to-right order as in the world. Every position is computed from
  the model.

## 6. Glow and depth

- Bloom is the only post-processing: intensity at most 0.7, threshold at least 0.55, so only
  emissive edges, dots and the selection glow.
- Text is never drawn in the 3D scene, so bloom never blurs it.
- Panels have one flat border and a soft shadow; no gradients on text.

## 7. Motion

- Camera flights: 700 ms, ease in and out, stop as soon as the user drags or presses a preset.
- The code galaxy has no motion of its own; only a change of view flies the camera.
- Autoplay: one step every 6 s (trace, tour) or 2.4 s (clock) at 1×, divided by the speed. It
  never starts by itself (the guided tour opens at its first stop and waits), stops at the last
  step, and is stopped by Back, Next, the slider, Pause or **Pause motion**.
- Dots along flows: steady speed, never faster than one flow length in four seconds.
- Anything that moves can be stopped: the **Pause motion** button (key `P`), and with the system's
  "reduce motion" setting the dots stop and the camera jumps instead of flying.
- Hover and focus changes are instant or at most 120 ms, on `opacity`, `background-color` and
  `border-color` only; never `transition: all`.
- A panel, a player or a dialog appears with a 160 ms fade (`opacity` only). The flat map's cards
  and arrows change emphasis in 120 ms (`opacity` only). With “reduce motion” set, there is no
  fade and no transition, and nothing on the flat map ever moves.

## 8. Contrast and access

- Text is at least 4.5:1 on its surface (`ink`, `ink2`, `muted`, `link`, `yes` pass on `bg`,
  `panel`, `raised` and `node`). Text is never set in a module colour or on a module-colour fill.
- Meaningful lines and borders are at least 3:1 (`edge`, `focus`, module colours).
- Keyboard focus is a 2 px `focus` outline with 2 px offset (`:focus-visible`).
- Each step's words are announced politely. The clock ring has its text equivalent in the job
  panel's list; the slider's value is read as time, day and job.
- Every action in the 3D world also exists as a button or key: modules from the legend, views from
  the top bar, turning and zooming with the arrow keys and `+`/`−`, moving with Shift and the
  arrows, once the view has the focus (it shows the focus ring inside its edge), flows listed in
  the panel.
- In the code galaxy every file is reached without pointing at a dot: a module in the legend opens
  its code panel, which lists its files; search finds a file by its name. The panels are the
  galaxy's text equivalent, with or without a 3D view.

## 9. Do and don't

- Do let the model decide what is drawn; do keep one meaning per axis.
- Don't hand-place a block, add a decorative animation, or put a paragraph in 3D.
- Don't use colour alone, a light surface, or a downloaded font, image or script.

## 10. Phones and small screens

- 900 px or less: the panel stacks under the view.
- 760 px or less (a phone): the flat map replaces the 3D view, so nothing heavy is drawn. The
  page scrolls from top to bottom: the top bar, the modules (one row that scrolls sideways), the
  player of a mode, the map, the panel. The key hints in buttons are hidden, controls are at least
  36 px high, and opening something moves to its panel (a jump when motion is reduced); starting a
  mode moves to its player. Closing a panel moves back to what opened it.
- On a narrow map the stores stand three abreast, and flow arrows show only for a chosen or lit
  module: at rest they would only pass behind the cards.
- Dialogs take the width of the screen; tables and flowcharts scroll inside their own box.
- Zoom is never disabled.

## 11. The Atlas (version 2): a living atlas

The look of `atlas.html` ([ATLAS-SPEC.md](ATLAS-SPEC.md); the owner's choice of 29 Nov 2026).
Sections 1 to 10 do not apply to it. A test holds this section's colour table and the page's CSS
(`tools/architecture_map/atlas/src/styles.css`) together and checks the contrast floors below.

### 11.1 Theme and atmosphere

A well-made reference book: warm paper, ink lines, serif headings, wide margins, flat grounds.
**Wood** is structure, **gold** is where you are and what is lit, and a **colour family** says
which group a module belongs to. Light first; dark is an option the reader chooses. 2D only
(SVG and HTML). No gradients, textures, glow or photographs.

### 11.2 Colour tokens

| CSS variable and its role | Light | Dark |
|---|---|---|
| `--paper` the page | `#f6f1e6` | `#17140f` |
| `--sheet` cards, labels, panels | `#fdfaf3` | `#201c15` |
| `--sunk` the logic tree's ground, notes | `#efe8da` | `#110f0b` |
| `--ink` main text | `#231f18` | `#f2ecdf` |
| `--ink2` secondary text | `#4f473a` | `#cfc5b1` |
| `--muted` stamps, labels, sources | `#665d4e` | `#a99e89` |
| `--rule` dividers, decorative only | `#d9cfba` | `#3a3427` |
| `--line` borders and the tree's guides | `#7d725f` | `#8f8470` |
| `--bark` the wood | `#8a6f4d` | `#a98a62` |
| `--link` links | `#1d5a8a` | `#8fc4ee` |
| `--focus` the keyboard focus ring | `#a8420a` | `#ffb454` |
| `--cond` a decision in a logic tree | `#6f3585` | `#d9a8ee` |
| `--outcome` an outcome in a logic tree | `#1c6841` | `#86d3a6` |
| `--stop` a line that ends the path | `#93301f` | `#f0998a` |
| `--lit` the fill of what is lit or chosen | `#ffe7a8` | `#4a3a0e` |
| `--litline` its ring, flows and sap | `#8a6100` | `#e7b84b` |
| `--g-platform` M1, M12 | `#566274` | `#9aa8bd` |
| `--g-data` M2 | `#7a5a2b` | `#d1a96a` |
| `--g-trunk` M3, M4 | `#2f6b4f` | `#7cc6a1` |
| `--g-money` M5 to M8 | `#9a4a1f` | `#e69a6b` |
| `--g-people` M9 to M11 | `#3d5a99` | `#92aef0` |

- **Floors, in both themes:** `ink`, `ink2`, `muted`, `link`, `cond`, `outcome` and `stop` are at
  least 4.5:1 on `paper`, `sheet` and `sunk`; `ink` and `ink2` are at least 4.5:1 on `lit`.
  `line`, `bark`, `focus`, `litline` and the five families are at least 3:1 on `paper` and `sheet`.
  Text is never set in a family colour.
- **Colour never carries identity or meaning alone:** a module shows its ID and name; a logic
  node shows the word (Then, If, Stops here, Outcome); "lit" adds a ring and, for parts, their
  numbers.

### 11.3 Type

- **Headings:** a serif the reader's system has (`ui-serif, "Iowan Old Style", "Palatino
  Linotype", Palatino, Georgia, …`). **Text:** the system sans. **Code and logic trees:** the
  system monospace. No web font: the page works offline.
- **One scale** (px): 12 tier labels and the thumbnail's caption · 13 stamps, eyebrows and IDs ·
  14 logic tree, tables, small buttons · 16 body · 18 lead line · 19 third heading, leaf names, the
  name of the page ·
  22 section heading · 28 chapter title · 34 the home title.
- Line height 1.55 for text, 1.2 for headings, 1.5 in logic trees. Prose is at most 68 characters
  wide. Numbers in tables use tabular figures. Sentence case. Code names carry `translate="no"`.

### 11.4 The tree's drawing rules

The layout rule is [ATLAS-SPEC.md section 3](ATLAS-SPEC.md#3-the-tree-layout-rule). The look:

- **Order:** fruit on top, then the tiers, the ground line, the roots. Each tier has a small
  label in words ("Where money moves").
- **Wood:** one trunk, tapered from 26 px at the ground to 6 px at the canopy; boughs to the
  inner side of each label, thicker lower down (9, 9, 6, 5 px); roots 13 px to the data branch and
  4 px to its tips; the fruit's vine 2.5 px. A compact tree uses 0.6 times these widths. Solid
  `bark`, round ends, no outline.
- **Labels** are HTML, never SVG text, so any font wraps: `sheet` with a 1 px `line` border, a
  6 px bar in the family colour, the ID in the code face and the short name in the serif, then one
  small leaf for each sub-module. At least 58 px high (38 px in a compact tree).
- **Lit:** `lit` fill and a 2 px `litline` ring. While something is lit, the rest is at 34%
  opacity: faded, never hidden, so the reader keeps their place.
- **Sap on the home tree:** a soft 7 px `litline` dot (75% opaque) along every flow between two
  drawn labels, with no line.
- **Flows:** a dashed 2.5 px `litline` curve with an arrowhead, drawn only for the open branch or
  the lit stop, and the one of four curves that runs behind the fewest other labels. A 9 px dot of
  sap runs along it. In an unfolded branch's list each flow is a straight dashed `litline` line
  with an arrowhead, so its direction is said without motion; sap runs along it.
- **Overlay on the home tree:** "Where money is decided" lights the whole tree, fruit and roots
  too; "The day", "Follow a stock" and the Stories use the compact tree.
- **Thumbnail:** the tree as dots on a stem, the current branch a bigger `lit` dot with its ID; it
  is an image with a text name ("Where you are in the tree: M4 Learning").

### 11.5 Components

| Component | Look | States |
|---|---|---|
| Top bar | `paper`, a `rule` under it, the page's name in the serif, the ways in (Tree, Book, Stories, Ask), Search, theme and motion | the current way in has a 3 px `litline` underline and `aria-current` |
| Button | `sheet`, 1 px `line`, 8 px radius, 44 px high | hover `sunk`; active `lit`; pressed `lit` with a `litline` border and `aria-pressed` |
| Voice switch | two joined buttons, Manager and Developer, 40 px | the chosen one is filled `lit`, `aria-pressed` |
| Leaf card | `sheet`, 6 px family bar, 14 px radius: ID, name, one line | hover `sunk`; a leaf on a twig of the branch's stem |
| Outline | module list; the current module opens | current chapter `lit`, `aria-current="page"`; folded under "Outline" on a narrow screen |
| Logic tree row | monospace on `sunk`; CSS guides (dashed to a decision's branch); a 28 × 34 px fold button; the mark's word in a ring of its colour | folded or open (`aria-expanded`), a folded line saying how much it holds; the word marks the node, the colour repeats it |
| Code mark and hint | a **‹/› code** button in `link` on the line; the hint is a `sheet` box with a `line` border holding `file::function` links | pointing at the line shows it over the tree, letting the pointer through; the button's hover or focus makes it followable; a click opens it in the tree (`aria-expanded`); `Esc` puts it away |
| Flowchart | SVG on `sunk`: boxes `sheet`; a decision is a `cond` hexagon, a start an `ink` pill, an outcome an `outcome` pill, details a dashed list; `line` arrows, thicker for what follows | a box that names code takes a `focus` ring and shows its names under the chart; Smaller, Larger, Fit, 100% |
| Empty slot | `sunk`, 1 px dashed `line`, 10 px radius: "Not written yet." and what will be there | |
| Callout | 4 px `litline` bar on `sheet` | |
| Clock ring | a 24-hour ring, ticks each hour, 00 06 12 18, a `lit` marker and hand at the job's time; the time in words, on the side the hand is not. One ring for each time of a job; beside them the job's name, when and what it does | |
| Store card | `sheet`, 12 px radius: how the part uses it (in words), the store's name, what it holds, its path (developer), then the other parts that use it as 28 px pills | long contents fold under their first clause |
| Settings table | `rule` between rows, tabular figures; long keys and values break anywhere | scrolls in its own box only if it must |
| Search dialog | a modal `paper` box with a labelled field and real links, each with its kind, name and detail; the first has a `litline` border: it is what Enter opens | `Esc`, Close or a click outside closes it |
| Page focus | the page takes focus after a move, shown by a 3 px `focus` bar at its top, not a ring round it | |
| Question chip | `sunk`, 18 px radius, 44 px | pressed: `lit` |
| Answer | numbered passages, each with its source in the code face; a note in a callout; when it was checked | "not covered" says so and offers the next step |
| Story stop | `sheet`, 14 px radius: "Stop n · when", the words in the serif (a money stop shows its rule as a logic tree row), what it touches as chips, its flows in words | the current stop has the `litline` ring and `aria-current="step"` |
| Compact tree | the branches alone, one row a tier at every width (the tier labels are for a screen reader), 12 px names; a lit branch lists its lit parts' numbers | a part's leaf is gold and larger when lit |
| Overlay bar | four chips over the home tree, real links | the one shown is filled `lit`, `aria-current="true"` |
| Sun | a range input of 48 half hours on a 4 px `line` track, a 32 px `lit` thumb with a `litline` rim, a small `litline` dot over each half hour with a start, 00:00 06:00 12:00 18:00 below | the time in words beside its label |
| Seed | a 14 px ring: `lit` inside, 3 px `litline`, 2 px `sheet` around; the leaf rows make room, so it covers no word | moves 0.6 s when the reader changes the stop |
| Glossary word | the text's own face with a dotted `litline` underline, at least 24 px each way; one tooltip, `sheet` with a `line` border | hover `sunk`, active `lit`; the tooltip stays while pointed at or focused |

Targets are at least 24 px everywhere (UI-CHECKLIST P1); the main controls are 44 px.

### 11.6 Layout

- Wide: the outline (230 px), the reading column (at most 72 characters), the thumbnail (170 px).
- 900 px or less: one column; the thumbnail stands top right at 108 px; the outline is folded.
- 700 px or less: the ways in take their own row; three-abreast tiers share the width, two stay
  side by side and four go two by two.
- A Story's tree stays at the top (on a wide screen, at the left), just under the top bar, with
  the stops scrolling beside or under it. Left and right content edges are equal on every part.

### 11.7 Motion

- **Motion means data:** only the dots of sap move, along flows, one pass in 4 s: soft and
  unlined on the home tree, on drawn lines in the open branch or the lit stop.
- No entrance animation, no hover lift or zoom, no parallax, no scroll-jacking. Hover changes
  colour only, in at most 120 ms. Scrolling a Story only picks which stop is lit. The one other
  movement is the seed of "Follow a stock", which the reader moves: once, 0.6 s, and not at all
  with "reduce motion".
- Anything moving longer than five seconds has a visible **Pause** (UI-CHECKLIST M2). With
  "reduce motion" set, there are no dots and no transitions, jumps replace smooth scrolling.
  Pause shows only on a view where something moves, and so never with reduced motion. A toggle
  keeps its name ("Pause", "Dark"); `aria-pressed` and the lit fill carry its state.

### 11.8 Borrowed from the tool radar

Read on 30 Nov 2026: `Leonxlnx/taste-skill` (MIT), its `design-taste-frontend` skill's main
file. Nothing was installed. It is written for marketing pages, so only some rules came over.

- **Borrowed:** equal left and right content edges; one heading scale with faces that are really
  there; text contrast checked; flat grounds and no effects; nothing moves on scroll, nothing
  stays hidden under reduced motion, a pause for anything that moves past five seconds; 44 px
  targets for the main controls.
- **Not borrowed:** one section a screen, hero moments, hover micro-animations, dealt web-font
  pairings (this page has no web font).
- **Before any later install:** its skill file registers a hook that runs a shell script while the
  skill is active; read it first (CLAUDE.md and the radar's rules: no install without the owner's
  word).
- Vercel's `web-design-guidelines` checks are already pinned in
  [UI-CHECKLIST.md](UI-CHECKLIST.md).
