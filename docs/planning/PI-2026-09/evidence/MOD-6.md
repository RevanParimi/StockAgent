# MOD-6 — receipt: the deep dive into M6, discovery

Lane: **light** (documents and planning records only: `docs/modules/`, the backlog, one new card,
the module README's status row; no code, setting, job or data changed; no buy, sell, size, grade,
ledger arithmetic or account write). **Accepted without a fresh-session review.** Card:
[MOD-6](../stories/MOD-6.md). Profit-path step: none directly (an owner request of 29 Nov 2026);
what it found sits on **find** (the weekly funnel) and **measure** (the job's own record).

## Phase (2 Dec 2026)

Autopilot `1202-0850-p3`, code-server, from 08:50 IST; **Sonnet 5.5 built, an Opus subagent
checked the claims** (the card). Base **`e83c523`**; `origin/main` was `040f217`, an ancestor of
the base, so nothing to rebase (9 commits unpushed). The box check read "nothing new" at the start,
before the suite and after it. It is outside the push window (about 09:50 IST), so **push pending
(next window 00:10)**. MOD-6 was taken first because the phase started before 09:30; PR-037's
catch-up run (a weekday 09:30 to 14:00 IST) goes to the first session inside its window.

## What was done

- [docs/modules/M6-discovery.md](../../../modules/M6-discovery.md), by the folder's template: all
  nine sections, each fact marked measured, read from code, reproduced or inferred. README's status
  row links it.
- **BACKLOG B-157 to B-161**, five entries (below), and **one card, FIX-047** (a defect that fires
  on 5 Dec, found by the Opus check). The card is in STATE as `todo`, next after PR-037's catch-up.
- `docs/modules/DELETIONS.md`: the "Working memory" row now names the memo's other-company forget
  (`shelf.py:979-991`) and the corrected line cite of the memo prune (`:960-977`). Every other M6
  delete, trim, rename and write-over found is already listed.
- HANDOFF.md's current section (MOD-6 done, FIX-047, next) and STATE.json (MOD-6 done, FIX-047
  `todo`, `next_task` FIX-047, `next_phase`).

## What it found

| Entry | Finding | Evidence |
|---|---|---|
| **FIX-047** (card) | The scheduler's record of the weekly job takes `int()` of `shelf.added` and `paper.reviewed`, both lists (`scheduler.py:819-820`): any run that adds an idea or reviews a paper idea raises `TypeError`, the row says `failed`, and a false "job crashed" alert is sent. Not yet seen in production: the first scheduled run after `job_runs` began is Sat 5 Dec | reproduced twice (the reviewer's script, then mine: `analysis_data/mod6-reads-1202/m6_jobtest_fix047.py`, funnel stubbed, real job method); the existing test passes results without `shelf` or `paper` |
| **B-157** | The shelf is held in memory: the paper stage (26 to 52 minutes) saves what it loaded at its start, over a drop or promote made meanwhile; a restart before the dives end loses the week's dives; no lock against a manual run | reproduced with the real classes in a temporary folder (`m6_race.py`); code |
| **B-158** | Nothing reads the paper lane's results; "failed" mostly means a new idea's first review; 47 of 86 paper folders belong to dropped ideas and nothing removes one | grep over `core/`, `services/`, `src/`, `scripts/`; production counts; saved logs |
| **B-159** | The screen cuts to 60 before the memo filter: 8, 12, 15, 22, 32 of the 42 to 62 candidates already dived; 15 of 45 calls unused on 28 Nov | the five runs' own result lines (Railway's saved logs) |
| **B-160** | The insider signal was dark in the 20 and 27 Nov screens with the job reading `ok` and no watchdog check; about a third of the shortlist has no readable pledge row and passes as unknown | the screens' `dark_signals` and `degraded_checks`, the result lines; the pledge half may be medium (reviewer): its trigger asks for a read |
| **B-161** | A weekday manual run's paper stage reviews today before the close (the PR-037 catch-up is one) | code; the catch-up's result line will show it |

Also measured and recorded in the deep dive: all five Saturdays completed with no entry in `errors`;
the weekly run takes 49 to 101 minutes; the shelf holds 90 ideas (39 active, 51 dropped); the
surveillance cache is shared with the autopilot's buy-time check; no discovery run is in the console
archive yet (it starts 30 Nov) and `job_runs` holds none for it (starts 29 Nov).

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `b8643fd5` (commit `040f217`), about 09:00 to 09:40 IST:
five probes and the eight section 8 commands, plus counts from Railway's saved logs of 30 Oct to 30 Nov
and the console archive already on the box. Scripts and output: `analysis_data/mod6-reads-1202/`
(`m6_probe1.py` to `m6_probe5.py`, `m6_checks.sh`, `m6_race.py`, `m6_jobtest_fix047.py`, `out/`).

- They printed counts, sizes, dates, status words and non-secret setting values. **No ticker, price,
  money figure, user id or record text was printed.** Command 5 first printed two containers (names
  inside); it was fixed to print `len()` and run again, and a grep of the saved output for three
  tickers found none.
- Each read files or opened SQLite `mode=ro`, imported no product module (B-41) and ran under
  `python -B` with logging off. Nothing was written, deleted, sent or spent.
- **Corrected by later reads:** the first local log regex missed lines with an "IST" token and a
  `[pid N]`; command 7's trailing text claimed "nothing above means no warning" and is reworded; command
  1 printed `dark_checks` in full, which can name symbols (`insider.py:304-305`), now only the part
  before the colon (tested on the five saved result lines).

## The Opus check (subagent): accept after fixes

It had no production access and edited nothing under the project; its brief carried the box's
100-thread limit (it created none). It read the code and the saved outputs, recomputed the figures it
could and re-ran the reproduction. Each finding was checked against the code or a saved output before
acting (the seven that decide something were re-run here).

| # | Finding | Done |
|---|---|---|
| 1 | **The weekly job's record crashes on a normal run** (`int()` of a list) | confirmed by running it; **card FIX-047**; deep dive sections 1.1, 7, 8 and the header rewritten |
| 2 | A missing `config.yaml` "shrinks the run, not stops it" is wrong: `discovery.enabled` falls back to false and neither job is scheduled | confirmed (`base.py:944`, `scheduler.py:391`, `:410`); section 6 intro and the section 7 row rewritten |
| 3 | A failed listing refresh does not stop the dives (the cached file is used); only a missing file does, and then the job reads `failed` | confirmed (`bhavcopy.py:220-229`, `__init__.py:131-134`); two rows |
| 4 | The paper stage lasts 26 to 52 minutes, not 10 to 52 (timed from the first `paper_lane` line, which comes after the reviews on three Saturdays) | recomputed from the shelf-alert line to the result line: 31.9, 51.9, 26.1, 50.5, 41.6; text and B-157's trigger window (from about 12:50) fixed |
| 5 | The pledge-unknown counts are of 80 until 13 Nov: 29 to 35 of 80, then 38 and 43 of 120 | confirmed from probe 3; B-160 and the found table |
| 6 | "33 held" counts `origin` held in the managed list, not holdings (30, M5) | worded so; B-159 says 30 holdings |
| 7 | 28 Nov made 29 new dives and 1 re-dive; "32 of 60" is of 62 candidates with the IPO slots | fixed in the text and B-159 |
| 8 | Section 5's first weekday difference was not one (a Saturday's `screen_date` is also the newest session) | replaced with the real difference (a Monday run rewrites the Friday's screen file; C2 keeps the old one) |
| 9 | The next planned run is the weekday catch-up, not 5 Dec | header rewritten |
| 10 to 12 | "Every stage is in a `try`" is false (the screen and the listing load are not); memo-write failure and an empty screen leave the job `ok`; a schema-invalid `shelf.json` is written over, not moved aside | confirmed in the code; three rows added, one rewritten |
| 13, 14 | Readers missed (`peers.py:145`, `watches.py:346`, `candidates.py:378`); two caches do not keep the old file on failure | added; the caches intro rewritten |
| 15 to 20 | Paper reviews skip the re-run when the forecast is close; a wrong cross-reference; two marks and a phrase; `dives.jsonl` has no row for a failed or other-company call; command 1 could print symbols; "leaves no record" | all fixed |
| 21 | The [L] reproduction is fair (real `run_paper_reviews`, `drop` and `save`; only the envelope, the review and the trading-day lookup stubbed) | B-157 now says a promote is undone the same way |
| 22 | B-157, B-158, B-161 are correctly low or latent; B-159 is acceptable but already happening; B-160's pledge half may be medium | B-159 says so; B-160's trigger became "any active idea or holding found pledge-unknown with a pledge over 25%", then a card |

The fixes were **not** sent back to Opus. Not checked by it, and not verified here: whether any
pledge-unknown stock reached the shelf or a holding (the screens' per-stock rows are in production
only and hold no pledge for those stocks); whether yfinance serves a part-day bar before the close
(B-161, needs the network); command 1 on the console archive's own line format (no Saturday run is in
it yet; the same parser ran on the five saved result lines); that a failed bare-judge row is ignored
by grading (`idea_lanes` not read); that the console archive carries INFO from `core.discovery.*`
(its docstring only).

## Tests and guards

No test was written: nothing here runs, and FIX-047 is a card.

`.stockai/bin/python scripts/ci/guarded_suite.py`, 09:23 to 09:44 IST, on the staged tree `3de03dcf`
(this receipt's results were filled in afterwards): **PASS.** Main step 9,149 passed, 5 skipped, 1
xfailed (397 s); browser step 62 passed (842 s). Peak anon 1,407 MB in the main step and 1,982 MB in
the browser step (limit 2,400); 956 MB at the start of the last step, 960 MB just after; no process
left behind. Box check "nothing new" at the start, before the suite and after it.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK
(53 open), architecture map matches the code, KT docs check no errors, `archive_done_tasks.py` ran
(MOD-6's entry archived). HANDOFF's current section is 8,160 bytes (limit 8 KB); `next_phase` 489
characters (limit 600).

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M6-discovery.md` | 353 / 0 |
| `docs/modules/DELETIONS.md` | 1 / 1 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 5 / 0 |
| `docs/planning/PI-2026-09/HANDOFF.md` | 31 / 33 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 31 / 10 |
| `docs/planning/PI-2026-09/stories/FIX-047.md` | 68 / 0 |

**Base revision** `e83c523`. **Diff digest** (sha256 of `git diff --cached --binary e83c523`
without this receipt): `8ebdf01bc31a99d57eeb6898d67ee74b46879ed7d78b0975e540f9df8e80e221`.

## Production

Not applicable: documents only. The commit deploys with the next window's push (3 Dec 00:10 IST at
the earliest), with the other waiting commits. FIX-047 is not fixed by it: Saturday 5 Dec 12:30 is
recorded `failed` with a false alert unless FIX-047 lands and is pushed in a window on 3, 4 or 5 Dec.
