# DATA-4 implementation: build sheet (31 Dec 2026)

**Built, tested near the change and replayed (section 8); the full suite, the proof and the review are still to come.** Autopilot 1231-1107-p11 wrote this design, 1231-1112-p12 read what
section 6 had left open and wrote the call logs, 1231-1118-p13 wrote the rest, 1231-1123-p14 the tests (all Opus 5.6; section 7). Each reached
its context budget. 1231-1130-p15 read it all; 1231-1138-p16 ran it. On `story/DATA-4`, `a9e1658a`. Lines are those of main at `bb5866d7`. Card: [DATA-4](../stories/DATA-4.md).

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-4 (in progress) | links each trade to its advice, its analysis and the code that made it | 14 of 72 trades made on an advice can be followed back | every trade made on an advice leads to its analysis, 10 trading days | built, not live. On a replayed day: 72 of 72 trades lead to their analysis |

## 1. Advice

- `AdviceRecord` (`src/backend/shared/schemas/portfolio.py`) gets `advice_id` (new for every row), `source_run_ids`, `versions` and
  `made_at` (with its zone). Each has an empty default, so an old row reads as before and "" means not known.
- Set all four in `core/portfolio/pipeline.py`, just before `store.append_advice(rec)`, never inside `decide`: `gated_decide` runs
  twice for a holding (the acting exit rule and the recorded one), and `decide` stays as it is.
- `data_gate` stays None when the gate had nothing to say; the ids go in the field of their own.
- `source_run_ids` = `signals.forecast_run_ids` plus the run of each analysis the advice read: the holding's score
  (`exit_shadow.holding_score`, line 272), the top-up check (`candidates.top_up_wait`, line 203) and the exit rule's research
  verdict. A score-history row holds its run id in `report_json`, `decision_gate.run_id`. A stock with no forecast has no
  forecast run, and then the analysis is the only link.
- `rationale_hash`, `advice_ref` and `txn_id` do not change: `make_txn_id` hashes the reference, and re-runs are stopped by it.

## 2. Trades and dives

- `TransactionRecord` gets `advice_id`, `source_run_id` (the analysis of the idea a buy opened from) and `basis`: "advice", "idea",
  "parking", "corporate_action", or "" (a hand trade, a seed or a deposit: `source` and `side` say so; or a row from before).
- Writers: `autopilot._txn` (line 203: sells, top-ups, both legs of a switch; the buy leg also gets the idea's run),
  `_deploy_idle_cash` (line 732: an idea, no advice), `parking._row` (line 233), `corp_actions.py` line 446.
- `DeepDiveResult` and `ShelfIdea` (`schemas/discovery.py`) get `source_run_id`. `run_deep_dives` already holds it as
  `gate_run_id`. `shelf.apply_deep_dives` and `apply_redives` copy it. A re-dive always replaces it, with "" when the dive has none:
  an old run must never stand beside a new verdict. `candidates.watchlist_idea` takes it from its score row.
- `dive_record._dive_row` writes the run id and `versions`.

## 3. The stamp

- One function, for example `src/backend/shared/pipeline/versions.py`: `{"code", "model", "prompt", "config"}`, meaning what was running
  when the record was written. SA-013 (removed, never built) names model, prompt, config, weight and lesson versions.
- `code`: `job_outcomes.deploy_identity()[1]`, "" off Railway. `model`: `settings.LLM_MODEL_REASONING`. `prompt`: 8 characters of a hash of
  the analyst's and the aggregator's prompt text (no prompt version exists today). `config`: the deciding switches by name and value,
  since the card allows no new store that could explain a hash. Candidates: data gate mode, `exit_rule`, `hard_bind_verdict_enabled`,
  `learning_mode`.
- Analysis: on `FinalReport`, set in the orchestrator's `_apply_decision_gate` (line 905, both entry points use it), with `made_at`.
- Forecast: on `PredictionEnvelope` beside `decision_gate` (`generate_forecast.py` line 626 and the re-forecast). Not on each of the 30
  rows: they name their run already.
- `score_history.run_at` stays naive UTC: `get_latest_before` and others compare it as text. The zoned time is `made_at` in the report.

## 4. Model calls and outside requests

**Written first (p12):** `log_store.py`, `run_logger.py`, `search_shadow.py`, `financials/shadow.py`.
- `llm_calls` has `run_id` and `ticker`, `request_attempts` has `ticker`, in `_SCHEMA` and `_migrate`. `_insert` leaves out any later column the
  database does not have and writes the row anyway (it replaces the old two-column fallback).
- Both logs take the run in flight and its stock (`current_run_id`, `current_ticker`), else those of the new `calls_about(ticker, run_id=None)`.
  `calls_about` stamps these two tables only, never `app_logs`: the error backlog takes a row's run id and ticker out of its message, so
  stamping more warnings would regroup known errors. This replaces the earlier plan of `ticker=` on every `record_llm_call`: most of
  those calls sit in helpers that are given two prompts and no stock.
- `run_logger` passes its run id and ticker on, but no ticker for the call that resolves a stock: that is the text a person typed.
- The two shadow threads run inside `calls_about(ticker, run_id)` and `because("measure:search_shadow")` or `because("measure:financials_shadow")`,
  so `scripts/ops/run_cost.py` shows them as measurements under their run. Each page-reading thread gets its own copy of the context.

**Written after (p13):**
- `@about_its_ticker` (in `log_store.py`, for a function whose first argument is `ticker`) on `run_daily_review`, `generate_forecast` and
  `regenerate_envelope`. That covers the feedback, thesis, event, question, dossier and price-path calls.
- `with calls_about(symbol):` around `narrate(rec, signals)` in `pipeline.py`; around the model call of `cases.py` (near 869), `explain.py`
  (541), `challenge.py` (362) and `bare_judge.py` (211). For the last two give the dive's `source_run_id` too.
- Left without a stock, since they are about several or none: event classification, the weekly and morning mails, macro news, the
  pre-open check, IPO papers.

## 5. Tests, written first

1. An analysis, an advice and a trade, then the walk back from the trade to the searches and model calls. It fails today.
2. Two advice rows of one day, stock and reason have two ids. A sale, a top-up, both switch legs, an idle-cash buy and a parking
   trade each say what they rest on.
3. Old rows of every kind load, and their links read "not known".
4. `llm_calls`: a database from before, one whose migration failed, a call inside a run and one outside.
5. The same day's data through the old code (a git worktree) and the new: every verdict, size and price equal, byte for byte apart from
   the new fields. The day is 29 Dec 2026 on OPS-008's copy of production (`analysis_data/ops008/app/data`, last review 28 Dec):
   `analysis_data/data4/run.sh` runs both versions offline with the same supplied prices (flat, mixed, 18% down) and compares every file and
   table, with an old-against-old control. Written 31 Dec, not run.

The walk back is a small read-only module, used by test 1 and by the production watch `DATA-4-W1` (10 trading days).

## 6. What was open, now read and decided

- **The runs an advice read** come from one new function that reads the same rows again; `decide`, `holding_score`, `top_up_wait` and
  `EvidenceReader` are not touched (a test replaces `top_up_wait` with a two-argument fake). For a symbol and day: the row of
  `exit_shadow.latest_actionable_verdict(records(symbol), symbol, on, date.min)` (the holding's score), the row of
  `latest_before(symbol, session_close_at(on))` (the top-up check), and the row whose `run_at` is `evidence.research_run_at` (the exit rule).
  Readers: `ScoreStore().get_records` and `get_latest_before`, or for a guest `reads.records` and `reads.latest_before`. Forecast runs first,
  then these, each once. A failure logs and keeps the forecast's runs: it must never cost the advice.
- **A row's run id:** `candidates._report(record)["decision_gate"]["run_id"]`, beside `_gate_status`.
- **Switches in the stamp:** `decision_gate.mode` (`dg.gate_mode()`), `advisor.exit_rule` (by `cfg`, fallback "shadow"),
  `settings.RL_HARD_BIND_VERDICT_ENABLED`, `settings.RL_LEARNING_MODE`.
- **Prompt hash, per sector:** the upper-case constants of the sector's prompt module (`unified_analyst.SECTOR_SPECS[sector].prompts_module`,
  else the `generic` one's) and of `backend.shared.prompts.signal_aggregator`; kept per process. An advice uses its holding's sector.
- **Order in `_apply_decision_gate`:** stamp the report first; the stamp never raises, and a part it cannot read is "".
- **The re-forecast** sets its fields at `generate_forecast.py` lines 849 to 853 (`envelope.decision_gate = ...`): put `versions` there too, from the
  report, as at line 626.
- **What a member sees:** `portfolio_api.get_advice` returns whole advice rows, and `analyse.py` line 78 and `stream.py` line 138 whole reports. Leave
  `versions` out of all three (`exclude={"versions"}`). The ids and `basis` on trades may show.
- **Trades of no advice:** a hand trade, a file import, a seed and a deposit keep `basis` "": `source` and `side` say it.
- **The walk back:** `core/portfolio/provenance.py`, read-only, given the trade, the advice rows, a reader of score rows by symbol and the
  telemetry database. It answers the basis, the advice, each run with its analysis, searches (`request_attempts`, kind `search`) and model calls,
  and whether an analysis was reached. A run counts as found only when its score row is there.
- **The watch:** a coded check in `core/ops/watchdog/watches.py` (`@watch_check("trade_leads_to_analysis")`), made like `renamed_identity` (read-only
  sqlite, `_account_dirs`, `_ledger`). Occasion: an autopilot BUY or SELL with verdict EXIT, TRIM, SWITCH or ADD since the watch began, judged by
  the verdict, not by `basis`, so a trade whose basis went missing counts as wrong. The guest books' score history is at
  `guest_lane.scores_path()`. Its registry row and STATE row open when the story is accepted.
- **Fakes of `record_llm_call`** take any keywords except `test_chat_llm_hardening.py` line 27; the function's signature does not change now.
- A new module needs the architecture map made again, and the Atlas if the curated model changes.

## 7. What was built, and what to check (31 Dec, p13)

| Part | Where |
|---|---|
| Advice: `advice_id`, `source_run_ids`, `versions`, `made_at` | `pipeline._say_what_it_rests_on`; the runs from `provenance.advice_runs` |
| Trades: `basis`, `advice_id`, `source_run_id` | `autopilot._txn` and `_deploy_idle_cash`, `parking._row`, `corp_actions.book_actions` |
| Dives and ideas: `source_run_id`; the dive's `versions` | `deep_dive.py`, `shelf.apply_deep_dives` and `apply_redives`, `dive_record._dive_row`, `candidates.watchlist_idea` |
| The stamp | `versions.current(sector)`; on a report by `versions.stamp`, first in `_apply_decision_gate`; on a forecast by `_report_versions` |
| Model calls outside a run | `about_its_ticker` on the three workflows; `calls_about` in `pipeline`, `cases`, `explain`, `challenge`, `bare_judge` |
| Hidden from members | `versions` left out in `analyse.py`, `stream.py`, `portfolio_api.get_advice` |
| The walk back and the watch | `provenance.walk_back`; `watches.trade_leads_to_analysis` (no registry row yet: it opens at acceptance) |

Not in the design: `bare_judge`'s call is also marked `measure:bare_judge`, as `challenge`'s already was, since it now carries the dive's
run id and would otherwise count as the run's own cost in `scripts/ops/run_cost.py`.

**Checked by reading (p14):**
- A whole stored report did reach a member: `GET /history/{ticker}/latest` returns the score row with its `report_json`. `versions` is now
  taken out there (`history._without_versions`). The chat, the advice audit and the other screens take named fields only.
- No code was found that compares or hashes a whole report, envelope, idea or trade (searched for `==` on dumps and for hashes).
- `GET /portfolio/transactions` and the hand-trade answers show a trade's `basis`, `advice_id` and `source_run_id`: ids only, left in. No
  screen in `src/frontend/prototypes` lists a trade's fields by looping over them.
- The watch read only a stock's 90 newest analyses, so an older trade could have counted as wrong: it reads all of them now.
- A renamed stock: the walk looks under the advice's symbol and the trade's; the analysis was stored under the advice's.

**Still to check:** the time of `advice_runs`, which reads the score history twice more for each holding, on a real-size database.

**Tests written (p14), not run:** `tests/unit/test_provenance_data4.py` covers section 5, items 1 to 4: the walk back through the real
`analyse`, pipeline, advisor and executor; every kind of trade; old rows; the call logs with an old and an unmigrated database; the stamp; dives
and ideas; the four member routes; the watch, a guest book included. Item 5: scripts written (p15), not run.

## 8. First runs (31 Dec, p16)

- **The new tests:** 11 of 39 failed at the first run. Nine were one wrong stub call and one a stub a level too deep, corrected in the
  test. **One was a real fault:** the store moves all but a stock's newest 90 analyses to `score_history_archive`, and the
  watch read only the live table, so an old trade would have counted as leading nowhere. It reads both now. 39 of 39 pass.
- **The nearest 164 of 517 test files:** four tests failed, all comparing two runs' files byte for byte (`test_exit_evidence_pr009.py` two,
  `test_loss_limit_pr028.py`, `test_two_book_days_fresh1.py`). An advice now has a random id and a time, so these are held still there;
  every other byte is compared as before. All four pass.
- **Item 5, the review of 29 Dec replayed on a copy of production**, old code (`8b0a1357`) against new (`df6b4d16`; only documents and tests
  changed after it), the same prices:

| Prices | Advice and trades | Differences in books, ledgers, digests and other files |
|---|---|---|
| mixed (-30% to +15%) | 49 advice rows: HOLD, EXIT, TRIM, SWITCH; 39 trades | 0; old against old also 0 |
| all 18% down | 37 EXIT, 7 SWITCH, 5 HOLD | 0; first run two log rows (one more failed Nifty download, network off), a repeat 0 |
| flat | 49 HOLD, idle cash spent, parking sold | 0 |

  Left out of the comparison: DATA-4's own fields, clock times, latencies and the text of log lines. A planted paisa and a planted verdict were
  both noticed.
- **The walk back on that day:** the watch counts 28 (mixed) and 44 (down) trades made on an advice, none leading nowhere. On the old code's
  28 trades it counts 28.
- **The cost of `advice_runs`:** 0.5 s for the 49 holdings of a review, 0.09 s the slowest.
- **The prompt hash** is the same in two processes, for all five prompt sets.
- Written with it: the design's section 10 and data tables, the autopilot guide, modules M1, M3, M5, M6, testing case 09-S, the map and the Atlas.
- **Not run:** the other 353 test files, `proof`, the full suite, the fresh review.

## 9. The proof, and a test for every part (31 Dec, p17)

- **Proof** (`autopilot.sh proof main..story/DATA-4`): proven, on `a9e1658a` and again on `68f11900`. It says little by itself: without the change the test
  file stops at an import, because `versions.py` is not there. So each part was checked alone.
- **Each of the 67 parts (hunks) of the changed product files was put back alone** and the new test file run. 52 were noticed. Of the 15 others, four are two
  comments and two schema lines the migration adds as well. The other eleven were **seven behaviours without a test**: the stock and the run on the model
  calls of `bare_judge`, `challenge`, `cases` and `explain`; a watchlist idea's run; the stamp on a new forecast and on a re-forecast.
- **Four tests now cover those seven** (`68f11900`, tests only; 43 in the file). Put back again, all eleven parts are noticed. No product line changed.
- The whole diff and its tests were read again: no fault found.
- **Not run:** the full suite on `68f11900`, the fresh review.
