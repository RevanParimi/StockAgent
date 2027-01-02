# What deletes logs or data (LOG-2)

The owner's word, 29 Nov 2026: "lets make sure we are not deleting any logs or data". This file
is the inventory: every place that deletes, trims or overwrites, what it removes, and where each
one stands. Line numbers are at LOG-2 step A (30 Nov 2026). The guard keeps the delete list
true by function name, so a moved line does not make it stale.

## The short answer

- **The product's run logs are kept.** Kept with no cap: the console on the volume (LOG-1),
  `telemetry.db`'s `app_logs`, `llm_calls`, `run_summaries`, `job_runs` and `budget_readings`,
  and the model-call files. `request_attempts` keeps 90 days there and its older months in the
  backup's bucket (DATA-3). The outbox's removed messages go to `outbox_archive` (step B), and
  the sent-alerts log's cut lines to `data/archive/delivery/` (step C1; 418 lines on 30 Nov, cut
  first at 4,000).
- **Records are archived, not deleted, from LOG-2 step B** (accepted by its fresh review on
  30 Nov 2026; production still deletes them until it is deployed): the eight delete calls in
  seven places the guard marked `pending` now copy what they remove first, and remove nothing
  when the copy fails. No `pending` line is left.
- **Trims keep what they drop from LOG-2 step C1** (accepted by its fresh review on 30 Nov
  2026; production still drops them until it is deployed): each row of
  "Trims" below says where.
- **Records written over keep their old version from LOG-2 step C2** (accepted by its fresh
  review on 30 Nov 2026; production still writes over them until it is deployed): each row of
  "Files overwritten in place" below says where, or why it may go. Some SQL rows updated in
  place and some bookkeeping files are not named yet (BACKLOG B-100).
- **Fixed in step A:** the operations backlog. A pruned or re-triaged issue is first copied into
  `error_issues_archive` (`core/ops/error_backlog.py`).
- **A new delete now fails CI** (`scripts/ci/check_deletions.py`) until it is listed with its
  reason in `scripts/ci/deletions_allowlist.txt`.

**Why two steps.** Almost every record store here is read by a buy, sell, size or grade (news
by the daily review; scores and daily prices by candidate picking; value history by the profit
figures), or it holds an account's own data. The card sends those changes to a fresh review.
The operations backlog is the one record store that is neither.

## What production is losing (measured)

Read-only probe, 30 Nov 2026 10:17 IST: counts, sizes and dates only. Each "after" figure is
the code's setting. This is what production deletes until step B is deployed.

| What | Removed after | Measured | State |
|---|---|---|---|
| Daily news feeds | 90 days | 65 files, 1 Sep to 30 Nov | **1 Sep's goes at the first feed update that adds news on 1 Dec (the 07:30 IST job at the earliest)**, then one a day. All 65, as they stood on 30 Nov at about 10:20 IST, are copied to the build box |
| Chat turns | 7 days, and all but a session's newest few | 26 numbers given, 2 rows left (the probe cannot say which rule took which) | ongoing |
| Delivered outbox messages | 30 days (a dead one's text is cleared at 30, its row at 180) | 271 delivered, oldest 30 Oct; 121 dead, oldest 29 Aug | ongoing |
| Score history | beyond a stock's newest 90 analyses | 2,122 rows, 204 stocks; 1 stock at 90, 18 above 60 | ongoing for that stock |
| Daily price files | beyond 550 sessions | 550 files from 9 Sep 2024 | one per new session (a cache, below) |
| Operations backlog issues | unseen for 90 days | 426 issues, oldest last seen 1 Sep | starting now; **step A keeps a copy** once deployed |
| Not reached yet | | ticker verdicts: 0 rows; value history: 93 of 400 lines; alerts log: 418 of 4,000 lines; IPO ledgers from Aug and Sep 2026, kept 400 and 1,200 days | nothing lost yet |

The build box's copy of the feeds: `analysis_data/log2/macro_news_20261130.tar.gz`
(git-ignored; 65 files, 2,772 entries, public news only; sha256 `c36215df…ff09f`). It holds 30
Nov's feed only as far as it had got; **from about 1 Mar 2027 feeds that are not in the copy
would start to go**, so step B (or a fresh copy) is needed by then.

## Every delete call (what the guard sees)

`python scripts/ci/check_deletions.py --list` prints them with their current lines.

### Kept first

Step B's helper is `services/data/stores/record_archive.py`: rows go to `<table>_archive` in the
same SQLite file, in the same transaction as their delete (with `archived_at` and
`archive_reason`; a column the table gains later is added to its archive); files and folders are
renamed into `data/archive/`, never over a file already there. Readers read only the live
tables and folders, so what each sees is unchanged.

| Source | What happens |
|---|---|
| `services/background/macro_news_cache.py` `_cleanup_old_files` | a day's news feed older than 90 days (`macro_news.retain_days`) moves to `data/archive/macro_news/`; one that cannot be moved stays and is tried at the next update |
| `services/data/stores/chat_session_store.py` `_archive_beyond_newest` (each chat turn) | a session's turns beyond the newest kept go to `chat_turns_archive`; the new turn is saved even when that copy fails |
| `services/data/stores/chat_session_store.py` `sweep_expired` (each start) | chat turns older than 7 days go to `chat_turns_archive` |
| `core/portfolio/retention.py` `_prune_outbox` (23:20 IST) | delivered messages after 30 days and dead letters after 180 go to `outbox_archive`; a dead letter's text is copied there before it is cleared at 30 days |
| `core/portfolio/retention.py` `_prune_ticker_verdicts` (23:20 IST) | shared verdict rows older than 400 days go to `ticker_verdicts_archive` |
| `services/data/stores/score_store.py` `prune_old_records` (each saved analysis) | analyses beyond a stock's newest 90 (`scheduler.score_history_max_rows`) go to `score_history_archive`, thesis, drivers and risks included; the analysis is saved even when the copy fails |
| `services/api/routes/ui_data.py` `_cleanup_ticker_rl_data` (the owner removes a managed ticker) | the ticker's whole prediction folder moves to `data/archive/removed_tickers/<sector>/<TICKER>-<UTC time>/`; one that cannot be moved stays in place |
| `core/ops/error_backlog.py` `prune` | the pruned issues are copied to `error_issues_archive` in the same transaction; if the copy fails, nothing is pruned. The copies, the owner's triage notes included, are kept with no end (the backlog holds message templates, never raw text or account data) |
| `core/ops/error_backlog.py` `_save` | rewrites an issue row. Its counts rebuild from `app_logs`; when the triage changes (the owner's, or a recurrence that reopens it) the old row is copied first |
| `scripts/backfill_score_history.py:186` | the owner's `remove` mode deletes only the rows that script copied, after backing up `scores.db` |
| `services/data/stores/history.py` `_leave` (after the 23:30 backup, DATA-3) | a run log's closed month goes to the backup's bucket; it leaves the volume once its last row is older than 90 days (`history.volume_days`), every day in it is counted in `metrics.db`, tonight's backup is off-site, and the bucket's copy, fetched again, equals it byte for byte. `history()` reads both places as one |
| `services/data/stores/history.py` `_leave_table` (the same night, DATA-3) | a month of `telemetry.db` `request_attempts`, once all its days are older than 90 days, under the same three conditions; all its rows in one transaction or none. `history()`, `scripts/ops/run_cost.py` and `provenance.walk_back` read both places |

### Disposable: these go on being deleted

**This is the list for the owner.** None is a log, and none is the only copy of a record of
what the product did, except where a row says what is lost.

| What | Source | Why it may go |
|---|---|---|
| Local backups beyond the newest 7 | `services/data/backup.py:370`, `:379` | copies of live data (the newest that passed its drill, and the newest whole one, stay). 25 MB a night: keeping all would fill the volume in about 5 months. Older versions of files written over are kept in `data/archive/` from step C2, so they no longer go with the backups |
| Off-site backup copies outside the rota: 7 nights, one a week for 4 weeks, one a month for 12 | `services/data/offsite.py:232`, `:356` | copies; never the archive's own objects (`history/`) |
| A day's plain console file | `services/data/stores/console_archive.py:223`, `:238` (`:235` a half-made gzip) | only after its gzipped copy reads back the same |
| Daily price files older than 550 sessions | `services/data/stores/eod_store.py:111` | a cache of NSE's public daily files; the first backfill fetched about two years of past days, and `fetch_day` asks for any day. That NSE will always serve them is not verified. **Say if you want them kept anyway** (about 4 MB a month). A setting of `discovery.history_days: 0` would delete them all (BACKLOG B-96) |
| One day's cost totals | `services/data/stores/log_store.py:605` | rebuilt in the same call from `llm_calls`, which is kept |
| A stock's membership index row | `services/data/stores/atlas_store.py:405` | an index; `scripts/atlas_etl.py` builds it again from each `portfolio.json`, with a new "added" date |
| The backlog's reading position | `core/ops/error_backlog.py` `refresh` | a bookmark in `app_logs` |
| An open day's daily figures, and how the last count went | `services/data/stores/metrics_store.py` `write_day`, `note_run` (DATA-2) | counted again from the raw rows, which are kept; a closed day is never written again. **A later removal of raw rows may take only a day that is closed, known and fully understood, and never a ledger or result file** |
| The background owner's record, when a job's start could not be written to it | `core/ops/background_owner.py` `_drop_record` | the old copy would say the job is still due, and the next owner would run it twice. It is made anew at the next good write; the runs are in `job_runs` (SA-037) |
| Login tokens, signed out or expired, and an account's other sessions when its password changes; sign-in limit counters past their 15-minute window or cleared by a right password | `services/data/stores/user_store.py` `revoke_session`, `sweep_expired_sessions`, `set_password`, `reserve_login_attempt`, `release_login_attempt` | logins, not records; a counter holds only hashed keys and a time (FIX-066) |
| **A deleted account's data** (DPDP erasure) | `services/data/stores/atlas_store.py` `delete_user_completely`; `chat_session_store.py` `delete_user_turns`; `user_store.py:195-197` | the law and the app's "Delete my account" promise it. Model-call rows stay, with the user id cleared (`log_store.py:742`). `user_store.delete_user` removes the sessions, `chat_usage` and the user only: **the account's `analyse_usage` rows and the `used_by` and `used_at` of the invite it signed up with stay** (a pseudonymous id; MOD-10, BACKLOG B-184). Step B's archives that name an account are erased too: `outbox_archive` and `chat_turns_archive` (each in its own step, so a failure there never keeps the live rows; it is logged as an error and a second call finishes it). From step C1 the sent-alerts log and its archive lose the account's lines (`alerts.erase_user`, its own step), and the value-history archive goes with the account's folder. The other archives hold no account data |
| Working memory | the narration cache (2 days, `narrative_cache.py:63`); the 30-day dive memo (`shelf.py:960-977`) and a stock's entry in it when its analysis was of another company (`shelf.py:979-991`, added by MOD-6, 2 Dec); the event feed's already-seen list (`events/store.py:138-143`, cite corrected by MOD-7, 2 Dec); a dossier's last 40 ingested event keys (`event_ingestor.py:261`); a backlog issue's recent days, run ids and tickers (`error_backlog.py` `_push_capped`) | bookkeeping for what was already done: every dive stays in `dives.jsonl`, each event in its `<SYMBOL>.jsonl`, each raw log row in `app_logs`. The narration is made again when needed. A dossier's save stamp, version and signature counter are left out of its archive for the same reason |
| What a model proposed that a cap refused | `dossier_curator.py:82` (observations beyond the day's 3, by materiality), `:133` (catalysts beyond the first 10) | never stored, so never a record of what the product did or knew; the same limits as before |
| Temporary and half-written files | `core/utils/atomic_io.py:62`; `core/portfolio/store.py:121`; `prediction_store.py:180`; `ledger_propagator.py:384`; `macro_news_cache.py:93`; `backup.py:302`; `offsite.py:150`, `:188`, `:192`, `:213`, `:349`, `:511`; `nse_client.py:59`; `store_migration.py:297` (an empty folder); `scripts/ci/guarded_suite.py:295` (build box); `scripts/docs/run_kt_checks.py` `main` (the copy of the sources a run made to test in); `history.py` `_archive_month`, `_check_copy`, `_fetch`, `_put` (its temporary folder) | never a record |

## What the guard cannot see

It reads delete calls and delete SQL. It cannot see a file rewritten with less in it, an
`UPDATE` or `ON CONFLICT ... DO UPDATE` that clears or replaces, a setting changed to keep
less (a shorter retention), SQL assembled from pieces, `from shutil import *`, a shell command
or a library that deletes. A new one of these gets past CI: reviews must look for them. These
were found by reading the code (by the builder and by the Opus check).

### Trims: record data dropped by a rewrite (kept from step C1)

Each trim still keeps its limit, so a reader sees what it saw before. From step C1 what it
drops is appended to an archive file first (`record_archive.append_lines`, or
`keep_before_rewrite`, which compares the file on disk with the new version); when that append
fails, the file is not rewritten. `dropped.jsonl` lines read `{archived_at, what, reason,
dropped}`. Line numbers here are at step A.

| Source | What is dropped | Kept in (step C1) |
|---|---|---|
| `core/portfolio/retention.py` `_prune_outbox` | a dead letter's message text, after 30 days | `outbox_archive`, copied before it is cleared (step B) |
| `core/portfolio/retention.py:140` | **value history** (a ledger) beyond 400 points; deposit points stay. An older line that cannot be read, or has no total, went without a word (`:105-111`) | `data/portfolio/<user>/archive/value_history.jsonl`, the lines as they were, unreadable ones too; in the account's folder, so account deletion removes it. Append fails: no trim |
| `core/ipo/signals.py:181`, `core/ipo/verdicts.py:204` | IPO demand snapshots after 400 days; IPO verdicts after 1,200 | `data/archive/ipo/ipo_signals.jsonl`, `ipo_verdicts.jsonl`, the rows as stored. Append fails: no prune (the caller logs it) |
| `core/delivery/alerts.py:194` | the sent-alerts log: cut to its newest 2,000 lines past 4,000 (it names accounts) | `data/archive/delivery/alerts_sent.jsonl`. Append fails: no cut. Account deletion removes the account's lines from the log and the archive (`alerts.erase_user`) |
| `core/intelligence/rl/agents/dossier_curator.py:82`, `:236` | a stock's dossier observations beyond the newest 30 | `data/archive/predictions/<sector>/<TICKER>/<TICKER>_dossier.dropped.jsonl`, written by `PredictionStore.save_dossier` for every row from here to the distillation's |
| same file `:93`, `:115`, `:146` | evidence dates (10), guidance (20), open questions (12) | the dossier's `dropped.jsonl` (an entry that changed keeps its earlier version) |
| same file `:126`, `:130`, `:133` | each new thesis and flow note replaces the last | the dossier's `dropped.jsonl` |
| same file `:234`, `:252`, `:258` (Monday's distillation) | dead response signatures; observations the model folds into a summary; signatures it drops. It also rewrites the business summary and flow notes | the dossier's `dropped.jsonl` |
| `src/backend/shared/schemas/feedback.py:760` | a factor's miss events beyond 12 (the total count stays) | the ledger's `dropped.jsonl` (`<TICKER>_learning_ledger`, `_shared_ledger`, `_market_ledger`), by `save_*_ledger` |
| `core/intelligence/rl/provenance.py:89` | a lesson's oldest evidence lines beyond its cap | the ledger's `dropped.jsonl`, by lesson id |
| `core/intelligence/rl/stores/prediction_store.py:442` | weight observations beyond 260 days, and a re-run's replaced record for the same day | `<TICKER>_weight_observations.dropped.jsonl` |
| `core/events/store.py:164-176` (`save_ownership`; cite corrected by MOD-7, 2 Dec) | a stock's shareholding snapshots beyond 8 quarters (first reached in about 2 years), or a quarter read again | `data/archive/events/ownership/<SYMBOL>.dropped.jsonl`. Append fails: nothing written (the feed logs it) |
| `services/data/stores/api_usage.py:85` | the month's search-call counters, reset each month. Each pipeline run's calls are also appended to `data/logs/api_usage_events.jsonl`; calls outside a run are not | `data/archive/logs/api_usage_months.jsonl`, the month that ends. **The one exception:** if that append fails, the counters restart anyway and an error is logged, because last month's count carried over would read as this month's calls. An unreadable counter file is still written over (a counter; the per-run events stay) |

For the dossier, the ledgers, the weight observations and the shareholding file, a file that
cannot be read is moved into the same archive folder as `<name>.unreadable-<UTC time>` before
the new one is written; before step C1 it was written over. When the dossier's, a ledger's or
the weight observations' archive cannot be written, the save raises as a failed write does
(its callers log it and go on; the file stays as it was). The paper lane's own tree
(`data/rl/paper/predictions/`) keeps its archive beside it, in `data/rl/paper/archive/predictions/`;
nothing reads either archive.

**Not kept, by design (on the owner's list above, "Disposable"):** the working memory and the proposals a
cap refuses before they are stored.

### Files overwritten in place (kept from step C2)

A save that writes over one of these first appends what the old version held that the
new one lacks (`record_archive.keep_previous`: the same comparison as the trims, one line
`{archived_at, what, reason, dropped}`) to the same path under `data/archive/` with
`.dropped.jsonl`, or, for an account's files, to its own `portfolio/<user>/archive/`.
Lists of records are compared record by record where a key names them (envelope rows by
date, lessons by id, shelf ideas by symbol), so a change keeps the changed fields, not
the whole record. Save stamps and run markers are left out. When the append fails, the
file is not written; an unreadable file is moved there as `<name>.unreadable-<UTC
time>`. Readers read only the live file, so what each sees is unchanged.

| File | Source | Kept in (step C2) | When the archive cannot be written |
|---|---|---|---|
| `portfolio.json`, digests, briefs, weekly reviews | `core/portfolio/store.py` `_write_json` | `portfolio/<user>/archive/<same path>.dropped.jsonl` (`updated_at`, `last_autopilot_run` left out). A holding removed without a cash figure is now there, whole. Account deletion removes it with the folder | `RuntimeError`, as for a failed write; nothing written |
| Forecast envelopes | `prediction_store.py` `save_envelope` | `data/archive/predictions/<sector>/<T>/<cycle>_prediction_envelope.dropped.jsonl`, rows compared by date (a daily revision keeps each row's earlier confidence, agent scores, assumptions, counts). A re-forecast's whole envelope is also still copied to `archived_envelopes/`, as before | `RuntimeError`; the callers log it, as a failed write |
| Feedback logs, control logs, the weight memory, off-market signals | `prediction_store.py` | the same folder (a re-run's replaced feedback entry, the weight memory's earlier weights without its stamp) | as above |
| The three learning ledgers, whole | `prediction_store.py` `save_*_ledger` | the same files as step C1's, lessons compared by id: a lesson's earlier confidence and counters, a lesson moved out, the miss counters, and C1's cut evidence and miss events (`last_updated` left out) | as above |
| The lesson cold store | `ledger_propagator.py` `_save_cold_store` | `<T>_archived_lessons.dropped.jsonl`, by lesson id: a lesson resurrected into the ledger is kept before the cold store forgets it (its ledger save comes after) | `RuntimeError`, as for a failed write |
| Prompt enhancements | `enhancer.py` `save_enhancements` | `<cycle>_prompt_enhancements.dropped.jsonl` beside the ledgers' | raises; the forecast logs it and goes on with the earlier file |
| The market regime | `regime/state.py` `_write_state`, `_write_state_with_marker` | `data/archive/predictions/_regime_state.dropped.jsonl`: each day's replaced streak, label and day marker | logged; the state is not written (deployment then reads no label for the day, as for a failed write) |
| Seasonal validation | `seasonal/validator.py` `save_state` | `data/archive/predictions/<sector>/_seasonal_validation.dropped.jsonl` | raises, as a failed write |
| A month's scorecard, learning evidence | `scorecard.py` `save_scorecard`, `learning_evidence.py` `save_report` | `data/archive/eval/scorecards/`, `.../learning_evidence/` (the `.txt` is rendered from the JSON) | raises; the earlier file stays |
| A day's screen run again | `discovery/screen.py` `_persist` | `data/archive/discovery/screens/<date>_screen.dropped.jsonl` | logged; the first run's file stays |
| The shelf | `discovery/shelf.py` `save` | `data/archive/discovery/shelf.dropped.jsonl`, ideas by symbol (an idea's fields before a re-dive, an idea that left). Its one-line-per-change events log stays as it was | raises, as a failed write |
| The weekly watch report | `ops/watchdog/report.py` `_save_json` | `data/archive/ops/watch_report.dropped.jsonl` (last week's report) | logged; not written |
| The owner's settings: `agent_weights.json`, `agent_tasks.json`, `watchlist.json`, `category_tickers.json`, `managed_tickers.json` | `ui_data.py` `_write_setting`, `_save_custom_weights`; `log_buffer.py` `save_managed_tickers` | `data/archive/<name>.dropped.jsonl` (a removed ticker, an earlier weight). A torn weights file is moved aside instead of being read as empty and written over | raises (the request fails); the file stays |
| The news feed's day file | `macro_news_cache.py` `_save_file` | `data/archive/macro_news/<date>.dropped.jsonl` (a refresh only adds, so normally nothing); a torn day file is moved aside instead of written over | logged; not written |
| The IPO history (`core/ipo/history.py` `upsert`, `upsert_many`; "the only copy") | `IpoHistoryStore._rewrite` | `data/archive/ipo/ipo_history.dropped.jsonl`: a symbol's replaced row, and an earlier duplicate the rewrite folds, each as one line | raises; the file stays whole |
| A stock's shared verdict row for a day (`ticker_verdicts`) | `services/data/verdict_store.py` `publish_projection` | `ticker_verdicts_archive`, reason `replaced_same_day`, in the same transaction, only when a field changes | rolled back; returns False, as for any failed publish |

**Disposable: written over, and may stay so** (on the owner's list):

| What | Source | Why it may go |
|---|---|---|
| Push subscriptions | `core/delivery/channels.py` `PushStore.remove` | a browser's delivery address and keys, not a record: removed when the person unsubscribes, or when a send answers 400, 403, 404 or 410. A wrong push key would answer 403 for all of them and remove every one (BACKLOG B-99). An account's deletion does not remove its entry from this file, the one the sender reads (BACKLOG B-175; [M9](M9-delivery.md) section 4) |
| Bookkeeping of what was already sent or checked | the watchdog's state (`runner.py`), the watch report's `watch_report_state.json`, the ops alerts' state (`ops_alerts.py`), the event feed's `state.json`, the Atlas prep marker, the self-heal checkpoint, the nightly audit summary | each says only what was already done; the notices sent are in the outbox and its archive, each run in `job_runs`, each grade in the audit store |
| The job outcomes view | `job_outcomes.py` | every run is in telemetry's `job_runs` |
| The last backup's status (`backup_status.json`) and an archive sidecar's drill mark (added by MOD-12, 3 Dec) | `backup.py` `_write_status`, `mark_drill` | each night's summary is also a console line, kept in the archive |
| The search shadow's weekly call counters (`search_shadow_budget.json`, restarted each Saturday) | `search_shadow.py` `reserve_call` | a counter; each row of `search_shadow.jsonl` carries the count as it stood (added by MOD-2, 1 Dec) |
| In a company's `data/financials` file: NSE's list as last read, the days it was asked and the count of failed requests (added by PR-021, 30 Dec) | `services/data/financials/store.py` `FinancialStore.update` | bookkeeping, asked again from NSE; the figures' rows beside it are only added |
| NSE's field names for each ticker (`data/nse/key_registry.json`) and the learned company names (`data/company_names.json`), each merged and written over | `nse_key_registry.py` `update_registry`; `symbol_resolver.py` `learn_company_name` | caches: found again from the next answer (added by MOD-2, 1 Dec) |
| Caches of public or fetched data | the market, search, company-profile, symbol, surveillance, corporate-event, corporate-action, bulk and block deal, listing, index-watch and IPO calendar files; the insider filings cache (`insider.py`); the last pledge reads (`pledges.py`; one more than 200 days old drops); the IPO research and extraction caches (`ipo/research.py`, `ipo/deep_dive.py`); the holiday calendar; the auditor's size-index lists and closes (`core/audit/size_yard.py`; the closes are only added to) | fetched again; what a decision took from them is in its own record (an IPO's verdict, a dive, an envelope; each size-matched grade keeps its bucket, the day its lists were read and both closes). For the holiday calendar a refetch of a coming year can write fewer dates than before (BACKLOG B-103). For the IPO calendar, a closed issue's final bid ladder is not fetched again (the refresh asks only for open issues and NSE's past list carries none): the capture ledger keeps the last reading ([M8](M8-ipo.md) section 4) |

Writers under `scripts/` that write into the repository (the documents, the map) are not
data. **This table is what reading found** (each `write_text`, atomic write and rename
under `core/`, `services/` and `src/` was looked at on 30 Nov 2026); a new writer gets
past CI, so reviews must look for one.

### Moves that already keep everything

Monday's lesson cleanup moves stale lessons into a per-stock cold store
(`ledger_propagator.py` `archive_stale_lessons`). Until step B one case lost them (not seen in
production, which has no cold store yet): a cold-store file that could not be read was read as
"empty" and written over with only the new lessons. **From step B** the cleanup renames an
unreadable cold store to `<name>.unreadable-<UTC time>` beside it and starts a new one; if the
rename fails, nothing is archived that week. Resurrection still reads an unreadable file as
empty, as before. The prediction quarantine and the Atlas
cutover move folders; an unreadable `portfolio.json` is renamed aside; the identity
reconciliation writes a backup and a log first. `scripts/clean_ledger_errors.py` keeps one
`.bak`, which a second `--apply` would overwrite.

## Outside the code

- **Redeploys** replace the container. Only `/app/data` (the volume) survives. Written outside
  it: the report of a hand-run learning evaluation (`outputs/eval/`, `run_eval.py:90`) and a
  factor-data cache (`core/data/cache/iima_ff`, downloaded again).
- **A background thread's own crash** is never stored (MOD-12, 3 Dec, reproduced): Python prints
  it to the error stream, not through logging, so neither the console archive nor `app_logs` holds
  it; only Railway's log, for about 30 days (BACKLOG B-95).
- **The warning store keeps less than the console** (MOD-12, 3 Dec): `app_logs` holds the first
  4,000 characters of a message (the console archive keeps it whole), and drops the store's own
  warnings, which reach the console and its archive only.
- **Boot** moves expired chat turns to their archive (from step B) and deletes expired login
  tokens (rows above).
- **Railway** keeps its own logs about 30 days (measured, LOG-1); the console archive is ours.
- **Before logging is set up** (MOD-1, 1 Dec): the config loader's `[config] loaded` line never
  reaches the archive (0 in 30 Nov's file for 12 starts), and by the code its warnings would
  reach only Railway's log.
- **An analysis's inputs and the model's raw answers are never written** (MOD-3, 1 Dec): the
  bundle text and both prompts, and the answers before parsing (only the first 500 characters of
  an unreadable aggregator answer reach the console). The parser also cuts what it keeps: a
  summary at 1,200 characters, other text fields at 400, lists at 5. Not a delete, but what a
  model was shown cannot be read back.
- **What the learning loop's models were shown is never written either** (MOD-4, 1 Dec): the
  prompts and raw answers of the miss analysis, thesis review, curator, distill, event
  ingestion, research, forecast profile, blindspot and shock-check calls (only excerpts of an
  unreadable miss analysis or thesis answer reach the console, and the shock check logs its
  headline, not the news it rated). The off-market fetch's errors are DEBUG lines, which no
  log keeps (BACKLOG B-135).
- **The Dockerfile** removes only the build's package lists. No Railway setting or CI job that
  deletes volume data was found in the repository; Railway's own settings were not read.

## Space (measured before keeping more)

Volume, 30 Nov: 4,614 MB, **498 MB used, 4,100 MB free**.

| Kept in addition | Measured basis | About a month |
|---|---|---|
| Score history | 779 rows in 30 days, 16.2 KB each (the most that could be pruned) | 13 MB or less |
| Outbox messages | 310 rows in 30 days, 6.9 KB of payload each | 2 MB |
| News feeds | 32 KB a day | 1 MB |
| Chat, backlog copies | small rows, rare events | under 1 MB |
| What trims drop (step C1) | **an estimate, not measured:** up to about 2 KB a day for each of the 60 managed stocks whose full dossier the 16:30 review saves (3 observations, the confirmed signatures' earlier versions, a replaced thesis), over 22 sessions, plus small ledger lines | about 3 MB |
| What saves write over (step C2) | **an estimate, not measured:** each review revises a stock's remaining forecast rows (about 15): each keeps its changed fields, about 250 bytes, so about 4 KB a stock a day; a ledger's changed lessons about 1 KB; 60 stocks, 22 sessions. Portfolios, the regime, settings, screens and reports add little | about 7 MB |
| Removed tickers' folders | the tree is 70 MB for 325 stock folders | under 1 MB a removal |
| **All records** | an estimate from the rows above | **about 30 MB** |
| Price files too, if wanted | 194 KB a session | 4 MB |

The table counts only what keeping more would add. The volume grows already: how fast was not
measured. If the whole of today's 498 MB (about five months, with a one-time 107 MB price
backfill in it) were growth, it would be about 100 MB a month, so with 30 MB more the free
space would last about two and a half years (**an inference, on the high side for growth**). The catch
is the backups: each local copy holds everything, so what is kept was stored up to 8 times
(compressed in the copies), and up to 4 since DATA-1 (3 copies once one is confirmed off-site). **Estimate, not measured.** From step B the watchdog warns
each morning while the volume has less than `watchdog.volume_free_warn_mb` (500 MB) free
(`volume_free_space_enough`, check `volume_free_space`), and since DATA-1 60 days before that
day comes, from nightly sizes (`telemetry.db` `store_sizes`); before step B, only the console and
model-call archives were watched (250 MB).

## The guard

`python scripts/ci/check_deletions.py` runs in CI's guard job, and a test runs it in the suite.
It reads `core/`, `services/`, `src/` and `scripts/`, and fails on: a delete that is not
listed (a SQL delete's key names its table, so one cannot be swapped for another); more deletes
in a function than listed; an entry with nothing behind it; a line without a known class and a
reason; and any `pending` line (step B archived the seven places that had one, and emptied
`PENDING`). `tools/` (the map's generator, which writes into the repository) is
not read.

MOD-1 to MOD-12 check what each module deletes against this file.
