# LOG-1 — receipt: the console is kept, and what Railway still held is saved

Lane: **light** (operations logging: a second log handler, files on the volume, one watchdog
invariant). It changes no buy, sell, size or grade, no ledger arithmetic and no one's access to
account data: the new files are on the volume and no route reads them. **Accepted without a
fresh-session review.** Card: [LOG-1](../stories/LOG-1.md). Profit-path step: **measure** (the
record of what the product did), at the owner's request of 29 Nov.

## Phase (29-30 Nov 2026)

Autopilot `1129-2242-p1`, code-server, from 22:42 IST Sun 29 Nov; **Sonnet 5.5 built, Opus
checked** (owner, 24 Nov). Base `d44909c` (16 commits ahead of `origin/main` = `6315c4e`, CI
green as HANDOFF recorded; unmoved at each fetch). The session sat idle from 23:03 until 06:19
IST while step 1's completion notice was due (the fetch had ended at 23:02:59); the cause was not
established. The box check read "nothing new" each time it was run. **That phase did not finish:**
at 07:03 its second reviewer's test filled the box's task cap (below). `1130-0817-p1` changed no
tracked file and was stopped at the owner's word at 09:00. **`1130-0900-p1`** (Sonnet 5.5, from
about 09:00 IST) finished the story: see "Finishing phase". Its base is **`f22b784`** (`d44909c`
plus the week's Sunday-report record, a commit of its own).

**Production reads**, all read-only, **at the owner's standing word, CLAUDE.md section 9**
(project carefree-renewal, service StockAgent): the deployment list, past deployments' logs,
`df`, `du`, `ls` and variable *names* on the container, and one read-only count of `llm_calls`.
Nothing was written, spent or sent, and no variable, flag or job was touched.

## Step 1: what Railway still held, saved

On this box only, git-ignored: `analysis_data/railway-logs/`, one gzipped JSON-lines file a
deployment, `manifest.json` (id, commit, dates, line counts, bytes, SHA-256) and the script
`fetch.py`. It can be re-run: it skips finished deployments already saved, and never replaces a
file with one holding fewer lines.

| Read (first at 22:47 IST 29 Nov, topped up 06:36 IST 30 Nov) | Result |
|---|---|
| Deployments listed | 345, from 4 May to 29 Nov |
| With any log left | **48**, the oldest created 30 Oct 03:40 UTC |
| Lines saved | **270,866** deploy and **481** HTTP lines; 4.69 MB gzipped |
| Oldest line | 30 Oct 17:30:02 UTC, 30 days to a few minutes before the first read |
| The 297 older deployments | no deploy line; HTTP asked on every 10th of them: none |
| Failed calls | 0 |

**The retention Railway gives: about 30 days**, by line time (inferred from the oldest line's age
and every older deployment being empty; Railway's own setting was not read). Facts for a re-run:
one call returns at most 5,000 lines (10,000 is refused), the newest in the window, so the script
pages back with `--until`; `--http` returns almost nothing without `--since`.

**Secrets in what was saved:** 12 secret-shaped rules (provider, GitHub and Resend keys, JWTs,
bearer values, secret query parameters, `name=value` secrets, URL passwords, email addresses,
push endpoints, cookies) matched **no line** in the 270,882 lines and HTTP paths scanned.
Only counts were printed. Lines holding `http`, `key` and `token` as ordinary words were counted
to show the scan read them. **The finished `mask()`** (shape rules; this box holds none of
production's values), run over all **271,347** saved lines after the top-up, would change
**none**: no shape or address in them, and no real diagnostic line over-masked.

## Step 2: measured before changing (30 Nov, 06:21 IST for the volume)

| Measure | Value |
|---|---|
| Volume `/app/data` | 4.84 GB; 522 MB used, **4.30 GB free** (11% used) |
| Local backups | 7 archives, 23.5 to 27.8 MB each |
| App and web server records, 29 full days | mean 0.30 MB a day; 32 KB gzipped |
| Everything printed, warnings included | mean 1.08 MB a day, most 2.62 MB; **gzipped 59 KB a day, most 114 KB: 21.5 MB a year** |
| yfinance's `Pandas4Warning` blocks | 217,599 of 270,401 lines, **72% of bytes** (B-94) |
| What is not a record or such a warning | 0.4% of bytes: continuation lines of records, container lines, a few `print()`s |
| `llm_log` | 4,856 model calls in 30 days at about 190 bytes: about 11 MB a year, plain |

**So:** Python warnings are archived too (they cost little gzipped), the watchdog's line is
**250 MB** for `console/` and `llm_log/` together (years away at this rate, so reaching it means
something writes far more than it did), and the nightly backup keeps both.

## Step 3: what was built

| Part | Where |
|---|---|
| `ConsoleArchiveHandler`: every record at INFO and above to `data/logs/console/<IST day>.log`, one append a record (two workers cannot mix lines), never raising; a failure of its own is said once an hour, on a separate thread; a record logged on its own two threads is written but starts no further thread | `services/data/stores/console_archive.py` (new) |
| The same handler on `uvicorn` and `uvicorn.access`, which do not pass records to the root; each Python warning copied in by wrapping `warnings.showwarning`, so the console and `app_logs` are unchanged (`logging.captureWarnings` would have put thousands a day into `app_logs`) | same, `attach` |
| A day is gzipped from 00:15 IST after it ends, at the first record of a process and then every 10 minutes, under a lock file; **the plain file goes only after the gzipped copy is read back and matches**; a late line starts `<day>.2.log.gz`; no archive is rewritten; nothing is pruned | same, `compress_finished_days` |
| `mask`: configured secrets by value; provider key, JWT and bearer shapes; secret query parameters (the percent-encoded push endpoint of the unsubscribe call too); passwords in URLs; push endpoints; cookies; email addresses | same |
| Attached by the one logging setup every entry point uses | `log_store.configure_logging` |
| `outputs/llm_log/` is now `data/logs/llm_log/` | `services/clients/llm_client.py` |
| Settings `logging.console_archive.{enabled, warn_above_mb}` | `config.yaml`, settings |
| Watchdog invariant `log_archive_within_size`: above 250 MB it warns the owner; an unreadable folder is unknown, never small; it deletes nothing | `core/ops/watchdog/checks.py`, `config/milestones.yaml` |
| Backup: leaves out only the file of the day being written, a half-made gzip and the lock | `services/data/backup.py` |
| `telemetry.db` no longer logs while holding its lock (the check's H1, below) | `log_store._get_conn`, `_migrate` |
| Tests switch the archive off at the hermetic boundary; its own tests switch it on | `tests/hermetic.py` |
| Documents: KT sections 3, 10 and 13, ARCHITECTURE, CODEBASE, PRODUCT_MAP, guide **12-R**, docs/modules/README.md; the map's trees (M1.1, M1.4, M12.1, M12.4, M12.5), a new store `S.logarchive`, and its page | |

**Step 5, the backup.** It covers the archive: finished days (gzipped, plus a plain day the gzip
step missed) and `llm_log`. Today's file is left out because it changes while it is read; it goes
in from the next night. Cost: each of the 7 local copies grows by the archive's size, about 22 MB
after a year (about 150 MB across the seven, under 4% of the volume). With no off-site target
set, these copies are on the same volume: they guard against a file damaged or removed on it,
not against losing the volume.

**Not kept** (stated in KT section 10): `print()` output; the uvicorn supervisor's own lines
(the process that starts the two workers never loads the app); Railway's HTTP log (uvicorn's
access line records each request that reached the app).

## A local run of the real server

`uvicorn services.api.server:app --workers 2`, as the Dockerfile starts it, in an empty directory
with made-up keys and the background-owner port held, so no scheduler, self-heal or model call
could start (30 Nov):

- lines from **both workers**; 61 of 61 `/health` access lines in the console were in the file,
  and the two other requests' lines;
- a day file left by "the last deploy" was gzipped at start;
- a `?token=` value, the made-up model key and the scheduler key were **not** in the file; the
  masked line kept its other parameter;
- the only console lines missing from the file were the supervisor's 8.

## The Opus check (Sonnet builds, Opus checks)

A fresh Opus subagent at xhigh reviewed the code diff; it changed nothing, ran focused tests, a
two-worker run of its own and 38 hostile inputs against the patterns.

| Finding | Severity | What was done |
|---|---|---|
| **H1: the server could hang for good** when `telemetry.db` could not open and the archive could not write (a read-only volume; a full disk with a migration pending): `_get_conn` logged "init failed" while holding its plain lock, the archive's write failed, its complaint went back through the database handler and waited on that lock. Reproduced by the reviewer, and again by the builder before the fix | high | Fixed twice over: the archive says its failures from a thread of its own, and `_get_conn`/`_migrate` log only after releasing the lock. A subprocess test with a time limit, and a lock-probe test; each half planted back is caught |
| L1: the shipped app unsubscribes with `DELETE /delivery/push/subscribe?endpoint=<percent-encoded>`; the access line kept it whole | low | Fixed (`endpoint`, and `*signature`/`*credential` for presigned URLs), with tests |
| L4: the map's line count was stale | low | Regenerated; `check.py` passes |
| L2: a line appended between the last size check and the removal would be lost (needs a record written 15 minutes late) | low | **B-91** |
| L3: nothing stops the archive before the volume is full | low | **B-92** |
| L5: a day that cannot be gzipped warns every 10 minutes a worker | low | **B-93** |
| Nits fixed: gzipped parts now 0600 like day files; a backup test that could fail at midnight; a test that only repeated a constant; a Telegram token in a `bot…` URL now matched | nit | Fixed |
| Nits left: each line costs about 0.1 ms to find the configured secrets (about 1 s a day at 10,000 lines); some shapes pass (a lower-case password after `password:`, short Basic values, Slack webhooks, PEM blocks: none logged by this code today; KT says masking reads shapes and known values); "basic FY2024-25" reads "basic ***" | nit | Left |

**Found by the builder before the check:** two masking patterns took time with the square of a
line's length (1.4 s for a 20,000-character blob; minutes for a 200,000-character one, which a
logging call would have waited out). Both now start only at the start of a run: 200,000
characters take about 50 ms or less, and an ordinary line 0.4 ms.

**Not caused by this story** (noticed while reading): uvicorn's records, "Exception in ASGI
application" included, never reach `app_logs`, so a crashing request is not in the operations
backlog (**B-95**).

## Finishing phase (30 Nov, autopilot `1130-0900-p1`)

**The box event it started from** (record: `autopilot/taskguard/incidents/20261130-0703-root-cause.md`,
outside the repository, and a manual session's note here, which this section replaces). At 07:03
the reviewer's `stress.py`, with `COMPLAIN_EVERY_S = 0`, reached 944 threads and filled the box's
1,000-task cap; both Remote Control links crashed and the phase exited. Not memory (about 1.2 GB,
no OOM kill, no restart). Re-run at 08:15 under a 150-thread cap: reached in 0.29 s, 133 of them
complaint threads. **Cause, a flaw in this story's code:** the complaint thread's own warning came
back to the archive on a new thread, where the `busy` flag was unset, so a failing archive
complained about its own complaint; only the hourly throttle stopped it. The gzip thread had the
same shape: its "could not gzip" warning could start the next gzip thread, held back only by the
10-minute throttle. In production both throttles were in place and nothing was deployed.

**Fix:** a record logged on either of the archive's threads (`_OWN_THREADS`) is written like any
other but starts neither a sweep nor a complaint, so the chain no longer depends on a throttle.
Marking the complaint thread "busy", as the note suggested, would have kept gzip complaints out of
the archive and left the gzip chain. **Tests** set both throttles to 0 under a **6-thread cap** that
the code under test cannot pass (`_capped_threads`): a write that fails asks for exactly two
threads; a gzip that fails asks for no further one, and its line is in the archive. With the old
behaviour planted back, all three cases fail by reaching the cap. The box read 133 to 142 tasks
around these runs.

**Also fixed:** the map's browser test that failed in the 07:52-08:12 suite (a manual session, on
the uncommitted tree: main 8,809 passed; browser 60 passed, 1 failed): its `LISTS` still held
M12.5, which this story's tree draws as a process. And three flaky tests of this story: a database
connection left open warned "unclosed database" inside a test that compares warnings (seen here:
1 of 139 failed once). The fixtures now close it, and the two warning tests count only their own.

### The second Opus check (the first second look never reported)

A fresh Opus subagent at xhigh, told the box's thread rule, reviewed the whole code diff with weight
on what changed after the first check. It changed no repository file. It ran this story's tests (123
passed then), 12 related files (329 passed), the map's logic tests (82 passed), the broad-except
guard, a Python 3.11 parse (this box tests on 3.13; production is 3.11), and timing and planted-bug
scripts well under the thread limit. It **confirmed** the hang fix (hangs again with the complaint
put back inline), the thread chain closed on every path (3 failures with the old behaviour
planted), no other way a log is lost or deleted, every secret-named environment variable masked by
value, no route or screen reading `data/logs`, and nothing on the decision path. Verdict: **fix
before commit**.

| Finding | Severity | What was done |
|---|---|---|
| **The token (JWT) pattern took time with the square of a line's length:** `\b` also starts a match after every `-`, so a URL of `eyJ-eyJ-…` stalled the worker logging the access line, with the archive's lock held (16 KB: 68 ms; 64 KB: 1.1 s; 200 KB: about 6 s). One anonymous request could send it | medium | Fixed: it now starts only at the start of a run, as the two other long patterns do. Reproduced by the builder (40,000 characters 434 ms, twice the length of 110 ms); after, 200,000 characters 49 ms, and a token is still masked after each usual separator. 37 other repeated inputs stay under 120 ms at 40,000. A `jwt-hyphens` case is in the test. A token glued straight after a `-` is now left; no such shape is logged by this code |
| Nothing limits how much is written in a day | low | Already **B-92**; its suggestion (a daily byte limit with a marker line) added there |
| A line appended while its day's plain file is removed would be lost | low | Already **B-91** |
| About 330 µs a record, of which about 135 µs rebuilds the secret list | nit | Left (B-92's trigger covers a console that grows far faster) |

The pattern fix is the one the check suggested and had tried on a copy, with its test case. It and
the later test clean-ups were **not sent back to Opus**; the builder measured and tested them.

## Tests

`tests/unit/ops/test_console_archive_log1.py` (new): what is written and under which IST day;
the gzip step with a failing case for each guard; three real processes writing one file; never
raising; the hang; masking with 22 secrets that must go and 9 ordinary lines that must stay, and
that masking twice changes nothing; wiring (uvicorn's loggers taken from uvicorn's own logging
setup, warnings, the switch); the backup; the size check. **Bugs planted** one at a time and put
back: lines written in pieces; no read-back before removal; no grace after midnight; nothing
masked; the backup taking today's file; the size check missing a folder; uvicorn's loggers, then
the access logger alone, not attached; the quadratic patterns; the complaint back on the logging
thread; both halves of the hang; a log call back inside the lock; the encoded endpoint and the
Telegram URL unmasked; gzipped parts world-readable. Every one is caught. Two were missed at
first, by tests that were then fixed (one read the logger names from the module under test; one
had already spent the hourly complaint before the case that needed it).

**Full suite through the memory guard** (`1130-0900-p1`, 09:29 to 09:49 IST, on this code and these
records): **PASS**. Main step 8,813 passed, 5 skipped, 1 expected failure; browser step 61 passed;
0 failed; no process left running. Anon 1,455 MB before and 1,346 MB just after. Peak 2,351 MB, in
the map's browser test: 49 MB under the guard's 2,400 MB stop (the 08:12 run peaked at 2,027 MB).
Guards: the map matches the code; watches 44, each with its STATE row; broad-except OK; KT docs no
errors. **After the suite**, besides this receipt, one test fixture changed: the made-up Telegram
token is written in two pieces, so that no secret scanner reads it as a real one (the same value;
this story's tests and the hermetic boundary's rerun, 139 passed).

## Manifest

Base **`f22b784`**. One commit holds the code and these records (AGENTS.md step 4).

- **Code and settings:** `config.yaml`, `config/milestones.yaml`, `core/ops/watchdog/checks.py`,
  `services/clients/llm_client.py`, `services/data/backup.py`,
  `services/data/stores/{console_archive.py (new),log_store.py}`,
  `src/backend/shared/config/settings/base.py`.
- **Tests:** `tests/hermetic.py`, `tests/unit/test_hermetic_boundary.py`,
  `tests/unit/ops/test_console_archive_log1.py` (new),
  `tests/frontend/architecture_map_logic.test.mjs`.
- **Documents and map:** `CODEBASE.md`, `docs/{ARCHITECTURE,PRODUCT_MAP,TEAM_TESTING_GUIDE,TECHNICAL_DESIGN}.md`,
  `docs/modules/README.md`, `docs/architecture-map/{TREES.md,index.html,model.json}`,
  `tools/architecture_map/model/curated/{stores.yaml,modules/M01-platform.yaml,modules/M12-operations.yaml}`.
- **Planning records:** `docs/planning/PI-2026-09/{BACKLOG.md,HANDOFF.md,STATE.json,STATE-tasks-archive.json,evidence/LOG-1.md}`.

**Diff digest** (sha256 of `git diff f22b784 -- .` without this receipt, as staged for the commit):
`0a54a450fdd882be22668a3bc11d2a5de2ebedb585e108632b95baf7bf923151`.

## Production

Not deployed: this phase commits; the autopilot runner pushes after the phase once the full
suite passes on that commit (the owner's order of 30 Nov, CLAUDE.md section 3). Rollback:
`logging.console_archive.enabled: false` (the console is then only in Railway's logs; files
already written stay). The container's `outputs/llm_log/` at the deploy is lost with it; its rows
are in `telemetry.db.llm_calls`. Until the deploy, Railway holds the running container's lines;
re-run `fetch.py` here afterwards to save the last ones (they stay about 30 days).

**`LOG-1-W1`** (STATE `pending_production_checks` and `config/milestones.yaml`): the first
morning after the deploy, from 00:30 IST. First, on the code-server, re-run
`analysis_data/railway-logs/fetch.py`: it saves the last lines of the container the deploy
replaced. Then from StockAgent: `railway ssh -- ls -l
/app/data/logs/console /app/data/logs/llm_log`, `curl <app>/health`, and in `/app` this script,
which prints names and counts only:

```python
import glob, gzip, os, sqlite3
from services.data.stores.console_archive import configured_secrets, mask
secrets, changed, held = configured_secrets(), 0, 0
for path in sorted(glob.glob("data/logs/console/*.log*")):
    opener = gzip.open if path.endswith(".gz") else open
    lines = 0
    with opener(path, "rt", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            lines += 1
            changed += mask(line) != line
            held += any(secret in line for secret in secrets)
    print(os.path.basename(path), lines, os.path.getsize(path))
print("lines the mask would still change:", changed, "| lines holding a configured secret:", held)
db = sqlite3.connect("file:data/telemetry.db?mode=ro", uri=True)
print("console_archive warnings:", db.execute(
    "SELECT COUNT(*) FROM app_logs WHERE message LIKE '[console_archive]%'").fetchone()[0])
```

A line the mask would still change can also be a record that holds another record's line break;
read the count with that in mind and look at the line's logger before calling it a leak. Pass and
fail are the STATE row's.

**Read 1 Dec 2026, about 00:59-01:05 IST** (autopilot 1201-0056-p6; read-only at the owner's
standing word, CLAUDE.md section 9; deploy `e394416a`): **`LOG-1-W1` passed.**
- `fetch.py` saved the 7 newest deployments' logs (351 listed, 0 errors).
- The first listing, before any request, still showed 30 Nov as a plain `.log` (last line 23:54):
  a finished day is gzipped when a later record is logged. After one `/health` it was
  `2026-11-30.log.gz` (12,961 lines, 108,939 bytes) beside `2026-12-01.log`, which grew from 108 to
  216 bytes with a second `/health` (200).
- Yesterday's file holds job lines (apscheduler, the scheduler), boot lines (the server) and 6
  `uvicorn.access` lines. `data/logs/llm_log/2026-11-30.jsonl` is there (27,482 bytes).
- Lines the mask would still change: 0. Lines holding a configured secret: 0. `[console_archive]`
  rows in `app_logs`: 0.
- Size: 0.1 MB gzipped for 13.8 hours, far under B-92's 100 MB a day. About 80% of the lines are
  yfinance `Pandas4Warning` records with their continuation lines: that is B-94, already listed.
- Probes (local, git-ignored): `analysis_data/watch-reads-1201/`. They printed counts, file names
  and logger names only.
