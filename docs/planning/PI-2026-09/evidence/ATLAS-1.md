# ATLAS-1 — receipt: the Atlas's clickable mockup, its design spec and DESIGN.md v2

Lane: **light** (a developer documentation page under `docs/architecture-map`, and two backlog
or story records). Nothing the app runs, ships or reads changed; no buy, sell, size or grade, no
ledger arithmetic and no one's access to account data. **Accepted without a fresh-session
review.** Card: [ATLAS-1](../stories/ATLAS-1.md). Profit-path step: none directly (it makes the
system learnable); the two faults it found serve **sell** and **measure**.

## Phase (30 Nov 2026)

Autopilot `1130-1917-p3`, code-server, from about 19:17 IST; **Sonnet 5.5 built, Opus checked**
(owner, 24 Nov). Base **`4403c52`** (6 commits ahead of `origin/main` = `a1fab4c`; CI there was
already recorded green in HANDOFF). The box check read "nothing new". No production read, write,
deploy, variable, flag or job. No model, search or other paid call by the product.

## What was built

| Part | Where |
|---|---|
| The clickable mockup: the tree home, M4 unfolded into its five leaves, the M4.1 chapter with its foldable logic tree, the first three stops of "One stock's life", the guide with two written questions; light and dark | `atlas-mockup/` (removed by ATLAS-2 when the real page landed; read it at `18aea41`): `build.mjs` + `template.html` + `content.json` → `index.html` (one file, offline) |
| Ten phone screenshots (390 px wide at deviceScaleFactor 2): tree, branch, chapter, story stop, guide; light and dark | `atlas-mockup/shots/` |
| The design spec: parts and addresses, tree layout rule, chapter template, written-content format and its place (`curated/atlas/<module>.yaml`), tier-0 index and tests, toolchain, what ATLAS-2 to ATLAS-9 build | [ATLAS-SPEC.md](../../../architecture-map/ATLAS-SPEC.md) |
| DESIGN.md version 2 (section 11): both themes' tokens, contrast floors, type scale, tree drawing rules, components, layout, motion; the 3D map's sections left as they were | [DESIGN.md](../../../architecture-map/DESIGN.md) |
| Tool-radar note: a few of `Leonxlnx/taste-skill`'s (MIT) layout and type rules borrowed, **nothing installed**. Its main skill file was read through a web-fetch subagent; it registers a hook that runs a shell script, noted for any later install | DESIGN.md 11.8 |
| Three new tests: DESIGN.md's Atlas colours equal the page's; the contrast floors hold in both themes; words are set only in colours held to the text floor | `tests/frontend/architecture_map_logic.test.mjs` |

**Real and written.** Modules, sub-modules, logic trees, flows, jobs, stores, settings,
production values and the story's words come from `model.json` (code inspected at `22095a8`).
"Why it exists", the worked example (made-up inputs), three check questions and two answers were
written here and checked against the code. The example's rows come from running the code's own
`build_monte_carlo_paths` and `SeasonalCalendar` on made-up inputs (offline, no network).

## Checks on the mockup

`node docs/architecture-map/atlas-mockup/shots.mjs`: **161 page checks passed.** From disk, network
off: the addresses at 320, 390 and 1280 px, light and dark, and with letter spacing widened (CI's
font is wider, FIX-035); no console error or request; targets at least 24 px; the words against
`model.json` (every module and its leaf count, M4's five cards and three flows, every node of
M4.1's logic tree in order, the example row by row, the three story stops and the flows each
names); folding, unknown addresses, keyboard and focus, the story's scroll, the guide's exact-only
match with four near misses, sap on the home tree, and "reduce motion". It was run directly (one
browser, one page at a time), not through `guarded_suite.py`: the shared Atlas rule sends browser
tests through the guard, and this script is a throwaway check that no suite runs.

**Seen in the screenshots and fixed before the Opus check:** vines crossing a tier label; a
caption on the trunk; a clock hand over its time; a stray line to hidden chips in the story; three
labels wrapping out of one row; "Measurement" broken mid-word; the story page wider than 320 px;
a dot left in a corner with "reduce motion"; squashed dots in the flow list.

**Tests shown to fail:** a page colour changed away from DESIGN.md failed the equality test; both
changed to a pale grey failed the contrast test; a text colour set to a family colour failed the
words test. Each file was restored and checked by SHA-256.

## The Opus check (subagent, xhigh) and its re-check

First verdict **accept after fixes**. Findings and what was done:

| # | Finding | Done |
|---|---|---|
| H1 | The answer to "Does the learning loop change what gets bought or sold?" left out the dossier (read by analyses), lessons and blindspot hints reaching the FeedbackAgent (whose miss type starts a shock re-forecast), ADD funding order and ADD's data gate | Rewritten as six passages and a note, each with its source |
| M1 | The example's confidence skipped the seasonal calendar the same page shows: row 20 saves as 0.53, not 0.58 | Run again with the calendar; a Calendar step and dated rows |
| M2 | The advisor compares the path with the reviewed day's close, not the base | Reworded, with the case that reads FLAT |
| M3 | The cached failed NSE close also reaches the portfolio's sale and ADD prices: decision path | Confirmed by code reading; **[FIX-037](../stories/FIX-037.md)** written (decision path, queued after the Atlas); B-102 moved to the backlog's promoted list |
| M4 | The spec let a similar question return a written answer | Exact match only; otherwise "Did you mean …?"; near misses in ATLAS-7's tests |
| M5 | The home tree had no sap, which the approved brainstorm and ATLAS-2's card ask for | Soft dots along every flow, no lines; spec and DESIGN.md say so |
| Low | "Nothing retries it"; "percentile paths"; thesis note; "last 7 reviews"; four-abreast stacked one a row at 320 px; toggles changing their names; a type size; the spec against ATLAS-3 to ATLAS-6 | All fixed. The spec now says it amends ATLAS-3's "same characters" with CSS connectors, gives module chapters the four written parts and two voices a field |
| Nit | Story scroll listeners piling up; a stop past the end left in the address; `#/tree/M4.1`; an unknown address with no message | All fixed and checked |
| Tests | A text colour outside the floors would pass; the settings table matched the example's selector; unasserted routes and near misses | Fixed (the words test; the checks above) |

**Re-check: accept after fixes**, three wording fixes in the dossier passage: who writes the
dossier; an analysis reads it from its own sector graph's folder (KT section 3: a pharma stock's
analysis looks in `generic/`); `case_broken` waits 10 sessions. All three made. One detail of its
first point was not taken: it counted one Saturday dossier job, but the scheduler has two
(`event_ingest_weekly` 10:00 and `research_loop_weekly` 11:00).

**Not changed, and agreed by the re-check:** no test re-runs the example's numbers (it would tie
product code to a throwaway page; ATLAS-SPEC section 5 now makes writer and checker re-run every
step). The final dossier wording was not sent back a third time; it is the checker's own wording
with the Saturday jobs and its sources confirmed here.

## Found in the product's code, not fixed (no code of the product changed)

- **B-101:** the forecast's path shape is saved but does not bend the path, while the miss prompt
  says it does. Confirmed by the Opus check; low and latent.
- **FIX-037:** above. Not reproduced against NSE; not seen in production.

## Tests and guards

- `node --test tests/frontend/architecture_map_logic.test.mjs`: **85 passed**.
- Guards: the map matches the code; watches 48, each with its STATE row; broad-except OK;
  deletions OK (44 listed); KT docs no errors.
- **Full suite through the memory guard** (20:02 to 20:24 IST, on the staged work and records, nothing
  changed after it but this receipt): **PASS**. Main step 8,967 passed, 5 skipped, 1 expected
  failure; browser step 61 passed; 0 failed; no process left running. Anon 861 MB before, peak
  1,765 MB (the map's browser test), 783 MB just after. The box check read "nothing new".

## Manifest

Base **`4403c52`**. One commit holds the work and these records (AGENTS.md step 4).

- **The mockup:** `docs/architecture-map/atlas-mockup/{README.md,build.mjs,content.json,index.html,shots.mjs,template.html}`
  and `shots/{1-tree,2-branch-m4,3-chapter-m4-1,4-story-stop,5-guide}-{light,dark}.png`.
- **Design:** `docs/architecture-map/{ATLAS-SPEC.md (new),DESIGN.md,README.md}`.
- **Tests:** `tests/frontend/architecture_map_logic.test.mjs`.
- **Planning records:** `docs/planning/PI-2026-09/{BACKLOG.md,HANDOFF.md,HANDOFF-archive.md,STATE.json,STATE-tasks-archive.json,stories/FIX-037.md (new),evidence/ATLAS-1.md (new)}`.

**Diff digest** (sha256 of `git diff --cached --binary 4403c52` without this receipt):
`b17267a3dd624e813c2ef7f92fbce15a52e4918563b0816233945014a63c8544`.

## Production

Not deployed by this story and nothing for the app to run: developer documentation only. No watch
(`production_verification`: not applicable). The commit waits with LOG-2 C2's commits for the next
push window (2 Dec 00:10 IST).
