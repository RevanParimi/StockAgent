# SA-036 step C — implementation receipt

**Story:** [SA-036](../stories/SA-036.md), record durable outcomes for every critical job.
**Step C** of the split in STATE (`sequencing_note`): the nightly backup archives every other file
when one SQLite file is bad (that file a failed manifest entry, the job `partial`; decide whether
such an archive goes off-site), and never prunes the newest archive that passed its drill (the
SA-007 review's F2 and I1).
Profit-path step: **measure**. The volume's ledgers (`transactions.jsonl`, `value_history.jsonl`,
the advice ledger) are the only record of what the paper book bought, sold and is worth. Before
this step one malformed database anywhere under `data/` (even the rebuildable `telemetry.db`)
stopped every nightly archive, so those ledgers went unprotected until someone repaired it.

**Lane: decision path, in doubt** (STATE `review_lane`, kept for the card; the card also asks for
the fresh-session review). Step C itself changes no buy, sell, size or grade: it touches the
backup, the restore drill, the backup job's outcome and one watchdog check. **Status after this
phase: `review_required`.** The next fresh conversation performs the hard review from
`REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1129-0339-p1`, code-server, Opus 5.5 at xhigh, Sun 29 Nov 2026
  from about 03:39 IST). Baseline **`625cd49`** (`main` with the in-progress record). **Revision
  for review: `b09c8ae`** on `story/SA-036` (local only, two commits: `4c5cfca` the code, tests
  and documents; `b09c8ae` the KT header's revision). Only a fresh review's acceptance merges it
  into `main`.
- **Production:** read only: GitHub's CI for `a873e04` (`check_github_ci.py`, GREEN, run
  46194390288). Nothing pushed, deployed, run or sent by this phase. No model, search or paid
  call.

## What changed [code]

1. **`create_backup_archive`** (`services/data/backup.py`): the reading of each file is guarded on
   its own. A database whose snapshot raises (`sqlite3.Error`, `OSError`) or whose
   `integrity_check` is not `ok`, and a file whose read raises `OSError`, is left out and named in
   the manifest's new `not_archived` list (`{"path", "kind", "error"}`, the error at most 300
   characters, logged at ERROR); every other file goes in as before. The sidecar adds
   `not_archived` (the paths). Only reading is forgiven: an error while writing the zip still
   aborts it (the `.part` file is removed, nothing is kept). A file that vanished between the
   listing and its read (`FileNotFoundError`) is skipped with an INFO line, not named.
2. **The drill** (`services/data/restore.py`, `_not_archived`): each listed file is a warning
   (`"atlas.db: NOT archived (DatabaseError: …)"`), first among the warnings, and
   `checked["not_archived"]` counts them. A list that is not a list, an entry with no path, a path
   listed twice or also archived, or a sidecar whose list differs, is an error. An archive made
   before step C (no list in either) drills as before.
3. **`run_backup_job`**: reads the list from the manifest (`not_archived_in`); after the drill,
   `mark_drill` writes `drill: {ok, checked_at}` into the archive's sidecar (never raises); then
   rotation; then off-site exactly as before (only `drill.ok` leaves). `backup_status.json` and
   the summary add `not_archived` (`{"path", "error"}`); the summary adds `files`.
4. **Rotation** (`prune_backups`, `protected_archives`): the newest 7 as before, and never the
   newest archive whose sidecar records a passed drill, nor the newest that passed with nothing
   left out. Unmarked archives (all made before the deploy) rotate by count as before; a sidecar
   that cannot be read, or a mark that is not exactly `ok: true`, protects nothing.
5. **The job's outcome** (`scheduler._backup_job`): `partial` when a file was left out (note
   `not archived: atlas.db`, at most 5 names, then "and N more"), as well as when a configured
   off-site copy was not confirmed (both notes joined); `produced` adds `files_not_archived`.
6. **The watchdog** (`backup_recoverable`): after a stopped job and a failed drill, a file left
   out is reported every morning (`repeat_days` 1, so it is never on the weekly no-target pace):
   "atlas.db could not be archived last night (DatabaseError: …) (and 1 more). Every other file
   was archived and passed the restore drill; <off-site state>. Local rotation keeps the newest
   archive that passed its drill with every file in it." Evidence adds `not_archived`.

## Decisions (the card's question, and routine choices)

| Choice | Taken | Why |
|---|---|---|
| **Does an archive with a file left out go off-site?** (the card's question) | **Yes.** It passes its drill (the file is a warning, not an error), so D3 lets it leave | SA-007 D4's argument: it is a faithful copy of everything readable; blocking would leave the ledgers without an off-site copy for as long as the database stays bad, to protect a database the archive cannot hold anyway. The cost is B-81 (below). D3 is unchanged: a failed drill never leaves |
| A failed entry's place | a separate `not_archived` list, not a `files` entry marked failed | `files` stays "what is in the zip" (the drill's member checks, the sidecar's count); old readers ignore the new key |
| A file left out in the drill | a warning, first in the list | The definition of a warning: the copy is faithful, the data is suspect |
| What rotation protects | the newest passed and the newest passed-and-whole (at most 2 extra, so at most 9 local archives) | I1 asks for the first; the second keeps the last good copy of a database that went bad, which the first would rotate out after 7 nights |
| Where the drill's verdict lives | the archive's own sidecar (`drill.ok`) | Per archive and self-describing; survives a lost or corrupt `backup_status.json`; no new file to prune |
| A file that vanished mid-run | skipped, not named | It is no longer on the volume; naming it would page for every temporary file. A ledger that disappears is still flagged by the continuity check |
| Other read errors (permission, I/O) | left out and named, like a bad database | The card's principle ("archives every other file"); a write error still aborts |
| Remote retention | unchanged (by count) | It needs each copy's remote manifest to tell a whole copy; latent while no bucket is configured. BACKLOG **B-81** with its trigger |
| `files_not_archived` in `produced` | always present (0 when none) | One shape for the history row |

## Tests

- **New: `tests/unit/test_backup_partial_sa036.py`** (31 tests). Expected values come from the
  fixture (bytes written, rows inserted, names chosen), and each bad database is really corrupted
  on disk three ways: SQLite's header then garbage (the snapshot raises "file is not a database");
  a valid database with its index root page's type byte overwritten (`integrity_check` raises
  "database disk image is malformed", the SA-007 review's probe P2); a valid database with one
  index key changed (`integrity_check` answers "row 8 missing from index …").
  - For each: the archive exists; both ledgers are in it byte for byte; `users.db` restores with
    its 3 rows; `atlas.db` is absent and named with the right error in the manifest and the
    sidecar; the drill passes with "atlas.db: NOT archived" first.
  - Two bad databases both named; an unreadable ledger (`PermissionError`) named with kind
    `ledger`; a vanished file skipped and the drill clean; a zip write that fails (`ENOSPC`)
    still leaves nothing.
  - The drill: an archive made before step C (no list in manifest or sidecar) drills clean; a
    list naming an archived file, a list that is not a list, an entry with no path, and a sidecar
    that hides a file left out each fail.
  - The night, end to end with a `dir` off-site target: no raise; summary, status and job name
    `atlas.db`; the off-site copy is confirmed, fetched, decrypted and drilled (ok, the warning,
    the ledger byte for byte); the watchdog reads pending, daily, naming the file and "confirmed
    off-site". A failed drill still sends nothing off-site.
  - The scheduler, through the real wrapper and the real job with no target (production today):
    the view reads `partial`, `produced` `{"archives": 1, "offsite_copies": 0,
    "files_not_archived": 1}`, the note names `atlas.db`.
  - The watchdog for each off-site state (confirmed, no target, unconfirmed with a reason): daily,
    the first file, "(and 1 more)".
  - Rotation: 2 passed then 7 failed nights keep day 2 and delete day 1; the last whole archive
    kept through 7 partial nights; the newest passed and the newest whole both kept; unmarked,
    unreadable or oddly marked sidecars (`"ok"`, `{"ok": "true"}`, `{"ok": 1}`) rotate by count;
    8 failed nights through `run_backup_job` keep the first good one (8 archives left);
    `mark_drill` with no sidecar or a non-object one returns False without raising.
- **Changed:** `test_backup_recovery.py::test_interrupted_build_leaves_no_archive` now fails the
  zip write (a failing `sqlite_facts` is now a file left out, by design);
  `test_job_runs_sa036.py::test_backup` gains two step C cases and `files_not_archived`, and a new
  case reads an older summary shape (no `not_archived`) as `ok`.
- **Mutants** (`analysis_data/sa036/c/mutants.py`, one exact replacement at a time, each asserted
  to occur once, the file restored; six test files): **14 of 14 caught**: an integrity failure
  raising again; snapshot errors not caught; a file left out read as a drill error; rotation
  ignoring protection; protecting only the newest passed; only the newest whole; the scheduler
  ignoring files left out; the watchdog branch removed; the sidecar's list unchecked; a vanished
  file named; the drill not marked; the mark always ok; the status without the list; a file both
  archived and listed accepted.
- **Focused:** the backup, recovery, off-site, watchdog-backup, job-runs and scheduler-delivery
  files with the new one: 223 passed; `tests/unit/ops`: 414 passed; the map's guard and
  generators: 200 passed.
- **Guards:** `tools/architecture_map/model/check.py` match (model and trees regenerated: line
  counts only; no curated, setting or job change, so no page rebuild); `check_kt_docs.py` errors
  [] at `b09c8ae`; `check_watches.py` 40 open, each with its row; `check_broad_except.py` OK (134
  grandfathered; the new handlers catch named exceptions).
- **On the baseline `625cd49`** (the new file copied into a detached worktree): 26 of 31 fail,
  for the defects, not only for missing names: each bad database raises `BackupError: atlas.db:
  snapshot failed integrity_check: row 8 missing from index …` or `DatabaseError` and leaves no
  archive (F2 reproduced, three ways); count rotation deletes the last good archive (`prune`
  removed 2 where 1 is right: I1 reproduced); a vanished file raises. The 5 that pass are the
  count-rotation cases for unmarked archives and the zip-write abort, which held before.
- **Full suite on `b09c8ae`:** **PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 04:14 to 04:32 IST on Sun 29 Nov: main step 8,449 passed,
  5 skipped, 1 xfailed, 0 failed (362 s, peak anon 1,457 MB); browser step 61 passed (737 s, peak
  anon 2,016 MB); no process left behind. Anon 1,000 MB at the start. (An earlier focused run of
  `tests/unit/architecture_map` outside the guard started the browser map test; it was stopped
  after about 10 minutes, and the browser suite ran only inside the guard.)

## Documents

KT section 10's backup (build: a file left out, with the example; drill: the warning, the errors,
the verdict in the sidecar; rotation: the two kept archives, at most 9; off-site: such an archive
goes; visibility: the daily notice and the job's `partial`; limits: the F2 limit replaced by the
repair and B-81, a deleted account's data in a kept archive), section 9's backup outcome rule,
the data table's backup row, section 11's list (step C gone), the header's revision;
`ARCHITECTURE.md`'s `data/backups/` row; `CODEBASE.md`'s backup line; the testing guide's 12-L (at
most 9 archives) and the new case 12-N (a witnessed corrupt database); BACKLOG B-81. The map's
model and trees regenerated (line counts).

## Self-review [code inspection; not the fresh review]

- **Nothing a buy, sell, size or grade reads changed.** No trading job reads the backup, its
  status or its outcome.
- **The night can only get better or stay the same:** a healthy volume produces the same zip
  members and drill result as before (plus an empty list and the sidecar's mark); a night that
  raised before for a bad database now archives the rest. A write error still raises.
- **The live volume:** the backup still opens each live database through `sqlite3.connect` and
  the backup API, as before; nothing new writes into `data/` except the sidecar's mark under
  `data/backups/`.
- **Disk:** at most 2 more local archives (about 9 MB each today).

## Limits and what the reviewer should look at

- **B-81:** off-site retention counts copies; on the 30th unrepaired night the last off-site copy
  of the database's good version is deleted (the local one is kept). Latent while no bucket
  exists.
- **A database bad from its first night** has no good archive to keep; the notice still names it.
- **Archives made before the deploy carry no mark,** so the first protected archive is the first
  night after the deploy whose drill passes.
- **The watchdog shows one message:** with a file left out it does not also say that a configured
  copy's last confirmation is N hours old, or that a ledger was rewritten; those are in the
  evidence and the drill's warnings.
- **Adversarial checks suggested:** a database whose live file has a hot `-journal` (opening it
  may roll back, before and after this step alike); a sidecar edited to mark a failed archive
  `ok: true`; a 10,000-file volume with one unreadable file (the note's 5-name cap, the status's
  list is not capped); the CLI `drill` of an archive with a file left out (exit 2).

## Review input

- Baseline `625cd49`, revision `b09c8ae` (`story/SA-036`, local only, two commits).
- `git diff 625cd49 b09c8ae | sha256sum` =
  `1d055966ef748f7899fbd8839c92742ee9c798822c5d735925cc5342802163eb` (14 files, +771 −71).
- Manifest [SA-036-C-manifest.json](SA-036-C-manifest.json) (14 files, git blob and SHA-256 per
  file): review-input SHA-256
  `a20a21a03fa3a51cbc0104a3f137924af273301498eb4886132e12e51f00ec15`;
  `kt_manifest.py verify … --rev b09c8ae`: mismatches [].

## Production watch (proposed, added with acceptance)

`SA-036-W3`, read-only, the first two nights' 23:30 backups after the deploy that carries step C,
deadline a week later: a `railway ssh` read of `data/backups/backup_status.json`, the newest
archive's sidecar and the `data_backup_nightly` view entry (or `GET /scheduler/status` with an
owner session). **Passes** when each night's status has `not_archived` `[]`, the drill passed, the
newest sidecar records `drill.ok` true, the job reads `ok` (no target is configured) with
`files_not_archived` 0, and `data/backups/` holds at most 9 archives. **Fails** when a healthy
night reads `partial`, a sidecar has no mark, or the archive count passes 9. A real bad database
in production is not staged; guide case 12-N witnesses that on a copy.
