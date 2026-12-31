# DATA-4 implementation: build sheet (31 Dec 2026)

**Nothing is built.** Autopilot 1231-1107-p11 (Opus 5.6) read the code and wrote this design, then reached its context budget.
No code, no test and no branch exists. Lines are those of main at `bb5866d7`. Card: [DATA-4](../stories/DATA-4.md).

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-4 (in progress) | links each trade to its advice, its analysis and the code that made it | 14 of 72 trades made on an advice can be followed back | every trade made on an advice leads to its analysis, 10 trading days | not built yet |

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

- `llm_calls` gets `run_id` and `ticker`, in `_SCHEMA` and in `_migrate` (`log_store.py` lines 145 and 394), by default from
  `current_run_id` and `current_ticker`. The insert's fallback for a missing column (line 509) must know both names, or a migration
  that met a lock loses every call. `run_logger.log_llm_call` is given both today and drops them at its mirror: pass them on.
- `request_attempts` has the run id already; give it `ticker` the same way.
- `search_shadow._job` and `financials/shadow._job` run on threads of their own with no run open, though both are given the run id and
  the stock. Open `run_context` there; the page reader's pool (`search_shadow.py` line 538) needs the context copied too.
- Calls outside a run that know their stock (narrator, thesis review, feedback, event ingestor, dossier, price path, cases,
  explain, challenge, bare judge): optional `ticker=` and `run_id=` on `record_llm_call`.
- **Do not open a stock context around the daily review.** `error_backlog._norm_text` takes the row's run id and ticker out of the message, so
  stamping more warnings can change the groups of known errors. Check the two shadow threads for the same effect.

## 5. Tests, written first

1. An analysis, an advice and a trade, then the walk back from the trade to the searches and model calls. It fails today.
2. Two advice rows of one day, stock and reason have two ids. A sale, a top-up, both switch legs, an idle-cash buy and a parking
   trade each say what they rest on.
3. Old rows of every kind load, and their links read "not known".
4. `llm_calls`: a database from before, one whose migration failed, a call inside a run and one outside.
5. The same day's data through the old code (a git worktree) and the new: every verdict, size and price equal, byte for byte apart from
   the new fields. Which copy of a day to use is not settled; look in `analysis_data/` first.

The walk back is a small read-only module, used by test 1 and by the production watch `DATA-4-W1` (10 trading days).

## 6. Not read yet, so not decided

- Which run the exit rule's research verdict came from (`exit_shadow.EvidenceReader`), and what guest books read (`guest_reads.py`).
- Whether `portfolio_api.py` lines 872 and 904 return whole advice and trade rows to a member: if so, decide whether `versions` belongs there.
- The re-forecast's writer, how the other watches are measured, and test fakes of `record_llm_call` with a fixed signature
  (`test_role_models_pr012.py`, `test_second_search_pr044.py`, `test_portfolio_narrator.py`).
- A new module needs the architecture map made again, and the Atlas if the curated model changes.
