# CLEAN-003 — receipt: what the price forecast and the learner cost, and what still reads them

Lane: **light**: the inventory and the plan (steps 1 and 2). Documents and planning records only:
no code, setting, job or flag changed. **Steps 1 and 2 accepted without a fresh-session review.**
The story stays open for step 3. Card: [CLEAN-003](../stories/CLEAN-003.md). Profit-path step:
none (housekeeping); what it found guards **hold** and **sell**.

## Phase (28 Nov 2026)

Autopilot `1128-1910-p4`, code-server, from about 19:10 IST; Sonnet 5.5. Base `5e93d27`
(20 commits ahead of `origin/main` = `2b5cc4c`, unmoved at the fetch). No deploy, variable, flag
or job trigger. No Opus check: no code changed.

**Production reads, at the owner's standing word, CLAUDE.md section 9** (19:15 to 19:20
IST, `railway ssh` unless said): each reads with `open()` or SQLite `mode=ro`, writes nothing,
calls no model or search, and prints counts, dates and code labels only. Scripts and outputs are
under the ignored `analysis_data/clean003/`.

| Read | Script, output (sha256, first 16) |
|---|---|
| Calls by caller, advice and trade rows, the exit tally, forecast and lesson stores, scorecards, the last two screens (dry-run on a fixture first) | `clean003_probe.py` `5c6a4416c5d534f7`, `prod_read_20261128.txt` `58b5d41dacc6b96f` |
| Analysis calls by IST clock | `split_probe.py` `cad85bfc7b996f25`, `split_read.txt` `66a6438c21bd4c9c` |
| The insider cache's run counts | `insider_read.py` `a6a78898732742b8`, `insider_read.txt` `adbfacebabe5d7bc` |
| Logged filing errors; loggers in the Saturday window | `insider_causes.py` `3125dded7f1691f1`, `insider_causes2.py` `ff6704e4278f2cce` |
| Where the holdings' research runs came from | `verdict_source.py` `25633ca1649854ea`, `verdict_source.txt` `885013ffc1fbd9c9` |
| `railway logs --http` per deployment, `/analytics` requests by path and status only | not saved |

Local, not production: `no_forecast_probe.py` `e9b7d15b494f9886` runs the real `decide` and
`evaluate_switch_candidates` on made-up holdings.

The 15 Nov counts this follows are in
[CLEAN-003-production-counts-2026-11-15.md](CLEAN-003-production-counts-2026-11-15.md).

## 1. Cost: model calls, last 30 days (29 Oct to 28 Nov): 4,973 calls, 16.91 M tokens

The log holds tokens, not prices, so no money figure. All calls succeeded.

| Caller | Calls | Tokens | Since 21 Nov (CLEAN-004/005 deployed) | Belongs to |
|---|---|---|---|---|
| `unified_analyst` + `aggregation` (800 each) | 1,600 | 9.85 M | 586 | split below |
| `dossier_curator` | 609 | 1.79 M | 185 | the dossier: **stays** |
| `FeedbackAgent` | 527 | 3.23 M | 164 | grading (item 3) and lessons (item 2) in one call |
| `company_events` | 510 | 0.36 M | 125 | stays |
| `thesis_reviewer` | 422 | 0.43 M | 136 | item 3 |
| `control_lane` | 312 | 0.39 M | **0** | removed by CLEAN-004 |
| `price_interpolator` | 148 | 0.11 M | 58 | item 3 |
| `macro_reviewer` | 91 | 0.15 M | 22 | **neither** (below) |
| `prompt_enhancer` | 76 | 0.03 M | 0 | item 2 |
| `preopen_check` | 21 | 0.02 M | 5 | item 3 |
| all others | 657 | 0.55 M | | not these items |

**Analysis calls by IST clock** (pairs, each one `unified_analyst` and one `aggregation`): weekday
16:25 to 19:00, the daily review: **480**; Saturday 12:00 to 16:00: 273; the 1st of a month: 21;
other times: 26.

**Estimate for the price path and the learner:** about **2,200 of 4,973 calls (44%) and 10.0 M
of 16.9 M tokens (59%)** in 30 days: the named callers of items 2 and 3 (1,194 calls, 3.82 M,
measured) plus the daily-window and 1st-of-month analyses (1,002 calls, 6.17 M). The second part is
an estimate: the log stores no job name, the daily-window calls are read as the grading re-run
(`daily_review.py:363`) and re-forecasts, and the average tokens per call are applied. The Saturday
paper-lane reviews are forecast work too and are not in it. The 30 days include 312 calls of the
removed control lane.

## 2. How often it ran or was used (production)

| What | Count |
|---|---|
| Forecast envelopes | October 21, November 46 |
| Re-forecasts | October: 36 `thesis_break`, 1 `manual`. November: 31 `thesis_break`. **No `external_shock` or `preopen_shock` in either month** |
| Daily-review entries, last 30 days | 411; with a thesis review 328; with new lessons 404; lessons counted as fired 0 |
| Lessons stored | 3,161 in 36 ledgers |
| Weight observations since 21 Nov | 78; applied 0 (observe mode holds) |
| Dossiers | 42; 32 updated since 21 Nov |
| Monthly learning scorecards | 5 files, June to October |
| Exit tally since the evidence rule acts (reviews of 20 to 26 Nov) | 64 rows, 0 disagreements, 0 `case_broken`, 0 `thesis_break` |
| Advice verdicts, 1 account, 1 Aug to 28 Nov | ADD 17 (all November, 6 since the evidence rule); TRIM 0; `shock_reforecast` 0; `crisis_regime_bearish` 0; `thesis_break` 6 (Aug to Oct); SWITCH 8 |
| Trades, same window | ADD buys 2 (November). `thesis_break` sales 6 (Aug 3, Sep 2, Oct 1). Deploy buys in November 25 |

## 3. What the profit path reads from items 2 and 3 (code)

**The full list of reads, with lines, is [PR-048](../stories/PR-048.md), "What reads the path
today".** Four things the card of 15 Nov did not name:

1. **Removing the forecast today would change decisions with no error.** On made-up holdings, the
   real rules with and without a forecast: ADD becomes HOLD; TRIM becomes HOLD; both falling-path
   exits become HOLD (the crisis one even with the crisis label recorded); and SWITCH reads the
   missing confidence as 0.5, so a plain sale to cash becomes a **buy** of an idea of conviction
   0.70. So item 3 cannot be switched off before PR-048.
2. **The sell rule that acts today needs fresh research on what is held.** Its code says each
   holding has one because the monthly forecast and the daily review re-analyse it
   (`exit_shadow.py:202`). Production, 26 holdings, usable runs after the buy in the last 22
   sessions: 141, of them **84 (60%) in the daily-review window**, 33 on Saturdays and 24 at other
   times; none SELL; every holding had at least one. The Saturday ones are not dives (a held stock
   is skipped, `deep_dive.py:185`) and are likely paper-lane forecast reviews (inference).
3. **The regime label** (stays) is written only inside `run_daily_review`
   (`daily_review.py:636`); idle-cash deployment holds cash on a day with none
   (`deployment.py:142`). The 16:30 job must keep this step.
4. **The dossier** (stays) is fed each day by a curator that takes the graded forecast row and
   `FeedbackAgent`'s output (`daily_review.py:1681`); the deep dive reads the dossier
   (`bundle_builder.py:554`). Its replacement input is decision-path work. The weekly **ledger
   cleanup job** (item 2) also runs the weekly **dossier distillation** (`scheduler.py:1225`):
   removing the job whole would drop it.

## 4. Are the lessons read by any prompt? (the 15 Nov counts left this to step 1)

**No lesson reaches the analysis that decides a buy, and none moves a score today.**

| Reader of the lesson ledgers | What it does | Proof |
|---|---|---|
| The two numeric effects | Off in observe mode | `lesson_emphasis.py:65`, `generate_forecast.py:143` |
| `FeedbackAgent`'s own prompt: tiered lessons and "recurring blindspots" | The learner reads itself | `daily_review.py:967`, `:972` |
| The seasonal calendar | Adds lesson **text** to its narrative, which becomes a forecast row's assumption (first 120 characters), which the thesis review reads | `generate_forecast.py:253`, `seasonal/calendar.py` `get_context` |
| The chat tool `get_rl_insights`, the RL Monitor, the scheduler status | Shown to people | `ui_data.py:2317`, `routes/rl_monitor.py`, `routes/scheduler_api.py` |
| The analysis prompts, the data bundle, discovery, portfolio, delivery | **No read** | a text search for "lesson" over `src/backend/sectors`, `shared/pipeline`, `core/config/prompts`, `services/data/context`, `core/discovery`, `core/portfolio` and `core/delivery` finds two files: `FeedbackAgent`'s own prompt and the bare judge's note that it reads none. The dossier's schema and curator do not name lessons |

`RL_LEARNING_MODE`: config.yaml still says `adapt`; production's `observe` is the Railway
variable. In `adapt`, an analysis weighs its agents by learned weights
(`base_orchestrator.py:363`), so a lost variable would change how buys are scored.

## 5. The two callers not yet placed

- **`macro_reviewer`**: neither item. It checks the macro news feed
  (`services/background/macro_news_fetcher.py`), which the morning brief, the chat and the daily
  review's context read. It **stays**.
- **`preopen_check`**: item 3. Its only effect is a `preopen_shock` re-forecast
  (`preopen_check.py:279`), read by the shock exit. No such re-forecast in October or November.

## 6. Candidate 9, the analytics feed (the one operator extra not yet asked)

- **What it is:** 8 routes under `/analytics` (RL export, agent accuracy, weight drift, miss
  breakdown, conviction outcomes, sector comparison, the Power BI feed and its metadata),
  `services/api/routes/analytics.py`.
- **What it reads:** the daily review's feedback logs, weight memory and envelopes, plus score
  history: mostly what items 2 and 3 stop writing.
- **Readers:** no screen and no test in the repository names these paths. Production use **cannot
  be measured**: Railway returned HTTP logs for the live deployment only (from 06:08 IST today, 3
  requests, none to `/analytics`), none for four earlier ones.
- **No sign-in** (code inspection; no route dependency, and the feed's own text says "no auth
  needed"). Known: audit finding F24, stretch card [SA-032](../stories/SA-032.md). It shows stock
  symbols and the forecast's record, not holdings.
- **Recommendation:** remove it with the RL Monitor (item 10). **The owner's yes is needed**; it
  was never asked. Silence keeps it.

Candidates 8 and 7d wait for `PR-014-R2`, as decided; nothing was measured for them. The other
operator extras were settled in PR-040.

## 7. Step 2: the plan, in order

Step A was built on 28 Nov 2026: [CLEAN-003-A-implementation.md](CLEAN-003-A-implementation.md);
accepted by its fresh review the same night and merged as `9d14c0a`:
[CLEAN-003-A-review.md](CLEAN-003-A-review.md).

Each part is switched off by a setting first and deleted after 4 weeks with nothing missed. One
commit each. Earliest for steps B to E: **23 Dec 2026** (a month of the evidence rule).

| Step | What | Saves, a month | One thing lost | Lane | Waits for |
|---|---|---|---|---|---|
| A | `rl.learning_mode: observe` in config.yaml; tests that need `adapt` set it | nothing | nothing today (the variable already says observe) | decision path, in doubt: it is the file's value for how a buy weighs its agents | **ready now** |
| 0 | [PR-048](../stories/PR-048.md): the rules, the sell rule's research, the regime step and the dossier stop needing the path | adds about 225 calls if choice 5A | with 1A, November's 2 top-ups | decision path | the owner's five choices |
| B | Item 2's parts that stand alone: weight proposals and the 2023 factor table (7b), shared-ledger propagation, lesson emphasis, the prompt enhancer, month-end validation, the ledger cleanup (**keep its dossier distillation**), the eval reports and the scorecard job (1st, 02:00) | 76 calls | the monthly "forecast against a bare model" card; PR-017's lanes compare the buy decisions instead | light, unless a part is found to move a buy | 23 Dec |
| C | Item 3: monthly forecast, start-up forecast (`server.py:171`), pre-open check, re-forecasts, daily grading with its agent re-run, `FeedbackAgent` (item 2's other half), thesis reviewer, the paper lane's forecasts and reviews, the four-sector seasonal calendar (7c), the forecast chart, digest lines, the chat's learning tool. **Keep:** the 16:30 job's regime step, advisor and autopilot; close checks; the curator on its new input | about 2,100 calls | a stock page's 30-day forecast chart | decision path | PR-048 live; 23 Dec. **Recommended: after `PR-014-R2` (11 Jan)**, so the owner's exit tally is judged first |
| D | Item 10: the RL Monitor and its routes; item 9 if the owner says yes | nothing | the owner's chart of predicted against actual by day | light | the later of B and C |
| E | Delete what stayed off for 4 weeks; fold in BACKLOG B-8's leftovers in the same files; B-10 and parts of B-25 close | | | as each step | 4 weeks after each switch-off |

## Seen on the way

- **BACKLOG B-69's trigger is seen.** The 27 Nov screen (run today 12:30) also ranked without
  `insider_buying`: 567 filings listed, 341 new, 0 read, 341 failed. It is now
  [FIX-036](../stories/FIX-036.md), next in the queue.
- `control_lane` made no call since 21 Nov. This is part of what `CLEAN-004-W1` reads; the watch
  is not closed here.

## Not shown

- Which job made an analysis call or a research run: not stored. Every split by job is by the
  clock and the code.
- Whether ADD, SWITCH or the forecast ever made money: not graded here (PR-017 and the scorecard
  grade the decisions).
- Use of the analytics feed before today's deploy.

## Changed files

`docs/planning/PI-2026-09/`: `evidence/CLEAN-003.md` (new), `stories/{FIX-036,PR-048}.md` (new),
`stories/CLEAN-003.md`, `BACKLOG.md`, `STATE.json`, `HANDOFF.md`.

## Tests and guards

- **Full suite** through the memory guard, 19:24 to 19:45 IST, on this commit's tree: main
  8,239 passed, 5 skipped, 1 xfailed, 0 failed (412 s, peak anon 1,428 MB); browser 61 passed
  (812 s, peak anon 1,999 MB); no process left behind; **PASS**. Anon 1,012 MB at the start and
  934 MB just after the end. After it, only this section and two times of day (here and in
  STATE's `next_phase`) were edited; the guards below were run again.
- **Guards:** `check_kt_docs.py` no errors; `check_watches.py` 38 open, each with its row;
  `check_broad_except.py` OK; the 114 links in the changed planning documents resolve (a script
  of this session). HANDOFF's current section is 5,905 bytes of the 8 KB.
- **Self-review**, before the suite: two first drafts claimed more than was read and were
  corrected: the Saturday research runs (not deep dives: `deep_dive.py:185` skips a held stock)
  and the text search for "lesson" (it also finds `FeedbackAgent`'s own prompt). The probe was
  dry-run on a made-up fixture, and symbols are masked in what it prints.

**Diff digest** (sha256 of `git diff 5e93d27 -- .` without this receipt, taken at the commit):
`32a40412bb4fe60921d749a299132d571478e2a167c43c68bec591e7695edef4`
