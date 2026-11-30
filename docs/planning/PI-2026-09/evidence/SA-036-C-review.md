# SA-036 step C — fresh-session review receipt

**Story:** [SA-036](../stories/SA-036.md), record durable outcomes for every critical job; **step
C** of the split in STATE (`sequencing_note`): the nightly backup archives every other file when
one SQLite file is bad (that file named, the job `partial`; decide whether such an archive goes
off-site), and never prunes the newest archive that passed its drill (the SA-007 review's F2 and
I1). Lane: **decision path, in doubt** (STATE `review_lane`, kept for the card; step C itself
changes no buy, sell, size or grade). Implementation receipt:
[SA-036-C-implementation.md](SA-036-C-implementation.md).

**Verdict: ACCEPTED** for revision `b09c8ae`, merged into `main` as `3f7303a`. No critical, high
or medium finding; one low (L1), written to [BACKLOG](../BACKLOG.md) as B-82. SA-036 stays open
for step B.

## Review context

- **Fresh session:** autopilot `1129-0453-p2`, code-server, Opus 5.5 at xhigh, Sun 29 Nov 2026
  from about 04:53 IST, inside the push window. It did not write the code; it read the card's
  split, the implementation receipt and the diff, not the implementing chat.
- **Production:** read only: GitHub's CI for `dadd912` (`check_github_ci.py`, in progress at
  04:55, GREEN at 05:02, run 46201381066). Nothing else read, and nothing run or sent. No model,
  search or paid call.

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/SA-036` | `b09c8ae`, two commits on `625cd49` | `b09c8ae`; `4c5cfca`, `b09c8ae` |
| `git diff 625cd49 b09c8ae \| sha256sum` | `1d055966…3eb` (14 files, +771 −71) | same |
| `kt_manifest.py verify SA-036-C-manifest.json --rev b09c8ae` | review input `a20a21a0…`, 0 mismatches | 14 files, mismatches [], `a20a21a0…` |
| Drift since | `main` = `dadd912` (records only) | the merge `3f7303a` holds each of the 14 files byte-identical to `b09c8ae` (git blobs compared); it differs from `b09c8ae` only by `dadd912`'s record files |

## The contract checked

1. **One bad file no longer stops the night:** a database whose snapshot raises, or whose
   `integrity_check` is not `ok`, and a file whose read raises `OSError`, is left out and named
   (manifest `not_archived` with its error, sidecar paths); every other file is archived as
   before; a zip write error still aborts the whole archive; a file that vanished is skipped.
2. **The drill:** each file left out is a warning; a list that contradicts itself, the archived
   files or the sidecar is an error; an archive made before step C drills as before.
3. **The night:** such an archive passed its drill, so it goes off-site (the card's question,
   answered yes with SA-007 D4's argument; D3 holds: a failed drill never leaves); the status,
   the summary, the job's outcome (`partial`, `files_not_archived`) and the 06:30 watchdog name it.
4. **Rotation (I1):** each sidecar records its drill; local rotation keeps the newest 7 and never
   the newest archive that passed, nor the newest that passed with nothing left out.
5. **Nothing a buy, sell, size or grade reads changed:** `git grep` finds `backup_status.json`
   read only by the watchdog's `backup_recoverable`, and the job id only in the wrapper's list
   and its registration; the wrapper caps the note and sends no alert on `partial`.

## Adversarial trace: a database goes bad for nine nights, then is repaired

**Input (reviewer case R1):** night 1 archives `atlas.db` (12 rows) whole; `atlas.db` is then
overwritten by a malformed file for 9 nights (more than the 7 kept); then the good bytes are put
back (the hand repair the KT names).

1. **`create_backup_archive`** (`backup.py:195`): `_is_sqlite` true; `_snapshot_sqlite` copies
   the pages; `sqlite_facts` raises `DatabaseError: database disk image is malformed`; caught at
   `:255`, `leave_out` adds `{path: atlas.db, kind: sqlite, error}` and logs ERROR; the ledgers,
   `users.db` and `portfolio.json` go in; the manifest carries `not_archived`; the sidecar its
   paths.
2. **`run_backup_job`** (`:410`): `not_archived_in` reads the list from the zip's manifest; the
   drill passes with "atlas.db: NOT archived (…)" first; `mark_drill` writes `drill.ok` true into
   the sidecar; `prune_backups` protects the newest passed (tonight) and the newest whole (night 1).
3. **Off-site** (`offsite.push`) uploads the archive and the in-memory sidecar (read before the
   mark, so the remote sidecar carries `not_archived` but no `drill`; the drill of a fetched copy
   compares only the digest and the list, so it passes the same way: the implementer's dir-target
   case fetches, decrypts and drills it).
4. **Persisted:** `backup_status.json` `not_archived` `[{path, error}]`; the job's view entry
   `partial`, `produced` `{"archives": 1, "offsite_copies": 0, "files_not_archived": 1}`, note
   `not archived: atlas.db`; one `job_runs` row.
5. **Consumers:** the 06:30 `backup_recoverable` returns `pending`, daily (`repeat_days` 1),
   naming `atlas.db` and its error; `GET /scheduler/status` is owner-only (`require_owner`).

**Observed (R1):** no night raised; after night 10, 8 archives (the newest 7 and night 1); night 1
restores `atlas.db` with its 12 rows; after the repair, night 11 is whole and rotation is back to
7, night 1 gone. Expected values written by hand from the scenario.

## Tests: would they fail for the original defect?

- **The new file on the baseline:** copied onto a checkout of `625cd49`: **26 failed, 5 passed**,
  as the receipt says (the 5 are count rotation of unmarked archives and the zip-write abort,
  which held before).
- **Reviewer mutants** (`analysis_data/sa036/c/review/reviewer_mutants.py`, one exact replacement
  at a time, each occurring once, the file restored; the six test files the implementer named):
  **6 of 8 caught** — protecting the oldest passed archive; a left-out entry's kind always
  `file`; an unreadable plain file aborting again; the sidecar without the list; the summary
  without `files`; the watchdog calling a copy confirmed when only a target exists. **2
  survived, neither a finding:** removing `OSError` from the snapshot's `except` (no path inside
  that `try` raises a bare `OSError`: sqlite raises its own errors, and `file_digest` sits
  outside it); the note's five-name cap cut to four (cosmetic; the full list is in the detail).
- **Expected values** in the new tests come from the fixture (bytes written, rows inserted, names
  chosen), and each bad database is really corrupted on disk three ways; no transport sits behind
  any stub (the off-site case uses the `dir` target, email refused).

## Reviewer cases (`analysis_data/sa036/c/review/test_reviewer_probe_sa036_c.py`, ignored; 6 passed on `b09c8ae`)

| Case | What | `b09c8ae` |
|---|---|---|
| R1 | Nine bad nights, then the repair (the trace above) | the last whole archive kept and restorable; back to 7 after the repair |
| R2 | A ledger unreadable one night (left out), row 1 rewritten before the next | night 3's drill does **not** warn "rewritten" (finding L1). On `625cd49` (`test_reviewer_probe_r2_baseline.py`) night 2 raises and night 3 warns |
| R3 | A partial archive drilled by the baseline's `restore.py` (a revert) | ok, no error: a rollback keeps the kept archives drillable |
| R4 | The CLI `drill` of an archive with a file left out | exit 2 (warnings), as the guide's 12-N says |
| R5 | A night with a file left out and a "rewritten" ledger warning | the 06:30 text names only the file; the warning is in the status and the evidence count (L1, part 2) |
| R6 | A database bad from the first night after the deploy (earlier archives unmarked) | after 7 nights the last pre-deploy archive is pruned (the receipt's disclosed limit; observation O2) |

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low (reviewer cases R2 on both revisions, R5) | `restore.py:236` (`_continuity`), `backup.py:433` (`previous=earlier[-1]`), `checks.py:421` | **While a file is left out, two of the drill's signals weaken.** (1) Continuity compares each ledger with the previous archive only. A ledger left out one night (an `OSError` on its read) is absent from that archive, so the next night has nothing to compare it with: a row rewritten in between is not warned. Before step C that night raised and made no archive, so the next night compared with the last archive that held the ledger and warned. (2) The 06:30 text names only the file left out; a "rewritten" warning the same night is only in `backup_status.json` and the evidence count (before step C such a night wrote no status at all, so (2) is no regression). **Trigger:** a ledger unreadable for a night and rewritten within the next, or a file left out while the drill warns of a rewritten ledger. Detection only; no buy, sell, size or grade reads either. | [BACKLOG](../BACKLOG.md) B-82, with the fixture and the trigger that promotes it. |

Observations, none needing a change:

- **O1 (product decision, agreed):** an archive with a file left out goes off-site. It is a
  faithful copy of everything readable, and blocking it would leave the ledgers without an
  off-site copy for as long as the database stays bad. Its cost is B-81 (remote retention by
  count), latent while no bucket is configured.
- **O2 (limit disclosed):** archives made before the deploy carry no drill mark, so a database
  bad from the first night after the deploy has no protected good archive (R6); the 06:30 text
  then says rotation keeps one with every file, which is not yet true. The window is the first
  night only: from the second night a marked whole archive exists.
- **O3:** a temporary-directory failure during a snapshot (the snapshot writes under the system
  temp dir) now leaves each database out and names it, rather than stopping the night; the
  ledgers still go in, and the last whole archive is kept. Better than before; recorded so a
  `partial` naming every database is read that way.
- **O4:** `backup_status.json`'s list and the job's detail are not capped (the note is: five
  names). Only a volume with many unreadable files makes them large; each name is then reported.

## Commands and environment

- `story/SA-036` checked out in place at `b09c8ae` (the tree was clean), `.stockai` Python
  3.13.5, hermetic; back on `main` afterwards.
- Focused on `b09c8ae`: the new file, `test_backup.py`, `test_backup_recovery.py`,
  `test_backup_offsite.py`, `test_job_runs_sa036.py`, `test_scheduler_delivery_jobs.py`,
  `ops/test_watchdog_backup.py`, `ops/test_watchdog_engine.py`: **253 passed** (6 s).
- Reviewer cases: 6 passed on `b09c8ae`; R2's baseline twin passed on `625cd49`. The new test
  file on `625cd49`: 26 failed, 5 passed. Reviewer mutants: 6 of 8 caught (above).
- Guards on `b09c8ae`: `tools/architecture_map/model/check.py` match;
  `scripts/docs/check_kt_docs.py` errors []; `scripts/ci/check_watches.py` 40 open, each with its
  row; `scripts/ci/check_broad_except.py` OK (134 grandfathered).
- **Full suite** on the commit that carries this receipt: see "Full suite" below.
- **Not exercised:** production; a real 23:30 run; an S3 bucket (none exists); a live database
  with a hot journal (opening it may roll the journal back, before and after this step alike).

## Full suite

Run on the commit that carries this receipt (the merge `3f7303a` with these records), through the
memory guard (`scripts/ci/guarded_suite.py`), before that commit is pushed: a push needs the full
suite on the exact commit (the owner's rule). Its result, and the push, are in the push record
that follows (STATE history, HANDOFF).

**Result** (filled in by the push record): on `6315c4e`, `.stockai` Python 3.13.5, hermetic,
Sun 29 Nov. **First run 05:07 to 05:25 IST: FAIL**, main step 8,449 passed, 5 skipped, 1
xfailed, 0 failed (376 s, peak anon 1,393 MB); browser step 1 failed, 60 passed (764 s, peak anon
2,030 MB): `test_viewer_browser_map002.py::test_architecture_map_browser_suite`, 1 of its 107
node checks, among the first 87; the wrapper keeps only the output's last 4,000 characters, so
the check is not named. Only record files differ from `b09c8ae`, whose run passed. **Alone**,
under the guard with its whole output kept (05:32 to 05:38): 107 of 107 passed (peak anon
1,881 MB). Logged as [BACKLOG](../BACKLOG.md) B-83. **Rerun 05:39 to 05:58: PASS**, main
8,449 passed, 5 skipped, 1 xfailed (399 s, peak anon 1,382 MB); browser 61 passed (796 s, peak
anon 1,909 MB); no process left behind; anon 968 MB at the start, 931 MB after. Box check exit
0; pushed `dadd912..6315c4e` at 05:58 IST; Railway `9246a6af` SUCCESS; `/health` 200 at
05:59:33 IST. GitHub CI: GREEN (run 46206560062, read 06:07 IST).

## Documents checked

KT section 10's backup (the build with a file left out and its example, the drill's warning and
errors, the verdict in the sidecar, rotation's two kept archives and at most 9, off-site, the
daily notice and the job's `partial`, the limits with B-81), section 9's backup outcome rule, the
data table's backup row, section 11's list; `ARCHITECTURE.md`'s `data/backups/` row;
`CODEBASE.md`'s backup line; the testing guide's 12-L (at most 9 archives) and 12-N (its status
line updated with this acceptance); BACKLOG B-81; the map's model and trees (line counts). They
describe the reviewed behaviour. No PDF was built (AGENTS.md).

## Acceptance checklist (step C)

- [x] One bad SQLite file no longer stops the night: every other file is archived, the bad one is
  a named entry (manifest, sidecar, drill, status), the job reads `partial` (three real
  corruptions; R1 over nine nights).
- [x] The card's question decided and recorded: such an archive goes off-site (O1); a failed drill
  still never leaves.
- [x] Local rotation never prunes the newest archive that passed its drill (I1), nor the newest
  that passed whole; unmarked archives rotate by count.
- [x] A write error still aborts; an archive made before step C drills as before; a revert keeps
  the new archives drillable (R3).
- [x] Nothing a buy, sell, size or grade reads changed.
- [x] Living documents describe it.
- [x] Fresh-session review (this receipt).

## Production

**`SA-036-W3`** (added with this acceptance; STATE row and `config/milestones.yaml` entry),
read-only, the first two 23:30 backups after the deploy that carries `3f7303a` (Sun 29 Nov and Mon
30 Nov if the Sun 29 Nov push deploys it; read from Tue 1 Dec), deadline a week later: a
`railway ssh` read of `data/backups/backup_status.json`, the newest archives' sidecars and the
`data_backup_nightly` view entry (or `GET /scheduler/status` from an owner session), at the
owner's standing word for read-only reads (CLAUDE.md section 9). **Passes** when each night's
status has `not_archived` `[]` and a passed drill, the newest sidecar records `drill.ok` true, the
job reads `ok` (no target is configured) with `files_not_archived` 0, and `data/backups/` holds at
most 9 archives. **Fails** when a healthy night reads `partial`, a sidecar has no drill mark, or
the archive count passes 9; a miss becomes a BACKLOG entry or a card. A real bad database is not
staged in production; guide case 12-N witnesses that on a copy.

**Read 1 Dec 2026, about 01:08 IST** (autopilot 1201-0056-p6; read-only at the owner's standing
word, CLAUDE.md section 9): **`SA-036-W3` passed.**
- Job rows `data_backup_nightly`, scheduled 29 Nov 23:30 (deploy `9246a6af`) and 30 Nov 23:30
  (`e394416a`): both `ok`, `{"archives": 1, "files_not_archived": 0, "offsite_copies": 0}`.
- Sidecars of both nights: `drill.ok` true, `not_archived` empty (4,154 and 4,254 files).
- `backup_status.json` holds the latest night only: `not_archived` empty, drill ok with 0 errors,
  no off-site target.
- 7 archives in `data/backups/` (at most 9). The 28 Nov archive has no drill mark: it was made
  before step C deployed.
