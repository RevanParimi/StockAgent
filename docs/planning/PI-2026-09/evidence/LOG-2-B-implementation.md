# LOG-2 step B — implementation receipt: retention archives what it removes

**Story:** [LOG-2](../stories/LOG-2.md), step B, as split in [step A's receipt](LOG-2-A.md) (30 Nov
2026). The owner's word of 29 Nov: "lets make sure we are not deleting any logs or data".
Profit-path step: **measure** (the record of what the product did and decided).

**Lane: decision path** (the card's, step A's split). Reason: the stores changed are read by a
buy, sell, size or grade (score history by candidate picking and the verdict-change screens; the
news feeds by the daily review; the prediction folders by the advisor and the evaluators), or
hold an account's data (chat turns, the outbox). **Status after this phase:
`review_required`.** The next fresh conversation performs the hard review from `REVIEW.md`; this
phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1130-1206-p3`, code-server, Opus 5.5 at xhigh, Mon 30 Nov 2026
  from about 12:07 IST). Baseline **`ae65ad4`** (`main` with the in-progress record, on
  `403bc8a`). **Revision for review: `4caa0b4`** on `story/LOG-2` (local only, two commits:
  `f291210` the code, tests and documents; `4caa0b4` the map's M1.4 wording, after the first full
  suite). Only a fresh review's acceptance merges it into `main`.
- **Production:** nothing read, pushed, deployed, run or sent in this phase. Step A's measured
  figures (DELETIONS.md, 30 Nov 10:17 IST) are the basis.
- Box check "nothing new" at the start and before the suite; the daily health line for 29 Nov was
  already written.

## Acceptance (step A's receipt) and where each is met

| # | Acceptance | Where |
|---|---|---|
| 1 | Each of the seven `pending` places keeps what it removes; every reader sees what it saw; nothing is removed when the copy fails; `PENDING` and the allow-list's `pending` lines end empty | `services/data/stores/record_archive.py` (new); the seven places below; `scripts/ci/check_deletions.py` (`PENDING` empty), `deletions_allowlist.txt` (7 lines now `kept`, 2 new `privacy`) |
| 2 | Every archive holding an account's data is erased by `delete_user_completely` | `atlas_store.delete_user_completely` step 1b (`outbox_archive`); `chat_session_store.delete_user_turns` (`chat_turns_archive`), reached from step 3 |
| 3 | The lesson cold store is never written over when it cannot be read | `ledger_propagator.archive_stale_lessons` with `_read_cold_store` and `_set_aside_unreadable` |
| 4 | The watchdog warns when the volume's free space falls below a set size | check `volume_free_space`, invariant `volume_free_space_enough` (`config/milestones.yaml`), `watchdog.volume_free_warn_mb: 500` |
| 5 | Archives outside the folders the evaluators walk, inside the nightly backup | `data/archive/` (the backup leaves out only `backups`, `market_cache`, `tavily_cache`, `nse`, `macro_news`, `eval` at the top); tables inside the stores' own SQLite files, all backed up |

## What was built

**The helper** (`record_archive.py`): `move_rows(conn, table, ids, delete_sql=…, reason=…)` copies
the rows into `<table>_archive` (every source column, declared types only, no keys or checks,
plus `archive_id`, `archived_at`, `archive_reason`; a column the source gains later is added on
the next move), then runs the caller's literal delete, in the caller's transaction. It refuses a
delete that is not `DELETE FROM <table>` by the archived ids, and raises `ArchiveError` when the
rows copied and deleted differ, so the caller rolls back. The caller's literal keeps the
deletions guard able to name each table. `move_into_archive(src, dest_dir)` renames a file or
folder into `data/archive/…` on the same volume, never over an existing name (`.2`, `.3` …).

| Place (was deleted) | Now | Rows chosen |
|---|---|---|
| `chat_session_store.append_turns` | the new turns are committed first; then `_archive_beyond_newest` moves the session's turns beyond its newest to `chat_turns_archive` in its own transaction; a failure rolls back only that | today's predicate, run once as a SELECT; the ids moved |
| `chat_session_store.sweep_expired` (each start) | turns older than 7 days → `chat_turns_archive` | `ts < cutoff`, as today |
| `score_store.prune_old_records` (each save) | analyses beyond the newest 90 → `score_history_archive`; a failure is a warning, the save still returns its id (before, a failed delete raised out of `save`) | today's predicate as a SELECT |
| `retention._prune_ticker_verdicts` (23:20) | verdicts past 400 days → `ticker_verdicts_archive` (by `rowid`; the table's key is composite) | `as_of_date < cutoff` |
| `retention._prune_outbox` (23:20) | delivered past 30 days and dead past 180 → `outbox_archive`; a dead row's text is copied with the row before it is cleared at 30 days (same transaction, copied = cleared or roll back) | as today |
| `macro_news_cache._cleanup_old_files` (each feed update) | a day's feed past 90 days → `data/archive/macro_news/`; one that cannot move stays | as today |
| `ui_data._cleanup_ticker_rl_data` (owner removes a managed ticker) | the folder → `data/archive/removed_tickers/<sector>/<TICKER>-<UTC time>/`; one that cannot move stays | as today; it now uses the module's `_PREDICTIONS_DIR` (the same `data/predictions`) |

`retention._in_transaction` now rolls back on any failure; before, a failed statement under the
atlas lock left the connection's transaction open.

**Erasure.** `delete_user_completely` erases `outbox_archive` rows of the account after the
cascade's commit, in its own step (summary `outbox_archive_erased`); `delete_user_turns` erases
`chat_turns_archive` after the live turns are committed gone. A failure in either archive step
is an ERROR log and a second call finishes it; it never keeps the live rows. The other archives
hold no account data (verdicts, analyses, news, a ticker's predictions).

**The cold store.** `archive_stale_lessons` reads strictly; an existing file that cannot be read
or parsed (JSON, OS, validation, wrong shape) is renamed to `<name>.unreadable-<UTC time>`
beside it, and a new cold store holds the week's lessons. If the rename fails it raises before
the ledger changes (the scheduler logs it, as for a failed write). `_load_cold_store`, which only
resurrection reads, is unchanged.

**Free space.** `volume_free_space` reads `shutil.disk_usage(data/)`: pending below
`VOLUME_FREE_WARN_MB` (1 MB = 1,000,000 bytes, as the log-archive check), satisfied above, and an
error reads unknown. The registry entry gives the owner's steps and names deletion as their call.

## Tests [local reproduction]

- **New:** `tests/unit/ops/test_records_archived_log2b.py`, 26 tests, each stated from outside:
  chat window unchanged and older turns kept whole; expired turns kept whole; a refused archive
  (a trigger that aborts every insert, as a full disk would) removes no turn and the new turn is
  saved; erasure of one account's archived turns and not another's; analyses kept whole, thesis
  included, live ∪ archive = every saved id, disjoint; a refused score archive keeps every row and
  `save` returns; verdicts and the outbox (every removed row equal to its row before, a dead
  text kept before it is cleared, queued never touched); a refused outbox archive changes no row
  and `run_retention` reports `error`; erasure of archived messages through
  `delete_user_completely`; the helper (a later column, a delete of another table or not by the
  ids refused, a delete of more rows refused and rolled back, no file moved over another); a
  removed ticker's folder kept whole while `universe._no_intelligence_history` reads it gone, and
  a folder that cannot move stays; an unreadable cold store set aside byte for byte under a name
  no `*.json` glob finds, and one that cannot be set aside left with the ledger unchanged; the
  archives in a real nightly zip and outside `data/predictions`, `data/rl`, `data/macro_news`;
  the free-space check pending below, satisfied above, unknown when unreadable, registered, 500
  shipped; `PENDING` and the pending lines empty and the guard clean.
- **On the baseline `ae65ad4`** (a detached worktree, the new test file plus only the helper
  module, so the old callers run): **18 of 26 fail**, each for its rule. The 8 that pass there:
  the helper's own 5 (it is new), the backup zip (the backup already took `data/archive`), the
  unreadable volume (no such check: unknown), and the ticker folder that cannot move (the old
  code read the literal `data/predictions`, so it never saw the test's folder: vacuous there).
- **Changed:** `tests/test_macro_news_cache.py`, two tests that pinned the delete (now: moved
  byte for byte to the archive; a file that cannot move stays, with "Could not archive").
- **Focused (existing):** scheduler contract, news cache, forgetting (cold store), LOG-2 step A,
  watchdog checks, registry, milestones, production watches, DPDP delete, Atlas retention, chat
  memory and binding, score history (FIX-010), backup recovery, LOG-1: 485 passed.
- **Guards:** `check_deletions.py` OK (44 listed, none pending); `check_broad_except.py` OK (134
  grandfathered; the new module staged first); `check_watches.py` 45 open; the map's `check.py`
  match (curated M1.4, M12.1, stores; model and trees regenerated; page rebuilt with `npm run
  build`); `check_kt_docs.py` errors [].
- **The first full suite caught one defect in the map's text** (on `f291210`, 12:23 to 12:42 IST):
  main step **8,898 passed**, 5 skipped, 1 xfailed, 0 failed (372 s, peak anon 1,268 MB); browser
  step 1 failed, 60 passed (795 s, peak anon 1,763 MB). The failure was the map's logic test
  "every part that is a process is drawn with an order or a decision": M1.4 (the data volume) is
  one of its plain lists, and the new rule line used a decision arrow and a step marker, so the
  map drew it as a process. Reworded as a plain item in `4caa0b4` (model, trees and page
  rebuilt); that test file alone then passed 82 of 82.
- **Full suite on `4caa0b4`:** **PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 12:43 to 13:01 IST on Mon 30 Nov: main step 8,898 passed,
  5 skipped, 1 xfailed, 0 failed (367 s, peak anon 1,178 MB); browser step 61 passed (744 s, peak
  anon 1,704 MB); no process left behind; anon 772 MB at the start. Only this receipt and the
  manifest (untracked) changed during it.

## Documents

KT section 10's new "Record archives" (rows, files, erasure, cold store, free space, an example),
section 3's setting and data rows (`data/archive/`, the archive tables, the managed list, score
history), section 10's score-history note, the header; `docs/modules/DELETIONS.md` (the short
answer, "Kept first" with the seven places, the erasure row, the cold store, space, the guard;
the trims and overwrites relabelled step C); `CODEBASE.md` (the helper); the testing guide's case
12-T; the map's curated M1.4 (the `data/archive/` line and the rule), M12.1 (the setting), stores
(`S.recordarchive`; the archive tables named under scores, chat and Atlas), the model, trees and
page.

## Self-review [code inspection; not the fresh review]

- **Readers.** Every reader of `chat_turns`, `score_history`, `ticker_verdicts`, `outbox`,
  `data/macro_news/` and `data/predictions/` reads the live table or folder only; the rules keep
  their limits and their row choice (today's predicate, run once as a SELECT, then exactly those
  ids). Searched: nothing reads `*_archive` or `data/archive/`; the only `rglob` over the whole
  of `data/` is the nightly backup, which should take the archives
  (`universe._no_intelligence_history` walks `data/predictions` only).
- **Nothing bought, sold, sized or graded changes** with the rules working. The one decision-path
  behaviour that moves is on failure: a score archive that fails no longer raises out of `save`
  (before, a failed delete did), so the orchestrator's caller sees a saved analysis.
- **Concurrency.** The copy and the delete run in one write transaction, so they see the same
  rows; the ids are chosen by a SELECT just before. Two workers pruning one chat session at once:
  the second copies and deletes only what is still there (counts equal), or its stale snapshot
  fails and rolls back, and the next turn's prune catches up. No test spawns threads.
- **Space.** Step A's estimate stands (about 17 MB a month for all records). Archive tables sit
  in their store's file, so each nightly copy carries them.

## Limits and what the reviewer should look at

- **The dead letter's text is now kept** in `outbox_archive`. SA-006 cleared it at 30 days as
  "private and stale"; the owner's word of 29 Nov and step A's acceptance (item 1, "a dead row's
  cleared text") keep it, and account deletion erases it. The reviewer should confirm this
  reading.
- **Chat turns past 7 days are now kept** (HANDOFF asked the owner, optionally, whether the 7-day
  deletion should stay; no answer by this phase, so the acceptance stands). Account deletion
  erases them.
- **No reader for the archives yet**, by design: getting a removed ticker's folder back is a
  rename by hand (the next add of the ticker starts a fresh folder).
- **Railway's volume and backups** hold the archives up to 8 times (step A's note).
- **Not changed:** the trims and files overwritten in place (step C), value history's 400-point
  cap (a trim, step C), `EodStore.prune` (a cache, the owner's call, B-96).
- **Adversarial checks suggested:** a source column added by `_migrate` after an archive exists
  (outbox's SA-006 columns); `move_rows` with more than 400 ids (chunking; the first sweep of a
  long-unswept chat table); a dead row whose payload is `'{}'` from the start; the 23:20 lane
  against a concurrent send claiming a dead row; `move_into_archive` across a volume boundary
  (it raises; nothing removed); the erasure when `outbox_archive` does not exist yet.

## Review input

- Baseline `ae65ad4`, revision `4caa0b4` (`story/LOG-2`, local only, two commits).
- `git diff ae65ad4 4caa0b4 | sha256sum` =
  `0340db7e04bb90e8688eb961e58815daa8a35a419fb0a36e9f1e3ca6e1fd7385` (26 files, +1,221 −190).
- Manifest [LOG-2-B-manifest.json](LOG-2-B-manifest.json) (26 files, git blob and SHA-256 per
  file): review-input SHA-256
  `b178c26b840d18a71f753a66604dd76762318abab4ad6ab90d9e8a4f19b741ef`;
  `kt_manifest.py verify … --rev 4caa0b4`: mismatches [].

## Production watch (proposed, added with acceptance)

`LOG-2-W2`, read-only, from the first 23:20 IST retention run after the deploy that carries step
B, deadline 14 days later: counts only (never contents) of `chat_turns_archive`,
`outbox_archive`, `ticker_verdicts_archive`, `score_history_archive` and the files under
`data/archive/`, and the live tables' counts against step A's measured figures. Pass: each
archive grew by what its rule removed (an `[retention]` or store log line with the counts), the
live tables keep their limits, no `archiving … failed` warning, and `volume_free_space_enough`
satisfied each morning. Fail: a rule removed rows with no archive row, or the free-space check
reads unknown.
