# PR-032 — implementation receipt

**Story:** [PR-032](../stories/PR-032.md): industry lenses, first slice. The general path searches
for, and is told, what moves each industry. Profit-path step: **invest** (the evidence a buy's
conviction is computed from). Design: section 4.1 of
[the lenses design](../../../superpowers/specs/2026-09-26-one-engine-sector-lenses-design.md), in
SA-026's file shape (SA-026 stays paused).

**Lane: decision path.** Reason: once switched on it changes the inputs the conviction is computed
from (the card's own lane; AGENTS.md step 4). **Status after this phase: `review_required`.** The
next fresh conversation performs the hard review from `REVIEW.md`; this phase's self-review does
not count as it.

## Phase

- **Implementation**, autopilot `1127-2257-p4` on the code-server (Opus at xhigh), 27 Nov 2026,
  from about 22:57 IST to about 00:15 IST on 28 Nov.
- **Baseline `eb5da62`** (`main`, 7 commits ahead of `origin/main` `69e7c28`). The code is on
  **`story/PR-032`**: **`f705a86`** (one commit). **Revision for review: `f705a86`.** Only a fresh review's acceptance merges it into
  `main`. The records commit on `main` is documentation only.
- Production: nothing read, pushed, deployed, run or sent. `lenses.enabled` ships **off**, so a
  deploy of this code changes no query, prompt, buy, sell, size or grade.

## In one example

- **Today:** a cement maker on the general path searches "India stock market November 2026 sector
  news policy demand" and "India generic sector macro economy INR USD crude oil RBI November
  2026"; the prompt tells the analyst to "first infer the company's industry from the bundle".
- **With `lenses.enabled` on:** the same stock searches "India cement prices demand volumes
  capacity news November 2026" and "India coal petcoke prices housing infrastructure spending
  diesel freight costs economy news November 2026"; its company search adds "results volumes
  realisation capacity"; its page extract asks for "<company> cement volumes realisation EBITDA
  per tonne capacity expansion 2026"; and the bundle opens with "Industry: Cement (Yahoo: Building
  Materials). What usually moves this industry's profits: realisation per tonne; sales volume
  growth; power and fuel cost per tonne; capacity utilisation and new capacity; EBITDA per tonne.
  Macro items that matter: … A number the bundle does not contain stays unknown." A stock whose
  Yahoo label no lens lists (a conglomerate) searches "India Conglomerates industry demand prices
  policy news November 2026". A stock with no label keeps today's searches, except that its macro
  search no longer names the graph.

## What was built [code]

1. **Lens files** (`config/lenses/*.yaml`, 25 files, 101 Yahoo labels; format in its README):
   `id`, `display`, `industries`, `kpis`, `news_terms`, `sector_query`, `policy_query`,
   `macro_drivers`. Groups: pharma, healthcare services, specialty chemicals, agri inputs, cement,
   building products, steel, non-ferrous metals and mining, capital goods, construction and
   infrastructure, defence, consumer staples and beverages, agri commodities, textiles, consumer
   durables, retail and restaurants, real estate, hotels/travel/airlines, logistics, oil and gas,
   insurance, media, internet platforms, electronics, paper and packaging.
2. **`services/data/context/lenses.py`:** `load_lenses` checks every file (required fields and
   types, `id` equal to the file name, list lengths, no label in two lenses (case-insensitive),
   only the allowed placeholders, never the word "generic") and raises `LensError`;
   `LensSet.lens_for(label)` gives a `LensChoice` of kind `lens`, `default` or `none`, which words
   the four searches and the industry block; `checked_lenses` (memoised per process until a file
   changes) and `active_lenses` (None unless the setting is on and the files load);
   `startup_line`; `coverage` and `coverage_line` for the weekly log.
3. **`services/data/context/bundle_builder.py`:** on the generic graph with the setting on,
   `_lens_and_peers` makes the bundle's one peer choice first (the stock's Yahoo label), picks the
   lens, and hands the same choice to `_fetch_peers_valuation`. The four search fetchers take an
   optional `lens`; with none, every line runs as before. The four search sections' provenance gets
   `lens` (id, `default` or `none`). `SectorDataBundle` gains `industry_block` and `lens`;
   `to_prompt_text` puts `## INDUSTRY` above the capped sections. `_safe` passes keyword arguments
   through.
4. **Setting** `lenses.enabled: false` (`config.yaml`).
5. **Startup:** `services/api/server.py` `_log_lens_check` logs the set (INFO) or why it does not
   load (ERROR); the server still starts.
6. **Coverage line:** `run_discovery_cycle` returns `lenses` (general-path dives by lens, default
   and no label, and the industries without a lens), and the Saturday job logs
   "Discovery lenses: …".
7. **Scripts** (`scripts/lenses/`): `draft_lens.py` (one model call from a fixed brief, checked by
   the server's parser, nothing written to `config/lenses`); `coverage_report.py` (read-only: the
   last 8 weeks' general-path dives and the share a lens covers, target 80%); `bench.py` (the
   card's A/B/C bench; plan only without `--yes`).
8. **Docs:** `docs/TECHNICAL_DESIGN.md` (section 4 "Industry lenses", the configuration row, a line
   in section 11's lenses design), `docs/TEAM_TESTING_GUIDE.md` case 02-R, `CODEBASE.md`, the
   lenses design (its first slice exists), the architecture map (M2.2's files, config and tree;
   `model.json`, `TREES.md` and `index.html` regenerated). The PDF is not rebuilt (owner's rule of
   17 Nov).

## The card's acceptance

| Criterion | Where it is shown | State |
|---|---|---|
| Lookup fixtures: a known label, an unlisted label, no label | `TestLookup` | met |
| A malformed file or a label in two lenses fails at startup | `TestChecks` (16 malformed shapes, two lenses, empty and missing folders); `TestStartup` (an ERROR line, `active_lenses` None, today's queries) | met, as "fails loud, not fatal" (decision 3) |
| On: no general-path query says "generic", each lens query holds the lens's words | `TestLensWording`, every label of every committed lens (101), the oracle read from the YAML directly | met |
| Off: every query on every path byte for byte today's | `TestTodaysWording`, golden strings typed from the code at `eb5da62`, 5 paths × 3 labels | met |
| The four sector paths unchanged on or off | the same goldens with the setting on | met |
| No extra network call per bundle; a test counts profile lookups | `TestOneLookup`: one peer choice per bundle on every path, on and off; the real choice with a counting Yahoo stub: the same lookups on and off | met |
| The block is not essential; an analysis without it is actionable | `TestBlockIsNotASection`: no status, the health row's counts and verdict the same on and off, `has_real_data` ignores it, the cap cuts the sections, not the block | met |
| Lenses until 80% of the last 8 weeks' general-path dives are covered | `PR-032-C1`, read in production 28 Nov (section below) | met: 49 of 53 (92%) |
| The bench summary, with n for every figure, and the rule's outcome | `scripts/lenses/bench.py`, dry-run on stubs (`TestDryRun`); its rule fixed in its docstring before any data | met: read 24 Dec, "PR-032-B1: the result" below |
| Living documents | listed above | met (PDF not rebuilt, by rule) |

**Which industries first.** The card asks for lenses until 80% of the last 8 weeks' general-path
dives are covered, counted from stored dives. Those files are in production only, and a production
read needs the owner's word. The 25 groups were chosen from the configured sector keys
(`config/sector_toggles.json`) and Yahoo's industry list; whether they reach 80% is
`PR-032-C1`'s read (`coverage_report.py`). A label no lens lists gets the default lens, which is
today's behaviour made industry-specific, not a failure.

## Decisions I took (routine, CLAUDE.md section 2)

1. **The lens files were drafted in this conversation from `draft_lens.py`'s brief**, not by the
   script's model call: this machine has no model key. The script exists for later lenses; the
   reviewing conversation reads every file (the card's rule).
2. **The industry block sits above the bundle's length cap** (at most 900 characters; the longest
   committed block is 517), so the sections keep every character they had.
3. **A broken lens set does not stop the server.** It is an ERROR line at startup and today's
   wording in every bundle; the suite loads the same files, so a broken file fails CI before a
   deploy. Stopping the server would stop the daily review and the portfolio over a search
   wording.
4. **No label keeps today's wording except the macro search**, which takes the default lens's
   economy wording, so that no general-path query names the graph (the card's invariant).
5. **`lens` is recorded only when a lens was looked up** (setting on, generic graph). Off, and on
   the sector paths, provenance is exactly as before.
6. **Labels are matched without case or edge spaces**, as the peers step matches industries.
7. **The bench measures conviction as the composite** (the dimension scores at the stock's
   weights, computed as the aggregator does; the verdict band is bound to it), not the
   aggregator's `final_score`: that second call would write a verdict-shadow row per arm and
   double the cost. **B is C's bundle without the block**, so B and C read the same evidence and
   the block's effect is C − B on every stock. An **A2 arm** (A's bundle, a second call) reports
   run-to-run noise beside the rule, which does not read it. "No call returns fewer usable
   results" is read per search as B's mean against A's over the stocks; on-industry words are the
   lens's KPI and news words of four letters or more, less a fixed list of words every business
   story uses. All of it is written in `bench.py`'s docstring before any data.
8. **The coverage line reads each dive's own Yahoo label**, so it works with the setting off and
   names the next lens to write before anything is switched on.
9. **No label a native graph takes is in a lens** (FIX-026's routing table): such a stock never
   reaches the general path.

## Findings and limits

- **F1 (for the switch-on decision): the search shadow reads the company search.** PR-043 sends
  the bundle's company query to the other engines. With lenses on, that query becomes the lens's
  for general-path stocks, mid-trial. Read `PR-043-W2` (Fri 4 Dec) before switching on, or note
  the switch date in that read. BACKLOG B-61.
- **F2: two Yahoo reads of one label.** The coverage line reads the dive's label
  (`market_classification`, a live call); the bundle's lens reads the peers' cached profile (up to
  30 days old). A label Yahoo changed in between is counted under one lens and searched under
  another. Display only. BACKLOG B-60.
- **F3: label spellings are Yahoo's taxonomy as known, not read from production.** A misspelt
  label falls to the default lens (safe); `PR-032-C1` lists every label seen with its lens.
- **F4: the default lens words its sector search from the label itself**, so a label containing
  "Generic" would carry the word; the only such label ("Drug Manufacturers - Specialty &
  Generic") is in the pharma lens. A company whose own name contains it keeps it in its company
  search; that is the company's name, not the graph's.
- **Not shown:** that the lens searches find better evidence, or that conviction improves. That is
  the bench (`PR-032-B1`) and then PR-017's grades.

## Tests [local]

- **New:** `tests/unit/test_lenses_pr032.py` (190) and `tests/unit/test_lens_scripts_pr032.py`
  (31): 221 passed.
- **Planted bugs: 19 of 19 caught** (lens on a sector path, the macro keeping the graph's name,
  the peer choice not shared, no `lens` in provenance, the block not rendered or inside the cap, a
  duplicate label allowed, any placeholder allowed, case-sensitive labels, no-label and default
  wording unchanged, coverage counting native dives, the setting always on, the block limit made
  strict, fewer usable results ignored, B keeping the block, errored dimensions counted, the graph
  not taken from the shelf, events dated in UTC).
- **Neighbouring suites** (bundle, sectors, peers, FIX-030, PR-043, data health, FIX-026, PR-004,
  PR-037, unified analyst, decision gate): 625 passed.
- **Guards:** broad-except OK (138 grandfathered); architecture map check OK after
  `generate.py`; map page rebuilt; `check_kt_docs.py` errors [].
- **Full suite (guarded), two runs.** The first, on the tree before the commit (27 Nov,
  23:22–23:42 IST): main 8,069 passed, 5 skipped, 1 xfailed (peak anon 1,293 MB); browser 60
  passed, **1 failed**: the map's rule "from a decision every arrow to a box says what leads
  there", on this card's new M2.2 tree (an unlabelled "yes:" arrow; a bug of this phase, not
  B-53 or B-59). The tree was fixed ("yes ─► …", and the lens answers made boxes that flow on to
  the provenance step), the map regenerated and its page rebuilt; the logic tests then passed 82
  of 82. **The second, on `f705a86`** (23:50–00:10 IST): **main 8,069 passed, 5 skipped, 1
  xfailed** (peak anon 1,304 MB); **browser 61 passed** (peak anon 1,818 MB); verdict PASS.

## Commands for the owner's reads (read-only plan; the bench spends)

- `PR-032-C1`, the coverage read (read-only, about a minute):
  `railway ssh "cd /app && python -B scripts/lenses/coverage_report.py"`.
  Below 80%: the next phase writes the named industries' lenses (one drafted file each, reviewed).
- `PR-032-B1`, the bench, after a deploy that carries this code: first the plan, which calls
  nothing: `railway ssh "cd /app && python -B scripts/lenses/bench.py"`; then, at the owner's
  word, `... bench.py --yes` (about 120 Serper searches, up to 40 Tavily pages and 80 calls of the
  analysis's model for 20 stocks; it writes the raw rows to `/tmp/pr032_bench.json` in the
  container, copied to `analysis_data/pr032/`). Not 16:25–17:15 IST on a weekday or
  12:00–15:00 IST on a Saturday.
- Switching `lenses.enabled` on is the owner's word after `PR-032-B1`'s rule says B is ready.

## Changed files

45 files at `f705a86` against `eb5da62`; manifest [PR-032-manifest.json](PR-032-manifest.json) (git blob and SHA-256 per file; review-input SHA-256 `fb25ffbcf86a048738995b00701c825eb9623c5143046bcc0f78100bca7d8eaf`; `kt_manifest.py verify … --rev f705a86`: mismatches []). Diff digest: SHA-256 of `git diff eb5da62 f705a86` = `08458656b73aa2601339dce92aabe2147824e2b5dd85df361865f248d3f2ff89`.

- `CODEBASE.md`
- `config.yaml`
- `core/discovery/__init__.py`
- `docs/TEAM_TESTING_GUIDE.md`
- `docs/TECHNICAL_DESIGN.md`
- `docs/architecture-map/TREES.md`
- `docs/architecture-map/index.html`
- `docs/architecture-map/model.json`
- `docs/superpowers/specs/2026-09-26-one-engine-sector-lenses-design.md`
- `scripts/lenses/bench.py`
- `scripts/lenses/coverage_report.py`
- `scripts/lenses/draft_lens.py`
- `services/api/server.py`
- `services/data/context/bundle_builder.py`
- `services/data/context/lenses.py`
- `services/scheduler/python/scheduler.py`
- `tests/unit/test_lens_scripts_pr032.py`
- `tests/unit/test_lenses_pr032.py`
- `tools/architecture_map/model/curated/modules/M02-data.yaml`
- `config/lenses/`: README.md and 25 lens files (agri_food, agri_inputs, building_products, capital_goods, cement, construction_infra, consumer_durables, defence, electronics, fmcg, healthcare_services, hospitality_travel, insurance, internet_platforms, logistics, media_entertainment, metals_mining, oil_gas, paper_packaging, pharma, real_estate, retail, specialty_chemicals, steel, textiles_apparel)

## PR-032-C1: the coverage read (Sat 28 Nov 2026)

- **Who and when:** autopilot `1128-1229-p4` (Opus at xhigh), at the owner's word of 28 Nov ("run
  the PR-032 coverage", CLAUDE.md section 9). The card's command ran at **12:30:18 IST**:
  `railway ssh "cd /app && python -B scripts/lenses/coverage_report.py"` (project
  carefree-renewal, production; deployed `2b5cc4c`, which carries PR-032 as `2db3347`). One
  follow-up read at the owner's standing word (CLAUDE.md section 9): the script's own `gather()`
  over the same files, naming the dives without a lens and the labels of the dives whose graph is
  unknown. Both read files only; nothing was written, sent or spent. Raw output:
  `analysis_data/pr032/c1_coverage_2026-11-28.txt` and `c1_extra_2026-11-28.txt` (ignored).
- **Timing:** the read fell on the minute the Saturday discovery job starts (12:30 IST), so it holds
  no dive of 28 Nov. `dives.jsonl` gave no rows: PR-017's seed comes with that run (`PR-017-W1`).

**The read.** Dives since Sat 3 Oct (8 weeks), one per stock and day: **127** (shelf events 69,
dive memo 58, `dives.jsonl` 0). **General path 53**, sector paths 19, graph unknown 55 (not
counted, by design).

**Covered by a lens: 49 of 53 (92%)**; 51 of 53 have a Yahoo label. **Target 80%: met, n 53**
(30 or more, so it can be judged). 16 of the 25 lenses were used:

| Lens | Dives | Labels seen |
|---|---|---|
| pharma | 8 | Drug Manufacturers - Specialty & Generic 6, Biotechnology 1, Drug Manufacturers - General 1 |
| specialty_chemicals | 6 | Specialty Chemicals 5, Chemicals 1 |
| textiles_apparel | 5 | Textile Manufacturing 5 |
| retail | 4 | Luxury Goods 3, Internet Retail 1 |
| fmcg | 4 | Beverages - Wineries & Distilleries 2, Household & Personal Products 2 |
| oil_gas | 4 | Oil & Gas E&P 2, Oil & Gas Refining & Marketing 1, Utilities - Regulated Gas 1 |
| steel | 3 | Steel 3 |
| capital_goods | 3 | Specialty Industrial Machinery 2, Electrical Equipment & Parts 1 |
| healthcare_services | 3 | Diagnostics & Research 1, Medical Care Facilities 1, Medical Instruments & Supplies 1 |
| logistics | 2 | Marine Shipping 2 |
| metals_mining | 2 | Other Precious Metals & Mining 2 |
| defence, consumer_durables, electronics, media_entertainment, real_estate | 1 each | Aerospace & Defense, Consumer Electronics, Electronic Components, Entertainment, Real Estate - Diversified |

**The 4 general-path dives without a lens**, all dived before FIX-026 began naming sector keys
(deployed 10 Nov):

- LIQUID1 (10 Oct, no label): the liquid ETF, since dropped as "not a company" (HANDOFF-archive).
- LAURUSLABS (7 Nov, no label; from the dive memo, so neither a shelf idea nor a cached profile
  names it).
- MUFIN (24 Oct, Credit Services) and UNIONBANK (31 Oct, Banks - Regional): Yahoo "Financial
  Services" labels, which the bank graph takes (`graph_guess`; decision 9). Both were filed
  "generic" before FIX-026; PR-033 found UNIONBANK active and unnamed. They get the default lens.

**Industries without a lens to write: none.** The only labels on the default lens belong to the
native graphs, so the card's "below 80%" step (draft the named industries' lenses) does not apply.

**F3, misspellings: none seen.** Every label with a lens matched its file exactly. The 8 labels
that fall to the default lens are all labels of the native graphs: Banks - Regional, Credit
Services, Capital Markets, Mortgage Finance (Financial Services: the bank graph); Information
Technology Services, Software - Application, Software - Infrastructure (the IT graph); Auto Parts
(the automobile graph).

**The 55 dives of unknown graph** (all from the dive memo: stocks dived 24 Oct to 21 Nov that
never reached the shelf, so no shelf idea gives the graph): 27 have no label; 14 carry labels of
the native graphs (Financial Services 9, IT 4, Auto Parts 1); 14 have a lens. So no labelled dive
that could be on the general path lacks a lens. Bounds, not the card's figure: counting the 14
with a lens as general path, 63 of 67 (94%); counting the 27 unlabelled as well, 63 of 94 (67%).
The second bound is a limit of this read, not a lens to write: a stock with no label gets
today's wording whether lenses are on or off, and only a label closes that gap.
(Corrected 24 Dec: its macro search does change with lenses on; the other three stay.)

**What this does not show:** that a lens search finds better evidence or that conviction improves
(the bench, `PR-032-B1`, then PR-017's grades), nor how many general-path bundles will carry a
label at dive time (the bundle reads the peers step's cached profile; BACKLOG B-60). The bench's
rows record the lens each bundle itself used (`bundle.lens`), so a `none` among its 20 labelled
stocks would show a bundle that missed its label.

**Next for this card:** BACKLOG B-62 (the bench's NSE prefetch), then `PR-032-B1` at the owner's
word of 28 Nov, best after `PR-043-W2` (Fri 4 Dec; B-61). `lenses.enabled` stays off until the
owner's word after the bench.

## PR-032-B1: the bench (started Thu 24 Dec 2026)

- **Who and when:** autopilot `1224-1757-p14` (Opus 5.6 at xhigh), at the owner's word of 28 Nov ("run the PR-032 bench",
  CLAUDE.md section 9). `PR-043-W2` was read on 22 Dec; the day's review had ended at 17:17 IST; this phase changed no setting.
  Deployed commit `00999d5`.
- **The plan, which calls nothing:** 20 stocks from 20 industries (the card asks for 8), each with a lens; about 120 Serper
  searches, 40 Tavily pages at most, 80 calls of the analyst's model (mimo-v2.6-pro, production's own); the run stops at 3x.
- **Checked before spending:** the bench's composite still follows the aggregator's rule after FIX-043 (a dimension marked "no
  data" is errored, and both leave errored ones out).
- **Started once, 17:58 IST,** detached in the container. The first stock (LAURUSLABS, 102 s) was looked at only to see that the
  capture works: three queries caught in both arms, all four composites on 8 dimensions, NSE answered. Its on-industry count was
  1 of 15 results in A and 9 of 15 in B; nothing else was read before this was written.
- **Limits, written before the outcome was known:**
  1. The on-industry words come from the lens's own KPIs and news words, and the lens's searches use some of the same words. So
     part of any rise is built in: it shows the searches return what they ask for, not that the evidence is better.
  2. 20 stocks are under 30: enough for the rule fixed in advance, not for a wider claim.
  3. From 26 Dec half the deep dives also read Exa's excerpts (PR-044). No arm here has them.
- **Result:** the section below. The rows are in `analysis_data/pr032/bench-2026-12-24/` (ignored).

## PR-032-B1: the result (read Thu 24 Dec 2026, 19:45 IST on)

Read by autopilot `1224-1945-p17` (Opus 5.6 at xhigh), a session that neither built the story nor started the bench. The run ended
at 18:36 IST with exit 0: 20 of 20 stocks, 0 errors, every one on a lens file (none on the default). `summarise` over the raw rows gives the saved
summary exactly, and a separate count of the share and the composites agrees. **[M]** measured, **[I]** inference.

**The rule's outcome: B and C ready** (the lens searches and the industry note).

| Rule | Needed | Found | n |
|---|---|---|---|
| On-industry share, B against A | +20 points | 8.3% (25) to 45.7% (137): **+37.3 points** | 300 results an arm, 20 stocks |
| Mean usable results, B not below A | each of 4 calls | 5 and 5 in the three searches, 1 and 1 for the page: **equal** | 20 stocks |
| The note alone, mean abs(C - B) | at most 0.05 | **0.019** (largest 0.049) | 20 stocks |

**Context the rule does not read [M], n 20 each:**

- Conviction moved by 0.029 on average with the searches (B - A) and 0.024 with both (C - A). Two runs on the same evidence
  differ by 0.009 (A2 - A). So the lenses do change the score, by about three times the run-to-run noise.
- Direction: the searches alone raise it a little (+0.012 on average, 15 up, 5 down), the note lowers it (-0.012, 5 up, 15 down);
  together -0.001. The lenses do not make the analyst more bullish as a whole.
- Verdict changed for 3 of 20 with both (CEIGALL and ETERNAL to BUY, ABDL to NEUTRAL). Two runs on the same evidence changed 2 of 20,
  CEIGALL and ETERNAL again: both sit at the edge of the band. Only ABDL's change is beyond that.
- The macro score moves most (0.110 against 0.014 between two equal runs): its search is the one whose subject changes.
- Results found by both the sector and the macro search: 0 in A, 3 in B.

**Read by eye and counted, because the rule could miss it [M]:**

- *Does the lens's company search lose the company?* It looked so for LAURUSLABS (titles naming it: 5 of 5, then 1 of 5; Alembic Pharma
  came instead). Over all 20: 76 of 100 titles name the company in A and 77 in B. Four stocks have fewer, eight more. SHREEJISPG goes from
  0 of 5 (ITC Hotels, Aegis Logistics) to 5 of 5. No loss overall.
- *Do loose lens words carry the rise?* Some are weak ("against", "average", "added", "product"). On titles alone (snippets were not kept): 12 of 300
  in A and 64 in B; without the weak words 12 and 62. The rise does not come from them. On titles alone it is 17 points, but the rule counts title or snippet.
- *Misses in B:* FINEORG's sector search brought US trade pages, and METROPOLIS (a laboratory chain) is asked about hospital beds,
  because one lens covers both. A narrower lens for laboratories is a later choice, not a fault of the rule.

**What this does not show:** that the evidence is better or that picks earn more. Part of the rise is built in, since the searches ask for some of the words
counted (limit 1 above), and 20 stocks are under 30. Only the grades after a switch-on can say more; each analysis records its lens.

**The page extract, reported and not changed:** 19 of 20 pages are longer than the 600 characters used (median 1,456, 5 over 2,000).
Lens words: 30 in the first 600, 48 in the first 2,000; pages with none: 5, then 1. Filed as BACKLOG B-352.

**Decisions (this phase):**

1. **The setting stays off, and the story is `blocked` on the owner's word,** not `done`: CLAUDE.md section 9 keeps this switch
   for the owner "after the bench", and that line leaves the file by itself once the story is `done`.
2. **Recommendation: switch both on.** The rule fixed in advance passed on every part, and `lenses.enabled: false` undoes it.
3. **B-61 closed:** `PR-043-W2` was read on 22 Dec with the lenses off. The same question for PR-044: its Exa search reuses the company
   search's query, so a switch-on changes both halves of its trial at the same time and the comparison stays fair [I]. Its rows before and after the
   switch would hold two wordings; a switch live before Sat 26 Dec 12:30 avoids even that.

No code changed in this phase, and nothing was run in production.

## Switched on (Thu 24 Dec 2026)

Built by autopilot `1224-2225-p1` (Sonnet 5.6), light: one setting the owner authorized. The owner's words, in a manual chat at about
22:25 IST (autopilot inbox): "switch the lenses on". Accepted without a fresh-session review.

- **Base** `7f612865`; code `ab9263a9` and `22de4783` (the check's findings); diff digest
  `git diff 7f612865..22de4783 | sha256sum` = `4cf23bb1342974ad51ab23361fac9a961a972ab3762cea2bca7258d23b15baf0`.
- **Proof:** `proven  PR-032: fails without the change (1 failed, 73 passed), passes with it (294 passed)`.
- **Suite** (guarded, on `22de4783`): PASS, both steps, 23:19 IST (browser step 62 passed). The map check and `check_kt_docs.py` pass.

- `config.yaml` `lenses.enabled: true`; the suite keeps lenses off unless a test switches them on (`tests/conftest.py`).
- Tests: `test_the_setting_ships_on` failed with the setting off and passes on; one new test reads lenses and PR-044's excerpts in
  one prompt, the pair Saturday 26 Dec runs for the first time.
- **The switch date** is the day the deploy lands (the push after 25 Dec 00:10 IST). Days before and after are read apart.

**Opus check (xhigh), findings:** no code fault. Fixed: a section of TECHNICAL_DESIGN and the design spec still said off; a comment
in the script test; the dates say "in the code". Not fixed, recorded here:

- **The bench did not measure two buy inputs.** Its conviction and verdict are the composite and its band (`bench.py` leaves out the
  aggregator's model call). In production that call's `final_score` is the shelf's conviction (the 0.55 floor, the buying order, the
  SWITCH gap) and a buy also needs its verdict BUY. So "0.019", "3 of 20 verdicts" and "not more bullish" say nothing about them.
  `PR-032-W1` reads them.
- **Held stocks see one jump until the 1 January forecast:** the frozen forecast scores were made with lenses off, and the macro
  score moved by 0.10 or more on 13 of 20 bench stocks (0 of 20 between two equal runs). The feedback agent may change the remaining
  forecasts' confidence, which SWITCH reads. The size is inferred, not measured.
- The default lens and the no-label path were not benched (all 20 had a lens file; 4 of 53 general-path dives did not).
- The Tavily page cache is keyed by query text and month, so a general-path stock is fetched once more this month. Serper is unchanged.

## Production: `PR-032-W1` (30 Dec 2026)

Autopilot 1230-0101-p9, read-only. Deploy that carries `22de4783`: 02:03 IST, 25 Dec (`faf433b`).

- **Passed:** the 26 Dec run's 17 general-path dives each have a lens file's id or `default` in `section_provenance`; the run log says
  `general-path dives 17: lens 17, default 0, no label 0; lenses.enabled on`; none of the kept engine's 70 queries says "generic"; no
  `lens files NOT loaded`.
- **Missed:** December's Tavily use is 424 of 500 on 29 Dec (the pass line was under 400). The daily rate did not rise with the lenses
  (BACKLOG B-406). So the watch is recorded as failed on this line alone.
- **(3), the two buy inputs the bench did not measure** (general-path rows of `verdict_shadow.jsonl`; different days and stocks, so no
  controlled comparison):

| | 11 to 24 Dec (before) | 25 to 29 Dec (after) |
| --- | --- | --- |
| Rows, stocks | 273, 58 | 101, 49 |
| Model's score less the composite, mean | -0.0086 | -0.0044 |
| Same, mean size | 0.0094 | 0.0063 |
| Model says BUY | 168 (61.5%) | 72 (71.3%) |
| Composite says BUY | 256 (93.8%) | 94 (93.1%) |
