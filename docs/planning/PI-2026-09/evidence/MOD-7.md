# MOD-7 — receipt: the deep dive into M7, company events

Lane: **light** (documents and planning records only: `docs/modules/`, the backlog, the module README's
status row; no code, setting, job or data changed; no buy, sell, size, grade, ledger arithmetic or account
write). **Accepted without a fresh-session review.** Card: [MOD-7](../stories/MOD-7.md). Profit-path step:
none directly (an owner request of 29 Nov 2026); what it found sits on **sell** (the evidence rule's input)
and **measure** (the feed's own record).

## Phase (2 Dec 2026)

Autopilot `1202-1324-p6`, code-server, from about 13:25 IST; **Sonnet 5.5 built, an Opus subagent checked the
claims** (the card). Base **`1b25060`**; `origin/main` was `040f217`, an ancestor of the base, so nothing to
rebase (13 commits unpushed with this one). The box check read "nothing new" at the start. It is outside the
push window, so **push pending (next window 00:10 IST)**.

## What was done

- [docs/modules/M7-events.md](../../../modules/M7-events.md), by the folder's template: all nine sections, each
  fact marked measured, read from code, reproduced or inferred. README's status row links it.
- **BACKLOG B-163, B-164, B-165, B-166** (below). No card: every finding is latent or a choice.
- `docs/modules/DELETIONS.md`: two stale line cites for M7's deletes corrected (the seen-list prune,
  `store.py:138-143`; the ownership trim, `store.py:164-176`). Nothing in M7 was missing from LOG-2's list: the
  feed deletes nothing from the store, and the two things it trims are listed.
- HANDOFF.md's current section and STATE.json (MOD-7 done, `next_task` MOD-8, `next_phase`).

## What it found

| Entry | Finding | Evidence |
|---|---|---|
| **B-163** | A run's 30 news searches go to the first 30 stocks of the plan (held, watched, shelf), the same 30 in both runs; with `max_holdings` 30 the held group filled the budget on 1 Dec 18:30, so no watched or shelf stock gets news since | the 54 runs' own records (`news_run_budget` 30, `news_not_searched` 28 to 32, `by_group`); the store's per-group counts (the 18 shelf-only stocks hold 4 news events in all); code `feed.py:92-122`, `:283-288`, `:349-357` |
| **B-164** | No alarm when the feed degrades or stops: 18 consecutive `partial` runs (16 to 27 Nov, 330 documents refused at the host check) were found through the weekly screen; the scheduler's crash alert needs a job that raises; no watchdog check reads the feed; a WARNING reaches the owner only through the error backlog's daily notice and the brief shows one line on a `partial` run; the evidence rule's gaps never name a missing run; the record counts events stored, not rows read | `runs.jsonl` (status by run, `disclosures_failed`), `job_runs`, code `scheduler.py:696-706`, `:1900-1947`, `job_runs.py:75`, `core/ops/watchdog/checks.py` (16 checks), `exit_shadow.py:438-455` |
| **B-165** | What the 18:30 run is for: by the FIX-031 clock the scheduled exit rule and the 08:50 brief need nothing it stores (the owner's manual advisor run after 15:30, a manual add's case, the API and `explain_trades.py` do read it earlier); it stored 624 of 1,326 events and costs 30 searches and about 14 calls a trading day; it is the backup when the morning run fails. An owner choice | code; reproduced `recent_negative_events` at the close boundary; the runs' per-slot counts |
| **B-166** | An unreadable shareholding quarter is cached as `read: false` and never fetched again, so its FII, DII and fund figures are lost for good; 3 of 145 cached quarters (found by the Opus check, reproduced) | `feed.py:502-525`; the ownership files; `documents_unreadable` |
| PR-012 (existing) | The label that can sell ("high" and "negative" on an NSE filing, by `deepseek/deepseek-v4-flash`) has not been benched; 17 announcements and 1 SAST filing read so in six weeks, 9 events reached 24 exit-shadow rows of 7 stocks, 5 of the 9 `management`. **All 8 SWITCH rows were made in `shadow` mode (the old rule acted); the 9 rows in `evidence` mode (from 20 Nov) say HOLD or ADD: no NSE label has sold a holding yet** | the store; `exit_shadow.jsonl` (probe 13); STATE (PR-012 `todo`) |

Also measured and recorded in the deep dive: 54 runs in 28 days (34 `ok`, 20 `partial`, 0 `failed`), 5.8 to 8.1
minutes each; the store is 77 files, 1,326 events, 0.86 MB; 22 of its files belong to stocks no longer tracked
(never removed, by design); TATAMOTORS is skipped for identity in all 54 runs; the classifier's only failures
were the 22 calls of one run on 22 Oct (the provider's authentication error).

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `b8643fd5` (commit `040f217`), 2 Dec after 13:25 IST: thirteen
probes (the 13th, after the Opus check, counted the rule mode of the 24 exit-shadow rows that named an event)
and the eight section 8 commands, plus counts from Railway's saved logs of 30 Oct to 30 Nov and the
console archive. Scripts and outputs: `analysis_data/mod7-reads-1202/` (`m7_probe1.py` to `m7_probe13.py`,
`m7_checks.sh`, `m7_logs_local.py`, `out/`).

- They printed counts, sizes, dates, hours, status words and setting or variable **names**. **No ticker, price,
  money figure, user id or event text was printed.** One probe printed a boolean (the single identity-skipped
  symbol is TATAMOTORS, a name already in the code's override list). The Railway variable list was filtered to
  names (`EVENTS`, `RL_EVENT`, `SERPER`) before printing.
- Each read files or opened SQLite `mode=ro`, imported no product module (B-41) and ran under `python -B` with
  logging off. Nothing was written, deleted, sent or spent: no NSE call, no search, no model call.
- **Corrected on the way:** the first reading of the exit-shadow timing (probe 9, "lag 0 days") was wrong in my
  head, not in the data: rows dated D are made by the run of D+1 for session D, and rows before 14 Nov (FIX-031)
  counted an event by its day, so events published after the close counted the same day. An earlier idea of a
  finding, "the feed should run before the 16:30 review", was dropped after reproducing the close boundary: the
  review decides session D at D's close and the 08:15 run already holds everything before it.

## The Opus check (subagent)

It had no production access and edited nothing under the project; its brief carried the box's
100-thread limit (it ran four small scratch scripts under the session's scratchpad and created no thread
stress). It read the code and the saved outputs, recomputed the figures it could and reproduced three
paths. Verdict: **accept after fixes** (1 to 9), and rethink B-164's trigger. Each finding was checked
against the code or a saved output before acting (the cites by `sed`, the shadow rows' mode by a new probe).

| # | Finding | Done |
|---|---|---|
| 1 | "Nothing alerts / told the owner" goes too far: the error backlog's daily notice reaches the owner for a WARNING (`checks.py:723`, `error_backlog_triaged`), the brief adds a line on a `partial` run (`brief.py:986-987`), and the crash alert fires for a failure outside `run_event_feed` | confirmed in the code; Read this first 4, section 7 (three rows), B-164 and 9.2 reworded: what is lost is a degradation that logs nothing |
| 2 | "31 to 32 stocks a run" is true of only the 8 runs from 23 Nov; the first 9 runs refused 54 documents (about 5 stocks a run) | confirmed from probe 2 (7 + 36 + 36 + 34 + 34 + 32 + 32 + 32 + 33 = 276, so 54 in the first nine); four places and check 5 (now "any refused document") fixed |
| 3 | An unreadable document is only counted (`documents_unreadable`): not named, the run stays `ok`; an unreadable shareholding quarter is cached as `read: false` and never fetched again | confirmed (`feed.py:460-463`, `:502-525`; the 30 Nov 08:15 run had 2 and was `ok`, `m7_checks.txt`); the section 7 row split in two; **new BACKLOG B-166** |
| 4 | "641 kept" ignores the 10 redirect results | now "at most 631 kept" |
| 5 | The evidence rule has been live since PR-015 (14 Nov), not PR-009; the 8 SWITCH rows mix eras, and whether any was in `evidence` mode was not read | **read it (probe 13, read-only)**: of the 24 rows naming an event, 15 are `shadow` mode (8 SWITCH, 6 HOLD, 1 ADD) and 9 are `evidence` mode (8 HOLD, 1 ADD); the rows record `evidence` from 20 Nov. **No NSE label has sold a holding yet.** Read this first 2, 9.4 and the receipt say so |
| 6 | "The 18:30 run adds nothing the exit rule needs" holds for the schedule only: the owner's manual `run-advisor` after 15:30 reviews session T itself, a manual add's case uses `as_of` now, `explain_trades.py` reads the store; the evening run is also a second chance for one stock's failed source | confirmed (`portfolio_api.py:578-616`, `:212-236`, `cases.py:1057-1060`); 1.2, section 5, 9.3, B-165 qualified, the manual paths named |
| 7 | "The day can spend more than 60" is wrong: each run takes `min(60 - counted, 30)` and only two jobs run | fixed (the day stays within 60) |
| 8 | TATAMOTORS: the override is checked against the NSE code (`TMPV`), so "its filings would be skipped even if resolved" is wrong; the stock is not held, so "the advisor holds it" read as a holding fact | both sentences made conditional or dropped |
| 9 | The section 1.2 example used a holiday (10 Nov) | now Wed 11 Nov |
| 10 | B-164's trigger could not be seen without the alarm it asks for | now a run read by hand (section 8 checks 1 and 5), the owner's word, or a second user; the card suggestion is left to the owner |
| 11 | Smaller: 28 (not 29) other stocks get no news; "the same 30 in both runs" when holdings change; "same articles by id" was not measured; "22 feed rows" is the `[events]` prefix; the header's diff list; three cites (`scheduler.py:378`, `exit_shadow.py:144`, `sources.py:143-145, :180-182`); the ingestor's qualifying list; the insider import list; the tree lists M6 as a reader; section 8's healthy ranges; `config.yaml:735-736`'s stale comment; the evidence gap only when `EventStore.load` raises | all fixed; the diff claim re-run (`git diff --stat 040f217 1b25060` over M7 and its readers is empty) |
| 12 | Four failure modes missing: the ownership archive cannot be appended, `state.json` cannot be written, the dossier ingestion raises, Serper answers a non-400 error | four rows added (the first reproduced by the Opus check) |
| (e) | B-163 and B-165 are rightly BACKLOG; B-164 is defensible but has already happened once on event kinds that can sell | **Decision:** kept in BACKLOG (no decision is shown to change; a gap leans toward not selling). The detection half as a light card waits for the owner's word, written in B-164, the doc and the summary |

The fixes were **not** sent back to Opus. Not verified here: the Opus-reproduced archive-failure case
(B-166's twin) was read from its report and the code, not re-run; the "every brief of 16 to 27 Nov showed
the partial line" is inferred from the code, not read from sent briefs [I].

## Tests and guards

No test was written: nothing here runs; the findings are BACKLOG entries.

`.stockai/bin/python scripts/ci/guarded_suite.py`, 14:01 to 14:22 IST, on the staged tree (this receipt's
results were filled in afterwards): **PASS.** Main step 9,155 passed, 5 skipped, 1 xfailed (447 s);
browser step 62 passed (809 s). Peak anon 1,484 MB in the main step and 1,982 MB in the browser step
(limit 2,400); 989 MB at the start and 1,004 MB just after; no process left behind. Box check "nothing
new" at the start, before the suite and after it.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (54
open, each with its STATE row), KT docs OK (no broken link), the architecture map matches the code. Code
changed: none (`git diff --cached --stat` lists documents and planning records only).

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M7-events.md` | 425 / 0 |
| `docs/modules/DELETIONS.md` | 2 / 2 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 4 / 0 |
| `docs/planning/PI-2026-09/HANDOFF.md` | 12 / 14 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 10 / 11 |
| `docs/planning/PI-2026-09/evidence/MOD-7.md` | this receipt |

**Base revision** `1b25060`. **Diff digest** (sha256 of `git diff --cached --binary 1b25060`
without this receipt): `48342087cfd01cdcfcb87fd84da70291387a2e17a1b532d394731aac71ab15b5`.

Scratch outside the repository (git-ignored): `analysis_data/mod7-reads-1202/` (13 probes, the eight
checks, their outputs). **Nothing pushed**: push pending (next window 00:10 IST, 3 Dec).

## Production

Not applicable: documents only. The commit deploys with the next window's push (3 Dec 00:10 IST at the earliest),
with the other waiting commits.
