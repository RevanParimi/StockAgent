# LOG-2 step C2 — implementation receipt: a record written over keeps its old version

**Story:** [LOG-2](../stories/LOG-2.md), step C, second part, as split in
[step C1's receipt](LOG-2-C1-implementation.md). The owner's word of 29 Nov: "lets make sure
we are not deleting any logs or data". Card item 2: "an overwrite of a record in place ─►
keep the old version". Profit-path step: **measure** (the record of what the product did,
knew and was told).

**Lane: decision path** (the card's, step A's split). Reason: the files changed are read by a
buy, sell, size or grade (envelopes by every decision and the grader, the ledgers and prompt
enhancements by every forecast, the regime by idle-cash deployment, the shelf and the day's
screen by buying and their grading, the scorecard is a grade, the managed list decides what
is reviewed), or hold an account's data (`portfolio.json`, digests). **Status after this
phase: `review_required`.** The next fresh conversation performs the hard review from
`REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1130-1738-p1`, code-server, Opus 5.5 at xhigh, Mon 30 Nov
  2026 from about 17:40 IST). Baseline **`22095a8`** (`main` with the in-progress record, on
  `a1fab4c`, which holds C1's merge `036714e`). **Revision for review: `e209385`** on
  `story/LOG-2` (local only, one commit). Only a fresh review's acceptance merges it.
- **Production:** nothing read, pushed, deployed, run or sent in this phase. GitHub CI for
  `a1fab4c` (origin/main at the start): **green** (run 46397978645, `check_github_ci.py`,
  17:40 IST).
- Box check "nothing new" at the start; the daily health line for 29 Nov was already written.

## What was found (the trace step A left open)

Step A's table listed 11 kinds of file written over, "the predictions tree's writers not all
traced". This phase looked at every `write_text`, atomic write, `os.replace` and
`replace_with_retry` under `core/`, `services/` and `src/` (110 call lines in 65 files) and
sorted each: a record written over (kept now), bookkeeping or a cache (disposable, with a
reason), already kept (C1, step B), or a repository file written by a script. Found beyond
step A's table: the **monthly scorecard** and the **learning evidence** made again for a
month, **seasonal validation**, **off-market signals**, **control logs**, the **lesson cold
store** (a resurrected lesson leaves it before its ledger is saved), an account's
**digests, briefs and weekly reviews** (a same-day rerun), the **shelf** (its events log has
one line per change, not the idea's fields; an unreadable shelf was read as empty and written
over), the **news feed's day file** (an unreadable one was read as empty and written over)
and the **agent weights** file (a torn one was read as empty, so a save for one sector wrote
over every other sector's weights).

## Acceptance (step C, C2's part) and where each is met

| File written over | Kept in | When the archive cannot be written |
|---|---|---|
| `portfolio.json`, digests, briefs, weekly reviews (`PortfolioStore._write_json`) | `portfolio/<user>/archive/<same path>.dropped.jsonl`; `updated_at` and `last_autopilot_run` left out. A holding removed without a cash figure (`delete_holding`'s `remove_holding` path) is there whole | `RuntimeError` before writing, as a failed write |
| Envelopes, feedback logs, control logs, weight memory, off-market signals (`PredictionStore`) | `data/archive/predictions/<same path>.dropped.jsonl` (C1's placement); envelope rows compared by date | `RuntimeError`, as C1 |
| The three ledgers, whole (C1 compared only the trimmed parts) | the same files as C1, lessons compared by id; `last_updated` left out | as C1 |
| The lesson cold store (`ledger_propagator._save_cold_store`) | `<T>_archived_lessons.dropped.jsonl` beside the ledgers', by lesson id | `RuntimeError`, as its failed write |
| Prompt enhancements (`PromptEnhancer.save_enhancements`) | `<cycle>_prompt_enhancements.dropped.jsonl` | raises; `generate_forecast` logs it non-fatal and keeps the earlier file |
| The regime state (both writers) | `data/archive/predictions/_regime_state.dropped.jsonl` | logged ERROR; the state is not written (never raises, as before) |
| Seasonal validation (`SeasonalValidator.save_state`) | `data/archive/predictions/<sector>/_seasonal_validation.dropped.jsonl` | raises; its caller logs it non-fatal |
| A month's scorecard, learning evidence | `data/archive/eval/scorecards/`, `data/archive/eval/learning_evidence/` | raises before writing |
| A day's screen run again (`screen._persist`) | `data/archive/discovery/screens/` | logged; the first file stays |
| The shelf (`ShelfStore.save`) | `data/archive/discovery/shelf.dropped.jsonl`, ideas by symbol | raises, as its failed write |
| The weekly watch report (`report._save_json(keep=...)`) | `data/archive/ops/watch_report.dropped.jsonl`; its state file is bookkeeping, not kept | logged; not written |
| The owner's settings (`ui_data._write_setting`, `_save_custom_weights`; `log_buffer.save_managed_tickers`) | `data/archive/<name>.dropped.jsonl` | raises (the request fails, as a failed write) |
| The news feed's day file (`macro_news_cache._save_file`) | `data/archive/macro_news/<date>.dropped.jsonl`; `last_refresh`, `refresh_count` left out | logged; not written |
| The IPO history spine (`IpoHistoryStore.upsert`, `upsert_many`) | `data/archive/ipo/ipo_history.dropped.jsonl`, one line per replaced row (or earlier duplicate folded) | raises; the file stays whole |
| A day's shared verdict row (`VerdictStore.publish_projection`) | `ticker_verdicts_archive`, reason `replaced_same_day`, same transaction, only when a field changes | rolled back; returns False, as any failed publish |
| Push subscriptions | **disposable** (a delivery address and keys, not a record); the 403 risk is BACKLOG **B-99** | — |
| Bookkeeping (watchdog, watch-report and ops-alert state, event watermark, prep marker, self-heal checkpoint, audit summary), the job outcomes view, caches of public data | **disposable**, listed in DELETIONS.md with reasons | — |

Every archive is under `data/archive/` or the account's own `archive/`; none is inside a
folder a reader walks (`data/predictions`, `data/eval/scorecards`, `data/discovery/screens`,
`data/portfolio/<user>/digests` …). An account's archive is inside its folder, which
`delete_user_completely` removes.

## What was built

**The helper** (`services/data/stores/record_archive.py`):

- `archive_file_for(path)`: `data/<rel>/<name>.json` → `data/archive/<rel>/<name>.dropped.jsonl`
  (cwd-relative `data`, as `backup.DATA_DIR`); a file outside `data/` keeps it in
  `<folder>/archive/` (tests' temporary folders).
- `keep_previous(path, new, …)`: C1's `keep_before_rewrite` with that default archive.
- `keyed(items, key)`: a list of records as a dict by key (`<key>#2` for a repeat,
  `#<position>` without one), so `dropped` keeps a changed record's changed fields only.
- `copy_rows(conn, table, where=…, params=…, reason=…)`: `INSERT … SELECT` into
  `<table>_archive` in the caller's transaction; `ArchiveError` on failure.

**The callers** are the 17 writers in the table. C1's `_ledger_parts` / `_ledger_trimmed`
projection is replaced by `_ledger_keyed` (whole ledger, lessons by id); `_envelope_keyed`
keys envelope rows by date.

## Tests [local reproduction]

- **New:** `tests/unit/ops/test_overwrites_kept_log2c2.py`, 36 tests, each stated from outside:
  the archive path; keyed records keep only changed fields; a removed holding kept whole and
  every old value in the new file or the archive; stamps alone write nothing; a blocked
  portfolio archive raises and leaves the file byte for byte; a same-day digest; account
  deletion erasing the portfolio archive; an envelope's daily revision keeping each row's
  replaced values and not whole rows, with the reader's envelope equal to what was saved; a
  feedback re-run's replaced entry, a new day dropping nothing; weight memory without its
  stamp; control log and off-market signals; a lesson that leaves a ledger, whole; a
  resurrected lesson kept by the cold store; a blocked envelope archive; prompt enhancements;
  the regime's days and a corrupt state moved aside; a blocked regime archive (not written,
  nothing raised); seasonal validation; a scorecard run again and a blocked one; learning
  evidence; a screen run again and a blocked one; the watch report kept, its state not; the
  watchlist and managed list; a torn weights file moved aside; an IPO row replaced, an earlier
  duplicate folded, a blocked IPO archive; a second verdict publish keeping the row it
  replaces (an identical one writing nothing) and a failing copy replacing nothing; a news
  day file moved aside, a news refresh that only adds writing nothing; the shelf by symbol;
  every archive under `data/archive/` and the readers' folders holding only their files.
  "Blocked" is a file holding the archive folder's name (a SQLite trigger that aborts the
  insert, for the verdict table).
- **Without the code** (the new file in a detached worktree of the baseline `22095a8`):
  **34 of 36 fail**, each for its rule. The 2 that pass are negative by design ("a save that
  changes only its stamps writes no line", "a news refresh that only adds writes no line"):
  the baseline writes no archive at all.
- **Changed existing tests (3, intended):** C1's two ledger tests asserted the narrow C1
  shape (`{"evidence": …}`, and "a confidence change is not [kept]"); C2 widens the ledger
  compare, so they now assert the C1 parts inside the whole-ledger shape and the replaced
  confidence and miss count with them. FIX-028's "a save that fails leaves the old list
  whole" listed the folder and now allows the one `archive/` folder (the kept entry, written
  before the refused rename); its rule (no temp file, old list byte for byte) is unchanged.
- **Focused (existing):** every test file that imports a changed module (165 files): **5,306
  passed**, 1 xfailed, after updating the 3 tests above (the first run stopped at C1's ledger
  test, the second at FIX-028's folder listing). Then the same with the map's and the
  deletions guard's tests and the new file (172 files): **5,638 passed, 1 failed**, 1 xfailed
  (851 s): the map guard, because the helper's docstring changed after the model was
  generated; regenerated and the page rebuilt, `test_guard.py` then 123 passed.
- **Guards:** `check_deletions.py` OK (44 listed; no new delete call); `check_broad_except.py`
  OK (134 grandfathered; the new test staged first); `check_watches.py` 47 open; the map's
  `check.py` match (curated `S.portfolio`, `S.history`, `S.atlas`, `S.recordarchive` and
  M1.4's layout and rule; model and trees regenerated; page rebuilt); `check_kt_docs.py`
  errors [].
- **Full suite on `e209385`:** **PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 18:36 to 18:56 IST on Mon 30 Nov: main step **8,967
  passed**, 5 skipped, 1 xfailed, 0 failed (402 s, peak anon 1,282 MB); browser step **61
  passed** (803 s, peak anon 1,788 MB); no process left behind; anon 840 MB at the start. Only
  this receipt (untracked) changed during it.

## Documents

KT section 10's new "Records written over keep their old version" (where, rows, not kept,
an example) and the C1 ledger sentence, section 3's `data/archive/` row, the header;
`docs/modules/DELETIONS.md` (the short answer, the overwritten-files table with where each
is kept and what happens on failure, the disposable overwrites, the backup row, the space
table); `CODEBASE.md` (the helper's step C2 functions); the testing guide's case 12-V; the
map's curated stores and M1.4, model, trees and page; BACKLOG B-99 (push subscriptions) and
B-98 (the IPO history has the same model-dump shape).

## Self-review [code inspection; not the fresh review]

- **Readers.** Every reader opens only the live file or table: `load`, `load_digest`,
  `load_latest_*`, `load_envelope`, `load_feedback_log`, `load_recent_feedback_entries`
  (globs its ticker folder, non-recursive), `load_control_log`, `load_weight_memory`,
  `load_*_ledger`, `_load_cold_store`, `load_enhancements`, `_read_state`,
  `load_validation_state`, `load_latest_screen` (globs `screens/`), the scorecard and
  evidence readers, `ShelfStore.load`, `load_managed_tickers`, the settings loaders,
  `IpoHistoryStore.load_all`, `get_verdict_card`. Each save writes the same bytes as before
  (the settings keep their indents). Nothing reads `*.dropped.jsonl`, `data/archive/` or
  `portfolio/<user>/archive/` (searched); the walks C1's review checked are unchanged.
- **What moves on failure** (the decision-path part): a save whose archive cannot be written
  now does what its failed write did: PortfolioStore, PredictionStore, the cold store, the
  shelf, the scorecard, evidence, seasonal validation, settings and IPO history raise; the
  regime, the screen, the watch report and the news day file log and do not write; the
  verdict publish rolls back and returns False. The archive and the file share the volume,
  so one fails when the other would. **One ordering to look at:** the autopilot appends its
  transactions and then saves `portfolio.json` (`autopilot.py` around line 772); a refused
  save leaves the trades in `transactions.jsonl` and the portfolio as it was, exactly as a
  failed write did before. The regime refusing to write means the day's label is not
  recorded, so idle-cash deployment opens nothing that day (its existing rule).
- **Duplicates, never loss.** The archive line is written before the file. If the write then
  fails, what was replaced is in both places, and the next save appends it again.
- **Space** (an estimate, not measured): an envelope revision keeps about 250 bytes a row,
  about 15 rows, so about 4 KB a stock a day; ledgers about 1 KB; 60 stocks, 22 sessions:
  about 7 MB a month. A re-forecast or a month's forecast run again keeps a whole envelope's
  differing values (rare). With steps B and C1: about 30 MB a month against 4,100 MB free on
  30 Nov; the 500 MB watchdog line stands.
- **Concurrency.** Per-ticker files: one writer at a time, as before. The shared ledgers
  compare and write under their lock (C1). The verdict copy and upsert run under the Atlas
  lock in one transaction. The settings files have no lock, as before. No test spawns
  threads or processes.

## Limits and what the reviewer should look at

- **The ledger compare widened**: C1's reviewed narrowing is replaced by the whole ledger,
  lessons by id. Check that the trimmed parts are still kept (the two C1 tests) and that a
  repeated lesson id (`L001#2`) cannot hide a dropped line.
- **`archive_file_for` depends on the working folder** (`data/` relative to `/app`, as the
  backup's `DATA_DIR`). A path setting made absolute and outside `/app/data` would put the
  archive in `<folder>/archive/`, inside the folder.
- **The IPO history archives model dumps** (B-98's shape; the rewrite already wrote them).
- **Not changed:** push subscriptions (B-99); the paper lane's cold store mirrors under
  `data/archive/rl/paper/predictions/` (its ledgers' C1 archive is under
  `data/rl/paper/archive/predictions/`); `EodStore.prune` (B-96).
- **Adversarial checks suggested:** a re-forecast after `archive_envelope` (one large line);
  a feedback log whose two entries share a date; a portfolio saved by the autopilot while a
  holding is deleted (the lock); a verdict published with `triggers` as a list and then as
  the same JSON string; an unreadable shelf with a `.tmp` beside it; a cold store whose two
  lessons share an id; a weights file holding a JSON list.

## Review input

- Baseline `22095a8`, revision `e209385` (`story/LOG-2`, local only, one commit).
- `git diff 22095a8 e209385 | sha256sum` =
  `a6173e432cd1980096b3ce05991f473325543e496c191a2be6c6b14d7343c490` (30 files, +1,229 −155).
- Manifest [LOG-2-C2-manifest.json](LOG-2-C2-manifest.json) (30 files, git blob and SHA-256 per
  file): review-input SHA-256
  `d4b224639031f4fc5e70aff3d6d6c9aa5804ec1a57b841033068ea91e289cbf3`;
  `kt_manifest.py verify … --rev e209385`: mismatches [].

## Production watch (proposed, added with acceptance)

`LOG-2-W4`, read-only, from the first weekday 16:30 IST review after the deploy that carries
C2, deadline 14 days later: counts only (never contents) of `*_prediction_envelope.dropped.jsonl`
files under `data/archive/predictions/` and their lines, of
`data/archive/predictions/_regime_state.dropped.jsonl`'s lines, of `*.unreadable-*` files
under `data/archive/`, and of each account's `archive/portfolio.dropped.jsonl` lines.
Pass: each reviewed stock's envelope archive gains a line per review; the regime archive a
line a day; no "Archive failed" line in the console since the deploy;
`volume_free_space_enough` satisfied each morning. Fail: a reviewed stock with no envelope
line, or an "Archive failed" line.
