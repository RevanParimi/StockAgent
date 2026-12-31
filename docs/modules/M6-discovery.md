# M6 Discovery: deep dive

Card [MOD-6](../planning/PI-2026-09/stories/MOD-6.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on the morning of 2 Dec 2026, 09:00 to 09:40 IST: production (commit `040f217`, live since 04:12 IST, Railway deploy `b8643fd5`), Railway's saved logs of 30 Oct to 30 Nov (git-ignored, on the build box) and the console archive on the volume (30 Nov onward). Counts, dates, status words and setting values only: no ticker, price, money figure, user id or thesis text was printed |
| **[C]** | Read from the code at `e83c523`. Production runs `040f217`; in M6's files the two differ only by SHADOW-1 (`shadow_shelves.py`, its lines in `__init__.py` and `results.py`, and the setting `discovery.shadow_shelves`), so every [M] below is the state **without** the shadow shelves |
| **[L]** | Reproduced on the build box with the real classes in a temporary folder; no model or network call |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

**The last Saturday run measured is 28 Nov.** PR-037's catch-up (`POST /discovery/run`) ran after these
figures were read, on Wed 2 Dec, 09:47 to 11:40 IST: the first run in the console archive (it starts 30
Nov) and the first on FIX-036's insider reads (all 591 filings read, `complete` true); 24 dives, 9
added, the shelf 39 to 45; no `job_runs` row. Every figure below is the state before it
([receipt](../planning/PI-2026-09/evidence/PR-037-implementation.md), "Rollout, Wed 2 Dec"). The
next scheduled run is Saturday 5 Dec, 12:30 IST: the first in `job_runs` (starts 29 Nov) and, if
SHADOW-1 is deployed by then, the first shadow-shelf row. **As production stands (`040f217`) it would be
recorded `failed` and raise a false "crashed" alert (FIX-047, section 1.1).** FIX-047 fixed it on `main` on 2 Dec; it is live once the push in a window on 3, 4 or 5 Dec has deployed. Section 8 says what each should show.

## Read this first

M6 is the weekly hunt for ideas: it screens every NSE company on six signals, has the model analyse
the best new ones, and keeps those rated BUY on **the shelf**. It buys nothing: the autopilot (M5) buys
from the shelf's fresh ideas at each 16:30 review. Four things hold the rest together.

1. **One job, one process, 49 to 101 minutes, and it writes its results at the end.** The Saturday
   12:30 run does all of section 1.1 in order (`__init__.py:82-359`). It took 68, 80, 49, 101 and 83
   minutes on the five Saturdays 31 Oct to 28 Nov **[M]**. The dive record, the dive memo and the
   shelf are written only after the last dive (`__init__.py:243`, `:255`, `:279-283`), and the
   paper stage that follows holds the shelf it loaded at its start for 26 to 52 minutes, then saves the
   whole of it (`paper_lane.py:67-68`, `:98`). A restart before the dives end loses the week's dives
   (the analyses stay in the score history and `run_summaries`; the dive record, the memo and the shelf
   rows do not) **[C]**; a drop or promote made during
   the paper stage is written over **[L]**. Both are B-157.
2. **The funnel is a list of exclusions, and the cut comes before them.** The screen keeps its top 60
   that pass the guards (`screen.py:115-120`); only then are the stocks dived in the last 30 days, the
   managed and the shelved taken out (`__init__.py:202-214`, `deep_dive.py:185`). On 28 Nov 32 of the 62
   candidates (60 and 2 IPO) were known already, so 29 new dives and 1 re-dive were made against a budget
   of 45, and the shelf took 9 against 25 a week earlier **[M]**. B-159.
3. **The shelf is not the buy list.** The shelf (39 active ideas **[M]**) is what the weekly run keeps. The
   autopilot may buy an idea only while its dive is at most 30 days old and made before the review
   session's close, with a BUY from the band **and** from the model, a decided sector key and no sale
   since (`candidates.py:273-355`, M5). 3 of the 39 are older than 30 days today and wait for Saturday's
   re-dive **[M]**.
4. **The paper lane is the part nothing reads.** Every active idea is analysed once more each Saturday in
   a separate "paper" tree (`paper_lane.py:64-100`); no code reads those results back (grep over `core/`,
   `services/`, `src/` and `scripts/`, section 2), and the week's `paper.failed` count (32 of 45 on 21
   Nov) is mostly ideas whose first review has no forecast row yet **[C, M]**. B-158.

**What this deep dive found, each a BACKLOG entry except the first, a card:**

| Entry | In one line | Reaches money? |
|---|---|---|
| **[FIX-047](../planning/PI-2026-09/stories/FIX-047.md)** | The scheduler's record of the weekly job calls `int()` on two lists (`scheduler.py:819-820`): any run that added an idea or reviewed a paper idea raises `TypeError`, so Saturday 5 Dec is recorded `failed` and a false "crashed" alert goes out, although every stage ran **[L]** | no (a false alarm and a wrong job record) |
| **B-157** | The weekly run keeps the shelf in memory while it works: a drop or promote made during the paper stage is written over **[L]**; a restart before the dives end loses the week's dives and leaves no job record and no dive record **[C]**; a manual run overlapping the Saturday job can write over its shelf **[C]** | latent (which ideas exist) |
| **B-158** | Nothing reads the paper lane's results; "failed" mostly means a new idea's first review; 47 of its 86 stock folders belong to ideas long dropped and are never removed; it costs up to 45 analyses a Saturday outside the budget | no (cost and noise) |
| **B-159** | The screen cuts to 60 before taking out stocks dived in the last 30 days: 8, 12, 15, 22, 32 of the 42 to 62 candidates on the last five Saturdays **[M]**; the budget of 45 bought 30 dives (29 new) on 28 Nov | latent (how many ideas) |
| **B-160** | A signal can go dark and nothing says so: the insider signal was dark in the 20 and 27 Nov screens while the job read `ok` (errors empty) and no watchdog check covers it; 29 to 43 of the shortlist (43 of 120 on 27 Nov) had no readable pledge row in each screen since 23 Oct **[M]**. FIX-070 (Dec 2026) closes the signal half: a dark signal makes the job `partial` and the watchdog names it. FIX-093 (Dec 2026) closes the pledge half: a stock the table leaves out is judged on its shareholding filing or its last read | closed |
| **B-161** | A weekday manual run (the PR-037 catch-up is one) reviewed "today" in the paper stage, before today's close (2 Dec: `paper.review_date` the run day, 20 reviewed); fixed on `main` by FIX-048 on 5 Dec, live once deployed | no (paper) |

Also measured and recorded below: all five Saturdays completed with no entry in the run's `errors`; the
insider signal read all 148, 201 and 293 filings on 31 Oct, 7 and 14 Nov, and left 188 of 458 and 341 of 567 unread
on 21 and 28 Nov; the 28 Nov run's own checks dropped two ideas whose analysis was of another company; and the
surveillance cache this module fills is also read by the autopilot at each buy (section 2).

## 1. In one tree

```
M6 Discovery: find, check, shelve
├── 6.1 Weekly funnel ......... run_discovery_cycle: the order of work, the analyst budget (45 a week)
├── 6.2 Screen and guards ..... EOD data -> six signals -> shortlist 120 -> guards -> 60 candidates
├── 6.3 Deep dive and shelf ... one analysis per new company; BUY by band and model joins the shelf
├── 6.4 Buy candidates ........ what the autopilot may buy on a review day (built at each 16:30, M5)
└── 6.5 Paper lane ............ a weekly paper review of every active idea (nothing reads it)
```

TREES.md and the curated map (`M06-discovery.yaml`) have each flow. What follows is what they do not
show.

### 1.1 One Saturday, in time

```
Sat 12:30 IST   discovery_weekly starts (scheduler.py:408-421)
├── sync EOD (7 days back), NSE's corporate-action list, bulk and block deals (4 weeks;
│   an unread report once more after 5 minutes)                                          __init__.py:91-115
├── insider filings: list the 28-day window (an unread list once more after 5 minutes),
│   read each new document (at most 600)                                                  __init__.py:121
├── NSE instrument listing (the latest bhavcopy, up to 5 trading days back)               __init__.py:131
├── IPO candidates (up to 2 slots)                                                        __init__.py:143
├── shelf upkeep: verify analyses, verify model verdicts, drop non-companies,
│   name sectors, list the re-dives (sold first, then unverified, then older than 30 days)  :175-190
├── screen -> screens/<date>_screen.json                                                  :207
├── deep dives: re-dives first (up to 28), IPO slots, the screen's new companies          :226
│   12:34 to 13:10-13:20 on the last two Saturdays [M]; one analyst call each, the
│   bare judge asks a plain model about each new dive (at most 20 in 7 days)              :249
├── dive record + dive memo written; sector summary; lens coverage                        :243-267
├── shelf: re-dives refreshed or dropped, new dives added, stale ideas rotated out        :279-283
├── shadow shelves (SHADOW-1; not deployed yet)                                           :295
├── alert to every account: "added to the research shelf, tracking only, not a buy"       :306
├── paper reviews: every active idea; a review re-runs the analysis unless its forecast was
│   close enough (B-14); 26 to 52 minutes [M]                                           :320
├── the challenge (PR-024, shadow): each dive the shelf would take argued against by one more call
│   on the evidence it read, at most 20 in 7 days, no new one after 10 minutes; recorded, never used
├── second runs (PR-025, for 14 days): up to 20 of the run's analyses asked again on the same
│   evidence, no new one after 20 minutes; recorded, never used
└── "[discovery] weekly cycle complete: {...}" (one INFO line, 359) and the job's record
Sat 13:18 to 14:11 IST   done, on the five Saturdays 31 Oct to 28 Nov [M]
```

Most stages are in their own `try`: a failure is added to `errors` and the run goes on. **Two are not:**
the screen (`__init__.py:207`; "never raises" is its docstring, not a `try`) and the listing load
(`:135`). If either raises, the cycle stops, the job records `failed`, and there are no dives, shelf
change or paper stage that week. Some failures reach no `errors` at all (section 7). The job's record
says `failed` when it screened candidates and dived none, `partial` when `errors` is not empty or the
paper reviews missed at least 3 and over a tenth of the ideas due, else `ok`. Its `expected` is the
ideas due for the paper review (reviewed or failed; one already reviewed for the session or added
after it is not due), and its note names any shortfall, e.g. "paper review 2026-12-11: 14 of 42 due
reviewed (44 active, 2 not due)"; a large one alerts the owner (`job_partial_output_discovery_paper_reviews`,
or zero output) (FIX-065).

**The record itself breaks (FIX-047).** It then builds its counts with `int()` of `shelf.added` and
`paper.reviewed` (`scheduler.py:819-820`), and both are lists of symbols (`shelf.py:622`,
`paper_lane.py:71`). Any run that added an idea or reviewed a paper idea raises `TypeError`:
`run_recorded` writes a `failed` row (`TypeError`) and re-raises, and `_on_job_error` sends the
"crashed" alert (`scheduler.py:684-692`), though every stage ran and wrote its files. **[L]**: the
reviewer's script and mine, the real job method with the cycle stubbed to return a result of the real
shape (`analysis_data/mod6-reads-1202/m6_jobtest_fix047.py`). It has not happened in production: the
28 Nov run was before the table and 5 Dec's is the first scheduled one. The test of this job
(`test_job_runs_sa036.py:611-625`) passes results with no `shelf` or `paper`, so it never sees it. A
manual run (`POST /discovery/run`) does not go through this method.

### 1.2 The five Saturdays **[M]**

From the run's own result line in Railway's saved logs (counts only):

| Saturday | Candidates (+IPO) | Already dived in 30 days | Dives (re-dives included) | Re-dives made | Added | Displaced | Turned away by sector cap | Paper reviewed / failed |
|---|---|---|---|---|---|---|---|---|
| 31 Oct | 40 (+2) | 8 | 20 | 0 | 7 | 0 | 4 | 10 / 7 |
| 7 Nov | 40 (+2) | 12 | 20 | 0 | 8 | 5 | 7 | 11 / 8 |
| 14 Nov | 40 (+2) | 15 | 20 | 7 | 8 | 6 | 2 | 9 / 11 |
| 21 Nov | 60 (+2) | 22 | 44 | 5 | 25 | 0 | 6 | 13 / 32 |
| 28 Nov | 60 (+2) | 32 | 30 | 1 | 9 | 2 | 4 | 25 / 14 |

The first three runs were under the old settings (shortlist 80, 40 candidates, 20 dives a week);
PR-037's settings (shortlist 120, 60 candidates, 45 calls) went live before 21 Nov. The 28 Nov run
also made its 20 bare-judge calls, asked about 20 of 29 new dives (9 skipped by the weekly cap),
turned away 7 new dives the band rated BUY and the model did not (`not_buy_model`), and gated 1 dive that
abstained.

## 2. Data it keeps

Everything is under `data/` on the volume (`/app/data`), so it survives a redeploy **[M]**: the
folders exist on the volume and every file's time is a Saturday or a weekday job's. `DISCOVERY_DATA_DIR`
is `data/discovery` (`base.py:968`, `config.yaml:681`).

**Records, in `data/discovery/`** (sizes and rows from the 2 Dec read **[M]**):

| File | One row is | Size | Written by | Read by |
|---|---|---|---|---|
| `shelf.json` | one idea (`ShelfIdea`): the dive's verdict, conviction, band, invalidation level, sector key and how it was named, `added`, `dived`, the run of its latest analysis (`source_run_id`, DATA-4), paper fields, `status` active / dropped / promoted. **Never pruned**: 90 ideas, 39 active, 51 dropped | 0.146 MB | `ShelfStore.save` (`shelf.py:578-592`), every mutation; an atomic rewrite; the file's old version goes to `data/archive/discovery/shelf.dropped.jsonl` first (LOG-2 C2, live since 2 Dec) | the autopilot's buy list (`pipeline.py:244`), the weekly review (`weekly.py:77`, `:92`), the brief (`brief.py:688`, `:1047`, `:1395`), the index watch (`index_watch.py:44`), the event feed (`feed.py:111`, `events_api.py:34`), `portfolio_api.py:228`, `ui_data.py:316`, the watchdog (`checks.py:842`, `watches.py:346`), every analysis's peer list (`peers.py:145`), the auditor, `GET /discovery/shelf` |
| `shelf_events.jsonl` | one line a change: `added` (90), `dropped` (51), `redived` (14), `promoted`; `ts`, `symbol`, `detail` (the reason). Append-only | 20 KB, 155 lines | `ShelfStore._event` (`shelf.py:594-603`) | the brief's "discovery adds" (`brief.py:1018`); the dive record's one-time seed |
| `dives.json` | the dive memo: each stock's latest dive for 30 days (date, conviction, verdict, gate): 123 entries from 31 Oct to 28 Nov | 13 KB | `record_dives` (`shelf.py:960-977`) | `recently_dived` (`shelf.py:993`): a stock in it is not dived again |
| `dives.jsonl` | one row per dive that returned a result (reference `dive:<date>\|<symbol>`) and one run row per run; append-only (a call that failed or returned another company's report has no row, though it counts against the budget); 182 dive rows (152 seeded from the old files, 30 recorded at the dive) and 6 run rows | 70 KB | `DiveRecord.append_run` (`dive_record.py:151-185`) | the auditor's idea lanes (`idea_lanes.py`, `report.py:104`), the shadow shelves |
| `dive_reads.jsonl` | what one dive of the half that reads the second search's excerpts read (PR-044, added 23 Dec; not in the 2 Dec read): the company section word for word, each excerpt's link, date and date source, what was left out and why, status, cost, seconds; append-only | none yet | `DiveRecord.append_reads` | nothing in the product: a person checking a call |
| `bare_judgements.jsonl` | one bare-model answer (BUY or SKIP, conviction, one line): 20 rows, all 28 Nov (5 BUY, 15 SKIP) | 8 KB | `bare_judge.judge` (`bare_judge.py:171-229`) | the auditor's `bare` lane |
| `challenges.jsonl` | one challenge of a dive the shelf would take (PR-024, not deployed yet): the objections with their quotes and whether each counts, both convictions, whether the shelf would still take it, the first analysis's text, tokens, seconds; a failed call has `challenged` null and its error's class; append-only | none yet | `challenge.challenge_buys` | the run itself (cap, once a dive), the audit report's grades; nothing that decides |
| `second_runs.jsonl` | one analysis asked twice (PR-025, added 25 Dec; not in the 2 Dec read): the first and second conviction, verdict, model verdict and whether the shelf would take each; a failed repeat has `second` null and its error's class; append-only | none yet | `second_run.measure` | the run itself (cap, the 14 days, the finding); nothing that decides |
| `shadow_shelves.jsonl` | one row a run day: the live shelf's additions and the two shadow shelves. **Absent in production** (SHADOW-1 not deployed) | none | `shadow_shelves.record_run` (`shadow_shelves.py:250-322`) | the monthly scorecard (`results.py:1133`) |
| `screens/<screen date>_screen.json` | one screen: universe size, shortlist size, up to 60 candidates (close, composite, signal ranks), every rejection with its gates, `dark_signals`, `degraded_checks`. 21 files, 10 Jul to 27 Nov, never pruned | 0.31 MB | `screen._persist` (`screen.py:155-168`); a second run on the same session keeps what the first held in `data/archive/discovery/screens/` | the auditor's screen lane, the watchdog (`checks.py:773`), `GET /discovery/screen/latest`, the dive record, `scripts/screen_cut.py` |

**Caches of public data it fills** (listed as caches in DELETIONS.md; a failed fetch keeps the old file, except two: a failed insider run writes `complete: false` and no nets, and a bulk-deal fetch that failed twice, 5 minutes apart, writes the old deals again with `degraded: true`, their own `fetched_at` and a `refresh_error` (FIX-039, FIX-071), which the screen reads for one week at most):

| File | What | Size | Written | Also read by |
|---|---|---|---|---|
| `listing.json` | NSE's series and ISIN of every security (3,752, as of 27 Nov) | 0.19 MB | each run (`bhavcopy.py:194-229`) | the screen, the deep dive, the shelf upkeep, `base_orchestrator.py:633` (identity), `active_share.py:333` (FLOOR-2), `size_yard.py:340` (the auditor), `candidates.py:378` (watchlist ideas on the buy list) |
| `insider_trades.json` | each filing in the 28-day window with its trades (no names), each company's net, and the run's counts (`complete`, `unread`, `failed`) | 0.11 MB | each run (`insider.py:249`); written over whole, filings outside the window drop | the screen's insider signal only |
| `pledges.json` (FIX-093, not in the 2 Dec read) | each stock's last pledge read: the % of the promoter holding, its quarter, and whether the table or a filing gave it (with the filing's address) | none yet | each run that read something new (`pledges.py`); written over whole, a read more than 200 days old drops | the screen's pledge guard only |
| `corporate_actions.json` | NSE's corporate-action list for every mainboard equity since the store's first session: 5,021 rows, 11 Sep 2024 to 1 Dec 2026 | 0.54 MB | the weekday 19:00 job and each run (`corporate_action_list.py:91-136`) | the price view: the screen, the deep dive, buy candidates |
| `surveillance.json` | the newest NSE surveillance report: 3,599 securities, as of 30 Nov | 0.15 MB | the screen's guards **and the autopilot at each buy** (`autopilot.py::surveillance_report`; its write at 17:47 IST on 1 Dec is not a discovery run's) | the guards; `autopilot.surveillance_issue` (M5.3) |
| `data/market_cache/bulk_block.json` | four weeks of bulk and block deals: 140 | 18 KB | each run (`bulk_block.py:227-280`; the path is relative to `/app`, which puts it on the volume) | the screen's bulk signal, the IPO tracker |

**Also read, kept by others:** the EOD price files (`data/market_cache/bhavcopy/`, 550 files, 104.7 MB, M2;
`EodStore().load_window`), the IPO calendar cache (`ipo.json`, M8), the score history (verdict shadow, M3), the
managed list (`managed_tickers.json`: 50 entries, 33 with `origin` held, which stays after a sale; the holdings count is M5's, 30 on 2 Dec **[M]**), the sector registry
(`config/sector_toggles.json`), and a user's watchlist (M5).

**The paper tree** (`data/rl/paper/predictions/`, `discovery.paper_data_dir`): a prediction folder
per idea, the same shape as the live one. 20.6 MB, 486 files, 18 sector folders, 92 stock folders under
86 names (6 stocks have a folder under two sector keys **[M]**, left by a re-dive that named a key **[I]**). File kinds: 165 `offmarket`, 127 envelopes, 80 feedback logs, 57 ledgers, 57 dossiers. **47 of
the 86 names are ideas no longer active, 0 of them removed**: nothing deletes a paper folder. Its archive
(`data/rl/paper/archive/`) does not exist yet: the first overwrite after the LOG-2 C2 deploy creates it.
The paper lane keeps its hints and thesis lines in its own tree **[C]**; what it wrote in the live
tree before stays (B-132, B-142; M4's deep dive), and a paper review of a month's last session
still updates the live seasonal-validation state (B-215). No reader of the paper results exists:
`PAPER_PREDICTION_DATA_DIR` is used only by `paper_lane.py`, `generate_forecast.py:488` and
`daily_review.py:602` **[C]**; the one other use of a paper field is the weekly review's `paper_shelf`
(symbol, conviction, `last_paper_review`, `weekly.py:312-316`).

**Where it is lost, not kept:** an analysis's inputs and the model's raw answer are never written
(DELETIONS.md, MOD-3); the weekly job's own full result (with every symbol and reason) exists only as the
one console line `[discovery] weekly cycle complete`, kept in the console archive from 30 Nov and, before
that, in Railway's logs (about 30 days) and the copy on the build box. A **manual** run has no `job_runs`
row and no scheduler line, only that console line (section 3).

## 3. Logs it writes

| Where | What | Survives a redeploy? | Read it with |
|---|---|---|---|
| Console archive `data/logs/console/<IST day>.log(.gz)` | every record at INFO and above from `core.discovery.*` and the fetchers: the cycle's result line (one long INFO line, 355), the screen's and guards' counts, one line a dive (`[deep_dive] <symbol> sector=… conviction=… verdict=… model=…`), shelf lines, `[paper_lane] weekly paper reviews`, fetcher lines. **Starts 30 Nov, so no Saturday run is in it yet** | yes | `zgrep` (section 8, command 1) |
| Railway's own logs, 30 days | the same lines for 30 Oct to 30 Nov, saved on the build box (git-ignored): 5 runs, `core.discovery.deep_dive` 136 INFO, `paper_lane` 76 INFO, `shelf` 43 INFO and 2 WARNING, `surveillance` 17, `bhavcopy` 31 **[M]** | the saved copy only | `analysis_data/railway-logs/` |
| `telemetry.db` `app_logs` | WARNING and above, with run id and ticker, **not masked** (M1). Discovery-side since 2 Jul: 328 `surveillance` (all between 18 Jul and 1 Aug or 5 and 12 Sep: the old per-symbol meta API's read timeouts, gone since FIX-011), 40 `deep_dive` (all 11 Jul: OpenRouter's "User not found", a key problem **[I]**), 7 `paper_lane` (a rate-limited yfinance close, a NaN envelope), 6 `bulk_block` / `bhavcopy` (NSE timeouts), 2 `shelf` (28 Nov, the two other-company drops) **[M]** | yes | SQL, `/ops/errors` |
| `telemetry.db` `job_runs` | one row per scheduler run: status, expected, produced, note. **0 rows for `discovery_weekly`: the table starts 29 Nov, and the 28 Nov run was before it** **[M]**. `bhavcopy_daily_sync` has rows from 30 Nov | yes | SQL |
| `telemetry.db` `llm_calls` | one row a model call, no text. The bare judge's 20 calls on 28 Nov (caller `bare_judge`, all successful) **[M]**; the dives' analyst calls are the analysis's own callers (M3) | yes | SQL |
| `telemetry.db` `run_summaries` | one row an analysis: 40, 83 and 63 on the Saturdays of 14, 21 and 28 Nov (dives plus the paper stage's analyses) **[M]** | yes | SQL |
| `data/logs/decision_gate.jsonl` | one row for each dive the gate would stop (`deep_dive.py:239-245`) | yes (M3) | `jq` |
| The files in section 2 | the dive record, the bare judge's rows, the shelf's events, the screens: the product's own record of what it saw and chose | yes | section 8 |

**What is not kept:** the run's *reasons* beyond the one result line (why a candidate was not dived is
in `hygiene`, which the result line carries); an INFO line before 30 Nov outside Railway's window;
`print()` output (none in M6's code except `dive_record.preview`, a manual helper, `dive_record.py:308`). The
other-company warning names both symbols; the insider failure warning names counts and the first two texts
by kind (`insider.py:226-229`).

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md) at `e83c523`. The guard sees one delete call here
(`EodStore.prune`, listed). The rest are rewrites it cannot see; each is below.

| What | Where | Removed | State |
|---|---|---|---|
| The dive memo's entries older than 30 days | `shelf.py:960-977` (`record_dives`, each run that dived) | working memory: every dive stays in `dives.jsonl` | listed in DELETIONS.md "Working memory" (its line cite, `:945-967`, is now `:960-977`) |
| A stock's memo entry when its analysis was of another company | `shelf.py:979-991` (`_forget_dives`, from `verify_analyses`) | so a later screen may dive the stock as itself | **not named in DELETIONS.md**: added to the "Working memory" row in this phase |
| An idea's fields before a re-dive, and ideas that left | `shelf.py:578-592` (`save`) | kept in `shelf.dropped.jsonl` first, by symbol | listed (C2); **the archive folder does not exist yet in production** **[M]**: no write since the 2 Dec deploy |
| A second run's screen over the first (same session) | `screen.py:155-168` | what the first held that the second lacks, kept in `…/screens/<date>_screen.dropped.jsonl` | listed (C2) |
| The insider cache, whole, each run: filings outside the 28-day window; the earlier nets when a run is not complete | `insider.py:188-253` | a cache; a failed run writes `complete: false` and no nets (so the signal is dark until a complete one) **[C]** | listed ("the insider filings cache") |
| The listing, surveillance report, corporate-action list and bulk-deal cache | `bhavcopy.py:212-216`, `surveillance.py:139-147`, `corporate_action_list.py:130-136`, `bulk_block.py:271-279` | each written over by a newer fetch; a failed fetch keeps the old file | listed ("caches of public or fetched data") |
| Price files beyond 550 sessions | `bhavcopy.py::sync_recent` calls `EodStore.prune` (`eod_store.py:111`) at the end of each sync | the oldest day's file, once a day | listed; **a setting of `discovery.history_days: 0` would delete them all** (B-96) |
| The paper tree's files, overwritten in place by paper reviews | `prediction_store.py` (M4) | the earlier version, kept in `data/rl/paper/archive/predictions/` (C2) | listed; the folders of dropped ideas are **never removed** |
| `.tmp` files, replaced atomically | every writer above | none | not records |

Nothing in M6 deletes a `shelf.json` idea, a `shelf_events.jsonl` line, a `dives.jsonl` row, a
`bare_judgements.jsonl` row, a screen file or a paper folder. **A dropped idea stays in `shelf.json` with
`status: dropped`** (51 of 90 **[M]**); every `ShelfStore.load()` parses all of them (0.146 MB, no cost
today). Not deleted either: an idea the shelf rotates out is only flagged.

## 5. When it runs

| What | When (IST) | Source |
|---|---|---|
| `discovery_weekly`, the whole funnel | **Saturday 12:30**, `misfire_grace_time` 7200 s, `coalesce`; after the 10:00 event ingest and 11:00 research loop. Only when `discovery.enabled` | `scheduler.py:408-421` **[C]**; ran at 12:30:00 on all five Saturdays **[M]** |
| `bhavcopy_daily_sync`: EOD cache, then NSE's corporate-action list | Mon to Fri 19:00 | `scheduler.py:390-406`; job record `ok` on 30 Nov and 1 Dec **[M]** |
| `POST /discovery/run` | when the owner (or the machine key) asks; answers 202 and runs `run_discovery_cycle()` in a background task of the web process | `discovery_api.py:37-43` **[C]**; no job record, no scheduler line, no lock |
| The buy list (`buy_candidates`) | each 16:30 review, for each account | `pipeline.py:244` (M5) |
| The shadow-shelf read | the scorecard of each month's first Sunday | `results.py:1133` (M11) |
| Reads of the shelf: brief 08:50 weekdays, weekly review, index watch, event feed (08:15 and 18:30), the screens' listing | daily and weekly | section 2 |

A **manual run on a weekday** (the PR-037 catch-up is one) differs from Saturday's in three ways
**[C]**: the screen's `screen_date` is the newest stored session, so a Monday run rewrites the screen file
of the Friday before (the earlier version is kept, C2), where a Saturday's is the Friday's too; the
paper stage reviewed `on` itself when it was a trading day, before its close too (B-161; fixed on `main`
by FIX-048, 5 Dec: it reviews the last session whose close has settled, 19:00 IST on a trading day); and the bare
judge's 20-in-7-days cap counts the Saturday's rows still inside the window (`bare_judge.py:116-124`),
so a catch-up on the Wednesday after a Saturday that asked 20 gets none (2 Dec: asked 0, skipped 24). It writes no `job_runs` row.

## 6. Settings

Production reads: the deployed `config.yaml` at `040f217` and the one Railway variable under these names
(`DECISION_GATE_MODE`) **[M]**. The code's fallback applies only if `config.yaml` is missing (M1: one
warning, every fallback applies). Then `discovery.enabled` falls back to false (`base.py:944`) and, with
no `DISCOVERY_*` variable set (none is), neither `discovery_weekly` nor the 19:00 sync is scheduled
(`scheduler.py:391`, `:410`) **[C]**; the other fallbacks are the old, smaller values.

| Setting (`discovery.`) | Fallback | Production | What it changes |
|---|---|---|---|
| `enabled` | false | true | whether `discovery_weekly` and the 19:00 sync are scheduled |
| `data_dir`, `paper_data_dir` | `data/discovery`, `data/rl/paper/predictions` | same | where section 2 lives |
| `history_days` | 550 | 550 | the EOD window the screen reads and the sessions kept |
| `min_price`, `liquidity_floor_cr`, `float_mcap_floor_cr` | 20, 5, 500 | 20, 5.0, 500.0 | price floor; median 60-day traded value (₹ crore); free-float market cap |
| `max_promoter_pledge_pct`, `pledge_guard` | 25, **false** | 25, true | reject above this pledge share (the table's, else the latest filing's, else the last read's); false makes the whole guard dark |
| `circuit_streak_max` | 3 | 3 | more upper-circuit days in a row rejects |
| `shortlist_size`, `max_candidates` | 80, 40 | 120, 60 | stocks that get the guards; candidates kept |
| `deep_dive_count`, `new_dive_floor` | 10, 0 | 45, 15 | analyst calls a week; the floor kept for new companies |
| `ipo_enabled`, `ipo_max_deep_dives` | **false**, 2 | true, 2 | whether IPO candidates take dive slots; how many |
| `bare_judge_enabled`, `bare_judge_max_per_week` | true, 20 | true, 20 | the second judge and its cap in any 7 days |
| `challenge_enabled`, `challenge_max_per_week`, `challenge_max_minutes` | true, 20, 10 | not deployed yet | PR-024: the challenge; off is the rollback |
| `second_run_enabled`, `second_run_days`, `second_run_max_per_week`, `second_run_max_minutes` | true, 14, 20, 20 | not deployed yet | PR-025 step 1: analyses asked twice; off is the rollback |
| `shelf_size`, `max_ideas_per_sector` | 10, 0 | 45, 6 | active ideas; per sector key (0 = no cap) |
| `redive_after_days`, `stale_days` | **0**, 60 | 30, 60 | re-dive age; 0 turns re-dives, the memo and the freshness rule off; rotate-out age |
| `max_unnamed_redives` | 2 | 2 | drop an idea still without a sector key after this many re-dives |
| `min_conviction` | 0.55 | 0.55 | the conviction floor to be shelved |
| `watchlist_buys` | **false** | true | a user's watchlist BUY is a buy candidate too |
| `signal_weights` | the same six | momentum 0.30, delivery_surge 0.15, volume_breakout 0.15, bulk_block 0.15, high_52wk_rs 0.10, insider_buying 0.10 | the composite, renormalised over the signals available |
| `insider_window_days`, `insider_max_documents` | 28, 600 | 28, 600 | the net-buying window; new filing documents read a run |
| `shadow_shelves` | true | not in the deployed file (SHADOW-1 not deployed) | the two shadow shelves |
| `include_sme` | false | false | **read only by the IPO fetcher** (`ipo.py:102`); the screen takes the EQ series whatever it says (`universe.py:30-34`) |
| `ipo_listing_window_days`, `ipo_lockin_warn_days`, `ipo_qib_weight` | 90, 7, 3.0 | same | IPO candidate age, lock-in alerts, QIB weight |
| Env `DECISION_GATE_MODE` | `record` | **enforce** | an abstained dive is not shelved; in `record` it would be |

## 7. How it fails

| Failure | What happens | What alerts | What does not |
|---|---|---|---|
| NSE's listing cannot be refreshed | the cached `listing.json` is used (`bhavcopy.py:220-229`), the dives go on | a console WARNING `listing not refreshed` | the run's `errors` and the job status |
| No listing at all (`listing.json` missing or unreadable) | `errors` says so; no deep dive runs (`__init__.py:135-138`) | job `failed` (candidates, no dives); `alert_job_zero_output` | |
| The EOD sync misses days | `sync.failed` lists them; the next weekday sync retries | `partial` if the sync raised; M2's checks | a screen on stale data is not marked |
| Insider list unreadable twice, 5 minutes apart (FIX-070), or documents refused or too many | the signal is dark (`dark_signals`), the composite renormalises; the job is `partial` and its note names the signal. With unread documents the run's `errors` stays empty. 188 of 458 filings unread on 21 Nov, 341 of 567 on 28 Nov (341 refused, KT) **[M]**; FIX-036 allowed the archive host: 5 Dec read all 629. The list itself was unreadable on 12 and 19 Dec **[M]** | one WARNING from `insider.py` per failed try; the run's `dark_checks`; the watchdog's `discovery_signals_lit`, right after the job | nothing (before FIX-070: the job status and the watchdog, B-160) |
| Bulk and block deal report unreadable twice, 5 minutes apart (FIX-071) | the last deals are kept. The signal reads those of the 29 days to the run while they cover 22 of them (a week), else it is dark and the composite renormalises. The run's `errors` names the failed read, so the job is `partial` either way. Seen on 12 and 19 Dec: both screens ranked on deals ending 5 Dec **[M]** | one WARNING per failed try from `bulk_block.py`; the screen's `bulk_block: refresh failed, ...` check; when dark, `discovery_signals_lit`, right after the job | the first week, when the older deals are still read: the job's note only, no message |
| NSE's pledge table empty for the whole shortlist (24 and 26 Dec, status 200 with no row **[M]**), or silent for some stocks (43 of 120 on 27 Nov **[M]**) | each stock it leaves out is judged on its latest shareholding filing, else on its last read in `pledges.json`, both at most 200 days old (FIX-093). A stock with neither is kept and named `promoter_pledge:<SYMBOL>` | table empty: the job is `partial`, its note says how many stocks were judged on what, and `discovery_pledge_table` tells it right after the job, then after 28 days; every time when no stock could be checked | a stock or two unknown: only the screen's checks name them |
| Surveillance report or Yahoo's float dark | the guard passes every stock and records one check (`surveillance`, `float_mcap`) | the watchdog's `discovery_guard_sources` after two weekly screens in a row (`checks.py:784`) | a partly dark source. The autopilot refuses every new position when no report is under 7 days old (`sizing.py:244-262`) |
| One dive's analysis fails (`AnalysisUnavailable`) | no idea, no memo entry; the call still counts; due again next week | the orchestrator's own log and count (M3); `alert_job_zero_output` only if **none** of the candidates was dived | one failed dive among many |
| A dive is of another company | no idea, no memo entry; named in `hygiene.other_company` | WARNING `[deep_dive] … not shelved`; for an old idea `[shelf] … dropped` (2 on 28 Nov **[M]**) | |
| A dive abstains (the gate, enforced) | returned and remembered (memo, dive record); never shelved (`gated`: 1 on 28 Nov) | the gate log row | |
| A dive is BUY by band but not by the model | not shelved (`not_buy_model`: 7 on 28 Nov); a re-dive of an idea drops it | the run's shelf summary | |
| Bare judge fails | a row with decision `""` and "call failed"; counts toward the 20 | a WARNING per call | grading ignores it |
| A challenge fails (PR-024) | a row with `challenged` null and the error's class; counts toward the 20; it is on neither side of the grades | a WARNING per challenge; a failed model call also logs ERROR, so it reaches the evening triage | `errors`, so the job status |
| A second run fails (PR-025) | a row with `second` null and the error's class; counts toward the 20; the first answer and the shelf stand | a WARNING per repeat; a failed model call also logs ERROR, so it reaches the evening triage | `errors`, so the job status |
| A restart or crash before the dives end | **the week's dives are lost**: the dive record, memo and shelf are written after the dive loop **[C]**. `job_runs` is written at the end, so the run leaves no row; the analyses stay in `run_summaries` and the score history | none | the next Saturday repeats the work; Railway restart events (OPS) are the only sign |
| The scheduler's record of the job (FIX-047) | every run that added an idea or reviewed a paper idea: `int()` of a list raises, the row says `failed` (`TypeError`) **[L]** | a critical "crashed" alert, **false**: every stage ran | the cause: nothing says which line |
| The dive memo cannot be written (`__init__.py:254-257`) | the week's dives are on the shelf and in the dive record, the memo lacks them; the next run dives the same stocks again | one WARNING `dive memo not written` | `errors`, so the job reads `ok` |
| The screen is empty (EOD store empty, `screen.py:63-69`; every signal dark, `:98-105`) | 0 candidates, no dives; the run goes on to the shelf upkeep and the paper stage | one WARNING from the screen | an empty store: the job reads `ok` ("a quiet week", `test_job_runs_sa036.py:615`) and `alert_job_zero_output` is skipped because nothing was expected. Every signal dark: `partial`, and `discovery_signals_lit` tells it (FIX-070) |
| The screen or the listing load raises (`__init__.py:135`, `:207`) | the cycle stops: no dives, no shelf change, no paper stage that week | job `failed` (the job's own `except`) | |
| A restart during the paper stage | shelf, memo, dive record and events are already written; paper fields and `last_paper_review` are lost | none | |
| A manual run overlapping the Saturday job, or a drop or promote during the paper stage | the later `save` wins; **[L]** a drop reverted to active while its `dropped` event stays in the log | none | B-157 |
| `shelf.json` unreadable | `load()` returns an empty shelf and logs ERROR (`shelf.py:569-576`) for **any** exception, a file that is not JSON or JSON that fails the schema. From the 2 Dec deploy the next save moves a file that is not JSON aside (`record_archive.py:302-310`); one that is JSON but fails the schema is written over, its ideas going to `shelf.dropped.jsonl` as removed. Either way the shelf starts empty and the 16:30 buy list has no shelf ideas until the next dives | the ERROR line | before C2 the file would have been overwritten |
| `config.yaml` missing | `discovery.enabled` falls back to false: **neither `discovery_weekly` nor the 19:00 sync is scheduled**, and nothing says so | one warning (Railway only, M1) | the weekly job's absence: no job row, no zero-output alert |
| Paper review of a new idea | "failed" (`no_forecast_row`: the envelope was made in the same run) | a WARNING `[daily_review] No forecast row` | the word "failed": 26 such lines on 21 Nov **[M]** (B-158) |
| Paper review cannot get a close | counted failed; one WARNING `[paper_lane] … failed` (5 in Aug and Sep, a rate-limited yfinance) **[M]** | the WARNING | |

## 8. Check it in production

Read-only; each prints counts or words. Run from StockAgent as in MOD-5
(`railway ssh "echo $(base64 -w0 script) | base64 -d | bash -s"`). **Tested as written on 2 Dec:** commands 2
to 8 on production, command 1 on the 28 Nov result line from Railway's saved logs (production's archive
holds no Saturday run yet). The script is `analysis_data/mod6-reads-1202/m6_checks.sh`, its output
`out/m6_checks.txt`. What each should show:

1. **The last run's counts**: one line a run in the console archive (the catch-up's is in the receipt; then 5 Dec's); compare to the
   table in 1.2. After 5 Dec expect `insider complete True`, `dark []` if FIX-036 works; `paper` with a
   large `failed` is normal (new ideas).
2. **The job record**: `0 rows` today. From 5 Dec one row: **`failed` with `TypeError` until FIX-047 is deployed**, then `ok` or `partial`.
3. **The shelf**: ideas by status and sector key, how many active ideas have a dive older than 30
   days (3 today; they wait for the re-dive), none with no model verdict or no gate; `analysis
   unverified` 1 until its next re-dive.
4. **The last two screens**: universe about 2,150, shortlist 120, candidates 60, the rejections by gate, the dark
   signals and checks by kind.
5. **The caches**: `insider_trades` `complete` and `unread` (today `False`, 341), `listing` as of the last
   session, `surveillance` as of the newest report, `corporate_actions` refreshed on the last weekday.
6. **The dive record, the bare judge, the shadow shelves**: a run row for the Saturday; a bare row count of at
   most 20 in 7 days; `shadow shelves rows: None` until SHADOW-1 is deployed, then one a run day.
7. **Warnings since last Saturday**, by logger: nothing, or the 2 `shelf` other-company lines of a week with that
   case.
8. **The paper tree against the shelf**: today 86 folders, 39 active, 47 not.

```bash
# (the script of the same name holds all eight; command 1 shown here)
for f in $(ls data/logs/console/*.log* | tail -8); do zgrep -h "weekly cycle complete" "$f"; done | python -B -c '
import sys, ast
for line in sys.stdin:
    r = ast.literal_eval(line.split("complete: ", 1)[1])
    n = lambda v: len(v) if isinstance(v, (list, dict)) else v
    print(line[:19], "candidates", r["candidates"], "dives", r["deep_dives"], "budget", r.get("budget"),
          "shelf", {k: n(v) for k, v in r["shelf"].items()}, "paper", {k: n(v) for k, v in r["paper"].items() if k != "review_date"},
          "dark", r["dark_signals"], [str(c).split(":")[0] for c in r.get("dark_checks") or []], "insider complete", (r.get("insider_trades") or {}).get("complete"), "errors", len(r["errors"]))'
```

## 9. Open questions

Each is a BACKLOG entry. Facts the KT already states (an idea of a held stock is never re-dived and rotates out 60
days after its latest dive, `shelf.py:1055-1072`; a stock sold and bought back needs a new dive) are not questions.

| # | Question | Entry |
|---|---|---|
| 1 | Should the run write the shelf and the dive record once per stage, and the paper stage save only its own fields, so a restart, a drop, a promote or a second run cannot undo another's work? | B-157 |
| 2 | Is the paper lane worth keeping, and if so what reads it? Nothing does today; it costs analyses, 20.6 MB and live-tree writes | B-158 |
| 3 | Should the screen skip stocks dived in the last 30 days (and the managed and the shelved) before it cuts to 60, so the budget buys new companies? | B-159 |
| 4 | Answered and fixed (FIX-093, Dec 2026): a stock the pledge table leaves out is judged on its shareholding filing or its last read; an empty table makes the run `partial` and reaches the watchdog ([receipt](../planning/PI-2026-09/evidence/FIX-093.md)) | B-160 |
| 5 | Answered and fixed (FIX-048, 5 Dec): the 2 Dec run graded 20 paper rows at prices of 10:22 to 11:27 IST; the stage now waits for a settled close ([receipt](../planning/PI-2026-09/evidence/FIX-048.md)) | B-161 |
