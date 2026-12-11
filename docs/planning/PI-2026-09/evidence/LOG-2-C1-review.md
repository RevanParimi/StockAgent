# LOG-2 step C1 — fresh-session review receipt

**Story:** [LOG-2](../stories/LOG-2.md), "Nothing deletes logs or data", **step C1** of the split
in [the implementation receipt](LOG-2-C1-implementation.md): each trim keeps what it drops (or
is on the owner's disposable list with a reason), every reader sees what it saw, nothing is
rewritten when the copy fails, unreadable files are moved aside, and an archive that names an
account is erased with it. Lane: **decision path** (STATE `review_lane`: the dossier, the
learning ledgers, the weight observations, the shareholding cache, the IPO ledgers and the
sent-alerts log are read by a buy, sell, size or grade; value history and the sent-alerts log
hold account data).

**Verdict: ACCEPTED** for revision `74bb70f`, merged into `main` as `036714e`. No critical, high
or medium finding. One low finding (L1), written to [BACKLOG](../BACKLOG.md) as B-98. LOG-2 stays
open for step C2 (the files overwritten in place, decision path).

## Review context

- **Fresh session:** autopilot `1130-1507-p6`, code-server, Opus 5.5 at xhigh, Mon 30 Nov 2026
  from about 15:07 IST. It did not write the code; it read the card, the receipt and the diff,
  not the implementing chat.
- **Production:** read only the deploy list, `/health` and GitHub CI for the previous push
  (below). Nothing written, run, pushed or sent.

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/LOG-2` | `74bb70f`, one commit on `c9ae6d8` | `74bb70f2…` |
| `git diff c9ae6d8 74bb70f \| sha256sum` | `96993de5…cf9c` (19 files, +1,066 −106) | same |
| `kt_manifest.py verify LOG-2-C1-manifest.json --rev 74bb70f` | review input `f57b0070…f0c7`, 0 mismatches | 19 files, mismatches [] |
| Drift | `main` = `25b6cb0` (records only) | `main` added only `211cea9` (this review's start record). The merge `036714e` holds each of the 19 files byte-identical to `74bb70f` (git blobs compared; the manifest verifies against `036714e` too) |

## The contract checked [code inspection]

1. **Readers see what they saw.** Each trim keeps its limit and its choice of what stays:
   `_split_value_lines` keeps exactly the old rule's lines (the deposit points and the newest
   400) and returns the rest; the IPO archives filter on the exact negation of `keep`'s
   predicate, after `guard_lossless_rewrite`; the sent-log keeps `lines[-2000:]` as before. The
   saves write the same `model_dump()` they wrote before; the compare runs on a JSON round trip
   of it and never changes it. Every reader opens only the live file. Searched every walk of
   the data folders: `data/archive/` is outside `data/predictions`, `events`, `delivery`,
   `logs`, `ipo` and `rl`; the paper lane's archive (`data/rl/paper/archive/predictions/`) is
   outside its own root, and nothing walks `data/rl` or `data/rl/paper` (searched `core/`,
   `services/`, `src/`, `scripts/`); the evaluators, the store inventory and migration walk a
   prediction root only; the value-history glob and `list_user_ids` look one level down.
2. **Nothing is rewritten when the copy fails.** `append_lines` raises before the rewrite;
   `PredictionStore._keep_dropped` turns it into the same `RuntimeError` a failed write raises;
   `save_ownership` raises `OSError` under its lock; the IPO prunes raise to callers that log
   "prune failed (non-fatal)" (`deep_dive.py:366`, `fetchers/ipo.py:376`); the sent-log rotation
   logs and leaves the log whole. `_archive_month` is the one place that goes on (below).
3. **The decision path.** No reader's input changes while the archive works. What moves is on
   failure: a dossier, ledger or weight-observation save whose archive cannot be written now
   stops before writing. Step 8.5 of the daily review (the dossier) logs and goes on; the
   ticker ledger and weight-observation saves in `daily_review.py` are not wrapped, so a refused
   save stops that ticker's review at that step, exactly as a failed write did before. The
   archive and the file share the volume and the process, so one fails when the other would. The
   event feed skips the stock for the run (`_one_symbol`'s `try`), as before for a failed write.
4. **Account data.** The value-history archive sits in the account's folder, which step 2 of
   `delete_user_completely` removes (`shutil.rmtree`). `alerts.erase_user` is its own step 3b,
   logs ERROR "call again to finish" on failure (B-97's shape), keeps a line it cannot read, and
   erases nothing for an empty id. The only account-deletion route refuses the owner's account.
5. **Bookkeeping left out.** The dossier's `last_updated`, `version`, `next_signature_id` and
   `ingested_event_keys` are top-level keys only, and DELETIONS.md lists them as working memory.
   The ledger compare is narrowed to miss events and evidence by lesson id; lessons that share an
   id (possible after a cold-store move: `next_lesson_id` counts the list) pool their lines.
   The rest of a ledger (lesson text, confidence, counters) is overwritten in place: step C2.
6. **Concurrency.** Reviews run one ticker at a time (`rl.scheduler_max_workers: 1`); the shared
   ledgers compare and write inside their per-path lock. Two writers of one dossier on one day
   (curator, ingestor, researcher) were a silent lost update before; now what the second drops
   is in the archive (R2).

## Adversarial cases [local reproduction]

`analysis_data/log2c1-review/test_log2c1_reviewer.py` (ignored; 8 cases, no threads, no
processes, no network), written from the card and the receipt, run in a detached worktree of
`74bb70f`: **8 passed**. On the baseline `c9ae6d8`: **7 of 8 fail**; R5 is negative by design.

| # | Case | Result |
|---|---|---|
| R1 | 3,000 seeded random JSON values against a plausible next version (keys removed, entries changed, added, reordered, nested lists and dicts, empty values, booleans against integers) | every non-empty value the old held is in the new or in what was dropped; an unchanged value drops nothing |
| R2 | the curator saves a new observation, then a stale copy loaded before it is saved | the curator's observation is in the archive (before step C1 it was lost without a trace) |
| R3 | two lessons share id L002; one's evidence is trimmed, then one goes to the cold store | only the trimmed line is archived; then the moved lesson's lines |
| R4 | a sent-alerts log of exactly 4,001 lines with a blank line in the cut part | live is the newest 2,000, the archive the other 2,000 non-blank lines in order, dedupe keys unchanged; a second rotation adds nothing |
| R5 | value history past the cap whose older part is all deposit points | file byte for byte, no archive folder made |
| R6 | an IPO prune whose archive append succeeds and whose rename then fails | the ledger whole; the next prune finishes; the old row twice in the archive, never lost |
| R7 | a relative `PREDICTION_DATA_DIR`, and one spelled with `..` | both archive beside the root, in one shared file |
| R8 | the default account's legacy sent-alert lines (no `user_id`) | read as that account's by the Inbox, not erased by `erase_user`; not reachable (below) |

The implementation's 33 new tests, on the same baseline: **31 fail**, as its receipt says; its 2
that pass there are the ones it names.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low, latent (the kept rows pre-exist it) | `core/ipo/signals.py` and `core/ipo/verdicts.py` `prune` | **The IPO archive holds each row as the model reads it, not as stored.** The prune archives `model_dump_json()` of the parsed row (the receipt says "the rows as stored"), and rewrites the kept rows the same way. Today's rows are written by the same models, so nothing differs. If a field is ever removed or renamed in `IpoSignalSnapshot` or `IpoVerdictRecord`, the next prune drops it from every row, kept and archived (pydantic ignores unknown fields). The guard has already checked that every line parsed, so the raw lines are at hand | BACKLOG **B-98**: archive the raw lines, and rewrite kept rows from their lines. Promote when a field of either model is removed or renamed |

Checked, not findings: R8's legacy lines belong to the default account, which the deletion route
cannot reach (`auth_api.delete_account` refuses the owner's account; the default id is not a
person's sign-in). A non-dict ledger file would pass the narrowed compare with nothing kept; the
store only ever writes dicts and `LearningLedger(**data)` raises on a wrong shape before any
save. `append_lines` under two appending processes writes each batch in one call on an
`O_APPEND` file. The archive adds one read and compare per save (small files).

## Product points confirmed, not findings

- **The monthly counters restart even when their archive fails** (ERROR logged). Agreed: the
  counters feed the search budget, and last month's count carried over would read as this
  month's calls and could refuse searches. The per-run events file keeps the calls made in runs.
- **The live sent-alerts log is erased with the account**, not only its archive. Agreed: step
  B's rule is that an archive holding an account's data is erased with it, and without the live
  erasure the rotation would move the deleted account's lines into the archive later and keep
  them. It changes what the alert outcomes grader reads only for a deleted account.
- **The dossier's archive keeps the earlier version of an entry that changed** (a signature's
  counts, a question's attempts): the overwrite part, here early because it shares the file.

## Commands and environment

- `.stockai` Python 3.13.5, hermetic suite settings; detached worktrees of `74bb70f` and
  `c9ae6d8` in the session's scratchpad.
- New file and reviewer cases on `74bb70f`: 33 passed, 8 passed.
- Focused tests on `74bb70f`: the 154 test files that import a changed module or a caller
  (prediction store, record archive, alerts, IPO stores, retention, search counters, event store,
  Atlas store, dossier curator, ledger propagator, daily review, event ingestor, question
  researcher): **5,010 passed**, 1 skipped, 1 xfailed, 0 failed (123 s).
- Guards on `74bb70f`: `check_deletions.py` OK (44 listed); `check_broad_except.py` OK (134
  grandfathered); `check_watches.py` 46 open (47 with LOG-2-W3 on `main`); the map's `check.py`
  match; `check_kt_docs.py` errors [].
- **Not re-run:** the full suite. The implementation's guarded run passed on `74bb70f` (14:22 to
  14:44 IST: 8,931 passed and 61 browser tests); the merge's code is byte-identical to it; the
  autopilot runner runs the full guarded suite on `main` before it pushes.
- **Not exercised:** a real Railway volume, the 16:30 review against production's dossiers, and
  two processes appending at once. These are the watch's.
- **The previous push** (the runner, `25b6cb0`, docs only, 15:06 IST): Railway `97d4bd35`
  SUCCESS; `/health` 200 (15:18 IST); GitHub CI **green** (run 46392164598,
  `check_github_ci.py`, 15:18 IST). Read-only, at the owner's standing word, CLAUDE.md section 9.

## Documents

KT section 10's "Trims keep what they drop" and section 3's `data/archive/` row, `CODEBASE.md`,
DELETIONS.md, the testing guide's case 12-U and the map describe the reviewed behaviour (read
against the code). At acceptance, DELETIONS.md's short answer and case 12-U, which said C1 was
waiting for its fresh review, now say it was accepted. KT section 3's row does not name the
paper lane's archive folder; DELETIONS.md does (a nit, left).

## Acceptance (step C1's part of step C)

| # | Item | Verdict |
|---|---|---|
| 1 | Each trim in DELETIONS.md keeps what it drops, or is on the disposable list with a reason | met (the trims table, the new tests, R1-R7) |
| 2 | Readers unchanged; nothing rewritten when the copy fails (one stated exception) | met (code, the new tests, R4-R6) |
| 3 | An unreadable record file is moved aside, never written over | met (the new tests) |
| 4 | Archives naming an account are erased with it | met (the new tests; its failure path is B-97's) |
| 5 | Archives outside the folders readers and evaluators walk, inside the backup | met (the walk search; `backup.EXCLUDE_DIRS` leaves out no archive) |

The card's "every log or record delete is now an archive" is met only after step C2.

## Production

Deploys with the runner's push after this phase. Rollback: revert the merge `036714e` (the
archive files stay, unread). Until the deploy, production still drops the trims.

**Watch `LOG-2-W3`** (STATE `pending_production_checks`, `config/milestones.yaml`), read-only,
from the first weekday 16:30 IST review after the deploy that carries `036714e`, deadline
14 days after the deploy: from StockAgent, `railway ssh`, in `/app`, run
`analysis_data/log2c1-review/w3_probe.py` with the deploy time (UTC) as its argument. It opens
nothing for writing and prints counts only: each archive's files and lines, the paper lane's
archive, value-history archives, the full dossiers (30 observations) saved since the deploy and
how many have an archive line since, the archive-failure lines in `data/logs/console/` since the
deploy, and the free space (tried on a filled and an empty fixture here, 30 Nov). Then `GET
/health` and the morning's `volume_free_space_enough` line. **Pass:** every full dossier saved
since the deploy has an archive line since; no "Archive failed", "could not be archived" or
"sent-log rotation failed" line; `volume_free_space_enough` satisfied; `/health` 200. **Fail:**
a full dossier saved with no archive line, or a failure line; a miss becomes a BACKLOG entry or
a card.

The probe (a copy is `analysis_data/log2c1-review/w3_probe.py` on the code-server; on another
device write it again from this):

```python
import gzip
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

since = datetime.fromisoformat(sys.argv[1]).replace(tzinfo=timezone.utc).timestamp()
data = Path("data")
arch = data / "archive"


def lines_in(p: Path) -> int:
    with p.open("rb") as fh:
        return sum(1 for _ in fh)


for label, pattern in (("dossier/ledger/weights dropped", "predictions/**/*.dropped.jsonl"),
                       ("unreadable moved aside", "predictions/**/*.unreadable-*"),
                       ("ipo", "ipo/*.jsonl"),
                       ("sent alerts", "delivery/alerts_sent.jsonl"),
                       ("shareholding", "events/ownership/*"),
                       ("search months", "logs/api_usage_months.jsonl")):
    files = [p for p in arch.glob(pattern) if p.is_file()] if arch.exists() else []
    print(f"{label}: {len(files)} files, {sum(lines_in(p) for p in files)} lines")
paper = data / "rl" / "paper" / "archive" / "predictions"
pf = [p for p in paper.rglob("*") if p.is_file()] if paper.exists() else []
print(f"paper lane archive: {len(pf)} files")
vh = list((data / "portfolio").glob("*/archive/value_history.jsonl"))
print(f"value-history archives: {len(vh)} accounts, {sum(lines_in(p) for p in vh)} lines")

full = with_line = 0
for d in (data / "predictions").glob("**/*_dossier.json"):
    if d.stat().st_mtime < since:
        continue
    try:
        n = len(json.loads(d.read_text(encoding="utf-8")).get("observations") or [])
    except (ValueError, OSError):
        continue
    if n >= 30:
        full += 1
        a = arch / d.relative_to(data).parent / f"{d.stem}.dropped.jsonl"
        if a.exists() and a.stat().st_mtime >= since:
            with_line += 1
print(f"full dossiers saved since the deploy: {full}; with an archive line since: {with_line}")

bad = 0
for f in sorted((data / "logs" / "console").glob("*.log*")):
    if f.stat().st_mtime < since:
        continue
    opener = gzip.open if f.suffix == ".gz" else open
    with opener(f, "rt", encoding="utf-8", errors="replace") as fh:
        bad += sum(1 for line in fh if "Archive failed" in line or "could not be archived" in line
                   or "sent-log rotation failed" in line)
print(f"archive failure lines since the deploy: {bad}")
u = shutil.disk_usage(data if data.exists() else ".")
print(f"volume: free {u.free / 1e6:.0f} MB of {u.total / 1e6:.0f} MB")
```

**Partial read 1 Dec 2026, about 01:06 IST** (autopilot 1201-0056-p6; read-only at the owner's
standing word, CLAUDE.md section 9; deploy time given to the probe: 30 Nov 10:13:34 UTC):
- 26 archive files with 26 lines under `predictions/**/*.dropped.jsonl`; none moved aside as
  unreadable; the other groups, the paper lane and value history have no archive yet.
- Full dossiers saved since the deploy: 13; with an archive line since: 13.
- Archive-failure lines in the console since the deploy: 0. Volume: 4,290 MB free of 4,838 MB.
  `/health` 200.
- **Not closed:** the pass rule also asks for the morning's `volume_free_space_enough` line. The
  06:30 watchdog had not run since the deploy. `LOG-2-W3` stays pending for that line only.

## `LOG-2-W3`: passed, 11 Dec 2026

Read 1 Dec 2026 (13 of 13) and again 11 Dec 2026 06:13 IST (autopilot 1211-0611-p7b, read-only at the owner's standing word, CLAUDE.md section 9): 17 full dossiers saved since the deploy, 17 with an archive line since; 0 archive-failure lines in the console since; the line left open on 1 Dec, volume_free_space_enough, reads satisfied; /health 200. PASSED.

Probes and raw output: `analysis_data/watches_20261211/` on the code-server (ignored).
