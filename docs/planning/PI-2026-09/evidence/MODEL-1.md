# MODEL-1: every tier to DeepSeek V4.1 Flash 1214, each behind its own gate

Lane: **decision path** (the analyst's scores set what is bought). Branch for the code: `story/MODEL-1`.

## Phase 1, 23 Dec 2026 (autopilot `1223-1245-p9`, Opus 5.6): design and gates, nothing built or run

`PR-012-W1` passed on 22 Dec, so the card's "not before" is met. Read-only production counts were
taken at the owner's standing word (CLAUDE.md section 9). No paid call was made.

### What was found

- **The card's replay covers half of the reasoning tier's decision.** `scripts/fix042_replay.py`
  replays the aggregator on stored reports. The analyst's composite sets the bound verdict
  (`verdict_from_composite`), and its inputs are not stored (`llm_calls` keeps counts, no text).
  So the reasoning gate gets a second part, R2 below. This adds to the card; it replaces nothing.
- **The chat fallback follows the reasoning tier** (`services/api/routes/ui_data.py:3463-3468`). If
  reasoning moves to 1214 with fast, chat loses its other-vendor fallback. The card keeps mimo there,
  so the move needs a setting of its own, `llm.model_chat_fallback` = `xiaomi/mimo-v2.6-pro`.
- **Calls in production, 21 days to 23 Dec** (`llm_calls`, all callers):

| tier | caller (calls) |
|---|---|
| reasoning, mimo | unified_analyst 942 · aggregation 942 · FeedbackAgent 724 · thesis_reviewer 350 (44 recorded as failed) · bare_judge 55 · investment_case 23 |
| bulk, v4-flash | dossier_curator 851 · portfolio_narrator 427 · ipo_extract 367 · price_interpolator 113 · question_researcher 108 · macro_reviewer 78 · event_ingestor 52 · prompt_enhancer 43 · ipo_narrate 36 · weekly_review 6 |
| fast, 1017 | preopen_check 16 (the chat has no row under a caller of its own in this count) |
| own model, 1017 | company_events 205 · plain_reasons 20 · morning_brief 18 |

- **Stored inputs:** stocks with a report in the last 30 days: automobile 22, banking 23, IT 9,
  renewable 4, generic 103. 56 dossiers. IPO research folder `data/ipo/research` present (its
  documents not counted). Serper balance 70,315.

### The gates, written before any run

Arms: `now`, `now2` (today's model twice), `new`, `new2` (1214 twice), all with today's call
settings; for reasoning also `low` (1214 with `reasoning: {"effort": "low"}`). A **change rate**
is the share of stocks on which two answers differ. *Noise* = `now` against `now2`. *New* = the
mean of the four pairs (`now` or `now2`) x (`new` or `new2`). **D = new - noise.**

**Reasoning** moves only if R1 and R2 both pass:

- **R1, stored reports** (the card's replay): the aggregator on up to 20 newest stocks a path, with
  production's current prompt. Measures: the model's verdict in or out of BUY; `final_score`
  across 0.55.
- **R2, the whole chain:** up to 12 stocks a path from R1's sample. Each stock's bundle is fetched
  once and its prompt frozen; each arm then runs the analyst and, on its own scores, the
  aggregator (weights: the stored report's). Measures: the bound verdict in or out of BUY; the
  model's verdict in or out of BUY; `final_score` across 0.55. At most 3 Serper searches and 1
  Tavily page a stock.
- **Pass, for each part:** (a) `new` + `new2` have no more unusable answers than `now` + `now2`
  (for the analyst, a missing or unreadable dimension counts too); and (b) for every measure,
  D is at most 0.05 and the one-sided 95% bootstrap lower bound of D (stocks resampled, fixed seed)
  is at most 0. The card says "within mimo's own noise"; the 0.05 and the bootstrap are this
  phase's reading of it for samples this small, and the reviewer judges them.
- Reported, not gated: mean score shift, BUYs gained and lost, output tokens, latency.
- `low` is judged by the same rule only if `new` fails.

**Fast** moves only if both pass:

- **Chat:** `scripts/model_bench.py`'s 4 questions x 3 tries on 1017 and 1214. 1214 has no more
  broken answers, invented sources, bracketed headlines or skipped tools than 1017, and no turn
  over the chat's 45 s.
- **Pre-open shock check:** the live context and three written ones with a known answer (a crash, a
  calm night, a rally) x 5. Every 1214 answer parses with `require_parameters` on, and it gets the
  written ones right (direction, and the side of the shock threshold) at least as often as 1017.

**Bulk** moves only if all three pass (arms: v4-flash twice, 1214 twice):

- **Ticker resolver:** 60 company names drawn by a fixed seed from NSE's cached listing; the
  listing's symbol is the truth. 1214 right at least as often as v4-flash.
- **Dossier distillation** (`distill_dossier`, in memory, on the stored dossiers): no more unusable
  answers, and no more signature ids or fold dates that the dossier does not hold.
- **IPO extraction** (`extract_document`, up to 60 stored documents): no more unusable answers, and
  its numbers agree with the corroborated ones at least as often.
- Supporting, already measured: 1214 agreed on 134 of 153 labelled events, v4-flash on 108.

**Explain, brief and events** have passed (the 15 Dec bench, [MODEL-1-bench.md](MODEL-1-bench.md)).

Not gated by a replay: FeedbackAgent and thesis_reviewer (the 15 Dec battery only), the case, the
bare judge, and the other bulk jobs. The production watch reads their failure counts by caller.

### Build sheet

1. `scripts/tier_replay.py`: `reports` (R1), `bundles` (fetch and freeze), `chain` (R2), `shock`,
   `bulk`, and `judge` (the rule, from the rows, offline). One JSON row an answer, no ticker in
   what is printed. Reuse `select_sample`, `StoredOutput`, `prompt_blocks`, `unusable` from
   `scripts/fix042_replay.py`, `quiet_run` from `scripts/role_bench.py`, and `spend_cap`.
2. An arm is a proxy put on `_client` that sets `model` and `extra_body` on `create`. Do not patch
   `settings`: calls run in threads.
3. Call `_build_prompt` / `_call_llm` / `_parse_all` (analyst) and `P.build_prompts` / `_call_llm` /
   `_parse` (aggregator), never either `run()`: those write telemetry and verdict-shadow rows.
   Repeat the analyst's fence strip and salvage.
4. Before the run, check what `build_sector_bundle` and `_prefetch_nse_data` write (known: the
   Tavily month cache and the API-usage counter). `model_bench.py` needs 1214 in `PRICES`, a
   try count and `quiet_run`.
5. Tests first: the rule by hand-worked rows, the proxy, R1's prompt equal to `run`'s, no write.
6. Run detached in production as FIX-042's replay was (its receipt, "What ran"), 10:00-16:00 or
   20:00-22:45 IST, plan first. Raw rows stay in `analysis_data/model1/`.

**Then, for each tier that passes:** `config.yaml` (tier comments at the top, `model_*`,
`cost_rates`, `advisor.narrate_model`, `events.model`); `settings/base.py:31-33` and
`_DEFAULT_COST_RATES`; the chat fallback setting; `tests/unit/test_llm_cost.py`,
`test_role_models_pr012.py`; a dated line in `config/decision_changes.yaml`; the documents that name
the models (CODEBASE, README, PRODUCT_MAP, ARCHITECTURE, AGENTIC_DESIGN, RL_DESIGN,
CHAT_ARCHITECTURE, modules M1, M3, M5, M7, M9); the map and Atlas rebuilt; a watch.
A tier that fails stays, with its counts here.

## Phase 2, 23 Dec 2026 (autopilot `1223-1250-p10`, Opus 5.6): the replay script, nothing run

`scripts/tier_replay.py` and its 38 tests are on `story/MODEL-1` (`5e2dc2cc`). No paid call, no
production write; production was read twice for counts, folder sizes and setting names, at the
owner's standing word. The gates above are unchanged.

**It runs in a private copy, which replaces build sheet 3 and 4.** `prepare` copies `/app` and the
data the parts read to `/tmp/model1/app` (databases through SQLite's backup; users, chats, portfolio,
backups and logs left behind). Every other part refuses to start outside such a copy, with a data
path that leaves it, or with an email, push or Healthchecks key set. So the product's own
`UnifiedAnalyst.run` and `SignalAggregator.run` are called as they are, and their log and
verdict-shadow rows land in the copy. The replay's calls therefore do not show in production's call
log; each row keeps its tokens, and `judge` adds them up.

**Read into the gates before any run** (the reviewer judges these too):

- A failed call, or an analysis with no scored dimension, is an unusable answer and gives no
  verdict: its stock is left out of that measure. An aggregator answer the parser falls back on
  counts as unusable and as what production would store (0.5, NEUTRAL).
- An analyst answer with one or more missing or unreadable dimensions counts once. "No data" is an
  answer, not a fault.
- An answer never asked for (the cap, a crash) means the part is incomplete: no pass.
- `low` runs once a stock, so it is held to today's unusable answers per arm, not to their sum.
- **Resolver:** the cached listing holds symbols without names, so symbols are drawn from it (EQ
  series, fixed seed) and each name is Yahoo's long name. No web search rescues a wrong answer.
- **Distillation:** the stored dossiers that hold an observation, at most 60 by the fixed seed.
- **IPO:** 60 documents drawn by the fixed seed from issues with a corroborated number (production:
  54 issues, 838 documents, 289 such numbers). "Agree as often" is a count over the same documents,
  within the product's own 25% tolerance, so a number left out counts against a model.
  The stored numbers came from today's bulk model, which favours it.

**Checked:** the 38 tests pass; so do the 44 of FIX-042's replay and the spend cap, which it uses.
Nine deliberate breaks of the script were tried: the tests caught eight; the ninth (the 0.05 limit
removed) got a case of its own, which fails without the limit. Broad-except guard OK. **Not done:**
the full suite, the proof, the map (`generate.py`, Atlas) and a run in production.

## Phase 3, 23 Dec 2026 (autopilot `1223-1301-p11`, Opus 5.6): the run started; fast passes, bulk fails

**The run.** Production, in the private copy `/tmp/model1/app`, from 13:04 IST; plans printed first, then a paid trial of
25 aggregator calls (its rows are in `/tmp/model1/trial`, not in the results). Production's variables pin no model.
Four chains side by side, each with one maths thread. `shock`, `chat`, `resolver`, `distill` and `ipo` ended with
exit 0 and no failed job. `reports` (365 answers) and `bundles` then `chain` (490 calls) were **still running** at the hand-over.

**A bug the plan showed:** `distill` found no dossier; they sit one folder deeper than the script looked. Fixed with a
test that saves one through the product's store (`1beb2bd3`). The part ran on the fixed script (`76feae6d`), the others on `a6400737`;
only that line differs.

**Results by the gates as written** (`judge`, rows in `analysis_data/model1/`):

| part | today | 1214 | gate |
|---|---|---|---|
| shock check, written nights right | 15 of 15 (1017) | 15 of 15; all 20 parse | pass |
| chat, 12 turns each | 0 broken, 0 skipped tools, 0 bracketed, 1 invented source; slowest 8.8 s | the same counts; slowest 10.1 s | pass |
| resolver, right of 120 | 56 (v4-flash) | 28 | **fail** |
| distillation, unusable of 112 | 9; 527 dates or ids the dossier does not hold | 69; none | **fail** |
| IPO, numbers agreeing (120 answers) | 116; 0 unusable | 117; 0 unusable | pass |

- **Fast passes. Bulk fails two of three, so it stays on v4-flash.** Every unusable distillation of either model
  ended at the call's 900-token limit: 1214 writes longer. The limit was not raised to make it pass: the gate was fixed first (B-335).
- The resolver has no web search here, so 56 of 120 is not production's rate; only the comparison counts.
- `low` was cut at 2,048 tokens in all 5 trial answers, so expect it to fail too.
- **Reasoning has no result yet.** `judge` on a part still running prints figures; they are not a result.

**Built on `story/MODEL-1` (`6400d4cf`), parked, not finished:** fast, `advisor.narrate_model` and `events.model` on 1214 in
`config.yaml`, `base.py` and the chat's own literal; 1214's list price of 23 Dec ($0.019 and $0.13); the documents; the
benches' lists; `tests/unit/test_model_tiers_model1.py`. 197 tests of the files touched pass. 1214 has 67 hosts today (22 on
15 Dec); 4 do not promise `response_format` (1017: 3 of 61).

**Owed:** the reasoning result; `config/decision_changes.yaml`; the map's sources, `generate.py` and both pages; the
watch; the full suite; the proof; the fresh review.

## Phase 4, 23 Dec 2026 (autopilot `1223-1508-p1`, Opus 5.6): reasoning judged, it stays; the build but for the suite

The last three parts ended with exit 0 and no failed job: 365 aggregator answers on 73 stocks, 245 chain answers on 49. No row is missing
and every arm of a stock got the same prompt. `judge`, by the gates as written (`now` = mimo twice, `new` = 1214 twice):

| part | measure | 1214 against mimo | mimo against itself | D (limit 0.05) | lower bound (limit 0) | |
|---|---|---|---|---|---|---|
| R1, aggregator | model's BUY | 5.5% | 4.1% | 0.014 | -0.021 | ok |
| R1 | over 0.55 | 3.4% | 2.7% | 0.007 | -0.021 | ok |
| R2, whole chain | bound BUY | 14.3% | 8.2% | 0.061 | -0.010 | **fail** |
| R2 | model's BUY | 17.3% | 6.1% | 0.112 | 0.031 | **fail** |
| R2 | over 0.55 | 17.3% | 6.1% | 0.112 | 0.031 | **fail** |

- **Reasoning stays on `xiaomi/mimo-v2.6-pro`.** Neither model gave an unusable answer. `low` fails both parts (42 of 73 answers cut off).
- **Checked by a second count** written without the judge's code: the same figures.
- **Why:** 1214's analyst scores 15 of 19 dimensions lower on average, five of them by 0.05 to 0.08; both its runs agree on turning 5
  stocks' model BUY off and 1 on. The aggregator alone is level (B-337).
- The chat's fallback follows reasoning, so it is still another vendor and needs no setting of its own.

**Built** (`3f9ac10a`, after main was merged in as `5758df77`): the reasoning result in `config.yaml`'s tier notes and a test that pins the
tier; `config/decision_changes.yaml` (24 Dec); the map's sources, `model.json`, TREES and both pages; M1 and M7 (the bench of 15 Dec beside that of 9 Dec).

**A defect of this branch, found and fixed:** `tier_replay.main` turns logging off for its process, and its test left it off for every test
after it (`test_second_search_pr044` failed when run later). A fixture puts it back; without it that test fails, with it 104 pass.

**Checks:** 506 tests of the files that touch the map, models and costs pass; the broad-except, watch, resume and documents checks are OK.
**Owed: the full suite, the proof, the self-review of the whole diff** (this phase read all of it before the last commit), then the fresh review.

**For the fresh review:**
- The date in `decision_changes.yaml` is 24 Dec, right only if this is pushed in that night's window. Set it to the first day live.
- PR-044 also changes half the deep dives from 26 Dec and has no line there. Decide whether it needs one.
- On acceptance file the watch `MODEL-1-W1`: read-only, two weekdays after the deploy. `llm_calls` by caller on 1214 (`preopen_check`,
  `company_events`, `plain_reasons`, `morning_brief`, the chat): at most 1 failed call in 20 for each; the brief uses the model's words on at
  least 3 of 4 days; no `preopen_check` answer that does not parse; no NSE filing read high and negative that is routine.
- PR-025 was held until this is done: offer it to the owner then (inbox, 22 Dec).

## Phase 5, 23 Dec 2026 (autopilot `1223-1527-p2`, Opus 5.6): suite, proof, self-review; ready for the fresh review

- **Branch:** `story/MODEL-1` at `410c9940` (main merged in; the merge brought records only). Review `git diff main...story/MODEL-1`: 28 files.
- **Full suite** on `410c9940`, through the guard, 15:28 to 16:07 IST: 11,158 passed, 5 skipped, 1 expected failure; browser step 62 passed;
  peak anon 1,907 MB; exit 0.
- **Proof:** "proven MODEL-1: fails without the change, passes with it (45 passed)"; 0 not proven. That failure is a collection error, so
  the switch was tested apart: `test_model_tiers_model1.py` on main's code fails 2 of 6 (the model each role runs, 1214's price); the
  other 4 hold on both sides (code defaults equal the config, the chat's two literals, another vendor as fallback, zero tokens).
- **Self-review of the whole diff** by the session that finished it (phases 1 to 4 were other sessions): nothing to fix. Checked: the figures
  in `config.yaml` against the rows and the 15 Dec bench; `judge` run again offline on the stored rows gives phase 4's table; the old
  model's name is left only in history, notes on rejected models, its rollback price, the walk-through dated 26 Nov and tests' constants.
- **Looked for because 1214 writes longer** (it lost the bulk gate that way): none of its 12 chat answers was cut (largest turn 476 output
  tokens; the limit is 700 a call); all 20 shock answers parse within 300 tokens.
- **Guards:** broad-except, deletions, watches, resume, HANDOFF size: OK.
- **`/tmp/model1` in production is not deleted by hand** (step 5 of the resume file until now): it lies outside the volume (`/app/data`), so
  the next deploy replaces it with the container. Until then a reviewer can still use it.

The points under "For the fresh review" (phase 4) stand.
