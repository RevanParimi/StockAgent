# The Atlas mockup (ATLAS-1)

A **throwaway** clickable mockup of the Atlas, drawn so its look can be seen before it is built.
[ATLAS-SPEC.md](../ATLAS-SPEC.md) is the design; ATLAS-2 builds the real page and this folder
goes with it. Developer documentation: nothing here ships in the app, and the app reads none of it.

**Open it:** double-click [index.html](index.html). It works offline and asks nothing of the
network.

What it draws:

| Address | What you see |
|---|---|
| `#/tree` | the whole product as one tree |
| `#/tree/M4` | the Learning branch unfolded into its five leaves |
| `#/book/M4.1` | the Monthly forecast chapter, with its live logic tree |
| `#/story/one-stocks-life/1` (to `3`) | the first three stops of "One stock's life" |
| `#/ask/M4.1` | the guide: two written questions; it says so when it has no answer |

`?theme=dark` before the `#` opens it dark; the button does the same. The **Manager** and
**Developer** switch in the chapter shows or hides code. Other chapters say they are not drawn yet.

**What is real:** modules, sub-modules, logic trees, flows, jobs, stores, settings, production
values and the story's words are read from [model.json](../model.json). **Written for the mockup**
([content.json](content.json)), and checked against the code on 30 Nov 2026: "why it exists", the
worked example (made-up inputs; its price rows come from running the code's own path builder),
three check questions and the two answers.

## Rebuild and check

From the repository root, after `npm ci`:

```text
node docs/architecture-map/atlas-mockup/build.mjs    # writes index.html from model.json
node docs/architecture-map/atlas-mockup/shots.mjs    # checks it, then takes shots/
```

`shots.mjs` opens the page from disk with the network off and checks: the addresses at 320, 390
and 1280 px, light and dark, and in a wider font; no error and no request; the words against
`model.json`; keyboard, folding, unknown addresses, the guide's honesty with near-miss
questions, and "reduce motion". The page is a snapshot:
it is not rebuilt when the model changes, and no suite runs `shots.mjs` (only the colour tests in
`tests/frontend/architecture_map_logic.test.mjs` read this folder).

## Screenshots (a phone at twice the pixels)

| | Light | Dark |
|---|---|---|
| The tree | [1](shots/1-tree-light.png) | [1](shots/1-tree-dark.png) |
| M4 unfolded | [2](shots/2-branch-m4-light.png) | [2](shots/2-branch-m4-dark.png) |
| The M4.1 chapter | [3](shots/3-chapter-m4-1-light.png) | [3](shots/3-chapter-m4-1-dark.png) |
| A Story stop | [4](shots/4-story-stop-light.png) | [4](shots/4-story-stop-dark.png) |
| The guide | [5](shots/5-guide-light.png) | [5](shots/5-guide-dark.png) |
