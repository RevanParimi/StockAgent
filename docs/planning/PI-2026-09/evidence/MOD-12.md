# MOD-12 — receipt: the deep dive into M12, Operations

Lane: **light** (documents and planning records only: `docs/modules/`, the backlog, the module README's
status row; no code, test, setting, job or data changed; no buy, sell, size, grade, ledger arithmetic or
account write). **Accepted without a fresh-session review.** Card:
[MOD-12](../stories/MOD-12.md). Profit-path step: **measure**.

## Phase (3 Dec 2026)

Autopilot `1203-0217-p6`, code-server, from about 02:17 IST; **Sonnet 5.5 built, an Opus subagent (xhigh)
checked the claims** (the card). Base **`bf9d2d5`**, equal to `origin/main` at the start and before the
commit. The box check read "nothing new" at the start, before the Opus check's fixes were recorded, before
the suite and before the commit.

At the start, on `bf9d2d5` (MOD-11's commit, pushed by the runner at 02:17): deployed (Railway `fc518d3f`
SUCCESS), `/health` 200 at 02:21 and 04:49 IST, GitHub CI **green** (run 46967168064, read 04:46). The
week's Sunday watch report (29 Nov) was already recorded.

## What was done

- [docs/modules/M12-operations.md](../../../modules/M12-operations.md), by the folder's template: all nine
  sections plus a "Read this first" block, a tree of how a problem reaches the owner, the watchdog's ladder,
  the error backlog's states, the ops alerts, the backup, and the logging map (M12.5: `configure_logging`,
  every `telemetry.db` table, every `data/logs` file, LOG-1 and LOG-2). Each fact marked measured, read from
  code, reproduced or inferred. README's status row links it.
- Every delete and log loss checked against [DELETIONS.md](../../../modules/DELETIONS.md). Added there: a
  thread's own crash trace is never stored; `app_logs` cuts a message at 4,000 characters and drops the
  store's own warnings; the backup's status and an archive's drill mark are written over.
- BACKLOG B-194 to B-199; B-94, B-95 (now reproduced), B-172 and B-175 extended.

## Findings

| Entry | What | Reaches money? |
|---|---|---|
| B-194 | The operations backlog raises a problem for two days only: 62 standing and not raised, 22 on 3 or more of the last 7 days; none of 432 ever triaged | no |
| B-95 (updated) | A crashed web request misses the warning store; a crashed thread misses the console archive too. Reproduced; none seen | no |
| B-195 | A watchdog notice that is not delivered is not sent again; the retry guard never runs | no |
| B-196 | A second model-failure streak the same day is dropped by the dedupe | no |
| B-197 | The OpenRouter low-balance warning cannot fire: the key has no limit (the owner's step, SA-035 D3) | no |
| B-198 | The volume grows about 20 MB a day over a short window, several times LOG-2's estimate (inferred) | no |
| B-199 | The daily cost rollup misses calls from 23:15 to 05:29 IST; nothing reads it | no |
| B-94, B-172, B-175 (updated) | Python warnings are 78% of a day's console archive; the 29 Nov heartbeat email failed; a deleted account's id would stay in `app_logs`, the archive and the cost rollup | no |

No finding is medium or higher on the decision path, so none became a card.

## Reproductions (build box, delivery stubbed, nothing sent)

In the session's scratch folder (`repro_uvicorn_error.py`, `repro.py`; copies in `analysis_data/mod12-reads-1203/`),
each from an empty temporary folder: uvicorn's logging set-up with the product's `configure_logging` (an
`uvicorn.error` record reaches the console archive, not `app_logs`); one raising thread (neither); the real
`run_watchdog` with a refused send (state advanced, next day silent); the real backlog on one warning a day
(raised on days 1 and 2 only); the real `record_llm_result` twice in a day (second alert dropped).

## Production reads (at the owner's standing word, CLAUDE.md section 9)

Thirteen read-only scripts through `railway ssh` (`m12_probe1.py` to `m12_probe13.py`), 02:21 to 02:27 and
about 04:30 to 04:55 IST: files read, SQLite opened `mode=ro`, no product module imported (one read imported
the uvicorn library), logging off. Output is counts, sizes, dates, status words, logger and setting names,
two provider credit figures and the opening words of normalised backlog templates. No address, account id,
symbol or secret was printed. `GET /ops/errors` was **not** called (it writes). Nothing was written,
deleted, sent or spent. Also read: counts over the Railway logs saved on the build box on 30 Nov.

## The Opus check

One subagent, model Opus at xhigh, no production access and no network, the 100-thread rule in its brief.
Verdict: **accept after fixes**; it reran the reproductions with the same results and found nothing private.

| # | Finding | Done |
|---|---|---|
| 1 | The backlog figures are as stored after 2 Dec's morning run (304 rows not yet folded) and judged by a copy of the rules | said in the mark table, "Read this first", the table and B-194 |
| 2 | B-194's promotion trigger was already met by standing warnings the doc itself lists | narrowed to a standing fault found to have cost a decision, a grade or a record (or SA-034, or the owner) |
| 3 | "If missed: runs up to 6 h late" holds only while the app is up; the job list is in memory | said in sections 3, 5 and 7 |
| 4 | Only `llm_calls`' user id is cleared on deletion; `cost_by_user_day` keeps one | fixed; added to B-175 |
| 5 | The console is stderr, not stdout | fixed |
| 6 | The list of jobs that catch their error was not complete | fixed |
| 7 | "Never closed, reads the same" overstated | fixed |
| 8 | Two counter files are rewritten, not append-only | fixed |
| 9 | Three losses or overwrites not in DELETIONS.md | added |
| 10 | The backup tree's steps were in the wrong order | fixed |
| 11 to 13 | An unmounted volume does store, on a disk that is lost; settings not read marked so; times, wording, full stops, the monthly ladder step | fixed |
| 14 | The cost rollup misses the night's calls | B-199 |
| 15 | The standing daily-review error is the no-forecast skip, already alerted | said |
| B-196 | Its trigger could be checked against history: one run of 10 failures on 11 Jul, one on 22 Oct, never two in a day (`m12_probe13.py`) | recorded in B-196; not met |

## Tests and guards

No test was written (nothing here runs). The guarded suite and the guards:

`.stockai/bin/python scripts/ci/guarded_suite.py`, once, 04:51 to 05:13 IST on the staged tree: **PASS.** Main
step 9,155 passed, 5 skipped, 1 xfailed (439 s); browser step 62 passed (875 s). Peak anon 1,230 MB in the
main step and 1,784 MB in the browser step (limit 2,400); no process left behind; anon 822 MiB at the start and
770 MiB just after. Box check "nothing new" before and after.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (54 open,
each with its STATE row), KT docs OK (no errors), the architecture map matches the code. No code changed. After
the suite only this receipt changed; the guards ran again before the commit.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/DELETIONS.md` | 7 / 0 |
| `docs/modules/M12-operations.md` | 452 / 0 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 10 / 4 |
| `docs/planning/PI-2026-09/HANDOFF-archive.md` | 60 / 0 |
| `docs/planning/PI-2026-09/HANDOFF.md` | 37 / 54 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 10 / 11 |
| `docs/planning/PI-2026-09/evidence/MOD-12.md` | this receipt |

**Base revision** `bf9d2d5`. **Diff digest** (sha256 of `git diff --cached --binary bf9d2d5` without this
receipt): `4f507ada99e2b481280fbf2dbc550e170869f9993391bcb7008d75aa3e07c0f9`.

Scratch outside the repository (git-ignored): `analysis_data/mod12-reads-1203/` (the production reads, the
reproductions and their outputs).
**Nothing pushed by this phase**: push pending (the runner pushes in a window after its own full suite).

## Production

Not applicable: documents and planning records. The commit deploys with the next push.
