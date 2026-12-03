# The StockAgent Atlas: design spec

What ATLAS-2 to ATLAS-9 build. The design was chosen by the owner on 29 Nov 2026 (all four
recommendations of [ATLAS-BRAINSTORM.md](ATLAS-BRAINSTORM.md) section 11). The look is in
[DESIGN.md](DESIGN.md) section 11; the interface checks are [UI-CHECKLIST.md](UI-CHECKLIST.md).
ATLAS-2 built the page ([atlas.html](atlas.html): the Tree, the Book's generated sections and
search) and ATLAS-3 added the live logic trees, the whole chapter template and the guard of the
written parts; how to open and rebuild it is in the [README](README.md#the-atlas). ATLAS-1's
throwaway mockup, which drew one slice of this spec, went when the page landed.

Developer documentation: nothing here ships in the app, and the app reads none of it.

## 1. Rules for every part

- **One page**, `docs/architecture-map/atlas.html`: self-contained, opens by double click, works
  offline, sends nothing. No web font, script, style, image or data outside the file.
- **The model is the truth.** Everything that can be read from `model.json` is read from it; the
  generator and `check.py` stay as they are. The written content (section 5) is the only new
  source, and it is checked against the model.
- **No production data** in the page. Production values only where the model's `production`
  list states them (from KT section 1). A worked example uses a made-up or labelled case.
- **2D only** (SVG and HTML). Mouse, touch and keyboard. "Reduce motion" is respected.
- **Text fits** in a wider font than the author's (CI's, FIX-035 and B-66): flex and grid lay out
  the labels, and the wood and the lines are drawn from where the labels ended up.

## 2. Parts and addresses

```
atlas.html
├── Tree (home) ................ #/tree
│   ├── a branch unfolded ...... #/tree/M4
│   └── an overlay ............. #/tree?overlay=money | day&t=16:30 | follow&n=3      (ATLAS-8)
├── Book ....................... #/book/M4  (module)  ·  #/book/M4.1  (sub-module)
│   ├── a section .............. #/book/M4.1/why | how | example | when | io | settings | code | check | ask
│   └── files of no module ..... #/book/shared
├── Stories .................... #/story  ·  #/story/<id>/<stop>   (one-stocks-life · day-on-the-clock · money)
├── Ask ........................ #/ask/<scope>  ·  #/ask/<scope>/<question id>  ·  ...?q=<typed>
└── Search (Ctrl-K) ............ a dialog over any part; it ends on one of the addresses above
```

- **Voice:** the manager voice holds until the reader chooses otherwise with the
  Manager/Developer switch, and that choice is kept for them (browser storage, wrapped in
  try/catch). `?v=dev` after an address shows it in the developer voice without keeping it. Pages
  followed from there stay in that voice and each carries `?v=dev`, so an address says what it
  shows, and Back and Forward restore it.
- **Theme:** light first. The button flips it and keeps the choice the same way.
- **Back and Forward** move through the addresses. The page title names what is open
  (`M4.1 Monthly forecast · StockAgent Atlas`).
- **No dead ends:** an unknown address shows the Tree and says the address was not found; a
  chapter with no written content shows its generated sections and a labelled empty slot for each
  written one ("Not written yet. This is where …"). A stop past a Story's end shows the last stop
  and corrects the address; so does an overlay's stop or time the page cannot read (a time is taken
  to its half hour). An unknown Story or overlay is an unknown address.
  A scope of `ask` is `all`, a module or a sub-module; another one is an unknown address, and an
  unknown question id opens the scope's guide and says so. A module has no logic tree: its `how`
  address opens the chapter and says to open a part.
- A deep link from the 3D map (`#m=M5.2`) opens `#/book/M5.2` once the map is retired (ATLAS-9).

## 3. The tree layout rule

The model gives each module a `plane` and a `column`, which suit the 3D world but not a tree. The
Atlas needs one more fact per module, its **tier**, so ATLAS-2 adds the curated file
`tools/architecture_map/model/curated/atlas.yaml`:

```yaml
tiers:              # top of the tree first
  - {id: canopy,   label: What people meet,      modules: [M9, M10, M11]}
  - {id: branches, label: Where money moves,     modules: [M5, M6, M7, M8]}
  - {id: trunk,    label: "Research & learning", modules: [M3, M4]}
  - {id: base,     label: The platform,          modules: [M1, M12]}
  - {id: roots,    label: Data,                  modules: [M2]}
fruit: [M9.1, M9.2, M9.3]   # what people receive; each is a sub-module id
```

The build **fails** unless the five tiers are there in this order, every module in the model is
in exactly one of them, the roots hold one module, and every fruit is a sub-module of one module
(the vine grows from it). A new module therefore cannot be drawn nowhere.

- Heights: fruit, canopy, branches, trunk, base, **ground line**, roots. Within a tier, modules
  stand in id order, left to right. No hand-placed coordinate exists.
- The **roots** are the data module, with its sub-modules as the root tips. Data rises through
  the ground line.
- A branch label shows the module's ID, short name and **one small leaf mark for each
  sub-module** (so the tree itself shows 52 leaves).
- The **wood** is drawn after layout, from the labels' real boxes: a tapering trunk from the
  ground to the canopy; a bough from the trunk to the inner side of each label that is not on
  it, thicker lower down; roots to the root tips; one vine from M9 to the fruit. It is redrawn
  when the window or the font changes.
- **Sap on the home tree** (the brainstorm's section 5): a soft dot travels along every flow of
  `model.flows` whose two ends are drawn, **with no lines**, so the tree stays calm.
- **Flow lines** (dashed curves with an arrowhead) are drawn only for the open branch or the lit
  stop. Of four candidate curves, the one running behind the fewest other labels is drawn.
- **Unfolding** a branch (`#/tree/<module>`): the page shows that branch alone, as one stem with
  a leaf card for each sub-module (ID, name, one-line summary), the thumbnail showing where it is,
  and the module's flows as a list. The rest of the tree is left to the thumbnail, faded.
- **Narrow screens** (700 px or less): three-abreast tiers share the width, two-abreast tiers
  stay side by side, four-abreast tiers go two by two (down to 320 px), and the Story's compact
  tree keeps one row a tier.

## 4. The chapter template

Every module and sub-module has a chapter. The sections, in order, with where each comes from:

| # | Section | Source | Shown to |
|---|---|---|---|
| 0 | Breadcrumb, ID and name, one-line summary, voice switch, tree thumbnail | model | both |
| 1 | Why it exists | written (section 5) | both |
| 2 | How it decides: the live logic tree | model `logic` | both |
| 3 | Worked example | written (section 5) | both |
| 4 | When it runs: a 24-hour ring for each job time, and the other triggers | model `jobs`; extra triggers written | both |
| 5 | What it reads and writes: one card a store, linking to the other parts that use it | model `stores` | paths: developer |
| 6 | Settings: key, repository default, production value or "none stated in KT section 1" | model `switches`, `production` | both |
| 7 | Code: `file::function` list and the sub-module's files | model `code`, `python_files` | developer |
| 8 | Check yourself: three questions, answers hidden, each with its source | written | both |
| 9 | Ask about this part | written questions and tier 0 | both |

The **outline** (left on a wide screen, folded under "Outline" on a narrow one) lists every module
and opens the current one, with the current chapter marked (`aria-current`). The **thumbnail**
stands top right.

As built (ATLAS-2), section 4 also lists the jobs of other parts whose run the model says can
reach the chapter (`jobs.lights`), since most parts have no job of their own.

**A module chapter** (`#/book/M4`) has sections 0, 1, 3, 4, 5, 6 (the union of its parts'), 8, 9,
and a list of its leaves. ATLAS-4 to ATLAS-6 write the four written parts "for each module and
sub-module", so a module has its own why, example, check questions and asked questions. It has no
logic tree, and no code section except where it holds files outside its parts (a few package
files and schemas): those it lists to developers, so that search can end on them.

### The live logic tree (ATLAS-3)

- Drawn from the model's nested nodes. **This amends ATLAS-3's card and the brainstorm's "same
  characters and indentation":** the tree keeps the owner's indentation and branching, but the
  **connectors are drawn with CSS**, because typed `├──` characters lose their guides when a line
  wraps on a narrow screen. "Copy as text" gives the exact TREES.md form (`├──`, `└──`, `│`).
- Each node with children has a fold button (`aria-expanded`); "Fold all" and "Unfold all".
- Node marks, from `kind`, `ends` and `then`: **Then** (follows the line above), **If** (a
  decision), **Stops here** (a decision that ends the path), **Outcome**. The word is the cue; the
  colour only repeats it.
- A toggle draws the same nodes as a flowchart (the 3D viewer's `buildFlow` and ELK layout are
  reused). A node that names code shows `file::function` on focus as well as on hover.

**As built (ATLAS-3):**

- A fold button is 28 × 34 px; a folded line says how many lines are folded under it. The tree
  opens unfolded. Marks are words in a ring of the same colour, before the line's words; a
  dashed guide leads to a branch of a decision.
- **Keys**, on a fold button or code mark: ↑ ↓ move by line, Home and End go to the ends, ← folds
  or goes to the line above, → opens or goes on. Tab works as everywhere, and a key with a
  modifier is the browser's.
- **Which code a line names:** a `file::function` of its own part, whole word by whole word; of
  another part only a name that cannot be an ordinary word (it has an underscore or a capital
  inside). A line that names code ends in a **‹/› code** button. Pointing at the line shows the
  hint over the tree **without catching the pointer** (a click meant for the line below reaches
  it); pointing at the button, or the keyboard's focus on it, lets its links be followed; a
  click or a tap opens the hint within the tree, moving the lines below down (`aria-expanded`),
  and again closes it. Escape puts a hint away wherever the focus is. A flowchart box that names
  code takes the focus and shows its names under the chart.
- **Copy as text** where the browser refuses the clipboard: the text, selected, in a box.
- **The flowchart:** `buildFlow` is imported from the viewer (`viewer/src/lib/flow.js`, part of
  the page's source fingerprint); ELK (`elkjs`, the viewer's pinned version) lays it out in the
  Atlas's own `ui/flowchart.js`. Text is measured by the same SVG text and styles that draw it,
  with `text-rendering: geometricPrecision`, so a wide font keeps its words inside the boxes at
  every zoom. It is drawn when first asked for, fits the width down to 75% (then scrolls, opening
  on its first box) and has Smaller, Larger, Fit and 100%.
- The page is about 1.75 MB, most of it ELK.

## 5. The written content

Only three parts and the asked questions are written by hand (the rest is generated). They live
in **`tools/architecture_map/model/curated/atlas/<module>.yaml`**, one file a module (ATLAS-3
makes the folder and the loader; the existing loader ignores it until then). ATLAS-1's mockup held
M4.1's in this shape, checked against the code on 30 Nov 2026; read it with
`git show 18aea41:docs/architecture-map/atlas-mockup/content.json`.

```yaml
chapters:                   # keys are sub-module ids, and the module's own id
  M4.1:
    why:                    # 2 or 3 plain sentences: what would go wrong without it
      - The daily review can only grade a forecast that was written down before the day ...
    example:
      title: XYZ on the 1st of December
      note: Made-up stock and inputs; the rows come from running the code's own path builder.
      steps:                # in the order of the logic tree
        - {step: Weights, text: ...}
      table: {head: [...], rows: [[...]]}       # optional
      after: [...]                              # optional: what follows from the numbers
    check:                  # exactly three
      - {q: ..., a: ..., source: "close_verifier.py::_compare"}
asked:                      # five to ten a sub-module (a module may have its own)
  - id: price-feed
    at: M4.1
    q: What happens if the price feed is down on the 1st?
    passages:               # the answer, one claim each, each with its source
      - {text: ..., source: "close_verifier.py::_compare · rl.close_verify_tolerance_pct"}
    note: ...               # optional: what comes before, or what the answer does not cover
checked: {by: ..., date: 2026-12-01, revision: 4403c52}
```

- **Two voices.** Where a manager and a developer need different words (ATLAS-4 to ATLAS-6 ask for
  both "where they differ"), any text value may instead be `{manager: ..., developer: ...}`. A plain
  value serves both.

- **A source** is one or more of: `file.py::function` (the function must exist in a file the
  model lists), a setting key in `model.switches`, a job id, or `KT section N`, written with
  ` · ` between them. ATLAS-3's guard fails the build when a written part names a file, function,
  setting or job the model lacks.
- **What the guard checks** (`atlas/src/lib/written.js`; the logic tests run it again on the
  built page against today's model and code, so a rename shows up):
  - **Sources.** A file may be named by its end (`close_verifier.py`) when only one file of the
    model ends so; a function by its name or `Class.method`. The finder reads Python as the map's
    own check does (not from strings, comments or inside a function), and also takes a method by
    its bare name. A source may say a setting's value (`rl.close_verify_tolerance_pct = 1.0`): it
    must be the repository default or the value KT section 1 states. A KT section must be one of
    the technical design's.
  - **A name in backticks** must be a Python file of the model, `file::function`, a function or
    class of one, a setting key or group, a job id, a store's path, another file the model lists,
    a path from the top of the repository that exists, or a name in `NOT_OUR_CLASSES`. So write a
    value or a made-up name without backticks.
  - **Plain words** are checked only where they look like code: `name.py` and
    `file.py::name` (also after `./`); a dotted word that begins as a setting key does and has an
    underscore or three parts (`logging.warning` passes); a call, `name()` or
    `name_with_underscores(…)`; a name written as a class is (`InsufficientDataError`; products'
    names and Python's own errors are listed in `NOT_OUR_CLASSES`); and `job some_name`.
    **Any other plain word is not checked**: put a code name in backticks when it must not go
    stale (a `snake_case` word may be a value, such as front_loaded).
  - A chapter file is `<module>.yaml`; its keys are that module and its parts; `why` is one to
    three lines, `check` exactly three, `checked` (with a quoted `revision`) is required, asked
    ids are unique. `golden.yaml` is ATLAS-7's. The page holds `{chapters, asked}`, each entry
    with its file's `checked` line.
- **Style** (owner, 29 Nov 2026): plain, well-formatted sentences; a tree only where the point is
  structure or branching. Production values only from KT section 1.
- **A made-up example says so.** One built from running the code states which functions made it,
  and runs **every** step of the logic tree that changes a shown number (ATLAS-1's first draft
  left out the seasonal calendar and showed a wrong confidence). Its checker runs it again.
- **Checked:** the writer's checker (an Opus subagent, ATLAS-4 to ATLAS-6) marks each answer
  "checked" against the code; a wrong one is fixed before the commit.

## 6. Ask the Atlas (ATLAS-7)

### Tier 0: offline, in the page

- **Passages, cut at build time:** each written paragraph, example step and asked-question
  passage; each logic node with its parent chain; each setting with its default and production
  value; each job; each store; and the KT sections a written source cites. Each carries
  `{scope, kind, text, source, link}`.
- **Ranking:** keyword scoring (BM25 over lower-cased, lightly stemmed words) with a small curated
  synonym list in `curated/atlas.yaml` (`synonyms: [[stop, invalidation], [buy, add, deploy]]`).
  The current scope's passages rank first, then the whole Atlas.
- **Asked questions first:** a typed question that is an asked question (the same words after
  normalising: case, punctuation and spaces) returns that checked answer whole. A merely similar
  one gets **"Did you mean …?"** with the asked question to tap, never its answer unasked: "is the
  price feed *wrong*" is not "is it *down*".
- **Otherwise** the best three passages are shown, each with its source link, labelled "from
  passages, not a written answer".
- **Honest when unsure:** below the threshold the guide says no passage covers it and offers
  tier 2. It never composes a sentence that is in no passage.
- **Limits:** the index is built into the page; its size is stated in the receipt. No network.

### Tier 2: "Ask Claude Code"

A button copies a context packet; nothing leaves the page until the developer pastes it:

```
Answer from this repository and cite file:line.
Question: <the question>
Part: M4.1 Monthly forecast (M4 Learning loop)
Files: <the sub-module's python_files>
Functions: <code>   Settings: <config>   Jobs: <ids>
Passages the Atlas found (may be incomplete or stale): <top 3 with sources>
```

If the browser refuses the clipboard, the packet is shown in a selectable box.

### Tier 1

A live model inside the app is **out of scope** (it spends, and waits for the owner's word). The
only hook is the guide's answer function taking the passages as its input.

### As built (ATLAS-7)

- **Where it is:** the **Ask** link in the header asks about the page the reader is on (else the
  whole Atlas); each chapter's section 7 has its own box. A part shows its asked questions as
  chips, a module shows them by chapter, the whole Atlas offers the branches. A typed question is
  in the address (`?q=`, at most 300 characters), so Back, Forward and a copied link keep it.
- **Passages** (`lib/passages.js`) are cut in the page, when first asked, from the model and the
  written parts it already holds (a second copy at build time would add about 400 KB); each
  chapter's summary and "check yourself" questions are passages too. An asked answer's claim is
  indexed with its question. Only the technical design is cut by the build (`lib/kt.js`, into
  `<script id="kt">`): the numbered sections a written source cites, as paragraphs, list items
  and table rows. As built: 2,835 passages (2,525 indexed words), 228 KB of it design text; the
  page grew from 2.1 MB to 2.35 MB.
- **No production data from the design**, which tells much of its history in what production
  showed. Left out: section 1's "Production state" parts; every example (a heading, or from where
  it begins inside a block); and any block with a calendar date, a money figure, the word
  "production" or "measured", the owner's book, a told incident or an email address. The items and
  rows under a left-out paragraph go with it, and a dated heading names no passage. It errs
  towards leaving out (about a third of the cited blocks go) and is no proof: whoever adds such
  a fact to a cited section in other words reads the rebuilt page's passages.
- **A cited design section changes → rebuild the Atlas.** The logic tests compare the page's
  design passages with `docs/TECHNICAL_DESIGN.md` as it is today.
- **Ranking** (`lib/ask.js`, the constants at its top): BM25 over a passage's words, its
  surroundings (chapter, the lines above, source) counting 0.35, plus half its whole chapter's
  score; times the idf-weighted share of the question's words the passage holds (at least 0.33,
  and passage and chapter together at least two of the words, or all when there are fewer), a
  weight by kind, and 1.8 for a setting, job or store when the question asks for one. A question
  more than half of whose weight is words found nowhere is not covered. The reader's own chapter
  goes first among passages scoring at least 40% of the best, and the best of all is always among
  the three. The same words are shown once, and at most one claim of a written answer.
- **Synonyms** are only words that mean the same here: this section's example list
  `[buy, add, deploy]` was not taken (`add` is a top-up, and a deploy is of cash or of the app).
- **Did you mean …?** up to three asked questions whose weighted words overlap by 0.45 or more,
  shown above the passages. "The same words" counts every letter, digit and sign that changes a
  meaning (`+5%` is not `-5%`).
- **The packet** (`lib/packet.js`) adds "Other files and folders" for a part's non-Python paths.
  Asked of the whole Atlas it names what the found passages' sources name; from an asked
  question it is of that question's own part, with the developer's words and up to three claims.
- **How well it finds (3 Dec 2026): below the card's bar.** Of the 40 golden questions the
  expected source is in the top three for **30** (the card asks 34), and for **19 of 30** of the
  checker's own questions (19 and 30 are the floors the tests hold). The first version showed 34
  of 40, on questions its ranking and synonyms had been tuned against, and found 16 of the 30
  before it had seen them. Fixing what the check found (design text that told production facts,
  three too generous expected sources, synonyms that blurred the product's own words, a stemmer
  fault) cost the difference, and no setting of the ranking gave it back.
- **Limits:** keyword ranking finds words, not meaning. It misses a question put in words the
  page does not use, and a passage it shows can be beside the point: that is what the label
  "from passages" and tier 2 are for.

### Tests (ATLAS-7)

- A golden set of 40 questions (10 per module group plus 10 across modules) in
  `curated/atlas/golden.yaml`: the expected source must be in the top three passages for at least
  34 (not reached: see "As built"). It runs offline in the Node test suite. Beside it, near misses of asked questions (one word
  changed): none may return the asked answer as its own.
- A browser test: no request leaves the page; an out-of-scope question gets the "not covered"
  reply; the packet holds the files and settings the model lists for that part.

## 7. Stories and overlays (ATLAS-8)

- **Three Stories**, each a list of stops beside a tree that stays on screen and lights each
  stop's parts: `one-stocks-life` from `model.traces`; `day-on-the-clock` from `model.jobs` in
  time order; `money` from a curated list of decision-path rules, each naming a logic node.
- A stop lights its modules (sub-module ids shown on the branch), draws its flows, and lists what
  it touches in words (stores, jobs and people have no branch of their own).
- Scrolling picks the stop; **Back** and **Next** do the same from the keyboard; the stop is in
  the address. Nothing moves by itself, and scrolling is never taken over.
- **Overlays**, one at a time, on the home tree: "Where money is decided" (decision-path leaves
  ringed and labelled), "The day" (a time slider; leaves whose jobs run then light up) and
  "Follow a stock" (the trace, stop by stop). A **glossary** (`curated/atlas.yaml`: conviction,
  envelope, shelf, regime, band, invalidation) shows a definition on focus as well as hover.

### As built (ATLAS-8)

- **A Story** is a list of stops beside the compact tree on a wide screen and under it on a narrow
  one; the tree and **Back** / **Next** stay under the top bar where they fit (beside the stops,
  within the screen's height; above them, within three quarters of it), else they scroll away. A
  low, wide screen draws the tree lower. The stop reached by scrolling is the last whose top has
  come up to that line, and the last of all at the foot of the page. Back and Next jump without
  gliding and keep the focus. The stop goes into the address once it has settled, without history.
- **A day on the clock** has a stop for every time of every job: the daily ones in clock order (a
  job with three times is there three times), then the weekly ones through the week, then the
  monthly and yearly ones.
- **Where money is decided** is `money` in `curated/atlas.yaml`: 70 rules of 25 parts in six
  groups (buys; add, trim and sell; sizes; the books; forecasts and grades; whose account data),
  "decision-path" as AGENTS.md means it. A rule names one line of a part's tree by how it begins
  and takes the lines under it, shown word for word. The build refuses the list unless every branch
  of a ruled part is a rule or `aside` with why, every other part says in `none` why it holds none,
  and each says how many lines it passes over (`under` an aside's line, the `lines` of a part in
  `none`), so a line new in any tree stops the build; only one new under a rule joins it unasked.
  **Limits:** which line is decision-path was judged by hand, and a line reworded in place (after a
  rule's or an aside's first words, or anywhere in a part in `none`) is not noticed.
- **Overlays:** four links on the home tree (Plain tree, Where money is decided, The day, Follow a
  stock). *Money* lights the whole tree and lists the parts with their rule counts. *The day* is a
  range input of 48 half hours (arrows, Home, End or drag), at 16:30 unless the address says
  (`t=HH:MM`); lit are the parts whose own jobs start in that half hour, whatever day, and the jobs
  are listed; **Earlier start** and **Later start** find the next half hour with one. *Follow a
  stock* steps through the trace; the seed stands on the leaf of the step's first part, on a
  branch's row of leaves when the step names the branch alone, and nowhere when it names only a
  store or a person.
- **Glossary:** six words, each with a source the build holds to the repository as it does the
  written parts. The first use in each section of a chapter or branch page, in each Story stop and
  on the follow card is a button: its definition shows on hover, focus or a tap, until the reader
  leaves it, presses Escape or presses elsewhere. Not in links, code, headings, logic trees,
  flowcharts or tables, and not in a phrase the entry lists under `not` ("veto shelf"). A word is
  marked by its letters: another sense nobody listed is marked too.
- **Found in passing:** a logic tree's line under a decision carried the class of the unfolded
  branch's view (`.branch`), which spaced those lines 16 px apart in every "How it decides". The
  view's rules now name `div.branch`.

### Tests (ATLAS-8)

- Node: each Story's stops against its source in the model (the trace's steps; every time of every
  job, in the clock's, the week's and the calendar's order; every rule against the model's own
  line), the money list's refusals, the addresses, the half hours and the glossary.
- Browser (offline): what each stop and overlay lights, against the model; Back, Next, scrolling,
  the browser's Back and the address; the keyboard, with nothing focused under the sticky tree at
  320, 390, 740 × 400 and 1280 px, in a wider font too; a tall screen and two low ones; motion with
  Pause, and none with "reduce motion"; the glossary on focus, hover and a tap that focuses
  nothing; every Story and overlay in the fit tests, in a wider font too.

## 8. Toolchain

**Reuse the viewer's build:** Vite with `vite-plugin-singlefile`, pinned versions, and install
scripts off (`.npmrc`), in a sibling package `tools/architecture_map/atlas/` whose
`npm run build` writes `docs/architecture-map/atlas.html`.

- **Same method as the 3D viewer:** the model and the written content go in as data; the page
  carries a source fingerprint (`source-hash.mjs`), and a test fails when the committed page was
  not built from the committed source or its model part differs from `model.json`.
- **No framework beyond need:** no three.js, no router, no state library. React is allowed only
  if ATLAS-2 shows it saves code; ATLAS-1's mockup showed that plain DOM code is enough.
  ATLAS-3 adds one runtime package, `elkjs`, for the flowcharts.
- **No new browser-test tool:** Playwright, already installed, from disk with the network off.
  Browser tests run through `scripts/ci/guarded_suite.py` and join CI's one-file-at-a-time steps.
- **The pure logic** (layout order, passage cutting, ranking) lives in modules Node can import
  without a browser, like the viewer's `lib/`.
- **As built (ATLAS-2):** plain DOM code, no React. The one new build package is `yaml` (pinned),
  so that the build can read the curated tiers; the model's Python generator stays as it was.
  The logic tests read the tiers from the built page, so they need none of the build packages.

## 9. Tests every Atlas card keeps

- Every module and sub-module in the model has a reachable chapter; a missing one or a broken
  address fails.
- The page asks the network for nothing, logs no error, and passes the checklist's keyboard, touch,
  reduce-motion and contrast items.
- Text fits at 320, 390 and 1280 px, in a wider font too.
- DESIGN.md section 11's colour tables match the page's CSS, and the colours meet its contrast
  floors.

## 10. What each card builds

| Card | Builds | Reads from this spec |
|---|---|---|
| ATLAS-2 | `atlas.html` and its build; `curated/atlas.yaml` (tiers, fruit); the Tree with unfolding; the Book's shell: outline, thumbnail, sections 0 and 4 to 7; deep links; voices, themes; Ctrl-K | 2, 3, 4, 8, 9 |
| ATLAS-3 | The live logic tree and flowchart toggle; the full chapter template with labelled empty slots; the `curated/atlas/` loader and the reference guard | 4, 5 |
| ATLAS-4 | The writing for M1 to M4 (19 sub-modules), after MOD-1 to MOD-4 | 5 |
| ATLAS-5 | The writing for M5 to M8 (15 sub-modules), after MOD-5 to MOD-8 | 5 |
| ATLAS-6 | The writing for M9 to M12 (18 sub-modules), after MOD-9 to MOD-12 | 5 |
| ATLAS-7 | Tier 0 and tier 2, the golden set | 6 |
| ATLAS-8 | The three Stories, the overlays, the glossary | 7 |
| ATLAS-9 | At the owner's word: removes the 3D viewer and its tests (first moving `viewer/src/lib/flow.js` into the Atlas, which draws its flowcharts with it), points the README, AGENTS.md rule and CI at `atlas.html` | 2 |

## 11. Found while building the mockup

Checking the mockup's words against the code turned up two faults in the product's code, neither
fixed here: [backlog](../planning/PI-2026-09/BACKLOG.md) **B-101** (the saved path shape does not
bend the forecast, though the miss analysis is told it does) and story
[**FIX-037**](../planning/PI-2026-09/stories/FIX-037.md) (a failed NSE close is remembered for the
day). Writing worked examples from the code, not from the documents, found both. The Opus check
then showed that the first draft of "Does learning change trades?" left out the dossier, among
other routes: an answer with "yes" or "no" in it needs **every** route traced. ATLAS-4 to ATLAS-6
should keep doing both.
