# LOG-2 step A — receipt: the inventory, the guard, and the one backlog that now loses nothing

Lane: **light**. The card makes the inventory and the guard light. The one store changed is the
operations error backlog: it is read by `GET /ops/errors`, the watchdog's `error_backlog` check
and `scripts/prod_errors.py`; no buy, sell, size or grade reads it, and it holds message
templates and the owner's triage notes, no account data. **Accepted without a fresh-session
review** (Sonnet built, Opus checked). Card: [LOG-2](../stories/LOG-2.md). Profit-path step:
**measure** (the record of what the product did), at the owner's request of 29 Nov.

## The split (30 Nov 2026)

Almost every other record store the inventory found is read by a buy, sell, size or grade, or
holds an account's own data. The card sends those changes to the decision path, and AGENTS.md
puts account data there too ("in doubt, it is the decision path"). So they are not in this
light phase. **LOG-2 goes back to `todo`.**

**Step B — decision path** (`story/LOG-2`, Opus builds, fresh-session review). Acceptance:

1. Each of the guard's seven `pending` places keeps what it removes: the news feeds, a removed
   ticker's folder, score history, shared verdict rows, delivered and dead outbox rows (and a
   dead row's cleared text), chat turns. What every reader sees stays exactly as today; when the
   copy cannot be written, nothing is removed. Tests for both, and `PENDING` and the
   allow-list's `pending` lines end empty.
2. Every archive that holds an account's data is erased by `delete_user_completely`, with a test.
3. The lesson cold store is never written over when it cannot be read
   (`ledger_propagator.py` `_load_cold_store`, `:349`, `:469-470`), with a test.
4. The watchdog warns the owner when the volume's free space falls below a set size.
5. Archives sit outside the folders the evaluators walk, and inside the nightly backup.

**Step C — decision path, after B.** Each trim and each file overwritten in place in
[DELETIONS.md](../../../modules/DELETIONS.md) keeps what it drops, or goes on the owner's
disposable list with its reason; the table of overwritten files says for each where its history
is. Split C again if it does not fit one phase. The story's acceptance ("every log or record
delete is now an archive") is met only after C.

## Phase

Autopilot `1130-1012-p2`, code-server, from about 10:12 IST Mon 30 Nov. **Sonnet 5.5 built;
Opus 5.5 checked** (xhigh). Base **`e354050`** (`origin/main`, in step at the start). The box
check read "nothing new". No stress or concurrency test was written by the builder.

**The push before this phase** (the runner): 18 commits to `e354050` at 10:12 IST; Railway
deployment `78fee709` **SUCCESS**; `/health` 200 (about 10:20 IST); GitHub CI **green** for
`e354050` (run 46354937059, `check_github_ci.py`, 10:27 IST).

**Production reads**, all read-only, **at the owner's standing word, CLAUDE.md section 9**
(project carefree-renewal, service StockAgent). Nothing was written, spent or sent, and no
variable, flag or job was touched.

| Read | What came back |
|---|---|
| `railway status`, deployment list, `GET /health` | the push record above |
| The space probe (`analysis_data/log2/probe_space.py`, output beside it): standard library only, SQLite opened `mode=ro`, no app module imported | counts, byte sizes and dates; no user id, ticker or message. Reported in DELETIONS.md |
| A copy of `data/macro_news/` (tar over `railway ssh`), because 1 Sep's feed is due to be deleted on 1 Dec, before step B can be reviewed and deployed | public news only: 65 files, 2,772 entries, all readable; `analysis_data/log2/macro_news_20261130.tar.gz` on the code-server (git-ignored), 426,815 bytes, sha256 `c36215dfb5c7f05a53fe6be9020761779341b1b6b723c84e035dd6cebc9ff09f` |

## What was built

| Part | Where |
|---|---|
| **The inventory:** every delete call with its source line, the trims and overwrites a guard cannot see, what production is losing (measured), the disposable list for the owner, the space estimate | `docs/modules/DELETIONS.md` (new), linked from `docs/modules/README.md` |
| **The guard:** finds file removals, truncations and SQL that removes rows, tables or columns (a SQL key names its table); fails on a delete not listed, on more than listed, on a stale or badly formed entry, and on a new `pending` line | `scripts/ci/check_deletions.py`, `deletions_allowlist.txt` (new, 44 deletes); a step in CI's guard job |
| **The backlog loses nothing:** before a row is pruned, or its triage is replaced (by the owner, or by a recurrence that reopens it), the row as it was goes into `error_issues_archive` in the same transaction. A failed copy fails the change | `core/ops/error_backlog.py` |
| Documents: KT sections 3 and 10 and the CI section, CODEBASE, the testing guide's **12-S**, the map's telemetry store, its model and page; BACKLOG **B-96** | |

Archived copies are made only when something would be lost: an ordinary recurrence copies
nothing (its counts rebuild from `app_logs`, which is kept).

## The Opus check (Sonnet builds, Opus checks)

A fresh Opus subagent at xhigh, told the box's task rule, reviewed `git diff HEAD` against
`e354050` and searched for missed deletes. It edited no repository file. Verdict: **fix before
commit** (documentation and one test); it found the backlog change sound and the lane split
right. It ran 159 focused tests and a two-process triage-and-prune run (160 triages, 160 copies,
no error). Each finding below was checked in the code by the builder before it was acted on.

| Finding | Severity | What was done |
|---|---|---|
| M1: DELETIONS.md said "No log is deleted"; the sent-alerts log and the outbox are cut. "Seven delete calls" were eight in seven places | medium | Fixed: the short answer names both |
| M2: missed overwrites and trims: the weekly watch report and watchdog state; the IPO history file; a day's verdict row; a day's screen; dossier catalysts, thesis and flow note; push subscriptions dropped on 400/403/404/410; `history_days: 0` deleting every price file; unreadable value-history lines. **And "the lesson archive keeps everything" was false: an unreadable cold store is written over** (latent: production has none) | medium | All added. The cold store is step B item 3; the price setting is **B-96** |
| L1: one delete could be swapped for another of the same kind in the same function (reproduced) | low | Fixed: SQL keys name the table. A swap between two file removals in one function still passes |
| L2: `import os.path` + `os.remove` and `DROP COLUMN` unseen; a new `pending` line unchecked; other forms | low | The two forms fixed; `pending` is open only to the seven named places; the other forms are stated as limits in the guard and DELETIONS.md |
| L3: with `assignee` and `task` left out of the triage fields, every test passed | low | Fixed: a test per field |
| L4: the space estimate ignored the volume's present growth | low | An inference added, labelled |
| L5: if the copy cannot be written, triage and the backlog's refresh fail (503; the check reads unknown) | low | As designed ("nothing is lost" over "keep going"); stated in KT |
| L6: archived triage notes are kept with no end | low | Stated in DELETIONS.md |
| Nits: a reopen copy stamped with the wall clock; the parse error did not name the file; the map did not mention the table; score history partly rebuildable | nit | Fixed. Left: CI skips this step when an earlier guard step fails (the suite's own test still runs it) |

**Not sent back to Opus:** these fixes were checked by the builder with tests and planted bugs.

## Tests

`tests/unit/ops/test_nothing_deleted_log2.py` (new). Backlog: a pruned issue is kept whole;
each triage field keeps the old row and its time; nothing is copied by an unchanged or refused
triage or an ordinary recurrence; a reopening keeps the fix claim; when the copy is refused (a
trigger), prune, triage and refresh change nothing, and the refresh reads the row again; an
older database gets the table. Guard: the repository passes; each form is found and look-alikes
(a list's `.remove`, docstrings, `ON DELETE CASCADE`, `os.replace`) are not; a new, extra,
swapped, stale, badly formed or new `pending` entry fails; CI runs it.

**Planted bugs, one at a time, files restored byte for byte:** 11 before the check (prune,
triage and reopen copying nothing; triage copying the new row, or comparing a row with itself;
a copy on every recurrence; docstrings counted; f-strings and imported names missed; new and
stale entries passing) and 5 after it (the check's surviving mutant; the reopen's clock; keys
without a table; `pending` open to anyone; `import os.path` missed). **All 16 are caught.**

**Full suite through the memory guard** (11:19 to 11:40 IST, on this code and these records,
this receipt's result lines aside): **PASS**. Main step 8,872 passed, 5 skipped, 1 expected
failure; browser step 61 passed; 0 failed; no process left running. Anon 1,400 MB before and
1,420 MB just after; peaks 1,826 MB (main) and 2,324 MB (the map's browser test, 76 MB under
the guard's 2,400 MB stop).

Guards: deletions (44 listed deletes), broad-except OK (134 grandfathered), watches 45, each
with its STATE row, the architecture map matches the code, KT docs no errors. The box check
read "nothing new" before and after the suite.

## Manifest

Base **`e354050`**. One commit holds the code and these records (AGENTS.md step 4).

- **Code and CI:** `.github/workflows/ci.yml`, `core/ops/error_backlog.py`,
  `scripts/ci/check_deletions.py` (new), `scripts/ci/deletions_allowlist.txt` (new).
- **Tests:** `tests/unit/ops/test_nothing_deleted_log2.py` (new).
- **Documents and map:** `CODEBASE.md`, `docs/{TEAM_TESTING_GUIDE,TECHNICAL_DESIGN}.md`,
  `docs/modules/{README,DELETIONS}.md`, `docs/architecture-map/{TREES.md,index.html,model.json}`,
  `tools/architecture_map/model/curated/stores.yaml`.
- **Planning records:** `config/milestones.yaml` (`LOG-2-W1`),
  `docs/planning/PI-2026-09/{BACKLOG.md,HANDOFF.md,STATE.json,evidence/LOG-2-A.md}`.

**Diff digest** (sha256 of `git diff e354050 -- .` without this receipt, as staged for the
commit): `14e73bcbc687d04414377493ccdcffe3d4d0a5359bfac9f6ab21bf846b712e73`.

## Production

Not deployed: this phase commits; the autopilot runner pushes after it once the full suite
passes on that commit. Rollback: revert the commit (the new table stays, unread).

**`LOG-2-W1`** (STATE `pending_production_checks` and `config/milestones.yaml`): the first
morning after the deploy, **after the 06:30 watchdog**, which refreshes and prunes the backlog.
From StockAgent, run this on the container with `railway ssh`, in `/app` (it reads only, and
prints counts and dates); then `curl <app>/health`.

```python
import sqlite3
from datetime import datetime, timezone
from core.ops import error_backlog as eb
db = sqlite3.connect("file:data/telemetry.db?mode=ro", uri=True)
print("archive table:", db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'error_issues_archive'").fetchone()[0])
for row in db.execute("SELECT reason, COUNT(*), MIN(archived_at), MAX(archived_at) FROM error_issues_archive GROUP BY reason"):
    print(*row)
issues = eb._load(db)
at = datetime.now(timezone.utc).replace(hour=1, minute=0, second=0, microsecond=0)   # today's 06:30 IST
print("issues:", len(issues), "| oldest last_seen:", min(i["last_seen"] for i in issues)[:10])
print("unprotected and overdue at 06:30 today:", len(eb.select_prunable(issues, at, eb.coverage(db), eb.params())))
print("backlog read up to:", eb.coverage(db))
```

Pass and fail are the STATE row's. (Tried on a temporary registry here, not on production.)

## `LOG-2-W1`, read 7 Dec 2026: passed

Read-only, at the owner's standing word (CLAUDE.md section 9), autopilot 1207-1717-p6 (Sonnet 5.5, records only). Probe output, counts and symbols only: `analysis_data/watches-2026-12-07.txt` (code-server).

error_issues_archive exists with 14 'pruned' rows (1 to 7 Dec); 467 issues; 0 unprotected and overdue at today's 06:30; the backlog read app_logs up to 2026-12-06 22:01 UTC; /health 200.
