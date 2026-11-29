# The StockAgent Atlas: a design brainstorm

Status: **brainstorm, design only.** No code until the owner says "approved" after the reviews
below (owner, 29 Nov 2026: "lets put planning and design as priority and then code"). This file
proposes; the owner chooses. It replaces nothing yet: the 3D map (MAP-001 to MAP-006) stays as
it is until a new design is accepted.

## 1. What the owner said about the 3D map

- "Looks good at first impression but it looks more artificial": a diagram for its own sake.
- "Not something easy to understand for new developers."
- Wanted: **tree structure**, "lookable, mesmerizing, but ultimately easy to learn".
- Free to use **2D HTML**: "a rich website, like a big document explained in one website".
- Ideas: a multi-module tree, click branches, zoom into sub-modules, then a flowchart or an
  artistic way to explain them; a **mini chatbot with built-in retrieval (RAG)** over each
  sub-module and its sub-parts, for what words and diagrams struggle to carry.

## 2. What went wrong, in one tree

```
Why the 3D map feels artificial
├── space carries no meaning ......... depth, planes and tilt are decoration; the reader must
│                                      learn the scene before the system
├── everything at once ............... 12 modules, 28 stores, 23 flows drawn together; nothing
│                                      says "start here"
├── the logic hides in a side panel .. the best content (52 logic trees) sits in a narrow
│                                      drawer, behind two clicks, read as a cramped flowchart
├── no story ......................... it shows what exists, not why, nor what happens to a stock
└── camera work ...................... orbit, zoom and tilt are a skill a new developer lacks
```

What to keep: the **model** (`docs/architecture-map/model.json`, generated from the code plus the
curated trees, guarded by `check.py`), the two voices (manager, developer), the trace of one
stock, the day clock, search. The content is good; the presentation is the problem.

## 3. The goal, measurable

A new developer, on day one, with no help:

```
After 30 minutes in the Atlas, a new developer can
├── name the 12 modules and say what each one is for, in one line
├── follow one stock from the Saturday screen to a paper trade and its grade
├── open any sub-module and explain how it decides (its logic tree), and where the code is
├── say which jobs run at 16:30 and what they read and write
└── ask a question in plain words and get an answer that cites the code or the docs
```

The owner can check it: give the Atlas to someone new and ask those five things.

## 4. Five directions (the brainstorm)

### A. The living tree (botanical)

The product drawn as one tree. Roots are where data comes in, the trunk is the platform, the
branches are modules, the leaves are sub-modules, the fruit is what people receive.

```
                 fruit:  morning brief · weekly review · alerts · the record page
                        \        |        /
          canopy:   M9 Delivery   M10 Interface   M11 Measurement
                         \           |           /
      branches:  M5 Portfolio ── M6 Discovery ── M7 Events ── M8 IPO
                          \          |          /
          trunk:   M3 Research ═══ M4 Learning
                               ║
          base:          M1 Platform  (+ M12 Operations, the gardener)
                               ║
          roots:   M2 Data ─ NSE · Yahoo · news · filings · search engines
```

- Data "sap" flows up the real flows (`model.flows`) as soft moving dots.
- Click a branch: it grows towards you and unfolds into its leaves; the rest fades.
- Strength: memorable, beautiful, and the owner's own word ("tree"). Weakness: real flows are not
  a tree (M5 feeds M11, M11 feeds the record page), so cross-links must be drawn as vines.

### B. The outline book (docs site)

A left-hand tree (collapsible, like a file explorer) and a reading pane: every module and
sub-module is a chapter. Like the best developer docs.

- Strength: the easiest to learn, prints well, searchable, fast. Weakness: plain; no "wow".

### C. Semantic zoom (a map you fall into)

One infinite canvas. Zooming does not enlarge, it **reveals the next level**: the product tree,
then a module's sub-modules, then a sub-module's logic, then its code lines.

```
zoom 1: product ──► zoom 2: module ──► zoom 3: sub-module ──► zoom 4: logic ──► zoom 5: code
12 boxes            M4's 5 parts      M4.1's tree             one branch        the function
```

- Strength: feels futuristic, never lost (you can always zoom out). Weakness: zoom is a skill;
  reading long text on a canvas is tiring.

### D. Scrollytelling (an explainer you scroll)

A long page in chapters. As you scroll, a sticky diagram beside the text changes: "Saturday,
12:30: the screen ranks 1,089 stocks" lights M6; the next paragraph moves the light to M3. Like
the best interactive explainers.

- Strength: the clearest for "why" and "what happens"; no controls to learn. Weakness: linear;
  bad for looking something up.

### E. The metro map

Modules as coloured lines, sub-modules as stations, a stock's life as a ride with changes.

- Strength: very readable flow. Weakness: not a tree; the owner prefers trees.

## 5. The recommendation: the Atlas = A + B + D, with C's zoom feel

One site, three ways in, all drawn from the same model.

```
StockAgent Atlas (one self-contained web page, works offline by double-click)
├── 1. The Tree (home)
│   ├── the living tree of A: 12 branches, 52 leaves, sap along the real flows
│   ├── click a branch ─► it unfolds (C's feel: the next level appears, the rest fades)
│   ├── click a leaf ─► its chapter in the Book
│   ├── overlays (one at a time, a switch at the top)
│   │   ├── "Where money is decided" ...... decision-path leaves glow gold
│   │   ├── "The day" .................... drag the sun across 00:00-24:00; leaves whose jobs
│   │   │                                   run then light up (from model.jobs)
│   │   └── "What changed this week" ..... leaves whose files changed bloom, with the story id
│   └── "Follow a stock" ─► one glowing seed travels the tree, stop by stop (model.traces)
├── 2. The Book (B's reading pane, one chapter per module and per sub-module)
│   ├── left: the outline tree, always visible, with "you are here"
│   ├── right: the chapter (template in section 6)
│   └── top-right: a thumbnail of the Tree, the current leaf lit
├── 3. The Stories (D's scrollytelling, three to start)
│   ├── "One stock's life" ......... Saturday screen ─► dive ─► shelf ─► buy ─► grade
│   ├── "A day on the clock" ....... 00:10 backup ... 16:30 review ... 23:45 audit
│   └── "Where money is decided" ... every rule that buys, sells, sizes or grades
└── 4. Ask the Atlas (the guide, section 7): on every page, scoped to where you are
```

Why this mix: the Tree gives the "mesmerizing" first look and the map of everything; the Book
does the real teaching (the owner's trees, readable at full width); the Stories give the why;
the guide answers what neither can.

## 6. A chapter (one sub-module's page)

```
┌ Atlas › M4 Learning › M4.1 Monthly forecast ─────────────────────── [Manager | Developer] ┐
│ ┌ outline ──────────┐  M4.1 Monthly forecast                               ┌ tree thumb ┐ │
│ │ M3 Research       │  A 30-day "envelope" of predicted closes per stock.  │   🌳 lit   │ │
│ │ ▼ M4 Learning     │                                                      └────────────┘ │
│ │   ● M4.1 Forecast │  WHY IT EXISTS  two sentences, plain words, a real example         │
│ │   ○ M4.2 Review   │                                                                   │
│ │   ○ M4.3 Weights  │  HOW IT DECIDES  the logic tree, full width, every branch         │
│ │   ○ M4.4 Lessons  │   generate_forecast(stock) on the 1st                              │
│ │   ○ M4.5 Regime   │   ├── weights: observe ─► sector defaults                          │
│ │ M5 Portfolio      │   ├── not actionable + enforce ─► no envelope       [▸ flowchart]  │
│ │ ...               │   └── ... (click a branch: it opens; hover: the code line)         │
│ └───────────────────┘                                                                   │
│                        WORKED EXAMPLE  KMEW on 1 Dec: inputs ─► the envelope, in numbers  │
│                        WHEN IT RUNS    a small clock ring: 1st of month 09:00, startup     │
│                        READS / WRITES  Prediction stores ◄─► ... (cards, linked)           │
│                        SETTINGS        rl.forecast_horizon_days = 30 (prod: 30)            │
│                        CODE            generate_forecast.py::generate_forecast  ↗ GitHub  │
│                        CHECK YOURSELF  3 questions, answers hidden                        │
│                        ┌ Ask about M4.1 ───────────────────────────────────────────────┐  │
│                        │ "What happens if the price feed is down on the 1st?"     [Ask] │  │
│                        └───────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

- The logic tree is the owner's ASCII tree made live: same characters and indentation, but each
  branch folds and unfolds, conditions and outcomes are coloured, and a toggle draws the same tree
  as a flowchart for those who prefer it. Text first, picture second.
- Every section is generated from the model, except three that need writing: **why it exists**,
  **worked example**, **check yourself** (section 9).

## 7. Ask the Atlas (the chatbot), in three tiers

The constraint: the Atlas is one file opened offline; a live model needs a key, the network and
money. So the guide has three tiers, and the first works everywhere.

```
Ask the Atlas
├── Tier 0: offline, free, always on (built into the file)
│   ├── every chapter, logic branch, setting, job, KT section and file summary is cut into
│   │   passages at build time and indexed (keyword search with synonyms: "stop" ≈ "invalidation")
│   ├── a question ─► the best passages, stitched into an answer card, each with its source link
│   ├── "Questions people ask" per sub-module: 5 to 10 questions with answers written and
│   │   checked at build time (by a phase, against the code), shown as tappable chips
│   └── honest when it doesn't know: "No passage covers this. Try Tier 2."
├── Tier 1: a real model, inside the app, behind the operator login (later; owner's word)
│   ├── /api/atlas/ask: retrieves the same passages, asks the narrate-tier model to answer
│   │   only from them, and cites each sentence's source
│   ├── a daily spend cap, logged like every model call (SA-035 classifies its failures)
│   └── never in the public file: no key ever ships in the page
└── Tier 2: "Ask Claude Code" (zero cost to run, best answers)
    ├── a button builds a context packet: the sub-module, its files, functions, settings, the
    │   question, and the instruction "answer from the repository, cite file:line"
    └── the developer pastes it into Claude Code in the repo, which reads the real code
```

- Recommendation: build Tier 0 and Tier 2 first. They cost nothing to run, work offline and can
  be tested. Tier 1 waits for the owner's word because it spends.
- The precomputed questions are the clever part: most new-developer questions repeat, so writing
  and checking their answers once beats generating them live, and a test can keep them true.

## 8. More futuristic ideas, sorted

```
Ideas
├── Version 1 (recommended)
│   ├── the Tree with unfolding branches and sap along the flows
│   ├── the Book with live logic trees, worked examples and "check yourself"
│   ├── "Follow a stock" and "The day" overlays
│   ├── Ask the Atlas, tiers 0 and 2
│   ├── Ctrl-K: jump to any module, sub-module, file, setting, job or route
│   └── glossary hover: conviction, envelope, shelf, regime, band, invalidation
├── Version 2
│   ├── "What changed this week": branches bloom where code changed, linked to the story
│   ├── a learning path: "Your first day" in 10 stops, with progress ("14 of 52 leaves read")
│   ├── code peek: hover a logic branch ─► the function's lines, embedded at build
│   └── the whole Book as one printable PDF
└── Later (each needs the owner's word)
    ├── Tier 1 live answers inside the app (spends)
    ├── health on the tree: leaves tinted by their jobs' last run, from SA-036's job_runs
    │   (inside the app behind login only: production data never goes in the public file)
    └── voice tour: the Stories read aloud
```

## 9. The look: from "night-sky machine" to "a living atlas"

- Today's rule (DESIGN.md section 1): dark only, a night-sky model. Proposed: **a light, warm
  "atlas" theme first**, like a well-made reference book: paper background, ink lines, one
  colour family per module group, serif headings, wide margins; a dark theme as the option.
  This changes DESIGN.md, so it is the owner's call (section 11, question 2).
- Motion only where it means something: the sap moves because data moves; a branch grows
  because you opened it. Everything respects "reduce motion".
- Tree drawn with smooth organic curves (tapering branches), not boxes and arrows. Leaves are
  readable labels, never icons alone.
- 2D only: SVG and HTML. No three.js, no camera to learn. Mouse, touch and keyboard.

## 10. What it costs, and what is reused

```
Reuse ─────────────── the generator (generate.py, curated/, check.py, TREES.md), model.json,
                      the guard that fails CI when the map and the code disagree, the trace,
                      the jobs, the tour, search
New code ──────────── a 2D viewer (tree layout, the Book, the Stories, the guide's index)
New writing ───────── per sub-module: "why it exists", one worked example, 3 check questions,
                      5-10 asked questions with answers: 52 sub-modules, written by phases
                      from KT, CODEBASE and the code, each checked against the code
Retire (after accept) the 3D viewer (2.9 MB page, three.js), once the Atlas covers it
```

The writing is the real work, more than the code: 52 chapters. It is also what makes it teach.

## 11. Questions for the owner (recommended answer first)

1. **Direction:** the Atlas mix of section 5 (recommended), or one pure direction from section 4?
2. **Look:** light "atlas" theme first with dark as an option (recommended), or stay dark?
3. **The guide:** tiers 0 and 2 first, tier 1 later at your word (recommended), or tier 1 now?
4. **The 3D map:** retire it once the Atlas is accepted (recommended), or keep it as a tab?

## 12. The plan: design first, code after "approved"

```
D1  this brainstorm ─────────────► owner picks a direction (section 11)
D2  clickable mockup ────────────► a static page, M4 end to end: the Tree, M4's branch unfolding,
                                   the M4.1 chapter, one Story's first stops, Tier 0 on M4 only;
                                   screenshots for review on the phone
D3  design spec + DESIGN.md v2 ──► the full spec, the chapter template, the guide's index and
                                   tests; reviews until the owner says "approved"
Code stories (only after "approved"), each small and accepted on its own
├── ATLAS-1 the Tree and the Book shell, from model.json
├── ATLAS-2 live logic trees and the chapter template, all 52 sub-modules
├── ATLAS-3 the writing: why, worked example, check yourself (module by module)
├── ATLAS-4 Ask the Atlas, tiers 0 and 2, with tests that keep answers true
├── ATLAS-5 the Stories and the overlays
└── ATLAS-6 retire the 3D viewer
```
