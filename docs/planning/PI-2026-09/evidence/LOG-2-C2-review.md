# LOG-2 step C2 — fresh-session review receipt

**Story:** [LOG-2](../stories/LOG-2.md), "Nothing deletes logs or data", **step C2** of the split
in [step C1's receipt](LOG-2-C1-implementation.md): a record file written over keeps what its
old version held (or is on the owner's disposable list with a reason), every reader sees what
it saw, nothing is written when the copy fails, unreadable files are moved aside, and an
archive that names an account is erased with it. Lane: **decision path** (STATE `review_lane`:
envelopes, ledgers, prompt enhancements, the regime, the shelf, screens, scorecards and the
managed list are read by a buy, sell, size or grade; `portfolio.json` and digests hold an
account's data).

**Verdict: ACCEPTED** for revision `e209385`, merged into `main` as `eb659b3`. No critical, high
or medium finding. One low finding (L1), written to [BACKLOG](../BACKLOG.md) as B-100. With
steps A, B, C1 and C2 accepted, **LOG-2 is done**; its production watches stay open.

## Review context

- **Fresh session:** autopilot `1130-1859-p2`, code-server, Opus 5.5 at xhigh, Mon 30 Nov 2026
  from about 19:00 IST. It did not write the code; it read the card, the receipt and the diff,
  not the implementing chat.
- **Production:** nothing read, written, run, pushed or sent. GitHub CI for `origin/main`
  (`a1fab4c`) was already recorded green (run 46397978645).

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/LOG-2` | `e209385`, one commit on `22095a8` | `e2093852…` |
| `git diff 22095a8 e209385 \| sha256sum` | `a6173e43…c490` (30 files, +1,229 −155) | same |
| `kt_manifest.py verify LOG-2-C2-manifest.json --rev e209385` | review input `d4b22463…bf3`, 0 mismatches | 30 files, mismatches [] |
| Drift | `main` = `9ed548d` (records only) | `main` added only `a1beeac` (this review's start record). The merge `eb659b3` holds each of the 30 files byte-identical to `e209385` (git blobs compared; the manifest verifies against `eb659b3` too) |

## The contract checked [code inspection]

1. **Readers see what they saw.** Each save computes its payload once and writes the same
   bytes as before (the settings keep their indents, the watchlist none; the screen and the
   shelf still write `model_dump_json(indent=2)`); the compare runs on a JSON round trip and
   never changes the payload. Every archive is under `data/archive/` or the account's own
   `archive/`. Searched every reader: nothing opens `*.dropped.jsonl`, `data/archive/` or an
   account's `archive/`. Walks: the store inventory walks one ticker folder, the universe check
   and the evaluators a prediction root, the account loaders `*.json` in their own folder
   (non-recursive), the backup everything (so the archives are backed up). Production's paths
   are the relative defaults under `/app` (`PREDICTION_DATA_DIR` `data/predictions`,
   `SCORECARD_DIR`, `DISCOVERY_DATA_DIR`; Dockerfile `WORKDIR /app`), so `archive_file_for`
   lands in `/app/data/archive/`.
2. **Nothing is written when the copy fails,** writer by writer as the receipt's table says:
   PortfolioStore, PredictionStore, the cold store, the shelf, the scorecard, the learning
   evidence, seasonal validation, the settings and the IPO history raise before writing; the
   regime, the screen, the watch report and the news day file log and keep the old file (the
   regime still never raises); the verdict publish runs the copy and the upsert in one implicit
   transaction (default isolation: the `INSERT OR IGNORE` into `instruments` opens it) and rolls
   back on failure, which also drops the backstop `instruments` row that used to stay pending
   on the shared connection until another caller committed.
3. **The decision path.** No input a decision reads changes while the archives work. What moves
   is on failure. The autopilot appends its transactions and then saves `portfolio.json` under
   the portfolio lock (`autopilot.py:771-774`): a refused save leaves the trades logged and the
   portfolio as it was, the state a failed write left before. The archive line is appended only
   when something is dropped, on the same volume, so it fails where the write would. A run with
   no trades changes only `last_autopilot_run` and `updated_at`, both left out, and writes no
   line. A refused regime write leaves the day without a label (the existing rule).
4. **The compare.** `keyed` turns a list of records into a dict by id (`<id>#2` for a repeat,
   `#<position>` without one), and `dropped` keeps a changed record's changed fields. R1 shows
   that no value is lost at its place, with repeated ids, keyless and non-dict records and
   flattened fields. When the first of two lessons sharing `L001` leaves, the archive holds its
   differing fields under `L001` and the second lesson whole under `L001#2` (R2): every value
   of both is kept, with the second duplicated. C1's two ledger tests still pass inside the
   whole-ledger shape.
5. **Account data.** `portfolio.json`, digests, briefs and weekly reviews keep theirs in the
   account's folder, which `delete_user_completely` removes (the implementer's test). The
   shared archives hold no account data: the settings are the owner's (`require_owner`); the
   shelf, screens, regime, scorecards and verdict rows are about stocks or the market.
6. **Concurrency.** Portfolio mutations and the autopilot save under the account's file lock;
   the shared ledgers compare and write under their per-path lock (C1); the verdict copy runs
   under the Atlas lock; the settings files have no lock, as before, and an interleaved second
   write now leaves the first one's change in the archive. No thread test was run (the box's
   100-task rule); this is code reading.
7. **Space.** `Holding` has no price field, so price moves write no portfolio line; the news
   feed only adds (known URLs skipped); an IPO row is archived only when it changes; envelopes
   gain a line per daily review. The receipt's estimate (about 7 MB a month for C2) is
   plausible; `LOG-2-W4` reads it.

## Adversarial cases [local reproduction]

`analysis_data/log2c2-review/test_log2c2_reviewer.py` (ignored; 13 tests, no threads, no
processes, no network), written from the card and the receipt, run from `tests/unit/ops/` of
a detached worktree of `e209385`: **13 passed**. On the baseline `22095a8`: **12 of 13 fail**;
R9 is negative by design (nothing written). R1, R1b and R10 fail there at import, since the
projections and `archive_file_for` are new.

| # | Case | Result |
|---|---|---|
| R1 | 1,500 seeded ledgers: lessons with ids from a pool of 3 (repeats), keyless and non-dict items, shuffled, removed, added, confidence changed, evidence cut, a field removed or flattened; miss events cut | every (path, value) of the old ledger is in the new one or in the archive line |
| R1b | 1,000 seeded envelopes: rows revised (confidence, assumptions, agent scores), the first row cut | the same, rows keyed by date |
| R2 | two lessons share `L001`; the first leaves, the second's confidence changes, through `save_learning_ledger` | the reader sees the second; the first's rule and evidence and the second's old confidence are in the archive |
| R3 | a verdict published again with the same values (triggers as the JSON string, a bool as 1, None as NULL), a partial publish of one unchanged column, then `predicted_close` set to NULL, then another day | no copy until the NULL; then one copy holding the whole earlier row; another day is a new row |
| R4 | a shelf file that is JSON but not a valid shelf (an idea without `added`): the reader reads it as empty, then a save | the old idea is kept whole in the archive |
| R5 | `agent_weights.json` holding a JSON list, then a sector saved | the list kept whole; the live file holds the new dict |
| R6 | a holding bought, added to (merged), partly sold, sold out | every value of every earlier `portfolio.json` is in the live file or the archive; the last 15 shares are there |
| R7 | weight memory and cold store with a blocked archive | `RuntimeError`; both files byte for byte, no `.tmp` left |
| R7b | prompt enhancements with a blocked archive | raises; the earlier file byte for byte (`generate_forecast` catches it, line 568) |
| R8 | the regime: a fresh state, a rerun the same day, calm days, a rerun, the exit | a rerun writes nothing; one line per day written; the last holds the severe label as it was |
| R9 | identical duplicate IPO rows folded; an upsert that changes nothing | no archive line |
| R10 | `archive_file_for` with `..` and an absolute path under `data/`; the paper lane's cold store | all under `data/archive/` |
| R11 | the watch report with a blocked archive | last week's report byte for byte, nothing raised |

The implementation's 36 new tests on the same baseline: **34 fail**, as its receipt says; the
2 that pass are the ones it names.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low, latent, pre-existing (not in C2's scope of files) | `core/delivery/outbox.py:280-290`; `core/portfolio/universe.py:150-155`; `services/data/stores/user_store.py:226-308`; `services/data/fetchers/search_shadow.py:424`; `services/data/fetchers/nse_key_registry.py:120` | **DELETIONS.md does not name some writes over.** SQL rows updated in place: an outbox row's `last_error` is replaced at each retry and cleared on delivery, so an earlier attempt's reason is kept nowhere in the outbox; the Atlas universe recompute overwrites an instrument's `status`, `cadence` and `enabled` with no history (dormant behind `ATLAS_ENABLED`). Bookkeeping: login sessions' `last_seen`, invites, daily usage counters, the search shadow's weekly budget, the NSE key-mapping cache. None is read by a buy, sell, size or grade today | BACKLOG **B-100**: list the bookkeeping as disposable; keep each retry's reason; copy an instrument row before its status, cadence or enabled changes (`record_archive.copy_rows`). Promote at the Atlas cutover (`ATLAS_ENABLED` on), or when a delivery question needs an earlier attempt's reason |

Checked, not findings: a verdict published again with the same triggers spelled as a
differently spaced JSON string copies a duplicate row (never a loss). A re-forecast keeps the
old envelope in `archived_envelopes/` and its differing values in the archive line (a duplicate
by design). The paper lane's cold-store archive (`data/archive/rl/paper/…`) sits apart from its
ledgers' (`data/rl/paper/archive/…`); both are outside the roots anything walks (the receipt
says so). An archive line keeps U+2028 and U+0085 unescaped (`ensure_ascii=False`): a future
reader should split on `\n` (as `for line in fh` does), not with `str.splitlines()`.

## Commands and environment

- `.stockai` Python 3.13.5, hermetic suite settings; detached worktrees of `e209385` and
  `22095a8` in the session's scratchpad.
- New and changed test files on `e209385` (`test_overwrites_kept_log2c2.py`,
  `test_trims_archived_log2c.py`, `test_sold_stock_leaves_review_fix028.py`): 92 passed.
- Focused tests on `e209385`: the 162 test files that import a changed module, with the
  reviewer file: **5,267 passed**, 1 skipped, 1 xfailed, 0 failed (162 s).
- Guards on `e209385`: `check_deletions.py` OK (44 listed); `check_broad_except.py` OK (134
  grandfathered); `check_kt_docs.py` errors []; the map's `check.py` match;
  `check_watches.py` 47 open (48 with `LOG-2-W4` on `main`).
- **Not re-run:** the full suite. The implementation's guarded run passed on `e209385` (18:36
  to 18:56 IST: 8,967 passed and 61 browser tests); the merge's code is byte-identical to it;
  the autopilot runner runs the full guarded suite on `main` before it pushes.
- **Not exercised:** a real Railway volume, two processes writing one file, production's files.
  These are the watch's.

## Documents

KT section 10's "Records written over keep their old version", section 3's `data/archive/`
row, `CODEBASE.md`, DELETIONS.md, the testing guide's case 12-V and the map describe the
reviewed behaviour (read against the code). At acceptance, DELETIONS.md's short answer and case
12-V, which said C2 was waiting for its fresh review, now say it was accepted.

## Acceptance

| # | Item (step C2's part, then the card) | Verdict |
|---|---|---|
| 1 | Each file DELETIONS.md lists as overwritten keeps its old version, or is on the disposable list with a reason | met (the table, the new tests, R1-R11) |
| 2 | Readers unchanged; nothing written when the copy fails | met (code, the new tests, R7, R7b, R11) |
| 3 | An unreadable record file is moved aside, never written over | met (the new tests, R4 for the valid-JSON case) |
| 4 | Archives naming an account are erased with it | met (the account folder; the new test) |
| 5 | Card: DELETIONS.md lists every delete with its source line | met (step A; overwrites it misses are L1) |
| 6 | Card: every log or record delete is now an archive, with tests; the guard has a failing-case test | met (steps B, C1, C2; step A's guard test) |
| 7 | Card: the owner's list of disposable deletes is in the summary | met (each step's summary; this one's below) |
| 8 | Card: full guarded suite passes | met (`e209385`, the implementation's run) |

## Production

Deploys with the runner's next push in a job-free window (not 1 Dec, the 1st of the month), so
Wed 2 Dec from 00:10 IST at the earliest. Rollback: revert the merge `eb659b3` (the archive
files stay, unread). Until the deploy, production still writes over these files.

**Watch `LOG-2-W4`** (STATE `pending_production_checks`, `config/milestones.yaml`), read-only,
from the first weekday 16:30 IST review after the deploy that carries `eb659b3`, deadline 14
days after the deploy: from StockAgent, `railway ssh`, in `/app`, run
`analysis_data/log2c2-review/w4_probe.py` with the deploy time (UTC) as its argument. It opens
nothing for writing and prints counts only: the envelopes saved since the deploy, how many were
issued before it, and how many of those have an archive line since; the regime archive's lines
and whether it was written after the deploy; unreadable files moved aside; the account and
settings archives; the archive-failure lines in `data/logs/console/` since the deploy; the free
space (tried on a fixture here, 30 Nov). Then `GET /health` and the morning's
`volume_free_space_enough` line. **Pass:** every envelope issued before the deploy and saved
since has an archive line since; the regime archive written after the deploy; no "Archive
failed", "could not be archived" or "persist failed" line; `volume_free_space_enough`
satisfied; `/health` 200. **Fail:** an envelope issued before the deploy and saved since with no
archive line, or a failure line; a miss becomes a BACKLOG entry or a card.

The probe (a copy is `analysis_data/log2c2-review/w4_probe.py` on the code-server; on another
device write it again from this):

```python
import gzip
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

deploy = datetime.fromisoformat(sys.argv[1]).replace(tzinfo=timezone.utc)
since = deploy.timestamp()
IST = timezone(timedelta(hours=5, minutes=30))
data = Path("data")
arch = data / "archive"


def lines_in(p: Path) -> int:
    with p.open("rb") as fh:
        return sum(1 for _ in fh)


def issued_before(env: Path) -> bool | None:
    try:
        raw = json.loads(env.read_text(encoding="utf-8")).get("generated_at") or ""
        at = datetime.fromisoformat(raw)
    except (ValueError, OSError, TypeError):
        return None
    if at.tzinfo is None:
        at = at.replace(tzinfo=IST)
    return at < deploy


saved = earlier = earlier_with_line = unknown = 0
for env in (data / "predictions").glob("**/*_prediction_envelope.json"):
    if env.stat().st_mtime < since:
        continue
    saved += 1
    before = issued_before(env)
    if before is None:
        unknown += 1
        continue
    if before:
        earlier += 1
        a = arch / env.relative_to(data).parent / f"{env.stem}.dropped.jsonl"
        if a.exists() and a.stat().st_mtime >= since:
            earlier_with_line += 1
print(f"envelopes saved since the deploy: {saved}; issued before it: {earlier}; "
      f"of those with an archive line since: {earlier_with_line}; unreadable: {unknown}")

reg = arch / "predictions" / "_regime_state.dropped.jsonl"
print(f"regime archive: {lines_in(reg) if reg.exists() else 0} lines"
      + (f", last written after the deploy: {reg.stat().st_mtime >= since}" if reg.exists() else ""))
aside = [p for p in arch.rglob("*.unreadable-*")] if arch.exists() else []
print(f"unreadable files moved aside under data/archive: {len(aside)}")
pa = list((data / "portfolio").glob("*/archive/**/*.dropped.jsonl"))
print(f"account archives (portfolio, digests, briefs, weekly): {len(pa)} files, "
      f"{len({p.relative_to(data / 'portfolio').parts[0] for p in pa})} accounts, "
      f"{sum(lines_in(p) for p in pa)} lines")
other = [p for p in arch.glob("*.dropped.jsonl")] if arch.exists() else []
print(f"settings archives: {len(other)} files, {sum(lines_in(p) for p in other)} lines")

bad = 0
for f in sorted((data / "logs" / "console").glob("*.log*")):
    if f.stat().st_mtime < since:
        continue
    opener = gzip.open if f.suffix == ".gz" else open
    with opener(f, "rt", encoding="utf-8", errors="replace") as fh:
        bad += sum(1 for line in fh if "Archive failed" in line or "could not be archived" in line
                   or "persist failed" in line)
print(f"archive failure lines since the deploy: {bad}")
u = shutil.disk_usage(data if data.exists() else ".")
print(f"volume: free {u.free / 1e6:.0f} MB of {u.total / 1e6:.0f} MB")
```

## The owner's disposable list after step C2

Push subscriptions (a browser's delivery address and keys; the 403 risk is B-99); bookkeeping
of what was already sent or checked (the watchdog's, the watch report's and the ops alerts'
state, the event feed's watermark, the Atlas prep marker, the self-heal checkpoint, the audit
summary); the job outcomes view; caches of public or fetched data. Steps B and C1's items stand
(chat turns past 7 days and a dead message's text are kept; working memory and refused model
proposals may go). DELETIONS.md lists each with its reason.

## Production read, 22 Dec 2026: LOG-2-W4 (passed)

Pass. Since 2 Dec 85 older forecast files saved again, 85 with their archive line, none unreadable; 15 regime archive lines; archive failure lines 0; volume 3,978 MB free of 4,838; /health 200.

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.
