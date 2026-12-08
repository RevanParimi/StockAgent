# ATLAS-7 — receipt: Ask the Atlas, tier 0 (offline) and tier 2 (Claude Code packet)

Lane: **light** (a developer documentation page under `docs/architecture-map` and
`tools/architecture_map`, its test files, documents and planning records; nothing the app runs,
ships or reads; no buy, sell, size or grade, no ledger arithmetic and no one's access to account
data). **No fresh-session review** (light lane). Card: [ATLAS-7](../stories/ATLAS-7.md).
Profit-path step: none directly; it makes the system learnable.

**State: built, tested and committed; blocked, not done.** The card asks for the expected source
in the top three for at least 34 of 40 golden questions; the guide scores **30**. Lowering that
bar is the owner's decision.

## Phase (3 Dec 2026)

Autopilot `1203-0708-p2`, code-server, from 07:08 IST; **Sonnet 5.5 built; an Opus subagent
(xhigh) checked the diff and the golden set** (the card; owner, 24 Nov). Base **`96b3a48`**
(ATLAS-6's commit, one ahead of `origin/main` = `125b673`, whose CI was already recorded green).
The box check read "nothing new". No production read, write, variable, flag or job; no model,
search or other paid call by the product; no download.

## What was built

| Part | Where |
|---|---|
| **Passages**: every chapter's summary, why lines, example steps, check questions, every asked answer's claim, every logic line with the lines above it, every setting, job and store, and the technical design's cited sections | `atlas/src/lib/passages.js`; the design's sections cut by the build, `lib/kt.js` |
| **Ranking** (tier 0): BM25 over lightly stemmed words with curated synonyms, the whole chapter's score blended in, the share of the question covered, the reader's chapter first | `lib/words.js`, `lib/ask.js`; `synonyms` in `curated/atlas.yaml` |
| **The Ask page**: `#/ask/<scope>[/<question id>][?q=]`; asked questions as chips; a written question typed word for word gets its answer whole; a similar one only "Did you mean …?"; else three passages "From passages, not a written answer", or "Not covered" | `ui/ask.js`, `lib/route.js`, `main.js`, `ui/written.js` (each chapter's section 7 has a box), the header's Ask link |
| **Tier 2**: "Ask Claude Code" copies the packet (part, files, functions, settings, jobs, question, "answer from the repository and cite file:line", the passages found); a selected box where the clipboard is refused | `lib/packet.js`, `ui/ask.js` |
| **Tier 1**: not built; `compose()` in `lib/ask.js` is the one documented hook | |
| Question sets | `curated/atlas/golden.yaml` (JSON, which is YAML): 40 golden questions, the checker's 30, 2 near misses, 10 uncovered |

**Size of the index:** 2,835 passages, 2,525 indexed words; 228 KB of the page is design text.
The page grew from 2,148,275 to 2,402,707 bytes. The index is built at the first question, in
about a quarter of a second in Node.

## The search bar (the card's acceptance): not met

The golden questions were written before any ranking code and have not been reworded.

| State | Golden, top three of 40 | The checker's 30 (unseen at first) |
|---|---|---|
| First ranking attempt | 17 | — |
| As handed to the check, after tuning against the 40 | **34** | **16** (19 asked from the owning module) |
| After the check's fixes | **30** | 19 (21 from the module), no longer unseen |

- The 34 was **in-sample**: ranker constants and synonyms were tuned against the 40.
- What took it to 30: three expected sources that let a non-answer count were narrowed
  (`loader.py::load_yaml`, `UnifiedAnalyst.run`, `compute_stop_pct`); synonym lists that merged
  words the product keeps apart were cut; the design cut now leaves out about a third of the
  cited blocks; a stemmer fault was fixed. Undoing the first two alone gives 33, not 34.
- Tried to win it back without tuning to single questions: an asked answer indexed with its
  question (kept: the checker's set 16 to 19); a sweep of CHAPTER, AROUND, B, K1 and the coverage
  exponent (29 to 30); setting, job and store passages given more surrounding words (no change);
  a boost for passages whose own question is alike (32 at best, the other set unchanged; not kept).
  I stopped there: more would be fitting the 40.
- Still missed: a job due during a redeploy; the setting for learned weights; the fall at which a
  stop fires; whether a headline can sell a holding; the size of a new position; a holding that
  rose less than the Nifty; what stops a buy on poor data; what runs on Saturdays; where every
  trade is kept; what happens to cash waiting to be invested. Four of these have the answering
  passage ranked 4th to 6th.
- Tests hold floors (30 of 40; 19 of 30) so a change cannot lose a question unseen. All 10
  uncovered questions say "not covered"; no near miss of any written question returns its answer.

## The Opus check

Read-only; no production, network or Python suite; under 100 threads and processes (the box
allows 1,000). It wrote 30 questions before opening the ranker or the golden set, ran the Atlas's
logic tests (56 of 56) and browser tests (34 of 34) once. Verdict: **accept after fixes**.

| # | Finding | Done |
|---|---|---|
| 1 | The design text in the page told production facts: holdings and weights, dated trades and verdicts, a balance, a cost per dive. The test re-applied the filter's own patterns, so it could not see it | **Fixed**: examples, dated, money, "production", "measured", owner's-book and told-incident blocks left out, with the items under them; the test now names the leaked phrases. 1,080 blocks became 720 |
| 2 | 34 of 40 flatters: tuned in-sample, many questions near "check yourself" ones, at least 3 hits that do not answer | **Fixed** (sources narrowed, floors and its 30 questions added, the guard refuses a copied check question, two M5 questions moved to the cross group), **and the bar is now not met** |
| 3 | Synonyms merged `add`/`deploy` with buy, warning with alert, budgets with credits, and others | **Fixed**: only true synonyms; the spec says why its example list was not taken |
| 4 | The stemmer turned note, owned, evening and backed into stop words; `settings` into `set` | **Fixed**, with tests |
| 5 | A bitcoin question showed passages | **Fixed**: a question mostly in words found nowhere is not covered; its five cases added |
| 6 | "The same words" ignored single letters and signs (`account A` = `account B`) | **Fixed**, with tests |
| 7 | Nits: asking from a part could hide the best passage; a chip's page showed foreign or old-voice words in the box; a chip on a module page copied a module packet | **Fixed**, with tests |
| 7 | Nits: a passage such as "This is story FIX-045." can be shown; a one-word logic leaf stands alone; the 300-character cut can split an emoji (harmless) | Not fixed: limits |
| 8 | Records not yet staged | In this commit |

**The fixes were not checked by Opus again** (one check a phase). I re-read the kept design
passages by pattern for told incidents and found rules only.

## Decisions

- Passages are cut in the page from the data it already holds (only the design at build).
- The design cut errs towards leaving out.
- The spec's example synonym list `[buy, add, deploy]` was not taken (the check's finding 3).
- The expected sources were narrowed although it cost the bar.
- Committed to main although blocked: a working developer page, all tests passing; nothing the
  app runs.
- The golden file is JSON so the Node tests read it with no YAML package.

## Not done, and limits

- **The bar (34 of 40)**, above. Keyword search finds words, not meaning.
- The design filter is patterns, not proof; a production fact told in other words in a cited
  section would be embedded.
- A change to a cited technical-design section now needs the Atlas rebuilt (a test fails).
- Not checked: Firefox, Safari, a real touch screen, a screen reader.

## Tests and guards

- **Atlas tests, on the final page:** `node --test tests/frontend/atlas_logic.test.mjs` **57 of
  57**; `node --test --test-concurrency=1 tests/frontend/atlas.test.mjs` (Chromium, offline)
  **34 of 34**, including five new ones for the guide and the rebuild check.
- **Guards, all exit 0:** broad-except (132 grandfathered), deletions (44 listed), watches
  (54 open), the map matches the code, KT docs (no errors), `archive_done_tasks.py --check`.
- **Full suite through the memory guard, on the final tree** (index `61ea3e09`, 09:57 to 10:19
  IST): **PASS**. Main step 9,155 passed, 5 skipped, 1 xfailed (7 min 40 s, peak anon 1,245 MB);
  browser step 62 passed (14 min 28 s, peak anon 1,832 MB; it runs the Atlas's files); no process
  left behind; anon 823 MB before, 792 MB after; the box check read "nothing new" after. After
  it, only this receipt changed.
- **Screens:** the Ask page looked at on a 390 px phone; the fit tests open it at 320, 390 and
  1280 px in wider letters.

## Manifest

Base **`96b3a48`**. One commit holds the work and these records.

- **New:** `tools/architecture_map/atlas/src/lib/{ask,kt,packet,passages,words}.js`,
  `src/ui/ask.js`, `tools/architecture_map/model/curated/atlas/golden.yaml`, this receipt.
- **Changed:** `tools/architecture_map/atlas/{index.html,vite.config.mjs}`,
  `src/{main.js,styles.css,lib/route.js,ui/chapter.js,ui/written.js}`,
  `model/curated/{atlas.yaml,atlas/README.md}`, `docs/architecture-map/{atlas.html,
  ATLAS-SPEC.md,README.md}`, `tests/frontend/{atlas.test.mjs,atlas_logic.test.mjs}`,
  `tests/TEST_DOCUMENTATION.md`, `CODEBASE.md`, `docs/planning/PI-2026-09/{HANDOFF.md,STATE.json}`.

**Diff digest** (sha256 of `git diff --cached --binary 96b3a48` without this receipt):
`439e36333db3757c5408bd832b2018dafa1f2497d3c34e5b8d82e4131344b948`.

## Accepted at 30 (8 Dec 2026)

The owner's word, 8 Dec 2026 (CLAUDE.md section 9): **"accept ATLAS-7 at 30"**. The card's golden
bar becomes 30 of 40 questions with the expected source in the top three (was 34); the guide built
and tested on 3 Dec meets it, and nothing was built or changed for this. Light lane, accepted
without a fresh-session review, on the full suite that last passed on `cbc00ed`, which carries it
(the runner's pre-push run, 8 Dec 00:11 IST). Recorded by autopilot `1208-0908-p1`. "Keep 34"
(search by meaning, a model) was not chosen. ATLAS-9 still waits for "retire the 3D map".
