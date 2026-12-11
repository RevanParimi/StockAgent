# LOG-2 step B — fresh-session review receipt

**Story:** [LOG-2](../stories/LOG-2.md), "Nothing deletes logs or data", **step B** of the split
in [step A's receipt](LOG-2-A.md): the seven places that deleted records keep what they remove,
every reader sees what it saw, nothing is removed when the copy fails, account deletion erases
the archives that hold an account's data, an unreadable lesson cold store is never written over,
the watchdog warns on low free space, and the archives sit outside the folders the evaluators
walk and inside the nightly backup. Lane: **decision path** (STATE `review_lane`: score history,
the news feeds and the prediction folders are read by a buy, sell, size or grade; chat turns and
the outbox hold account data). Implementation receipt:
[LOG-2-B-implementation.md](LOG-2-B-implementation.md).

**Verdict: ACCEPTED** for revision `4caa0b4`, merged into `main` as `27e1da6`. No critical, high
or medium finding. One low finding (L1), written to [BACKLOG](../BACKLOG.md) as B-97. LOG-2 stays
open for step C (the trims and files overwritten in place, decision path).

## Review context

- **Fresh session:** autopilot `1130-1323-p4`, code-server, Opus 5.5 at xhigh, Mon 30 Nov 2026
  from about 13:25 IST. It did not write the code; it read the card, the split, the
  implementation receipt and the diff, not the implementing chat.
- **Production:** nothing read, run, pushed or sent by this phase.

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/LOG-2` | `4caa0b4`, two commits on `ae65ad4` | `f291210`, `4caa0b4` |
| `git diff ae65ad4 4caa0b4 \| sha256sum` | `0340db7e…7385` (26 files, +1,221 −190) | same |
| `kt_manifest.py verify LOG-2-B-manifest.json --rev 4caa0b4` | review input `b178c26b…41ef`, 0 mismatches | 26 files, mismatches [], `b178c26b…41ef` |
| Drift | `main` = `c312fec` (records only) | `main` added only `5b1187a` (this review's start record). The merge `27e1da6` holds each of the 26 files byte-identical to `4caa0b4` (git blobs compared) |

## The contract checked [code inspection]

1. **Copy and delete are one transaction.** All four stores use Python's default transaction
   handling (no `isolation_level=None`): the id `SELECT` runs outside a transaction, the
   archive's `CREATE TABLE` commits on its own (harmless), and the `INSERT … SELECT` opens the
   transaction that the literal `DELETE` joins; the caller commits or rolls back
   (`chat_session_store._archive_beyond_newest`, `sweep_expired`; `ScoreStore._conn` rolls back
   on any exception; `retention._in_transaction`). `move_rows` refuses a delete that is not
   `DELETE FROM <table>` by `{marks}` and raises when the rows copied and deleted differ.
2. **Every reader sees what it saw.** Each rule keeps today's predicate (run once as a
   `SELECT`, then exactly those ids). Searched every recursive walk under `core/`, `services/`,
   `src/` and `scripts/`: only the nightly backup walks the whole of `data/`;
   `universe._no_intelligence_history` walks `PREDICTION_DATA_DIR` (`data/predictions`), the
   store inventory a ticker's store folder, `clean_ledger_errors.py` the predictions root. No
   code reads a `*_archive` table or `data/archive/`. The two whole-database table walkers
   (`watchdog/prep._atlas_table_counts`, `backup.sqlite_facts`) only count rows.
3. **Account data.** `outbox_archive` and `chat_turns_archive` carry `user_id` with no foreign
   key, so the cascade from `users` does not reach them; `delete_user_completely` step 1b and
   `delete_user_turns` erase them. `score_history` and `ticker_verdicts` have no user column
   (checked in their schemas), so their archives hold no account data. The only account-deletion
   route (`auth_api.delete_account`) calls `delete_user_completely`; the other
   `user_store.delete_user` call undoes a sign-up whose invite failed, before any chat or message.
4. **The decision path.** No live table's contents change while the rules work. The one
   behaviour that moves is on failure: a score archive that fails is now a warning, and `save`
   returns the id of the row it had already committed (before, the failed prune raised out of
   `save` after the row was saved).
5. **The cold store.** `_read_cold_store` reads exactly as `_load_cold_store` and also catches
   `TypeError` and `AttributeError` (a wrong shape), so a file this code wrote is read back, not
   set aside (R8). The weekly job is Monday 03:30 IST (`scheduler._ledger_cleanup_job`), as KT
   says; its per-ticker `try` already logs a raised `RuntimeError`.
6. **Files.** `move_into_archive` is a rename on the same volume, never over an existing name;
   `ui_data._PREDICTIONS_DIR` is the same relative `data/predictions` the old code spelled out,
   and `datetime`/`timezone` are imported at the module's top.

## Adversarial cases [local reproduction]

`analysis_data/log2b-review/test_log2b_reviewer.py` (ignored; 9 cases, no threads, no network),
written from the card and the receipt, run in a detached worktree of `4caa0b4`: **9 passed**. On
the baseline `ae65ad4` (plus only the new helper module) 7 of 9 fail; R2 tests the helper alone,
and R8 is a guard that a good cold store is still appended to (true before and after).

| # | Case | Result |
|---|---|---|
| R1 | 1,000 expired turns in seven sessions and three users (more than two 400-id chunks) | all 1,000 in the archive byte for byte; the fresh turn stays; a second sweep moves and copies nothing |
| R2 | a second connection archives ids 1-3 between the first's `SELECT` of 1-6 and its move | ids 1-3 once (by the other), 4-6 once; counts equal, no error, no row lost |
| R3 | account deletion before any archive table exists | `outbox_archive_erased` 0, chat erased, no ERROR line |
| R4 | the archived-turn erasure fails once (a trigger refuses the delete) | the live turns still go; an ERROR "call again to finish"; a second call erases the 4 archived turns |
| R5 | a dead row whose text was `'{}'` from the start; a `failed` row 400 days old | nothing copied or removed, twice |
| R6 | a news feed whose rename fails with `EXDEV` (another volume) | the file stays, "kept in place" logged |
| R7 | the nightly retention run twice | each verdict and dead text archived once |
| R8 | a cold store written by `_save_cold_store`, then a new stale lesson | read back and appended; nothing set aside |
| R9 | a session at exactly its window, then one exchange over; another user on the same session id | nothing archived at the edge; then exactly the oldest pair; the other user's turns untouched |

The implementation's 26 new tests, on the same baseline: **18 fail**, as its receipt says, each
for its rule; its 8 that pass there are the ones it names.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low, latent (the shape pre-exists) | `services/data/stores/atlas_store.py` `delete_user_completely` (steps 1b and 3); `services/api/routes/auth_api.py` `delete_account` | **An erasure step that fails is never finished by itself.** Each step logs and carries on, and the route answers `ok`. Step B's two archive steps follow the same rule and log ERROR "call again to finish", but the account and its session are already gone, so only an operator can call again. Step B raises the stakes: before it, a failed chat erasure left at most 7 days of turns; now it could leave the person's whole chat history in `chat_turns_archive`. Reproduced in R4 (a trigger refusing the delete). Needs a SQLite failure (a lock past the 5 s timeout, a full disk) during a rare request | BACKLOG **B-97**: record an unfinished erasure and finish it at the 23:20 retention run. Promote when a "DPDP … failed" or "call again to finish" line is seen in production, or before the first account deletion by a person other than the owner |

Not findings (checked): `move_rows` compares the copied and deleted totals across chunks, not per
chunk; a mismatch could cancel out only if a delete removed rows its copy did not select, which
the literal `DELETE FROM <table> WHERE <key> IN ({marks})` form prevents. `_free_target`
checks for a free name before the rename (a race between two moves of one name loses nothing:
the second finds its source gone). Archive tables have no index; their only filtered query is
the erasure by `user_id`, rare and small.

## Product points confirmed, not findings

- **A dead message's text is now kept** in `outbox_archive` (SA-006 cleared it at 30 days as
  "private and stale"), and **chat turns past 7 days are kept** in `chat_turns_archive`. Both
  follow the owner's word of 29 Nov ("lets make sure we are not deleting any logs or data") and
  step A's acceptance; account deletion erases both. HANDOFF already offers the owner,
  optionally, to keep either deletion; no answer has come, so the acceptance stands.
- **The nightly backup now carries the archives**, chat included (`chat_sessions.db` was always
  in it; the backup is never emailed, `backup.py:430`).

## Commands and environment

- `.stockai` Python 3.13.5, SQLite 3.46.1, hermetic suite settings (the checkout's `data/` is
  guarded); detached worktrees of `4caa0b4` and `ae65ad4` in the session's scratchpad.
- Focused tests on `4caa0b4`: the new file, the reviewer cases, the news cache, forgetting and
  the shared ledger, LOG-2 step A, the watchdog's checks and registry, milestones, production
  watches, LOG-1, the error backlog, DPDP delete, Atlas retention, chat binding and memory,
  score history (FIX-010), backup and its recovery, the auth API, the scheduler contract,
  delivery channels: **711 passed**, 0 failed (26 s).
- Guards on `4caa0b4`: `check_deletions.py` OK (44 listed); `check_broad_except.py` OK (134
  grandfathered); `check_watches.py` 45 open; the map's `check.py` match; `check_kt_docs.py`
  errors [].
- **Not re-run:** the full suite. The implementation's guarded run passed on `4caa0b4` (12:43 to
  13:01 IST: 8,898 passed and 61 browser tests); the merge's code is byte-identical to it; the
  autopilot runner runs the full guarded suite on `main` before it pushes.
- **Not exercised:** a real Railway volume (`shutil.disk_usage` on `/app/data`), the 23:20 job
  against production's tables, and concurrent processes beyond the deterministic interleaving of
  R2. These are the watch's.

## Documents

KT section 10 "Record archives", section 3's rows, `CODEBASE.md`, DELETIONS.md, the testing
guide's case 12-T and the map describe the reviewed behaviour (read against the code above). At
acceptance, DELETIONS.md's short answer, which said step B was "waiting for its fresh review",
now says it was accepted and is deployed with the push after this phase.

## Acceptance (step A's split, step B's items)

| # | Item | Verdict |
|---|---|---|
| 1 | The seven places keep what they remove; readers unchanged; nothing removed when the copy fails; `PENDING` and the `pending` lines empty | met (code, the new tests, R1, R2, R5-R7, R9; the guard) |
| 2 | Archives holding an account's data are erased by `delete_user_completely` | met (R3, R4, the new tests); its failure path is L1 |
| 3 | An unreadable lesson cold store is never written over | met (the new tests, R8) |
| 4 | The watchdog warns below a set free space | met (the check and its registry entry; 500 MB) |
| 5 | Archives outside the evaluators' folders, inside the backup | met (the walk search above; the backup test) |

The card's "every log or record delete is now an archive" is met only after step C.

## Production

Deploys with the runner's push after this phase. Rollback: revert the merge `27e1da6` (the
archive tables and `data/archive/` stay, unread). **Watch `LOG-2-W2`** (STATE
`pending_production_checks`, `config/milestones.yaml`), read-only, from the first morning after
the deploy (Tue 1 Dec if it deploys on 30 Nov), deadline 14 Dec: counts only, never contents.
Until the deploy, production still deletes the seven records (HANDOFF: disable a ticker rather
than remove it).

From StockAgent, `railway ssh`, in `/app` (it opens every store read-only and prints counts,
reasons and dates; tried on an empty and a filled fixture here, 30 Nov; a copy is
`analysis_data/log2b-review/w2_probe.py` on the code-server):

```python
import os, shutil, sqlite3
from pathlib import Path
def ro(p):
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True) if Path(p).exists() else None
def has(c, t):
    return c is not None and c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()
for db, live, arch in (("data/chat_sessions.db", "chat_turns", "chat_turns_archive"),
                       ("data/scores.db", "score_history", "score_history_archive"),
                       ("data/atlas.db", "ticker_verdicts", "ticker_verdicts_archive"),
                       ("data/atlas.db", "outbox", "outbox_archive")):
    c = ro(db)
    n_live = c.execute(f"SELECT COUNT(*) FROM {live}").fetchone()[0] if has(c, live) else None
    print(f"{arch}: live {live}={n_live}")
    if has(c, arch):
        for row in c.execute(f"SELECT archive_reason, COUNT(*), MIN(archived_at), MAX(archived_at) FROM {arch} GROUP BY archive_reason ORDER BY archive_reason"):
            print("   ", row)
    else:
        print("    (no archive table yet)")
for sub in ("macro_news", "removed_tickers"):
    d = Path("data/archive") / sub
    files = [p for p in d.rglob("*") if p.is_file()] if d.exists() else []
    print(f"data/archive/{sub}: {len(files)} files, {sum(p.stat().st_size for p in files)} bytes")
feeds = sorted(p.name[:10] for p in Path("data/macro_news").glob("*_macro_feed.json"))
print("live feeds:", len(feeds), "oldest", feeds[:1])
t = ro("data/telemetry.db")
if has(t, "job_runs"):
    for row in t.execute("SELECT started_at, status, note FROM job_runs WHERE job_id='atlas_retention' ORDER BY started_at DESC LIMIT 3"):
        print("atlas_retention:", row)
u = shutil.disk_usage("data")
print(f"volume: free {u.free/1e6:.0f} MB of {u.total/1e6:.0f} MB")
```

Then `GET /health`, and the morning's watchdog line for `volume_free_space_enough`. **Pass:** the
23:20 `atlas_retention` run after the deploy reads `ok` (or `skipped` with Atlas off, which is
recorded, and then no outbox or verdict archive is expected); every archive table that exists
holds only its rule's reasons (`beyond_session_window`, `older_than_7d`,
`beyond_newest_90`, `older_than_400d`, `delivered_older_than_30d`,
`dead_text_cleared_after_30d`, `dead_older_than_180d`); `score_history` holds no stock past 90
analyses; the oldest live feed is within 90 days and, from 1 Dec's update on, the feed of 1 Sep
is in `data/archive/macro_news/`; no `archiving … failed` or `Could not archive` warning in the
console archive (`data/logs/console/`); `volume_free_space_enough` satisfied; `/health` 200.
**Fail:** a rule removed rows with no archive row (a live table under its limit while its
archive is empty after a run that should have moved rows), an archive warning, or the free-space
check unknown. A miss becomes a BACKLOG entry or a card.

## `LOG-2-W2`: passed, 11 Dec 2026

Read 11 Dec 2026 06:13 IST (autopilot 1211-0611-p7b, read-only at the owner's standing word, CLAUDE.md section 9): atlas_retention ok every night, 30 Nov to 10 Dec; archives hold only their rules' reasons (chat turns 2 older_than_7d; score history 64 beyond_newest_90; outbox 94 delivered_older_than_30d and 8 dead_text_cleared_after_30d; no verdict archive, the live table is empty); no stock past 90 live analyses; feeds of 1 to 10 Sep in data/archive/macro_news, oldest live 11 Sep (90 days old at the last update, 10 Dec); 0 archive warnings in 218,430 console lines; 4,127 MB free of 4,838; volume_free_space_enough satisfied; /health 200. PASSED.

Probes and raw output: `analysis_data/watches_20261211/` on the code-server (ignored).
