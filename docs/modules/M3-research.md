# M3 Research engine: deep dive

Card [MOD-3](../planning/PI-2026-09/stories/MOD-3.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured in production by read-only reads on 1 Dec 2026, about 07:20 to 07:30 IST (deploy `e394416a`, commit `a1fab4c`). "30 days" is 1 Nov to that read. Counts, shares, durations and settings only |
| **[C]** | Read from the code at the commit that holds this file. The pipeline, prompts, sector paths, analysis stores, on-demand routes other than the chat's file, and the model client are the same at production's `a1fab4c` |
| **[L]** | Reproduced on the build box (Python 3.13; production is 3.11, whose `wait_for` reads the same way): the real classes, with every model call, network call and writer replaced by a stub |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

## Read this first: two faults on the buy path

| Card | In one line | Step |
|---|---|---|
| [**FIX-042**](../planning/PI-2026-09/stories/FIX-042.md) | The second model call, which writes the conviction score and the model's own verdict that every new position needs, told the model every stock is an Indian automobile stock with nine automobile analysts. 640 of 770 analyses were not. Its prompt now names each path's own stocks and dimensions (1.5) | invest |
| [**FIX-043**](../planning/PI-2026-09/stories/FIX-043.md) | A dimension the model says it has no data for is still scored, mostly above neutral, and counted. On the generic path 5 reports in 30 days (all older than the kept model verdict) read BUY only because of such dimensions | invest |

## 1. In one tree

```
M3 Research engine: one stock ─► one verdict
├── 3.5 Sector routing ..... which of five paths runs
├── 3.1 Orchestrator ....... resolve, weights, bundle (M2.2), record
├── 3.2 Unified analyst .... model call 1: every dimension scored 0 to 1
├── 3.3 Aggregator ......... weights ─► composite; model call 2 ─► words, score, verdict
└── 3.4 Decision gate ...... may this verdict be acted on?
```

**What makes this module hard to see:** one report carries **two scores and two verdicts**,
written by different things, and each decides something else.

| Field | Written by | What reads it |
|---|---|---|
| composite (not a report field) | code: weighted mean of the analyst's scores | the verdict's band; kept only in `verdict_shadow.jsonl`, or recomputed from the report's weighted scores **[C]** |
| `verdict` | code: the composite's band (hard bind), or `INSUFFICIENT DATA` from the gate | every screen; the doors for a new position; the review's grading **[C]** |
| `final_score` | **model call 2** | the shelf's floor of 0.55, which ideas rank first or are pushed out (`shelf.py:634`, `:648`); the watchlist's floor (`candidates.py:228`); and the forecast's starting confidence (`generate_forecast.py:212`), so **held stocks** too (below) **[C]** |
| `model_verdict` | **model call 2** | every **new position** needs it to be BUY too: the shelf, the SWITCH buy, idle-cash deployment (`shelf.py::verdict_wait`). A top-up of a holding needs both too (`candidates.py::top_up_wait`, filled in by the pipeline and applied by `advisor.py::decide`) **[C]** |

**How `final_score` reaches a holding** **[C]**: each forecast day's confidence is the score times a decay, less a
band penalty (`price_interpolator.py:299`), so the score sets how far confidence falls over the days
that remain. That slope is not itself a reason to sell: for a holding up 25% or more, TRIM fires when
the daily reviews have cut the days still ahead by 0.05 or more on average since they were issued
(`advisor.py::decide`). Top-ups are taken in order of confidence (`autopilot.py::_execute_buys`). No
TRIM has sold in production (read 25 Dec 2026).

**30 days at a glance [M]:** 770 analyses: generic 267, banking 166, automobile 130, IT 114,
renewable 93. Each made one analyst call and one aggregator call, both on
`xiaomi/mimo-v2.6-pro`. A run took 69.7 s at the median (90th centile 97.8 s, longest 237 s;
**714 of 770 took over 45 s**). The run logger prices a run at $0.0069 (median) and the 770
at $5.39, from configured rates.

### 1.1 Two ways in, and they differ

```
analyse()         jobs: daily review re-run, monthly forecast, re-forecasts, startup self-heal,
                  envelope generation for a managed stock, Saturday deep dives, paper lane
analyse_async()   people: POST /analyse, /ws/stream, the chat's analysis tool
```

| | `analyse()` (jobs) | `analyse_async()` (people) |
|---|---|---|
| The input | an NSE symbol (`exact_symbol=True`): no model is asked which company it is **[C]** | free text. A managed or tracked ticker is itself; anything else goes to a model (1.2) **[C]** |
| The sector path | the caller's: the managed record's, the shelf idea's, or the deep dive's route | `detect_sector` on the text as typed (1.3) **[C]** |
| Sector question | the deep dive adds one to call 1 | none |
| The aggregator call | in the job's own thread | **on the web server's event loop** (`base_orchestrator.py:153`) **[C] [L]** |

The last row means that while call 2 runs (24 s at the median, 40 s at the 95th centile,
185 s longest, over all 770 runs **[M]**) that worker answers nothing else. The server runs
2 workers (`Dockerfile:41`). The recording steps run there too, including a Yahoo price
request for the analysis log (`analysis_logger.py::_fetch_price`) **[C]**. In the
reproduction, a 20 ms heartbeat on the same loop stopped for the whole aggregator stub
**[L]**. B-127.

**Giving up does not stop the work.** The chat's tool waits 45 s (`ui_data.py:2150`) and
`/ws/stream` cancels when the last viewer leaves (`stream.py:117`). A cancel that lands while
data is fetched or the analyst runs cannot stop that thread: it finishes and is paid for,
call 2 never starts, and no score is saved **[C] [L]**. A cancel that lands during call 2
cannot act until it ends, and nothing after it waits, so the run is saved and returned even
past the limit **[C] [L]**. In 30 days **394 of 770 runs (51%) took over 45 s before call 2
began** (jobs' runs; the median was 45.5 s) **[M]**, so about half of the chat's new analyses
could be expected to be dropped **[I]**. The tool first returns any saved score, of any age,
with its date, and analyses only a stock with none **[C]**. No run in 30 days has a health
row without a run summary, so none was seen dropped **[M]**. B-126.

### 1.2 Which company (free text only)

```
typed text
├── a managed or tracked ticker ─────────────► itself, no model call
└── anything else ─► bulk model, asked to "identify ... the Indian automobile company"
    ├── answer complete and Yahoo prices it ─► used
    ├── otherwise ─► one web search ─► the model again ─► its answer is used UNCHECKED
    │               (no search results: the first, unverified answer is used)
    └── the call fails ─► the typed text itself becomes the ticker
```

The prompt asks for "the Indian automobile company" and names ten car and truck makers
(`backend/shared/prompts/orchestrator.py:23-34`); its system prompt, sent with it, says
"Respond only about Indian-listed automobile companies" (`:18`). After the retry nothing
verifies the ticker (`base_orchestrator.py:599-627`) **[C]**. In 30 days the model was asked in
146 runs, **all in the Saturday discovery job's hours before FIX-033's deploy** (23 Nov), when
its deep dives and paper lane still passed free text: 143 returned the symbol typed and 3
another one. **None since the deploy** **[M]**. So today it can only mislead a person who
types a stock the app does not track. B-125.

### 1.3 Sector routing (M3.5)

| Who asks | Where the sector comes from |
|---|---|
| review, forecasts, re-forecasts | the managed record |
| deep dive | `known_key`: managed record, then the ticker map, then a key an earlier analysis named; else `graph_guess` from Yahoo's industry (`sector_naming.py:104`, `:253`) |
| paper lane | the shelf idea's stored sector |
| `/analyse`, stream, chat | `detect_sector`: the ticker map (202 tickers, 21 keys) and a few name fragments, else generic. **It reads neither the managed record nor the shelf** (`sectors/__init__.py:13`) |
| `/analyse` with a `sector` in its request | whatever key the caller names, in place of the above (`analyse.py:26`, `:55`). The app's own Analyze box sends only the ticker |
| `run_schedule.py run-now` (hand-run only, B-8) | the automobile path for every ticker, without the exact-symbol flag (`scheduler.py:2023`) |

The key then picks a path (`registry.py::get_graph_sector`): four have their own
(automobile, banking_bfsi, it_sector, renewable_energy); the map's other 17 keys run generic
**[C] [L]**. The comment in `config/sector_toggles.json` says disabled sectors fall back to
automobile; they run generic (B-129).

**One stock can be scored by two dimension sets**, and score history keeps them in one list,
where readers take the newest. In 30 days 5 of 131 stocks were; 4 had their last generic run
on or before 21 Nov. One still is: managed as banking, with an old shelf idea filed `generic`
with no source for the key, so weekdays run the banking path and Saturdays the generic one.
Its verdict was the same at every change of path **[M]**. B-128.

### 1.4 The unified analyst (M3.2)

**In:** the bundle's text (M2.2): ten sections, each cut at 2,500 characters, the nine before the
dossier together at 18,000 and the dossier's digest after them; the system and user prompts of the path (`sectors/<sector>/prompts/unified.py`).
**Call:** reasoning tier, temperature 0.2, at most 6,000 output tokens, JSON mode with the
provider's reasoning off (`unified_analyst.py:493-515`) **[C]**.

**Retries are two layers** **[C]**:

| The error | The SDK (`max_retries` 2, its default) | The analyst's own loop (3 attempts) | Requests at most |
|---|---|---|---|
| rate limit, timeout | retries twice | retries twice more | 9 |
| HTTP 408 or 409 | retries twice | stops | 3 |
| HTTP 5xx, connection failure | retries twice | stops (`except APIError`, `:534`) | 3 |
| another 4xx | none | stops | 1 |

The failure text says "after 3 attempts" also when the loop stopped after one (B-27). The
120 s timeout is for each request (in the HTTP library it limits each wait for data, not a
whole answer), so there is no single cap on a run **[C]**. Longest recorded calls: 131 s in
30 days; 17 minutes since July (aggregator: 185 s and 30 minutes) **[M]**.

**Size [M]:** 6,435 input and 2,167 output tokens at the median; the largest output in 30
days was 3,356 of 6,000.

**How one dimension block is read** (`_parse_all`, `_parse_dimension`) **[L]**:

| The model's block | Result |
|---|---|
| `"score": "0.7"` | 0.7 |
| `"score": null` | errored, left out of the composite |
| no block for the dimension | errored, left out |
| a block with **no `score` key**, even `{}` | errored, left out (FIX-043) |
| `"score": "NaN"`, `true`, `"high"`, or 7 on a ten-point scale | errored, left out (FIX-043) |
| `"no_data": true`, or every sub-score named in `"no_data_sub_scores"` | errored `no_data`, left out (FIX-043) |
| a sub-score `null`, or not a number from 0 to 1 (`"N/A"`, 1.7) | that sub-score takes the dimension's score |

Eight empty blocks are therefore no analysis. Before FIX-043 they read 0.5 each and `NaN`,
`true` or 7 read 1.0; none of these shapes was seen: in all 1,070 saved full reports no
scored dimension is exactly 1.0, and none is 0.5 with an empty summary **[M]**. B-124.

A cut-off answer keeps the blocks that closed; the rest are errored. The warning says they
"degrade to neutral", but errored dimensions are left out, not counted as neutral **[C]**.

**"No data" is a field, and such a dimension is left out (FIX-043) [C].** The generic prompt
asks for `"no_data": true` on a dimension the bundle does not support; the four sector prompts
ask for the names of the sub-scores without data in `"no_data_sub_scores"`, and the dimension
is scored from the rest. A dimension so marked (generic), or whose every sub-score is named
(sector paths), is errored `no_data`: left out of the composite and counted missing by the
gate; the model's score for it is not kept. A part-named one keeps the model's score.

**Before FIX-043** every prompt said: with no supporting data, score 0.5 and add "no real-time
data for this dimension" to its risks, and the score was counted. What that did:

- **Generic, 30 days [M]:** 36 of 267 reports carried that exact phrase, on 72 dimensions.
  **68 were scored above 0.5** and 4 at 0.5. In **5 reports the composite reads BUY only with
  them**. One: 0.617 with, 0.450 without; six of eight dimensions carried the phrase, scored
  0.55 to 0.75. Had they counted as missing, 2 of 8 would have scored and the gate would have
  abstained.
- All 5 are from before PR-047, so the model's own verdict was not kept.
- **Sector paths [M]:** of 454 dimensions with the phrase, 346 have some sub-scores at 0.5
  (the phrase may mean only those), 97 have every sub-score at 0.5, and 11 none.
- **Other wording [M]:** the 526 exact phrases on all paths (72 + 454) are not all. Another 814
  scored dimensions say "no real-time data" in other words, 636 of them above 0.5. In all,
  1,340 of 5,763 scored dimensions (23%) carry it, and 191 of 770 reports on half or more of
  theirs.
- **How far leaving them out would move things [M]** (all paths, exact phrase, each counted as
  a whole dimension, which overstates the sector paths): of 207 reports with one, the band
  would change from BUY to NEUTRAL in 23 and to SELL in 5, **from NEUTRAL to BUY in 9**, and
  from NEUTRAL to a SELL in 11. 35 of the 770 would fall under the gate's half. Of the 28 BUYs
  that rest on them, 24 kept no model verdict, 3 had the model at NEUTRAL and 1 at BUY.
- **Not checked:** whether the data was truly absent. The bundle is not stored (section 4).

### 1.5 The aggregator (M3.3)

```
composite = Σ(score × weight) ÷ Σ(weight), over dimensions without an error
conflicts = every pair of scored dimensions 0.30 or more apart, listed in the prompt
call 2    ─► final_score, verdict, thesis, drivers, risks   (2,048 output tokens at most)
verdict   = the composite's band (hard bind); model_verdict keeps the model's own
```

| Band | ≥ 0.75 | ≥ 0.55 | ≥ 0.40 | ≥ 0.20 | below |
|---|---|---|---|---|---|
| Verdict | STRONG BUY | BUY | NEUTRAL | SELL | STRONG SELL |

**Default weights** (what production uses: `rl.learning_mode` is `observe` **[M]**). Each
path's weights name exactly its dimensions and add to 1 **[L]**.

| Path | Weights |
|---|---|
| automobile | fundamentals .18, sales_demand .15, risk_macro .13, valuation_catalyst .12, pattern_analysis .11, raw_materials .09, policy_regulatory .09, competitive_intel .09, sentiment .04 |
| banking_bfsi | fundamentals .25, risk .20, macro_policy .20, institutional .15, pattern_analysis .15, universe_setup .05 |
| it_sector | fundamentals .25, global_macro .20, risk_macro .15, peer_benchmark .15, pattern_analysis .10, sentiment .08, transcript_nlp .04, insider_smart_money .03 |
| renewable_energy | fundamentals .25, business .25, valuation .15, sentiment_policy .15, technical .10, risk .10 |
| generic | fundamentals .18, business .14, valuation .14, technical .12, macro .12, risk .12, management .09, earnings .09 |

**Each path's own prompt (FIX-042)** (`backend/shared/prompts/signal_aggregator.py::build_prompts`)
**[C]**: the system prompt names the path's stocks (`SECTOR_LABELS`) and lists the path's own
dimensions from `SECTOR_SPECS`, with their count. The automobile example (`sales_demand` against
`raw_materials`) and the `valuation_catalyst` extras are asked on the automobile path only. The
answer's shape no longer asks for the weighted scores the code ignored; it keeps every key the
parser reads.

**Before FIX-042, one prompt served all five paths:** "for **Indian automobile stocks**", "**nine
specialist agents**" listed, instructions reasoning with `sales_demand` and `raw_materials`, and an
answer shape repeating the nine keys with scores. A banking run really was sent this **[L]**.
In 30 days, **11 of 640 non-automobile reports** name an automobile-only dimension
(`sales_demand`, `raw_materials`, ...) in their resolved conflicts or top risks: banking 3, IT 5,
generic 3 **[M]**. FIX-042's paired replay (`scripts/fix042_replay.py`, 8 Dec 2026: 74 recent
reports, each sent the old prompt twice and the new one once) **[M]**: the new prompt moved
`final_score` by 0.005 on average (the old prompt's own repeat: 0.002), none crossed the 0.55
floor, 5 model verdicts changed (3 to BUY, 2 to SELL, all from NEUTRAL; the repeat changed 1),
2 old answers and no new one named another path's dimension, and answers were 24% shorter.

**The two verdicts disagree often.** Reports that kept a model verdict (since PR-047), 30
days **[M]**:

| Path | Band BUY | ... and the model says BUY |
|---|---|---|
| banking_bfsi | 22 | 20 |
| generic | 58 | 46 |
| automobile | 19 | 12 |
| it_sector | 4 | 4 |
| renewable_energy | 7 | 1 |
| **All** | **110** | **83** |

No report had a model BUY outside a BUY band. These counts do not show what caused the
difference. Over all 770 runs the two differed in 180 (23%, `verdict_shadow.jsonl`) **[M]**.

**When call 2 goes wrong** **[C] [L]**:

| What happens | The report |
|---|---|
| the call raises (after the SDK's 2 retries; no loop of its own) | none: a plain exception, not "no analysis" (section 7) |
| the answer is not readable JSON | **built anyway:** `final_score` 0.5, `model_verdict` NEUTRAL, `verdict` the composite's band, thesis "Aggregation failed: ...", one ERROR line |
| the answer is empty (read as `{}`), or JSON without the asked keys | the same, with an empty thesis and no line from the aggregator |
| valid JSON without `verdict` | `model_verdict` NEUTRAL by default |

Such a report cannot open a position: 0.5 is under the 0.55 floor and NEUTRAL fails those
doors. It is saved, gated and shown as a real analysis. Seen **2 times in 1,070** full
reports since 16 Oct: 4 Nov (empty thesis, generic) and 12 Nov (unreadable, renewable)
**[M]**. B-123. **The output cap is near, and has been reached:** the largest answer in 30
days was 1,945 of 2,048 tokens and 9 of 770 passed 1,800; since July 21 answers reported
2,048 tokens or more (11 exactly 2,048; the largest 13,436) **[M]**.

### 1.6 The decision gate (M3.4)

```
ABSTAIN if any
├── an essential section (fundamentals, technicals, peers_valuation) is neither ok,
│   cache_hit nor n/a
├── scored dimensions ÷ expected < 0.5
├── no dimension scored, or no section live ("hollow")
├── no description of the bundle, or the gate itself crashed
└── identity unresolved, or prices came from another symbol
else DEGRADED if anything else is short, else ACTIONABLE
enforce + ABSTAIN ─► verdict = INSUFFICIENT DATA; the old one is kept as withheld_verdict
```

(`decision_gate.py:123-232`, `data_health.py:118-160`) **[C]**.

- `final_score`, `model_verdict` and the dimension scores stay as computed; each reader that
  acts on them must check the gate first **[C]**.
- **The half-of-the-dimensions floor decided nothing in 30 days:** no run scored only some of
  its dimensions. One scored none (4 Nov, before CLEAN-005) **[M]**. The prompts ask for a
  score even without data (1.4), so a dimension goes missing only when its block cannot be
  read **[C]**.
- **30 days [M]:** actionable 762 (344 under `enforce`, 418 under `record` before it),
  abstain 7 (2 enforced), degraded 1. No essential section read `n/a`. The first reason of
  the analyses that abstained: technicals `AttributeError` 3 (B-18, in FIX-038),
  fundamentals empty 2, hollow 1, technicals empty 1.

## 2. Data it keeps

All paths are under `/app/data`, **on the volume**, unless said. Sizes **[M]** (MB = 1,048,576 bytes).

| Store | One row is | Read by |
|---|---|---|
| `scores.db` `score_history` (18.1 MB) | one finished analysis, with the whole report as JSON; naive UTC time. 2,149 rows; 1,070 hold a full report (from 16 Oct), the rest are a backfill without one | Home, watchlist, chat, history and analytics routes; **watchlist buy candidates** (the newest analysis before a close, whoever asked for it, `candidates.py:197`); investment cases, plain explanations, the exit shadow, the identity check **[C]** |
| `scores.db` `score_history_archive` | a row past a stock's newest 90 (1 row so far) | the watch that walks back from a trade (DATA-4); no other product reader found |
| `telemetry.db` `run_summaries`, `llm_calls`, `data_health` (11.6 MB, with M1's tables) | a run, a model call (no prompt or answer text), what a run received | the status page, cost rollup, watches |
| `logs/agent_calls.jsonl` (1.9 MB), `run_summaries.jsonl` (1.2 MB) | the same calls and runs, as files; the call line also has the run id | people |
| `logs/data_health.jsonl` (2.8 MB), `decision_gate.jsonl` (138 KB) | a run's inputs; an action the gate stopped or would have | people |
| `logs/analysis_rich.jsonl` (17.8 MB) | every analysis in full; closed months are in the bucket after 90 days | the daily figures; `scripts/ops/readable_analysis.py`, as plain text on request **[C]** |
| `rl/verdict_shadow.jsonl` (634 KB) | a run's composite, its band and the model's verdict | the shelf, for ideas from before PR-047; the monthly learning evidence (`learning_evidence.py:394`) |
| `rl/analysis_failures.jsonl` | an analysis that scored nothing. **Absent [M]:** none recorded since it began (20 Nov) | the status page's `analyses_failed_today` |
| `company_names.json` | a learned company name | the next run |
| In memory | the stream's shared run per ticker (`stream.py`) | lost on restart |

**The analysis log mislabels three things** **[C]**: every row says `"sector": "automobile"`
(`analysis_logger.py:133`); `model` is the **bulk** model, though both calls use the
reasoning one (`base_orchestrator.py:189`); and its price comes from plain `TICKER.NS`, not
the registry's symbol. B-129.

## 3. Logs it writes

Console lines reach the archive on the volume (LOG-1). No `print()` was found in the
pipeline, its stores or the bundle builder **[C]**.

| Level | Lines worth searching for |
|---|---|
| INFO | `Run <id> started`, `Resolved:`, `done in ... verdict=`, `[verdict_shadow]` |
| WARNING | `No analysis for`; `response truncated`; `dimensions excluded from composite`; `Ticker resolution failed`; `score history not written`; `[data_health]` when not ok; `[decision_gate] ... SKIPPED` |
| ERROR | `[UnifiedAnalyst] run() failed`; `[SignalAggregator] Parse error` (with the answer's first 500 characters); `decision gate failed ... abstaining` |

Every WARNING and ERROR in a run is also a row in `telemetry.db`'s `app_logs` with its run id
(`run_context`, `log_store.py`). Files and tables are in section 2; all survive a redeploy.

## 4. What it deletes

**One delete, and it archives:** a stock's analyses past its newest 90 move to
`score_history_archive` after each save (`score_store.py::prune_old_records`; listed in
[DELETIONS.md](DELETIONS.md), live in production since 30 Nov). A learned company name is
written into `company_names.json` over the old file (a cache, already listed there).

**Never written at all** **[C]** (now noted in DELETIONS.md):

- the bundle text and both prompts, so **what a model was shown cannot be read back**; the
  health row keeps only each section's status and source;
- the raw answers, apart from the 500 characters above;
- what the parser cuts: a summary past 1,200 characters, other text fields past 400, lists
  past 5 items.

## 5. When it runs

Times from KT section 9, IST. No job belongs to M3; others call it.

| Caller | When | Path |
|---|---|---|
| Daily review re-run (M4.2) | weekdays 16:30, **only for a miss day**: skipped when the direction was right and the price error under 0.5% | `analyse` |
| Monthly forecast (M4) | the 1st, 09:00 | `analyse` |
| Re-forecasts (shock checks), startup self-heal, envelope generation for a managed stock (added, or asked for) | on the event | `analyse` |
| Deep dives and paper lane (M6) | Saturday 12:30 job | `analyse` |
| `/analyse`, `/ws/stream` | a person; 10 a day for each member, the owner exempt (`auth.py::check_analyse_quota`) | `analyse_async` |
| Chat tool | a chat question about a stock with no saved score; **not counted in those 10** (`ui_data.py:2129`) | `analyse_async` |

## 6. Settings

Production: no environment variable overrides any model, token or timeout setting below;
`DECISION_GATE_MODE=enforce` and `RL_LEARNING_MODE=observe` are set **[M]**.

| Setting (`config.yaml` unless said) | Value | What it changes |
|---|---|---|
| `llm.model_reasoning` / `model_bulk` | `xiaomi/mimo-v2.6-pro` / `deepseek/deepseek-v4-flash` | calls 1 and 2 / free-text resolution |
| `llm.temperature`, `llm.max_tokens` | 0.2, 2048 | **the aggregator** (the analyst has its own cap) |
| `unified_analyst.max_tokens` | 6000 | the analyst's cap |
| `unified_analyst.section_max_chars` / `bundle_max_chars` | 2500 / 18000 | how much the analyst reads |
| `llm.timeout_seconds` | 120 | each model request |
| `rl.hard_bind_verdict_enabled` | true | `verdict` = the composite's band |
| `score_thresholds` | table in 1.5 | the bands |
| `decision_gate.mode` | repository `record`, **production `enforce`** | whether an abstain withholds |
| `decision_gate.min_dimensions_fraction` | 0.5 | the gate's floor |
| `observability.data_health_essential_sections` | fundamentals, technicals, peers_valuation | which sections can make it abstain |
| `observability.data_health_enabled` | true | the health row only; the gate computes anyway |
| `discovery.min_conviction` | 0.55 | the `final_score` floor for ideas |
| `sectors.generic_fallback_enabled` | true | unknown tickers and keys run generic |
| `config/sector_toggles.json` (in the image) | four paths on | which sectors have their own path |
| `agent_weights` (automobile), `generic_graph.agent_weights`; the other three paths' `AGENT_WEIGHTS` in their code | table in 1.5 | the composite. The Agents page's weight sliders reach no score (B-25) |
| `rl.learning_mode` | `observe` | default weights, not learned ones |
| `rl.agent_rerun_threshold_pct` | 0.5 | when the review skips its re-run |
| `scheduler.score_history_max_rows` | 90 | score history kept per stock |
| `analyse.daily_quota` | 10 | on-demand runs per member |

## 7. How it fails

| Failure | What happens | What alerts | What does not |
|---|---|---|---|
| The analyst call fails, or scores nothing | **no analysis:** no verdict, score or summary; the caller skips the stock | an `analysis_failures` row; 10 failed model calls in a row | |
| The analyst's answer is cut off | the closed blocks are kept; the rest are left out | a WARNING | the gate abstains only under half |
| A block has no score; `NaN`; a 0 to 10 scale | errored, left out | a parse-error line | |
| The model marks a dimension as having no data | errored `no_data`, left out; the gate counts it missing | the aggregator's WARNING naming the left-out dimensions | |
| The aggregator call raises | a plain exception: no score row and no `analysis_failures` row. `/analyse` answers 503; the monthly job records the stock as failed; **the daily review grades with the forecast's stored scores and verdict, with no gate check on a re-run** (`daily_review.py:408`, `:857`) **[C]** | a WARNING or ERROR line; the failed `llm_calls` row | no "no analysis" count; B-130. None seen in 30 days (every health row has a summary) **[M]**. Failed calls have rows only since 30 Nov (SA-035) |
| The aggregator's answer is unusable | a report with 0.5 and NEUTRAL | at most one ERROR line from the aggregator | nothing marks the report; B-123 |
| A deep dive's analysis raises | the stock is skipped, and the call still counts against the week's budget (`deep_dive.py:287`) | a WARNING | |
| A re-forecast's analysis raises | the current envelope is kept (`generate_forecast.py::regenerate_envelope`) | an ERROR, unless it was "no analysis" | |
| The analysis log fails to be built or its folder made | it is not guarded and runs after the score row is saved, so the caller gets a plain exception (`analysis_logger.py::log_analysis`) **[C]**, not seen | the caller's line | |
| The chat tool's run raises | the exception's text is handed to the chat model (`ui_data.py:2162`) | nothing | B-126 |
| The framing of call 2 before FIX-042 | scores moved by under 0.01, none across the 0.55 floor; 5 of 74 model verdicts changed (FIX-042's replay, 8 Dec 2026) | nothing | fixed by FIX-042 |
| The score row cannot be written | the analysis still returns | a WARNING | readers see the older row |
| The gate cannot be computed | abstain | an ERROR | |
| A person gives up while data is fetched or the analyst runs | the analyst is paid for; nothing saved | nothing | B-126 |
| A slow aggregator call on `/analyse` | that web worker answers nothing else | nothing | B-127 |

## 8. Check it in production

Read-only. Run from StockAgent. Databases open with `mode=ro`; nothing is imported from the
product (B-41). Counts and dates only.

```bash
# 1. The last day's analyses by path and health
railway ssh "cd /app && python -B -c \"import sqlite3; db=sqlite3.connect('file:data/telemetry.db?mode=ro', uri=True); print(db.execute('select sector, health, count(*) from data_health where ts >= strftime(\\\"%Y-%m-%dT%H:%M:%S\\\", \\\"now\\\", \\\"-1 day\\\") group by 1, 2').fetchall())\""

# 2. Reports built from an unusable aggregator answer (B-123; 2 on 1 Dec)
railway ssh "cd /app && python -B -c \"import sqlite3,json; db=sqlite3.connect('file:data/scores.db?mode=ro', uri=True); r=[(t[:10], 'empty' if not h else 'unreadable') for t,h,j in db.execute('select run_at, investment_thesis, report_json from score_history') if json.loads(j or '{}').get('agent_outputs') and (not h or h.startswith('Aggregation failed:'))]; print(len(r), r[-5:])\""

# 3. Aggregator answers near the 2,048 cap, last 30 days
railway ssh "cd /app && python -B -c \"import sqlite3; db=sqlite3.connect('file:data/telemetry.db?mode=ro', uri=True); print(db.execute('select count(*), max(output_tokens), sum(output_tokens > 1800), sum(output_tokens >= 2048) from llm_calls where caller like \\\"aggregation:%\\\" and ts >= date(\\\"now\\\", \\\"-30 day\\\")').fetchone())\""

# 4. Analyses that scored nothing (no file = none)
railway ssh "cd /app && wc -l data/rl/analysis_failures.jsonl 2>/dev/null || echo none"

# 5. Runs that left a health row and no summary, last 30 days (no analysis, dropped, or failed later)
railway ssh "cd /app && python -B -c \"import sqlite3; db=sqlite3.connect('file:data/telemetry.db?mode=ro', uri=True); print(db.execute('select count(*) from data_health h where ts >= date(\\\"now\\\", \\\"-30 day\\\") and not exists (select 1 from run_summaries s where s.run_id = h.run_id)').fetchone()[0])\""
```

## 9. Open questions

Cards, on the buy path: **FIX-042**, **FIX-043** (above).

Each other question is a [BACKLOG](../planning/PI-2026-09/BACKLOG.md) entry:

| Entry | Question |
|---|---|
| **B-123** | Should an unusable aggregator answer be a report at all? |
| **B-124** | Should a block without a usable score count as missing? |
| **B-125** | Should free text be resolved by an all-sector prompt, and its ticker always checked? |
| **B-126** | Should a person who stops waiting still get the paid analysis saved? |
| **B-127** | Should the aggregator call and the recording leave the web server's event loop? |
| **B-128** | Should one stock have one sector path, whoever asks? |
| **B-129** | Should the analysis log name the real sector, model and price symbol? |
| **B-130** | Should the daily review treat an aggregator failure as "no analysis"? |
