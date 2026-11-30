# MOD-1 — receipt: the deep dive into M1, platform and runtime

Lane: **light** (documents only: `docs/modules/`, the backlog, one KT sentence and planning
records; no code, setting, job or data changed; no buy, sell, size, grade, ledger arithmetic or
account access). **Accepted without a fresh-session review.** Card: [MOD-1](../stories/MOD-1.md).
Profit-path step: none directly; an owner request of 29 Nov 2026.

## Phase (1 Dec 2026)

Autopilot `1201-0056-p6`, code-server, from about 00:56 IST; **Sonnet 5.5 built, an Opus
subagent (xhigh) checked the claims** (the card). Base **`dc8d59b`**: this phase's own record of
the due watches (`LOG-1-W1` and `SA-036-W3` passed, `LOG-2-W3` read in part), made before the
story. `origin/main` was `a1fab4c`, whose CI HANDOFF already recorded green. The box check read
"nothing new".

## What was done

- [docs/modules/M1-platform.md](../../../modules/M1-platform.md), by the folder's template:
  all nine sections, each fact marked measured, read from code or inferred.
- Open questions: [BACKLOG](../BACKLOG.md) **B-103 to B-111**. B-103 is dated (31 Dec).
- `docs/modules/README.md`: M1's status row links the file.
- `docs/modules/DELETIONS.md`: one log loss added (the config loader's lines), and the holiday
  calendar's "fetched again" reason qualified.
- `docs/TECHNICAL_DESIGN.md` section 3: it called `llm_log/` a copy of `llm_calls`. It holds only
  the calls recorded through `record_llm_call`. One sentence corrected.

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `e394416a`, about 00:59 to 01:30 IST and once more
during the review fixes. Scripts are local and git-ignored in `analysis_data/watch-reads-1201/`
(`m1_probe*.py`) plus a few one-line `python -B` reads. They printed settings values that are
not secrets, environment variable **names** from a fixed list, file sizes and counts, table row
counts, job statuses, logger names, public holiday dates, forecast date ranges and counts of log
lines matching fixed texts. SQLite files were opened `mode=ro`. No script imports a module that
sets up logging (B-41). Nothing was written, deleted, sent or spent; two `GET /health` requests
(for `LOG-1-W1`) each wrote the usual access line.

Locally reproduced: `SCHEDULER_ENABLED=enabled` makes the settings import raise `ValueError`;
an empty variable falls back to `config.yaml`; a key in neither place returns the text.

## The Opus check (subagent, xhigh): accept after fixes

It read the document against the code and the installed libraries, compared every measured
figure with the raw outputs, and ran section 8's SQL against a scratch database. It did not touch
production. Its brief carried the box's 100-thread limit. **18 findings**, all acted on. Before
rewriting, I checked against the code the ones that changed a claim (1 to 7, 9, 16, 18), and
re-read production once for 9 (0 `[config] loaded` lines for 12 starts) and `MAX_RETRIES`.

| # | Finding | Done |
|---|---|---|
| 1 | "No other code builds a client", "every failed call is named": the search shadow posts straight to OpenRouter, unobserved; there are two factories | fixed; B-111 |
| 2 | "Up to 9 tries" holds only for timeouts and rate limits; the analyst's own loop and chat were missed | fixed in 6.1 and B-105 |
| 3 | 2027: the job records `ok` on the fallback, replaces the year in the file, and reloads one worker only | fixed; B-103 now says fix the built-in list |
| 4 | The streak alert is also deduplicated per day, so a second outage that day is silent | fixed; B-108 rewritten |
| 5 | Missing: a missing or unreadable managed list is re-seeded with five stocks | added; B-110 |
| 6 | Section 4 lacked account deletion and two M1.4 deletes (all were already in DELETIONS.md) | added |
| 7 | A failed telemetry write reaches only the console | added |
| 8 | "A job cut by a restart leaves no row" was too wide | narrowed to a killed process |
| 9 | The config loader's lines are lost before logging is set up | added here and in DELETIONS.md |
| 10 | The supervisor's usual trigger is a dead worker; the ping has its own thread | fixed |
| 11-12 | Weekday jobs unmarked; the rollup's window is 23:15 to 05:30 | fixed |
| 13-16 | `[M]` labels and units; settings' variable names; which narrators set 0 retries | fixed (`MAX_RETRIES` then read) |
| 17 | Section 8: placeholder, "yesterday" meant the last 24 h, `/health` writes a line | fixed |
| 18 | The calendar check, `llm_log/`'s coverage, the list's lock, a heading clash, B-109's trigger | fixed; KT corrected |

The fixes were **not** sent back to Opus.

## Not verified

uvicorn replacing a worker in production (from its code); how long Railway waits on a stop;
whether NSE's holiday API will list 2027, or answer production, on 31 Dec; chat's attempt count
(the reviewer's reading, its two constants checked). No test was written: nothing runs.

## Tests and guards

`.stockai/bin/python scripts/ci/guarded_suite.py`, 01:31 to 01:53 IST, on the staged tree
(this receipt's results were filled in afterwards): **PASS.** Main step 8,967 passed, 5 skipped,
1 xfailed; browser step 62 passed. Peak anon 1,813 MB (limit 2,400); 855 MB before, 815 MB
just after; no process left behind; box check "nothing new". Earlier, before the watch records'
commit: their focused tests, 570 passed. The reviewer reported that it wrote only in the scratch
folder and edited nothing in the repository.

Guards: broad-except OK (134 grandfathered), deletions OK (44 listed), watches OK (46 open),
architecture map matches the code, KT docs check no errors.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M1-platform.md` (new) | 412 / 0 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/modules/DELETIONS.md` | 4 / 1 |
| `docs/TECHNICAL_DESIGN.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 9 / 0 |
| `HANDOFF.md`, `HANDOFF-archive.md` (the ATLAS-3 entry moved) | 12 / 13, 10 / 0 |
| `STATE.json`, `STATE-tasks-archive.json` | 24 / 3, 7 / 0 |

**Diff digest** (sha256 of `git diff --cached --binary dc8d59b` without this receipt):
`7c4c5293d2884cb410a969e33ddbbb62f5b215ad79f83f3905f0e44b700653bd`

## Production

Not applicable: documents only. The commit deploys with the next window's push (2 Dec 00:10 IST
at the earliest), with the other waiting commits.
