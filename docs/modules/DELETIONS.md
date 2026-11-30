# What deletes logs or data (LOG-2)

The owner's word, 29 Nov 2026: "lets make sure we are not deleting any logs or data". This file
is the inventory: every place that deletes, trims or overwrites, what it removes, and where each
one stands. Line numbers are at LOG-2 step A (30 Nov 2026). The guard keeps the delete list
true by function name, so a moved line does not make it stale.

## The short answer

- **The product's run logs are kept.** Kept with no cap: the console on the volume (LOG-1),
  `telemetry.db`'s `app_logs`, `llm_calls`, `run_summaries`, `job_runs` and `budget_readings`,
  and the model-call files. The outbox's removed messages go to `outbox_archive` (step B), and
  the sent-alerts log's cut lines to `data/archive/delivery/` (step C1; 418 lines on 30 Nov, cut
  first at 4,000).
- **Records are archived, not deleted, from LOG-2 step B** (accepted by its fresh review on
  30 Nov 2026; production still deletes them until it is deployed): the eight delete calls in
  seven places the guard marked `pending` now copy what they remove first, and remove nothing
  when the copy fails. No `pending` line is left.
- **Trims keep what they drop from LOG-2 step C1** (implemented 30 Nov 2026 on `story/LOG-2`,
  awaiting its fresh review; production still drops them until it is deployed): each row of
  "Trims" below says where. **Still dropped:** the older versions of files overwritten in
  place, which are **step C2**.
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

### Disposable: these go on being deleted

**This is the list for the owner.** None is a log, and none is the only copy of a record of
what the product did, except where a row says what is lost.

| What | Source | Why it may go |
|---|---|---|
| Local backups beyond the newest 7 | `services/data/backup.py:370`, `:379` | copies of live data (the newest that passed its drill, and the newest whole one, stay). 25 MB a night: keeping all would fill the volume in about 5 months. **Lost with them:** older versions of files that are overwritten in place |
| Off-site backup copies beyond 30 | `services/data/offsite.py:232`, `:356` | copies; no off-site target is set today |
| A day's plain console file | `services/data/stores/console_archive.py:223`, `:238` (`:235` a half-made gzip) | only after its gzipped copy reads back the same |
| Daily price files older than 550 sessions | `services/data/stores/eod_store.py:111` | a cache of NSE's public daily files; the first backfill fetched about two years of past days, and `fetch_day` asks for any day. That NSE will always serve them is not verified. **Say if you want them kept anyway** (about 4 MB a month). A setting of `discovery.history_days: 0` would delete them all (BACKLOG B-96) |
| One day's cost totals | `services/data/stores/log_store.py:605` | rebuilt in the same call from `llm_calls`, which is kept |
| A stock's membership index row | `services/data/stores/atlas_store.py:405` | an index; `scripts/atlas_etl.py` builds it again from each `portfolio.json`, with a new "added" date |
| The backlog's reading position | `core/ops/error_backlog.py` `refresh` | a bookmark in `app_logs` |
| Login tokens, signed out or expired | `services/data/stores/user_store.py:235`, `:243` | logins, not records |
| **A deleted account's data** (DPDP erasure) | `services/data/stores/atlas_store.py` `delete_user_completely`; `chat_session_store.py` `delete_user_turns`; `user_store.py:195-197` | the law and the app's "Delete my account" promise it. Model-call rows stay, with the user id cleared (`log_store.py:742`). Step B's archives that name an account are erased too: `outbox_archive` and `chat_turns_archive` (each in its own step, so a failure there never keeps the live rows; it is logged as an error and a second call finishes it). From step C1 the sent-alerts log and its archive lose the account's lines (`alerts.erase_user`, its own step), and the value-history archive goes with the account's folder. The other archives hold no account data |
| Working memory | the narration cache (2 days, `narrative_cache.py:63`); the 30-day dive memo (`shelf.py:945-967`); the event feed's already-seen list (`events/store.py:130`); a dossier's last 40 ingested event keys (`event_ingestor.py:261`); a backlog issue's recent days, run ids and tickers (`error_backlog.py` `_push_capped`) | bookkeeping for what was already done: every dive stays in `dives.jsonl`, each event in its `<SYMBOL>.jsonl`, each raw log row in `app_logs`. The narration is made again when needed. A dossier's save stamp, version and signature counter are left out of its archive for the same reason |
| What a model proposed that a cap refused | `dossier_curator.py:82` (observations beyond the day's 3, by materiality), `:133` (catalysts beyond the first 10) | never stored, so never a record of what the product did or knew; the same limits as before |
| Temporary and half-written files | `core/utils/atomic_io.py:62`; `core/portfolio/store.py:121`; `prediction_store.py:180`; `ledger_propagator.py:384`; `macro_news_cache.py:93`; `backup.py:302`; `offsite.py:150`, `:188`, `:192`, `:213`, `:349`, `:511`; `nse_client.py:59`; `store_migration.py:297` (an empty folder); `scripts/ci/guarded_suite.py:295` (build box) | never a record |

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
| `core/events/store.py:158` | a stock's shareholding snapshots beyond 8 quarters (first reached in about 2 years), or a quarter read again | `data/archive/events/ownership/<SYMBOL>.dropped.jsonl`. Append fails: nothing written (the feed logs it) |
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

### Files overwritten in place (step C2 checks which is the only copy of a record)

The writer keeps no old version (the dossier, the ledgers, the weight observations and the
shareholding file keep what a save drops from step C1, above). Step A did **not** trace for each whether its history is kept
elsewhere, except where this says so.

| File | Note |
|---|---|
| `portfolio.json` (`core/portfolio/store.py:172`) | trades are in `transactions.jsonl`. **A holding removed from a portfolio with no cash figure leaves no row** (`services/api/routes/portfolio_api.py` `delete_holding`) |
| the predictions tree: envelopes, feedback logs, ledgers, dossiers, weight memory | `archive_envelope` copies an envelope before some re-forecasts; not every writer is traced |
| the owner's settings: `agent_weights.json`, `agent_tasks.json`, `watchlist.json`, `category_tickers.json` (`ui_data.py:570`, `:1152`, `:1263`, `:1324`), `managed_tickers.json` (`log_buffer.py:205`) | no history found |
| `discovery/shelf.json` | its changes are appended to `shelf_events.jsonl` |
| the market regime (`regime/state.py:114`, `:319`), prompt enhancements (`enhancer.py:550`), the learning evidence report (`learning_evidence.py:580`) | not traced |
| the IPO history file (`core/ipo/history.py:107`, `:124`; run by `scripts/ipo_backfill.py`) | the code calls it "the only copy"; a symbol's earlier row is not kept |
| a stock's shared verdict row for a day (`services/data/verdict_store.py:135`) | a second publish that day replaces it |
| a day's stored weekly screen (`core/discovery/screen.py:159`), which is graded later | a second run that day replaces it |
| the weekly watch report (`core/ops/watchdog/report.py:225`) and the watchdog's state (`runner.py:42`) | no history found; last week's report then survives as its outbox message, deleted after 30 days |
| push subscriptions (`core/delivery/channels.py:96`, `:569`) | removed when the person unsubscribes, **and automatically when a send answers 400, 403, 404 or 410** (a wrong push key, 403, would remove them all) |

Other writers seen are caches (market, search, company-profile, symbol, surveillance,
corporate-event and IPO calendar files), the job outcomes view (every run is in `job_runs`) and
the ops-alert and watch-report bookkeeping of what was already sent. **This table is what
reading found; it is not proof that nothing else is overwritten** (the predictions tree's
writers are not all traced).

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
- **Boot** moves expired chat turns to their archive (from step B) and deletes expired login
  tokens (rows above).
- **Railway** keeps its own logs about 30 days (measured, LOG-1); the console archive is ours.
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
| Removed tickers' folders | the tree is 70 MB for 325 stock folders | under 1 MB a removal |
| **All records** | an estimate from the rows above | **about 20 MB** |
| Price files too, if wanted | 194 KB a session | 4 MB |

The table counts only what keeping more would add. The volume grows already: how fast was not
measured. If the whole of today's 498 MB (about five months, with a one-time 107 MB price
backfill in it) were growth, it would be about 100 MB a month, so with 20 MB more the free
space would last about three years (**an inference, on the high side for growth**). The catch
is the backups: each of the 7 local copies holds everything, so what is kept is stored up to 8
times (compressed in the copies). **Estimate, not measured.** From step B the watchdog warns
each morning while the volume has less than `watchdog.volume_free_warn_mb` (500 MB) free
(`volume_free_space_enough`, check `volume_free_space`); before it, only the console and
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
