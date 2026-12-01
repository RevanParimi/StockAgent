# MOD-3 — receipt: the deep dive into M3, the research engine

Lane: **light** (documents and planning records only: `docs/modules/`, two new cards, the
backlog, two corrected KT lines; no code, setting, job or data changed; no buy, sell, size,
grade, ledger arithmetic or account access). **Accepted without a fresh-session review.**
Card: [MOD-3](../stories/MOD-3.md). Profit-path step: none directly (an owner request of 29
Nov 2026); what it found sits on **invest**.

## Phase (1 Dec 2026)

Autopilot `1201-0717-p4`, code-server, from about 07:17 IST; **Sonnet 5.5 built, an Opus
subagent checked the claims** (the card). Base **`032f510`**. `origin/main` was `a1fab4c`,
whose CI HANDOFF already recorded green. The box check read "nothing new" at the start and at
09:06. The week's Sunday watch report was already recorded. The four watches HANDOFF names
as ready after 06:30 were not read: they are not this phase's.

The Opus subagent stopped on the account's 5-hour usage limit (reset 08:50 IST) and was
resumed at 09:06 with its work kept.

## What was done

- [docs/modules/M3-research.md](../../../modules/M3-research.md), by the folder's template:
  all nine sections, each fact marked measured, read from code, reproduced or inferred.
  README's status row links it.
- **Two cards** (medium, on the buy path): [FIX-042](../stories/FIX-042.md) and
  [FIX-043](../stories/FIX-043.md).
- **BACKLOG B-123 to B-130.** Two things it met were already listed: B-27 (the failure text's
  "3 attempts") and B-42 (a top-up reads no verdict).
- `docs/modules/DELETIONS.md`: what M3 never writes (the analyst's input and the raw
  answers). Its one delete, score history's prune, was already listed.
- `docs/TECHNICAL_DESIGN.md`: two sentences said every buy needs the model's verdict; a
  top-up reads neither verdict (its section 6 already said so).
- **The queue:** both cards after FIX-041, which keeps the owner's 29 Nov order.

## Local reproductions (build box, Python 3.13)

Real classes; every model call, network call and writer stubbed. Scripts:
`analysis_data/mod3-reads-1201/repro/` (git-ignored). `git status` was the same before and
after the first.

- A dimension block with no `score`, or `{}`: 0.5 with no error; eight empty blocks are not
  "scored nothing". `"NaN"`, 7 and `true`: 1.0. A sub-score `"N/A"`: the dimension errored.
- Aggregator answers cut off, empty, or without `verdict`: a report with the band's verdict
  (BUY for all-0.70 scores) and `model_verdict` NEUTRAL; the first two have `final_score` 0.5.
- A banking run's prompts carry the automobile system prompt and the nine automobile keys.
- `analyse_async` runs the aggregator on the loop's own thread (a 20 ms heartbeat stopped
  0.81 s for a 0.8 s stub).
- A `wait_for` that expires during the analyst leaves its thread to finish and never starts
  the aggregator; one that expires during the aggregator returns the report.

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `e394416a` (commit `a1fab4c`), about 07:20 to
07:35 IST, then section 8's five commands as written. Ten scripts and their output:
`analysis_data/mod3-reads-1201/` (`m3_probe1.py` to `m3_probe10.py`, `out/`).

- They printed counts, shares, token and time figures, file sizes, dates, sector and
  dimension names, verdict words, dimension scores of anonymous cases and non-secret setting
  values. **No ticker, no text from a record and no typed input was printed.** Probe 3 printed,
  for five unnamed stocks, their sector filings and verdicts.
- Each switched logging off first and imported no product module (B-41). SQLite was opened
  `mode=ro`. Nothing was written, deleted, sent to anyone or spent.
- **Corrected while reading:** probe 2's managed-list parse was wrong (1 entry for 48);
  probe 3 read it properly, and nothing uses probe 2's figure. A first reading that 28 BUY
  bands rested on "no data" dimensions was narrowed before writing: four of the five prompts
  use the phrase for a sub-score too (probes 6 to 8).
- **One slip:** one `GET /health` went to a web address I had guessed instead of one on
  record. It answered 404. The request carried no data, and nothing needed it.

## The Opus check (subagent): accept after fixes

It had no production access and edited nothing under the project. Its brief carried the box's
100-thread limit. It tried to disprove FIX-042 and FIX-043 and could not; every measured
figure it compared matched the saved output. Each finding was checked against the code or
the saved output before acting.

| # | Finding | Done |
|---|---|---|
| 1 | **Wrong:** not every buy needs `model_verdict`; a top-up reads neither verdict | fixed in the deep dive, FIX-042, B-123 and two KT sentences (B-42 already holds the fact) |
| 2 | `final_score` also reaches holdings: forecast confidence, then TRIM and the order of top-ups | added to the deep dive and FIX-042 (from code; not measured) |
| 3 | FIX-043 left out that its 5 cases predate the kept model verdict, and that the change cuts both ways | added to the card and the deep dive |
| 4 | The exact phrase undercounts (814 more in other words) | added to both; the card's steps say which wording counts |
| 5 | "The unused repeat is part of every answer" cannot have been measured | marked inferred |
| 6 | The aggregator's cap has been reached before | history added; B-123's trigger is now a new one |
| 7 | `/analyse` accepts a sector override | added (1.3, B-128) |
| 8 | A bad sub-score errors the dimension; `true` reads 1.0 | reproduced; added (1.4, B-124, FIX-043) |
| 9 | B-130's "no gate check" and "empty answer" were too strong | reworded |
| 10 | Two line citations, 408/409 retries, a settings row; B-25 | fixed |
| 11 | Missing callers and failure paths (hand-run command, chat quota and error text, deep dive, re-forecast, the unguarded analysis log) | added (1.3, 5, 7, B-126) |
| 12 | A second write-over and a second reader of the verdict shadow | added |
| 13 | Python versions, the discovery job's two lanes, check 5's wider catch, MB units | fixed |

The fixes were **not** sent back to Opus.

## Not verified

How far the aggregator's framing moves a score or verdict; whether a "no data" flag is true
(the input is not stored); how often confidence from `final_score` has decided a trim or a
top-up; whether any of the five generic BUY reports was bought; a run on Python 3.11 (its
`wait_for` was read, not run); why the longest aggregator call since July took 30 minutes;
whether the 4 Nov answer was empty or only lacked the asked keys. No test was written:
nothing runs.

## Tests and guards

`.stockai/bin/python scripts/ci/guarded_suite.py`, 09:22 to 09:45 IST, on the staged tree
`0735194d` (this receipt's results were filled in afterwards): **PASS.** Main step 8,994
passed, 5 skipped, 1 xfailed; browser step 62 passed. Peak anon 1,897 MB (limit 2,400);
957 MB at the start, 894 MB just after; no process left behind; box check "nothing new"
before and after.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed),
watches OK (47 open), architecture map matches the code, KT docs check no errors, nothing
left for `archive_done_tasks.py`.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M3-research.md` (new) | 438 / 0 |
| `docs/planning/PI-2026-09/stories/FIX-042.md`, `FIX-043.md` (new) | 72, 80 / 0 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 8 / 0 |
| `docs/modules/DELETIONS.md` | 5 / 0 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/TECHNICAL_DESIGN.md` | 5 / 4 |
| `HANDOFF.md`, `HANDOFF-archive.md` (the MOD-2 bullet moved) | 10 / 9, 7 / 0 |
| `STATE.json`, `STATE-tasks-archive.json` | 26 / 3, 7 / 0 |

**Diff digest** (sha256 of `git diff --cached --binary 032f510` without this receipt):
`c263f9c4b0a4eeaed712702f97ebae509da76c9ed215245e6660ab362d5df7a2`

## Production

Not applicable: documents only. The commit deploys with the next window's push (2 Dec 00:10
IST at the earliest), with the other waiting commits.
