# M4 Learning loop: deep dive

Card [MOD-4](../planning/PI-2026-09/stories/MOD-4.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on the morning of 1 Dec 2026: production (deploy `e394416a`, commit `a1fab4c`), or Railway's saved logs of 30 Oct to 30 Nov (git-ignored, on the build box). "30 days" is 1 Nov to the read. Counts, dates and settings only |
| **[C]** | Read from the code at the commit that holds this file. Production runs `a1fab4c`: FIX-038's price readers and LOG-2 step C2's archives are on `main` and not deployed. Neither changes a finding here |
| **[L]** | Reproduced on the build box with the real classes, in a temporary folder |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

## Read this first

**Production runs `observe`** **[M]**: learned weights move nothing, and lessons move no
agent score **[C]**. Four things the learning loop writes **still reach money**:

| What it writes | Who acts on it **[C]** | Step |
|---|---|---|
| The **30-day forecast** and its daily revisions | ADD needs a rising path; the shock and crisis exits need a falling one; TRIM reads its confidence and the conviction streak (`advisor.py::build_signals`, `advisor.py::decide`) | sell |
| The **daily grades** | ADD needs enough right directions in the last 7 (`advisor.py::build_signals`) | invest |
| The **market regime** label | idle-cash deployment's target (80%, 50% or 0% invested), the crisis exit, the ADD gate, a SWITCH's purchase (none in a crisis or with no label; `deployment.py::switch_closed`) | invest, sell |
| The **company dossier** | a digest of it is the last section of the analyst's input, after the 18,000 cut (`bundle_builder.py::_fetch_dossier`), so it reaches the verdict a buy needs, and a SELL verdict, which the sell rule reads | invest, sell |

**Two faults on these paths, each with a card:**

| Card | In one line |
|---|---|
| [**FIX-044**](../planning/PI-2026-09/stories/FIX-044.md) | A review of an **older** day, run after a newer one, moves today's market regime. It can lift RISK_OFF sessions early, or put a calm market back into MACRO_CRISIS. Rare, and not seen to change a label |
| [**FIX-045**](../planning/PI-2026-09/stories/FIX-045.md) | One long dossier section does not fit the analyst's digest, and everything after it is dropped: **recent observations fit it for only 4 of the 32** readable dossiers that hold them, open guidance for 3 of 24 |

## 1. In one tree

```
M4 Learning: forecast each month, grade each day, remember
├── 4.1 Monthly forecast .......... 30 trading-day rows of predicted closes
├── 4.2 Daily review .............. grade one stock on one session, then revise
├── 4.3 Weights, learning mode .... observe: weights held (proposals off)
├── 4.4 Lessons and dossier ....... what was learned; what is known about the company
└── 4.5 Regime, living envelope ... how rough is the market; re-forecasts
```

TREES.md has each flow. What follows is what it does not show.

### 1.1 The market regime (4.5), and two ways it goes wrong

```
every non-paper review, first thing (daily_review.py, step 0)
├── why_not_moved(THAT DAY)                                   state.py
│   ├── after today (IST) ───────────────────────────► not stored
│   └── older than the stored "last update" ─────────► not moved
│       (a stored last update after today counts for nothing: the next real day replaces it)
│       └── either way: the review takes the day's own raw reading for its label and
│           multipliers, as the paper lane does, and fires no regime_flip
└── update_sticky_regime(that day's label, THAT DAY)          state.py
    ├── is the stored "last update" exactly that day, and established? ─► no change
    ├── severer than stored ───────► enter it at once, "since" = that day
    ├── same severity ─────────────► keep the stored label, calm streak back to 0
    └── milder ────────────────────► calm streak + 1; after 3, take the milder label
record_unavailable_day: the same two checks first
```

**Older days (FIX-044).** Before FIX-044 the same-day test compared for equality only, and
`record_unavailable_day` used the same test **[C]**, so an older day read after a newer one
moved the state as if it were the next day. Reproduced **[L]**, 1 Dec (each case is now a
test, and now changes nothing):

| Stored | Then | Result |
|---|---|---|
| RISK_OFF since 8 Dec, one calm day (9 Dec) | stock by stock, calm reviews of 1 Dec and 9 Dec | **NORMAL** during the first stock, and recorded as 9 Dec's label |
| NORMAL, 9 Dec | a MACRO_CRISIS review of 1 Dec, then 9 Dec again | **MACRO_CRISIS "since 1 Dec"**, recorded as 9 Dec's label |
| RISK_OFF, 30 Nov | calm reviews of 3, 4 and 5 Nov | NORMAL "since 5 Nov"; no label for 30 Nov |
| a month with a severe spell | **one** stock reviews every day, oldest first | the true label: a whole walk does no harm |

**When an older day comes after a newer one** **[C]**:

- **The month's first session.** Its grade is filed in **last** month's log (this month's
  forecast starts the day after), and the self-heal reads only this month's. So the month's
  first start reviews it again, even after the 16:30 run graded it. Once a later session
  has been reviewed, that is an older day. For the regime, a first start on the 2nd is harmless.
- **Walks stock by stock.** The self-heal goes through each stock's missing days; the next
  stock starts older again.
- **By hand:** `/scheduler/daily-review`, `/scheduler/backfill`, and the command lines
  (`daily_review.py::main`, `run_schedule.py`).

**In production** **[M]**: after 7 starts between 10 and 28 Nov (IST) the self-heal reviewed
older November days; at the 27 Nov start, 10 stocks × up to 17 days. Those logs show no
severe label, so **no label has been seen to move**. At the 27 and 28 Nov starts, 20 reads
of 2 and 3 Nov found inputs "did not answer", which writes the state file with that old day
**[I]**: the detector asks Yahoo for one month back from **today** (`detector.py:222-273`),
too little for a day that old **[C]**. Feedback entries carry RISK_OFF in 5 of the 7 months
May to November, 263 of them in October.

**Calm labels never replace each other** (B-131). "Same severity" keeps the stored label, and
NORMAL, RISK_ON, MOMENTUM_EXTENDED and OVERSOLD are all severity 0 **[C]**. Production
stores **RISK_ON since 28 Oct** **[M]**. On every 16:30 run in the saved logs from 6 to 30
Nov, reviews logged raw NORMAL against sticky RISK_ON **[M]**.

- Deployment and the advisor treat the four calm labels alike **[C]**.
- The review's weight multipliers do not: RISK_ON's apply (fundamentals ×1.10, sentiment
  ×1.15) when the day reads NORMAL, and move the remaining rows' confidence **[C]**.
- Each feedback entry stores the sticky label. A forecast filters its history by that day's
  **raw** label, so on a raw-NORMAL day all of November's entries are passed over **[C]**.
- Which calm label a day reads depends on the sector index's RSI, so the market-wide calm
  label comes from whichever stock is reviewed first **[C]**.

### 1.2 The daily review (4.2): what the tree leaves out

- **A stock's first graded day is the day after its forecast is made**: a forecast's rows
  start on the next trading day (`generate_forecast.py::_trading_dates`) **[C]**. On Mon 30
  Nov the review of Fri 27 Nov graded **26 of 41**; the other 15 were `no_forecast_row`
  **[M]**. That their forecasts were made on or after 27 Nov was not read **[I]**.
- **The thesis reviewer** (after a large or structural miss) has 1,500 tokens for its answer.
  One it cannot read, and a call that failed, is **no review** (FIX-099): the entry holds
  none, no confidence cut, no thesis re-forecast **[C]**. Before FIX-099 the cap was 300 and
  such an answer read "thesis intact, multiplier 1.0"; in the 30 days read here **51 of 413
  calls reached that cap**, with 48 "JSON parse error" warnings **[M]**.
- **Since 1 Nov** **[M]**: 395 entries; miss types magnitude 267, direction flip 90, model
  bias 6, data gap 3, timing 2, none 27, **external shock 0**; 312 thesis reviews (in
  production their trigger still sits at its 1.5% floor: FIX-038 is not deployed); 33 re-forecasts,
  **all `thesis_break`**; the 2-a-month cap refused 14 more times.
- **Off-market signals never arrive** (B-135). All **1,956** saved files are empty **[M]**.
  Production's `nse` 3.2.1 has no `bulkDeals` method **[M]**; its `blockDeals` returns a
  dict whose `data` key is the list, and the code loops over the dict
  (`offmarket_fetcher.py:60-79`) **[C]**. Each error is logged at DEBUG, which is not kept.
  Why the pre-open reading is empty was not traced.

**A start can review a session twice** (B-138; SA-015's routed input I1 named the first
half). On a month's first start, the self-heal reviews the month's first session (above)
and any day missing from this month's log, yesterday included. If the 16:30 run also
reviews it, the entry is replaced. The rest is **not** **[C]**: lesson occurrences and miss
counts rise twice, the conviction streak counts the day twice, the remaining rows'
confidence is revised twice, and the models are paid twice. At 09:55 IST on 1 Dec **[M]**:
no December checkpoint yet, and 41 of 42 enabled stocks had a November forecast with a 1
Dec row. So the first start on 2 Dec would review 1 Dec for them, ahead of that day's
16:30 run **[I]**.

### 1.3 The monthly forecast (4.1)

- **What the profile model is told as history is not history** (B-139, audit AUD-068, open
  since September). `compute_historical_avg_return` returns the median **forecast error**
  of past daily reviews with that verdict, `(actual − predicted) ÷ predicted`. The prompt
  calls it "Historical average return ... over 30 days" (`price_interpolator.py:355`,
  `:532`) **[C]**.
  - **Example:** predicted ₹110, closed ₹105 from ₹100: the stock **rose** 5%, and the
    number sent is **−4.5%**.
  - December **[M]**: with the filter that day's run used (41 of 42 raw readings were
    RISK_ON), 25 of 42 forecasts had a number, 10 of them negative. Of the BUYs with one,
    the 8 negative and the 7 others had the **same median monthly move, +3.0%**: no effect
    is visible in this small sample. No BUY turned flat or down.
- The path's shape is saved and does not bend the path (B-101). The profile's ATR ignores
  the review day (B-121).
- **The 08:45 shock check** reads four fixed ticker lists (B-49). It raised no shock in 30
  days; the last was 14 Sep **[M]**.

### 1.4 Weights and mode (4.3)

`observe` **[M]**: 880 stored proposals, **0 applied**. Weight files: 28 at v0, 3 at v1 to
v20, 20 at v21 or higher, left from `adapt` **[M]**; no decision reads them
(`learning_mode.py::decision_weights`) **[C]**. `claims_fired` is empty in `observe` **[C]**.

### 1.5 Lessons and the dossier (4.4)

**Lessons** **[M]**: 3,210 on 36 stock ledgers (3,083 valid, 3,154 tagged). Shared: 449 on
the sector and market ledgers; **7 confirmed by more than one stock**. In `observe` a lesson
moves no score. It reaches the next review's miss analysis; a `seasonal` one also adds a
line to the seasonal text of the forecast and the review **[C]**.

**Never recorded** (B-137): `add_miss_event` has no caller, and no ledger holds one event
**[C] [M]**. So the recency ranking of misses, and its discount for external shocks, never
run: the ranking is the raw count. The "blindspot" file built from it is only **text added
to the miss analysis's prompt** (`daily_review.py:994`); no research agent loads it,
whatever the module's docstring says **[C]**.

**Seasonal validation** (B-136) **[C]**: at month end it checks each active pattern against
**that one day** (`validator.py:196`), once for each stock, into counts shared by the
sector. Two stocks on one day make a pattern "validated by 2 cycles". The "invalidated
patterns run at half confidence" rule has no caller. Production: automobile 3 patterns
validated, 1 invalidated; renewable energy 1 invalidated **[M]**.

**What the analyst gets of a dossier (FIX-045).**

```
to_digest(1,500 characters)                         dossier.py::TickerDossier.to_digest
? the whole digest fits
  ! yes ─► header, business, thesis, signatures, guidance, catalysts, flows,
           open questions, recent observations: the text as before
  ! no  ─► the sections share the budget, line by line (_SHARED_FILL):
           newest open guidance ─► newest observation ─► business ─► thesis
           ─► 2nd guidance, 2nd observation ─► top signature
           ─► 3rd guidance, 3rd observation ─► the rest in print order
           > a line that does not fit is passed over; the next one is offered
           > sections and lines print in the usual order; no line is cut
           > never over the budget
to_prompt_text()                                    bundle_builder.py
  the nine sections before the dossier ─► cut together at 18,000
  the dossier's block ─► after them, outside the cut
```

Before FIX-045 the first section that did not fit ended the digest, and the top-8 signature
section (median about 1,800 characters) ended most of them after the thesis. Both rules
replayed on production's stored dossiers, 5 Dec, the **37 in folders an analysis path
reads**, at 1,500 characters **[M]**:

| Section | Dossiers holding it | Reached before | Reached after |
|---|---|---|---|
| business summary | 29 | 29 | 29 |
| thesis | 22 | 22 | **19** |
| response signatures | 37 | 13 | 17 |
| **open guidance** | 25 | **2** | **25** |
| recurring catalysts | 28 | 3 | 3 |
| institutional flows | 34 | 7 | 7 |
| open questions | 29 | 5 | 3 |
| **recent observations** | 37 | **3** | **37** |

- The newest open guidance item is in the digest for **25 of 25** (was 2), the newest
  observation for **37 of 37** (was 3). What gives way: the thesis in 3 of 22, and some
  catalyst and open-question lines.
- The median digest is 1,464 of 1,500 characters (was 920); none is over its budget.
- At the curator's 2,500 every thesis stays; guidance reaches 25 (was 5), observations 37
  (was 8).
- The 18,000 cut: the bundle's text is not stored. From the analyst's input tokens (30 days)
  the median bundle is about **10,500 characters** on every path **[I]**, so the cut rarely
  binds; when it does, it cuts the nine sections and the dossier still follows.
- What it changes in a score is not measured (that needs paired runs, which spend).
- **17 dossiers are filed in folders no path reads** **[M]**: the analyst reads
  `<analysis path>/<TICKER>`, and stocks filed under a sector with no path of its own are
  never read (KT section 3; SA-026, paused).
- The investment case written at a buy reads open guidance in full (`cases.py:378-397`).
  Its invalidation price is set by code from the shelf idea, not from the dossier **[C]**.

**The weekly distill sees little of a long dossier** (B-134). It sends the first 20,000
characters of the JSON (`dossier_curator.py:243`) **[C]**. Signatures come before
observations, are never capped (median 13 a dossier, **max 96**; 61% of the JSON) and none
was yet dead enough to drop **[M]**.

- 21 of 43 dossiers are longer than the cut. For **19** the model is shown **no
  observation**; for 2, some **[M]**.
- Its answer is capped at 900 tokens: 23 of 114 Monday calls reached the cap, and **42
  distill passes failed to parse** in 30 days (9 cut mid-string) **[M]**. A failed pass
  keeps only the static cleanup.
- The daily curator has the same cap: 24 of 522 calls reached it; 22 curator failures in 30
  days, each losing that day's knowledge for the stock **[M]**.

## 2. Data it keeps

Paths are under `/app/data`, **on the volume**, unless said. The live tree
(`data/predictions/`, `PREDICTION_DATA_DIR`): **2,891 files, 74.3 MB** **[M]** (MB =
1,048,576 bytes). `<S>` is a sector, `<T>` a stock.

| Path under `predictions/<S>/<T>/` | One row or file is | Files, MB **[M]** | Read by **[C]** |
|---|---|---|---|
| `<T>_<month>_prediction_envelope.json` | one month's forecast: a row a trading day | 163, 23.7 | advisor, review, shock check, screens |
| `archived_envelopes/<month>_v<n>.json` | the forecast as it stood before a re-forecast | 172, 24.7 | a decision at an earlier close (FIX-027) |
| `<T>_<month>_daily_feedback_log.json` | one graded day | 110, 15.0 | advisor, weight adapter, forecast history, scorecard, screens |
| `<T>_<month>_control_log.json` | the removed control lane's calls. **No writer since CLEAN-004** | 106, 0.7 | the monthly scorecard (`scorecard.py:222`) |
| `<T>_agent_weight_memory.json` | stored weights and their history | 51, 1.3 | review, screens |
| `<T>_weight_observations.json` | `observe` with `rl.learning_diagnostics_enabled` (off): a day's proposal | 32, 1.2 | the RL Monitor's route; no screen shows it |
| `<T>_learning_ledger.json` | lessons and miss counts | 36, 4.7 | miss analysis, forecast |
| `<T>_learning_ledger.json.bak` | a hand-run cleanup's copy (newest June) | 5, under 0.1 | nothing |
| `<T>_archived_lessons.json` | the lesson cold store | **none yet** | resurrection |
| `<T>_dossier.json` | the company's knowledge | 43, 1.2 | **the analyst**, curator, research, brief, investment case, scorecard |
| `<T>_<date>_offmarket.json` | a day's deals and pre-open gap | 1,956, 0.5 (**all empty**) | the next review |
| `<T>_<month>_prompt_enhancements.json` | the month's "blindspot" lines | 124, 0.4 | the review's prompt |
| `thesis_calls.jsonl` | one thesis review's multiplier | 76, 0.2 | **no product code** |

| Elsewhere | What | Read by |
|---|---|---|
| `predictions/<S>/_shared_ledger.json` (11), `_market_ledger.json` | shared lessons | miss analysis |
| `predictions/<S>/_seasonal_validation.json` (4) | pattern hits and misses | the month-end check |
| `predictions/_regime_state.json` | label, since, calm streak, last update, "unavailable" | review, deployment, advisor; the brief reads the label directly (`brief.py:533`) |
| `rl/news_availability.jsonl` | a live review: was company news there? | measurement (M11) |
| `rl/paper/predictions/` (486 files, 20.6 MB, 92 stocks) **[M]** | discovery's paper lane | the paper lane |
| `archive/predictions/` (26 files) **[M]** | what trims dropped (LOG-2 step C1) | nothing |
| `prediction_quarantine/` (293 files, 8.7 MB) **[M]** | stores moved out in October | rollback only |
| `self_heal_checkpoint_<month>.json` | stocks this month's self-heal finished | self-heal |
| `telemetry.db` | `llm_calls`, `app_logs` warnings, `job_runs` | status page, watches |
| `core/data/cache/iima_ff/` (**not on the volume**, `factor_regime.py:55`) | factor data, downloaded again after a redeploy | weight adapter, when it runs |

**A paper run keeps its hints and thesis lines under the paper root** **[C]**: a paper forecast saves its
blindspot hints, built from the paper ledger, in the paper store, where the paper review reads
them, and a paper review's thesis review appends `thesis_calls.jsonl` there too. A live run's
`thesis_calls.jsonl` stays at the fixed `data/predictions/...` path. **One paper write still
reaches the live tree** **[C]**: a paper review of a month's last session runs the month-end
seasonal validation, which updates the live `data/predictions/<sector>/_seasonal_validation.json`
(`month_end_validation.py:53-56`; B-215). **What earlier paper runs
left in the live tree stays there** **[M]**: 20 live folders that hold only
`thesis_calls.jsonl` (1 Dec; 17 are unmanaged paper stocks, all 33 rows dated Saturdays,
25 Jul to 28 Nov; B-132), and 19 December hint files from the 2 Dec paper stage, 7 of them over
the live forecast's (5 Dec; B-142). January's live forecast writes the live hints again on 1 Jan.

## 3. Logs it writes

Console lines at INFO and above are kept (LOG-1). **DEBUG lines are not**, and that is where
the off-market errors go. No `print()` in a scheduled path (the hand-run command lines
print) **[C]**.

| Level | Lines worth searching for |
|---|---|
| INFO | `[daily_review] === <T> \| sector=... learning_mode=`, `Complete — <T>`, `[RegimeDetector] <day> \| ... →`, `Sticky regime: raw=`, `[preopen_check] severity=`, `[startup] Backfill`, `reforecast cap reached`, `Dropping malformed miss factor` |
| WARNING | `data gate — review skipped`, `[DossierCurator] non-fatal failure`, `[distill_dossier] LLM pass failed`, `[ThesisReviewer] Answer not read` (a length, not the text), `did not answer` |
| ERROR | `[FeedbackAgent] LLM call failed` or `Unparseable`, `exceeds the ... absurd`, `[PredictionStore] Write failed` or `Archive failed` |

**Warnings in 30 days** (`app_logs`) **[M]**:

| Count | What |
|---|---|
| 785 | miss factors dropped as malformed |
| 48 | thesis answers unreadable |
| 42 | distill passes failed |
| 22 | curator failures |
| 20 | a regime input did not answer: all self-heal reads of 2 and 3 Nov, at the 27 and 28 Nov starts |
| 14 | re-forecast cap reached |
| 12 | reviews stopped by the data gate |
| 7 | no company news for a review |
| 5 | miss analysis unreadable or off-shape |
| 3, 2, 1 | event ingestion, research judgement, absurd price error |

**Model calls in 30 days** (`llm_calls`) **[M]**; a review's or re-forecast's own analysis
is counted under M3:

| Caller | Calls | Tokens in / out |
|---|---|---|
| curator and distill (`dossier_curator`) | 636 | 1.56 M / 366 k |
| miss analysis (`FeedbackAgent`) | 522 | 2.79 M / 418 k |
| thesis review | 413 (411 ok) | 309 k / 107 k |
| forecast profile, blindspot queries | 178, 154 | 172 k / 24 k |
| event ingestion, research | 104, 78 | 184 k / 37 k |
| pre-open check | 22 | 17 k / 1 k |

**Jobs** **[M]**: the 30 Nov review ran 16:30 to 17:17 IST (`partial`, 26 of 41); the
30 Nov 03:30 cleanup took 98 s for 41 stocks and changed 34 lessons.

## 4. What it deletes

Every delete, trim and write-over found is in [DELETIONS.md](DELETIONS.md) (checked line by
line, 1 Dec) **[C]**:

| What | When | Kept in production today? |
|---|---|---|
| Dossier caps and the distill's folding; 30 observations, 20 guidance, 12 questions, 10 catalysts | each save, Monday | yes (step C1) |
| Ledger miss events past 12 (none exist), lesson evidence past its cap | each save | yes (step C1) |
| Weight observations past 260 days; a re-run's replaced one | each review | yes (step C1) |
| A forecast row's earlier confidence and scores; a re-run's replaced entry; weight memory; off-market and blindspot files | each review | **no**: step C2 is not deployed |
| The regime state's earlier label and streak; seasonal counts | each review, month end | **no**: step C2 |
| The lesson cold store (a move, then resurrection) | Monday | nothing moved yet **[M]** |

- A re-forecast first copies the forecast into `archived_envelopes/` (never pruned) **[C]**.
- **Never written** **[C]** (now noted in DELETIONS.md): the prompts and raw answers of
  these model calls (only the first 400 characters of an unreadable miss analysis, 200 of a
  thesis answer); and the overnight news the shock check rated (only its headline).

## 5. When it runs

Times from KT section 9, IST.

| Job or trigger | When | Does |
|---|---|---|
| `rl_monthly_forecast` | the 1st, 09:00 | a forecast for every enabled stock. 1 Dec: 42 of 42, 09:00 to 09:59 **[M]** |
| `preopen_shock_check` | weekdays 08:45 | 1 search, 1 fast call; may re-forecast |
| `rl_daily_review` | weekdays 16:30 | the previous session, one stock at a time; then the portfolio pipeline |
| `ledger_cleanup_weekly` | Monday 03:30 | stale lessons; **one distill call a dossier** |
| `event_ingest_weekly` | Saturday 10:00 | filings into dossiers (also same day, from the event feed) |
| `research_loop_weekly` | Saturday 11:00 | up to 2 open questions a stock |
| Discovery (M6) | Saturday | paper forecasts and paper reviews, isolated tree (but B-132) |
| **Each app start** | on deploy | self-heal: for each stock not yet checked this month, a missing forecast, then each day missing from this month's log, oldest first (1.1) |
| Re-forecast | inside a review or the shock check | external shock, thesis break, a turn into crisis; at most 2 a month |
| By hand | any time | `/scheduler/daily-review`, `/scheduler/backfill`, `/scheduler/forecast` |

## 6. Settings

Production sets `RL_LEARNING_MODE=observe`, `DECISION_GATE_MODE=enforce` and
`PREDICTION_DATA_DIR=/app/data/predictions`; no other `RL_`, `REGIME_`, `DOSSIER_`,
`EVENT_INGEST_`, `ARCHIVE_`, `FEEDBACK_` or `PAPER_` variable **[M]**.

| Setting (`config.yaml` unless said) | Value | What it changes |
|---|---|---|
| `rl.learning_mode` | `observe` | learned weights and lesson emphasis act, or not |
| `rl.forecast_horizon_days` | 30 | rows in a forecast |
| `rl.agent_rerun_threshold_pct` | 0.5 | a small, right miss skips the re-analysis |
| `rl.hard_bind_verdict_enabled` | true | the day is graded against the fresh verdict |
| `rl.reforecast_enabled` / `rl.reforecast_max_per_month` | true / 2 | re-forecasts |
| `rl.reforecast_thesis_mult_threshold` | 0.5 | a thesis multiplier this low re-forecasts |
| `regime.calm_days` | 3 | milder days before a severe label is left |
| `rl.regime_sticky_enabled` | true | off: no state file, the raw label |
| `regime.*` thresholds, `regime_multipliers` | KT, TREES 4.5 | the label; the review's weights |
| `autopilot.deploy_target_invested_pct` | calm 80, RISK_OFF 50, MACRO_CRISIS 0 | deployment's target |
| `autopilot.deploy_idle_cash`, `portfolio.overrides.primary.deploy_idle_cash` | false, **true** | idle-cash deployment is on for the owner's portfolio only |
| `rl.preopen_check_enabled` / `rl.preopen_shock_severity` | true / 0.7 | the 08:45 check |
| `rl.scheduler_max_workers` | 1 | reviews one at a time |
| `rl.dossier_enabled` | true | curator, distill, the analyst's section |
| `rl.dossier_agent_digest_chars` | **1,500** | what the analyst reads (FIX-045) |
| `rl.dossier_digest_max_chars` | 2,500 | what the curator reads |
| `rl.dossier_distill_input_max_chars` | 20,000 | what the distill reads (B-134) |
| `rl.dossier_max_observations` / `..._max_new_obs_per_day` | 30 / 3 | caps |
| `rl.event_ingest_enabled`, `rl.research_loop_enabled` | true | Saturday knowledge jobs |
| Answer caps, in code | miss analysis 4,000; curator, distill, ingestion, research 900; thesis and shock check 300; profile 180; blindspot 120 | cut answers |

## 7. How it fails

| Failure | What happens | What alerts | What does not |
|---|---|---|---|
| A stock has no forecast, or no row for the day | the review is skipped (`no_envelope`, `no_forecast_row`) | the partial-output alert | |
| Stale or gated input (`enforce`) | `data_gated`, nothing written | counted on its own | |
| The miss analysis fails | grade kept, no lesson, miss type `data_gap`, no confidence change | an ERROR | |
| The re-analysis scores nothing | the stock is skipped | the outcome record | |
| The aggregator call raises | graded with the forecast's stored scores and verdict (B-130) | a WARNING | |
| A thesis answer is cut | no review (FIX-099) | a WARNING, a failed `llm_calls` row | the entry looks like a day that needed no review; `thesis_calls.jsonl` has a line with nulls |
| A curator or distill answer is cut | that day's, or week's, knowledge is lost | a WARNING | no count anywhere (B-134) |
| Off-market fetch fails | an empty file | nothing | B-135 |
| A regime input does not answer | the sticky label is kept; no ADD, no new position | a WARNING | |
| A review of an older day, after a newer one | the market regime stays; the review takes the day's own reading | a log line | FIX-044 |
| A long dossier | **the analyst loses its later sections** | nothing | FIX-045 |
| A forecast is withheld on the 1st | reviews grade against last month's rows while it has them; the advisor reads only this month's, so no ADD and no falling-path exit | named in the job's record | |
| A self-heal backfill fails | not retried (B-104) | an ERROR | |

## 8. Check it in production

Read-only. Run from StockAgent. Databases open with `mode=ro`; nothing is imported from the
product (B-41). Counts and dates only.

```bash
# 1. The stored market regime and the day it was last updated (never older than the last review)
railway ssh "cat /app/data/predictions/_regime_state.json"

# 2. The last review's outcomes by status and reason, no tickers in the output
railway ssh "cd /app && python -B -c \"import json,collections,re; d=json.load(open('data/scheduler_job_outcomes.json'))['rl_daily_review']; x=d.get('detail') or d; b=x['by_ticker']; print(d['status'], collections.Counter((v['outcome'], (v.get('reason') or '').split(':')[0] if (v.get('reason') or '') in ('no_forecast_row','no_envelope','') else 'other') for v in b.values()))\""

# 3. Learning calls that reached their answer cap, last 30 days: (calls, at the cap)
railway ssh "cd /app && python -B -c \"import sqlite3; db=sqlite3.connect('file:data/telemetry.db?mode=ro', uri=True); print([(c, db.execute('select count(*), sum(output_tokens >= ?) from llm_calls where caller=? and ts >= date(\\\"now\\\", \\\"-30 day\\\")', (n, c)).fetchone()) for c, n in (('thesis_reviewer', 1500), ('dossier_curator', 900))])\""

# 4. Off-market files, and how many hold anything (1,956 and 0 on 1 Dec)
railway ssh "cd /app && python -B -c \"import json,pathlib; f=list(pathlib.Path('data/predictions').glob('*/*/*_offmarket.json')); print(len(f), sum(bool(json.load(open(p)).get('summary')) for p in f))\""

# 5. Live folders that hold only thesis_calls.jsonl (B-132; 20 on 1 Dec)
railway ssh "cd /app && python -B -c \"import pathlib; print(sum([x.name for x in d.iterdir()] == ['thesis_calls.jsonl'] for d in pathlib.Path('data/predictions').glob('*/*') if d.is_dir()))\""
```

## 9. Open questions

Cards, on the money paths: **FIX-044**, **FIX-045** (above).

Each other question is a [BACKLOG](../planning/PI-2026-09/BACKLOG.md) entry:

| Entry | Question |
|---|---|
| **B-131** | Should one calm regime label replace another? |
| **B-132** | Should a paper review write nothing into the live tree? |
| **B-134** | Should the distill see the observations, and the curator's answers fit? |
| **B-135** | Should the off-market signals be fixed or removed? |
| **B-136** | Should a seasonal pattern be judged on its whole window, and does the verdict act? |
| **B-137** | Should misses be recorded as events, and the blindspot lines go where the docstring says? |
| **B-138** | Should a start leave yesterday to the 16:30 run? |
| **B-139** | Should the forecast be told a realised return, or no history (AUD-068)? |
| **B-140** | Should a lesson id never be reused? |
