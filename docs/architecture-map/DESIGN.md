# The Atlas: design rules

The one look of `atlas.html` ([ATLAS-SPEC.md](ATLAS-SPEC.md)): a light "living atlas" with dark as
an option. A story that adds a visual element adds it here first. Sections 1 to 10 were the 3D
map's and went with it (ATLAS-9, 29 Dec 2026); section 11 keeps its number because the code, the
tests and the spec cite it.

## 11. The Atlas (version 2): a living atlas

The look of `atlas.html` ([ATLAS-SPEC.md](ATLAS-SPEC.md); the owner's choice of 29 Nov 2026).
A test holds this section's colour table and the page's CSS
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
