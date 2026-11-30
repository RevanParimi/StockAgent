# LOG-2 step C1 — implementation receipt: a trim keeps what it drops

**Story:** [LOG-2](../stories/LOG-2.md), step C, as split in [step A's receipt](LOG-2-A.md) and
split again here (30 Nov 2026). The owner's word of 29 Nov: "lets make sure we are not deleting
any logs or data". Profit-path step: **measure** (the record of what the product did and knew).

**Lane: decision path** (the card's, step A's split). Reason: the files changed are read by a
buy, sell, size or grade (the dossier and the three learning ledgers by every forecast; the
weight observations by the learning-mode evidence; the shareholding cache by the event feed's
ownership events; the IPO ledgers by the IPO verdicts and their grading; the sent-alerts log by
the alert outcomes grader), or hold an account's data (value history, the sent-alerts log).
**Status after this phase: `review_required`.** The next fresh conversation performs the hard
review from `REVIEW.md`; this phase's self-review does not count as it.

## The split (30 Nov 2026)

Step C was two tables in [DELETIONS.md](../../../modules/DELETIONS.md): the **trims** (record
data a rewrite drops, 13 rows) and the **files overwritten in place** (11 rows, the
predictions tree's writers not all traced). Together they do not fit one phase with tests, so,
as the card allows:

- **C1 (this phase):** each trim keeps what it drops, or is on the owner's disposable list with
  its reason.
- **C2 (next, decision path, `story/LOG-2`, Opus):** each file overwritten in place keeps its
  old version, or is listed with where its history is, or is disposable with a reason. The
  card's "every log or record delete is now an archive" is met only after C2.

## Phase

- **Implementation** (autopilot `1130-1358-p5`, code-server, Opus 5.5 at xhigh, Mon 30 Nov 2026
  from about 14:00 IST). Baseline **`c9ae6d8`** (`main` with the in-progress record, on
  `3c75d7e`, which holds step B's merge `27e1da6`). **Revision for review: `74bb70f`** on
  `story/LOG-2` (local only, one commit; it amends the first commit `5ab486d`, never pushed,
  whose one test was vacuous, below). Only a fresh review's acceptance merges it into `main`.
- **Production:** nothing read, pushed, deployed, run or sent in this phase. Step A's measured
  figures (DELETIONS.md, 30 Nov 10:17 IST) are the basis; the trims' space is an estimate.
- Box check "nothing new" at the start and before the suite; the daily health line for 29 Nov was
  already written.
- **The push before this phase** (the runner, `3c75d7e`, step B's merge): Railway deployment
  `285011e7` **SUCCESS** (13:56 IST); `/health` 200 (14:23 IST); GitHub CI **green** (run
  46381784270, `check_github_ci.py`, 14:23 IST; it was still running at 14:05). Read-only, at the
  owner's standing word, CLAUDE.md section 9.

## Acceptance (step C, C1's part) and where each is met

| Trim (DELETIONS.md) | Kept in | When the archive cannot be written |
|---|---|---|
| A dead letter's text after 30 days | `outbox_archive` (step B, unchanged) | as step B |
| Value history beyond 400 points; unreadable or total-less older lines | `data/portfolio/<user>/archive/value_history.jsonl`, the lines as they were (`retention._split_value_lines`) | the file is not trimmed (the per-file warning, as before) |
| IPO demand snapshots after 400 days, verdicts after 1,200 | `data/archive/ipo/ipo_signals.jsonl`, `ipo_verdicts.jsonl` (the rows as stored) | `prune` raises before the rewrite; its two callers log "prune failed (non-fatal)" |
| The sent-alerts log past 4,000 lines, cut to 2,000 | `data/archive/delivery/alerts_sent.jsonl` | no cut; the rotation's warning, and the next emit tries again |
| The dossier: observations beyond 30, evidence dates, guidance, open questions, a replaced thesis and flow note, the distillation's dropped signatures, folded observations and rewritten summary | `data/archive/predictions/<sector>/<TICKER>/<TICKER>_dossier.dropped.jsonl` (`PredictionStore.save_dossier` compares with the file on disk) | `save_dossier` raises `RuntimeError` before writing, as a failed write does; its five callers already log it and go on |
| A factor's miss events beyond 12; a lesson's evidence beyond its cap | `<TICKER>_learning_ledger.dropped.jsonl`, `<sector>/_shared_ledger.dropped.jsonl`, `_market_ledger.dropped.jsonl` (only those two parts are compared) | the save raises, as above |
| Weight observations beyond 260 (and a re-run's replaced day, found while building) | `<TICKER>_weight_observations.dropped.jsonl` | the save raises, as above |
| Shareholding snapshots beyond 8 quarters (and a quarter read again) | `data/archive/events/ownership/<SYMBOL>.dropped.jsonl` | `save_ownership` raises `OSError` before writing; the feed logs it |
| The month's search counters | `data/archive/logs/api_usage_months.jsonl`, the month that ends | **the one exception:** the counters restart anyway, with an ERROR log (last month's count carried over would read as this month's calls) |
| Catalysts beyond 10; observations beyond the day's 3 | **disposable** (DELETIONS.md): a model's proposal refused before it is ever stored | — |
| Working memory (narration cache, dive memo, the event feed's seen list, a dossier's event watermark, a backlog issue's recent days) | **disposable**, listed with reasons (each is bookkeeping for what is kept elsewhere) | — |

**Account data.** The value-history archive sits in the account's folder, which
`delete_user_completely` already removes (step 2). The sent-alerts lines name accounts: a new
step 3b, `alerts.erase_user`, rewrites the log **and** its archive without the account's lines
(an unreadable line is kept; an empty id erases nothing). Erasing the live log too is needed:
otherwise a deleted account's live lines would be rotated into the archive after the deletion
and kept for ever. Before this phase the live log's lines were never erased (they waited for
the rotation, about a year away).

**Unreadable files.** For the dossier, the three ledgers, the weight observations and the
shareholding cache, a file that is there but cannot be read as JSON is moved into its archive
folder as `<name>.unreadable-<UTC time>` (`record_archive.move_into_archive`, never over a name
already there) before the new one is written. Before, each was read as missing and written
over. The readers' view is the same as before (they read it as missing either way).

## What was built

**The helper** (`services/data/stores/record_archive.py`, step B's module):

- `append_lines(path, lines)`: appends records to a JSON-lines file, flushed and `fsync`ed before
  it returns; ends a torn last line first; refuses a record holding a line break; raises
  `OSError` when it cannot write, so the caller removes nothing.
- `dropped(old, new)`: what an old JSON value holds that the new one lacks. Dicts key by key;
  lists as multisets by canonical JSON (an entry whose fields changed counts as its old version
  dropped); a replaced scalar returns its old value; `None`, `""`, `[]`, `{}` hold nothing.
- `keep_dropped(...)`: one line `{archived_at, what, reason, dropped}` when something was dropped
  (top-level bookkeeping keys can be ignored).
- `dropped_log_for(path, data_root)`: `data/<area>/<sub>/<name>.json` →
  `data/archive/<area>/<sub>/<name>.dropped.jsonl`.
- `keep_before_rewrite(path, archive_file, new, ...)`: reads the file on disk, compares it with
  the new version as the file will hold it (a JSON round trip), optionally narrowed by
  `project(old, new)`, and appends what is dropped; an unreadable file is moved aside instead.

**The callers.** `PredictionStore._keep_dropped` runs before `save_dossier` (ignoring the save
stamp, `version`, `next_signature_id` and `ingested_event_keys`), `save_learning_ledger`,
`save_sector_ledger` and `save_market_ledger` (inside their shared lock; narrowed by
`_ledger_parts` to each factor's miss events and each lesson's evidence keyed by lesson id,
lessons sharing an id pooling their lines) and `record_weight_observation`. The line trims
(`retention._prune_value_history`, `IpoSignalStore.prune`, `IpoVerdictStore.prune`,
`alerts._rotate_sent_log`) append exactly the lines they drop before their rewrite.
`EventStore.save_ownership` uses `keep_before_rewrite` under its file lock. `api_usage.record_call`
appends the ending month before `_ensure_month` restarts it.

## Tests [local reproduction]

- **New:** `tests/unit/ops/test_trims_archived_log2c.py`, 33 tests, each stated from outside: the
  comparison (for five shapes, every value the old file held is in the new file or in what was
  dropped; adding drops nothing; empty values hold nothing); a torn last line ended, a line break
  refused; value history (the live file equals the old rule's result, the archive holds exactly
  the other non-blank lines in order, live plus archive is every line; a second trim adds only
  its own; a blocked archive leaves the file byte for byte; the archive is neither an account nor
  trimmed itself); IPO snapshots and verdicts (pruned rows kept as stored, the live ledger the
  same; a blocked archive raises and leaves the ledger byte for byte); the sent-alerts log (cut
  lines kept in order, dedupe keys unchanged, a blocked archive leaves the log whole; erasure of
  one account's lines from the log and the archive, not another's, an unreadable line kept, an
  empty id erasing nothing, a second call finding nothing; `delete_user_completely` erasing the
  alert lines and the value-history archive); the dossier (a full dossier's oldest observation
  and the replaced thesis kept, the reader's dossier equal to what was saved, the save stamp left
  out; the distillation's folded observation and rewritten summary kept; a save that drops
  nothing writes no line; a blocked archive raises and leaves the file byte for byte; an
  unreadable dossier moved aside byte for byte and the new one read back); a ledger's 13th miss
  event and capped evidence kept while a confidence change is not; the sector and market ledgers;
  weight observations past the cap and a re-run's replaced day; shareholding past 8 quarters and
  an unreadable file moved aside; the month's counters kept, and restarted with an ERROR when the
  archive is blocked; every archive under `data/archive/` and outside `data/predictions`,
  `events`, `delivery`, `logs`, `ipo`, `rl`.
  "Blocked" is a file holding the archive folder's name, so the folder cannot be made, as a full
  or broken disk would refuse it.
- **Without the code** (the new test file in a detached worktree of the baseline `c9ae6d8`):
  **31 of 33 fail**, each for its rule. The 2 that pass there are negative by design: a save that
  drops nothing writes no archive line, and the value-history archive is neither an account nor
  trimmed (the baseline has no archive at all). A first run found a third passing test, "when the
  sent-log archive fails the log is not cut": it lowered the rotation's trigger but not its keep
  window of 2,000, so even the old code cut nothing. It now lowers both, and fails on the
  baseline.
- **Focused (existing):** every test file that imports a changed module, 83 files: **3,533
  passed, 1 failed** on the first run: the hot-path rule that an `except` binding logged in
  `prediction_store.py` carries `exc_info=True`; fixed, that file then 33 passed. Then
  `tests/unit/ops/`, DPDP delete, Atlas retention and the hermetic boundary: 857 passed.
- **Guards:** `check_deletions.py` OK (44 listed; no new delete call: the moves are renames);
  `check_broad_except.py` OK (134 grandfathered; the new test file staged first);
  `check_watches.py` 46 open; the map's `check.py` match (curated M1.4's archive line and rule,
  stores `S.recordarchive` and `S.history`; model and trees regenerated; page rebuilt with `npm
  run build`); `check_kt_docs.py` errors [].
- **A first full suite on `5ab486d` was stopped** after 99 s, by hand, to fix that test (the
  guard ended its one process; nothing left behind).
- **Full suite on `74bb70f`:** **PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 14:22 to 14:44 IST on Mon 30 Nov: main step **8,931
  passed**, 5 skipped, 1 xfailed, 0 failed (448 s, peak anon 1,224 MB); browser step **61
  passed** (837 s, peak anon 1,772 MB); no process left behind; anon 826 MB at the start. Only
  this receipt (untracked) changed during it.

## Documents

KT section 10's new "Trims keep what they drop" (the line trims, what a save leaves out, the
monthly counters, what is not kept, an example), section 3's `data/archive/` row, the header,
the free-space estimate; `docs/modules/DELETIONS.md` (the short answer, the trims table with
where each is kept, the unreadable files, the disposable list's working memory and refused
proposals, the erasure row, the space table, the overwritten files relabelled C2);
`CODEBASE.md` (the helper's step C1 functions); the testing guide's case 12-U (and 12-T's status
now "accepted"); the map's curated M1.4 and stores, model, trees and page.

## Self-review [code inspection; not the fresh review]

- **Readers.** Every reader of these files reads the live file only: `load_dossier`,
  `load_learning_ledger`, `load_sector_ledger`, `load_market_ledger`,
  `load_weight_observations`, `load_ownership`, the IPO stores' `load_all`, `_seen_keys`,
  `load_recent_alerts`, the outcomes grader's `_load_alert_rows`, value history's readers, and
  `get_usage`. Each trim keeps its limit and its choice of what stays, so with the archive
  working nothing a forecast, a review, a grade or a screen reads changes. Searched: nothing
  reads `*.dropped.jsonl`, `data/archive/` or `portfolio/<user>/archive/`; the only walk over the
  user folders (`list_user_ids`, `_account_dirs`, the value-history glob) looks one level down
  and needs `portfolio.json` or `transactions.jsonl`; `universe._no_intelligence_history` walks
  `data/predictions` only.
- **What moves on failure** (the decision-path part): a dossier, ledger or weight-observation
  save whose archive cannot be written now raises before writing. Each caller already handles a
  failed write (`_write_json` raises the same `RuntimeError`): the daily review's step 8.5 and the
  scheduler's distillation, the researcher and the event ingestor log and go on; a ledger or
  weight-observation save fails as a failed write would. In practice the archive and the file
  share the volume, so one fails when the other would.
- **Duplicates, never loss.** The archive is written before the rewrite. If the rewrite then
  fails, what was dropped is in both places, and the next trim appends it again. A reader of the
  archive must treat a repeated line as one.
- **Concurrency.** The shared ledgers compare and write inside their per-path lock; per-ticker
  files have no lock, as before (one writer per ticker at a time). `erase_user` rewrites the
  sent-alerts log while an emit may append to it: a line appended between its read and its
  rename would be lost. Account deletion is rare and the rotation has the same window today; it
  is noted, not fixed. No test spawns threads.
- **The dossier's archive keeps earlier versions** of entries that changed (a confirmed
  signature's counts, a question's attempts). That is the overwrite part C2 is about, here only
  for the dossier because its trims and its changes share one file.
- **Space.** An estimate, not measured: up to about 2 KB a day per managed stock whose full
  dossier is saved (60 stocks, 22 sessions: about 3 MB a month), the rest small; with step B,
  about 20 MB a month against 4,100 MB free on 30 Nov; the 500 MB watchdog line stands.
- **The paper lane** keeps its own tree's archive beside it (`data/rl/paper/archive/predictions/`;
  `archive_dir_for` of its base folder). Nothing walks the paper tree; its three users build a
  `PredictionStore` for one ticker. It is in the nightly backup.

## Limits and what the reviewer should look at

- **The monthly counters' exception** (restart even when the archive fails) is a choice; the
  reviewer should confirm it.
- **The sent-alerts log is now erased with the account**, live log included (it was not before).
  The reviewer should confirm this reading of step B's rule for a new archive.
- **Not changed:** the files overwritten in place (step C2): `portfolio.json` and a removed
  holding, envelopes, feedback logs, control logs, weight memory, the owner's settings files,
  the regime state, prompt enhancements, the learning evidence report, the IPO history file, a
  day's shared verdict row and weekly screen, the watch report and watchdog state, push
  subscriptions; the lesson cold store's resurrection path; `EodStore.prune` (B-96).
- **Adversarial checks suggested:** a dossier saved by two callers on one day (curator, ingestor,
  researcher); a ledger whose lessons share an id after a cold-store move (`next_lesson_id`
  counts the list); a value history whose older part is all deposit points (nothing dropped); a
  sent-log of exactly 4,001 lines; `dropped` on a list of equal entries removed one at a time;
  a relative against an absolute `PREDICTION_DATA_DIR` in `dropped_log_for`; an IPO prune whose
  archive append succeeds and whose rewrite fails (duplicates on the next run).

## Review input

- Baseline `c9ae6d8`, revision `74bb70f` (`story/LOG-2`, local only, one commit).
- `git diff c9ae6d8 74bb70f | sha256sum` =
  `96993de5378d0161cb0ea2440ce610a8e032b89d31ff131ac0a562cc1b92cf9c` (19 files, +1,066 −106).
- Manifest [LOG-2-C1-manifest.json](LOG-2-C1-manifest.json) (19 files, git blob and SHA-256 per
  file): review-input SHA-256
  `f57b00703b4038c59c483b64b416fba84b8e1987bfb5893c62b0257cf13af0c7`;
  `kt_manifest.py verify … --rev 74bb70f`: mismatches [].

## Production watch (proposed, added with acceptance)

`LOG-2-W3`, read-only, from the first weekday 16:30 IST review after the deploy that carries C1,
deadline 14 days later: counts only (never contents) of the `*.dropped.jsonl` files under
`data/archive/predictions/` and their lines, of `*.unreadable-*` files there, and one reviewed
stock's dossier observation count. Pass: dossiers at 30 observations gain a `dropped` line per
save and stay at 30; no "Archive failed" error line; `volume_free_space_enough` satisfied each
morning. Fail: a full dossier saved with no archive line, or an "Archive failed" line.
