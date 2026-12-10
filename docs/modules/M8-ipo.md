# M8 IPO: deep dive

Card [MOD-8](../planning/PI-2026-09/stories/MOD-8.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on 2 Dec 2026, about 14:55 to 15:15 IST: production (commit `040f217`, live since 04:12 IST, Railway deploy `b8643fd5`), the console archive on the volume (30 Nov onward) and Railway's saved logs of 30 Oct to 30 Nov (git-ignored, on the build box). Counts, dates, status words and setting names only: no company name, price, user id or note text was printed; one 3-letter symbol did appear in the warning lines of probe 3 (a mask let short symbols through) and was redacted from the saved output, and is in no file of this story |
| **[C]** | Read from the code at `9d9f14f` (main). Production runs `040f217`; the two differ in no file of M8 or of its readers in section 2: `git diff --stat 040f217 HEAD` over them shows `config.yaml` (one SHADOW-1 line), `config/milestones.yaml` (watches), `scheduler.py` (one job and a helper: FIX-047, SHADOW-1) and `base.py` (SHADOW-1 settings), none of which M8 reads **[C]**, so what is read here is what runs |
| **[L]** | Reproduced on the build box with the real function; no network or model call |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

**The newest reads measured:** the 08:00 refresh of Wed 2 Dec, and the 19:00 sweep of Tue 1 Dec (the verdict store's newest row is from Sun 29 Nov 19:00). The weekly discovery run of 2 Dec (09:47 to 11:40) refreshed the calendar cache once more, at about 09:50 **[M]**.

## Read this first

M8 watches India's mainboard IPOs. It copies NSE's three IPO lists twice a day, reads each open issue's bid book (QIB, non-institutional, retail, total, in "times subscribed"), keeps every distinct reading, and each evening writes a research verdict about the issues closing tomorrow or just closed. **It buys nothing and no verdict reaches a screen.** What reaches a person: the morning brief and the Sunday review show an "IPO watch" with a plain demand label, and the brief alone adds lock-in expiry flags for stocks the owner follows. **The verdict half reaches no money; the calendar half feeds M6**: the `past` list picks the up to 2 recent listings M6 dives on each Saturday (a BUY dive can join the shelf) and scores a listing by its return over the issue price (`core/discovery/__init__.py:136-145`, `ipo_tracker.py:106-110`). Five things hold the rest together.

1. **Two products in one module.** The *calendar and bids* half (refresh, ledger, brief) is live and does its job: 267 captured readings of 68 issues since 18 Aug, no stale-cache warning since 19 Sep and every recorded run `ok` since 29 Nov **[M]**. The *research verdict* half (deep dive, indices, narration, grading) is dark: 51 rows for 31 issues, written since 24 Sep, shown to nobody, graded nightly into a lane nothing reads (the audit's report drops lane `ipo`, `report.py:141`; `verdicts.py:1-8`; KT section 8, "IPO layers"). The only thing M8 can ever claim is a listing-day lean, and only from demand (`verdict.py:9-24`).
2. **The perishable half is the ledger.** The refresh reads the bid book of open issues only, so a pass that fails or is not captured is an intermediate reading gone for good; the ledger (`data/ipo/ipo_signals.jsonl`) is the only keeper of them (`signals.py:1-9`). The one exception is the final book: NSE keeps serving it, one call a symbol (`/api/ipo-detail` serves listed symbols back to May 2024, `scripts/ipo_backfill.py:213-217`), stamped about 19:00 on the close day. The evening sweep asks for it when the ledger's last reading is from before the close, and adds it to the ledger (`final_book.py`; 3 below). Only a ladder the refresh itself just read is captured: the copy of an older ladder a cache row carries is never stored as a new reading (`_capture_signals`).
3. **Every closed issue gets the row the gate counts, whichever of NSE's lists it is on, and only on a final book.** The verdict gate (`ipo_verdicts_visible_gate`, deadline **31 Mar 2027**, the owner's word of 10 Dec) counts only post-close rows, `short.evidenced` true. NSE drops an issue from `current` at some hour after it closes, and its `past` rows carry no issue dates. So the sweep takes a closed issue's window from the cache row when that has one, and otherwise from the capture ledger and the issue's own stored verdicts, for 14 days after the close: a withdrawn issue never lists and would hold a slot for ever (`candidates`, `row_from_ledgers`). **The row rests on a final book or is not written:** a reading taken from 17:00 IST on the close day counts; otherwise NSE is asked once for its final book, which must carry NSE's own stamp from that moment or later; with neither, the sweep counts `no_final_book` and asks again the next evening (`final_book.py::ensure_final_book`). Issues that closed before the sweep worked this way get their row from a one-off rebuild, `scripts/ipo_post_close.py` (a dry run unless `--write`; no search, no model call, no note), and its `--tally` prints the gate's count with the rebuilt rows apart from the forward ones. **Why, measured on 10 Dec 2026 [M]:** by the cache's dates alone, 17 of the 39 issues closed from 24 Sep to 9 Dec had no post-close row, and not at random (they leave `current` earlier); and after three failed refreshes on 3 and 4 Dec one stored row rested on the book of the day before its close, `mixed` where the final book says `strong`. The close day's 17:45 reading and NSE's final book gave the same lean in 21 of 21 issues, which is why that reading counts as final.
4. **Quiet failures.** Neither IPO job calls an ops alert, `fetched_at` is stamped even when all three NSE calls failed (reproduced), and the watchdog's two IPO checks ask only whether the cache file is under 48 hours old and whether any snapshot ever exists for an open issue. A dead NSE feed would show as `failed` in `job_runs`, which nothing reads, plus a WARNING that only the generic error-backlog notice (once a day while a new issue is untriaged) would carry **[L]**. No IPO-specific alert exists. B-167.
5. **Some legs of the indices have never been read in production.** None of the 207 ledger ladders carries a foreign-institution, domestic-fund or mutual-fund multiple: the recorded NSE payload gives those sub-rows a bid quantity and a blank multiple (test fixture `test_ipo_bids.py:13-16`), and `_read_ladder` reads multiples only (`ipo_bids.py:105-119`). So `mutual_fund_x`, one of the five equal Substance legs, is dark by construction in 51 of 51 verdicts; the P/E-against-peers leg is dark in 50, revenue growth in 22, profit growth in 8; GMP and news volume were never written. The Substance index is empty in 22 of 51 rows (three legs give coverage 0.6, two give 0.4, under the 0.5 cut) **[M][C]**. B-170.

**What this deep dive found, each a BACKLOG entry** (nothing reaches a buy, sell, size or grade; no code changed):

| Entry | In one line | Reaches money? |
|---|---|---|
| **B-167** | A dead NSE feed, a failed sweep or a lost ladder is recorded in `job_runs` only: no alert, a fresh timestamp on a stale cache, a watchdog that passes | no (the brief and M6's IPO slots read a stale list; ledger readings are lost) |
| **B-168** | Closed issues without a post-close verdict (10 of 31 on 2 Dec): NSE's `past` list has no issue dates, and the sweep read dates from the cache alone. **Fixed by FIX-063** (3 above) | no (the gate's sample was smaller and skewed to issues NSE keeps on `current`) |
| **B-169** | The audit lane cannot grade an IPO at 126 or 252 trading days on production: the history spine is not on the volume and the cache forgets a listing after 120 days; the first 126-day grade falls due in late March or early April 2027, the cache forgets those listings in late January | no (the long view ships dark) |
| **B-170** | Index legs production never fills: QIB sub-rows (a blank multiple by construction, 0 of 207), GMP and news volume (0 of 267), OFS share, P/E against peers (1 of 51); the Substance index is empty in 22 of 51 rows | no (dark) |
| **B-171** | The 180-day pre-IPO lock-in flag cannot fire: the cache holds listings of the last 120 days only | no (a flag; the brief's alert) |

The verdict gate itself is the owner's call and unchanged by this deep dive: section 9 has the counts.

## 1. In one tree

```
M8 IPO: watch each issue's window and bids, keep the readings, write a dark research verdict
└── 8.1 IPO pipeline
    ├── calendar ......... NSE's three lists (current, upcoming, past 120 days) → data/market_cache/ipo.json
    │                      (ipo.py:294-393)
    ├── bid book ......... one call per OPEN issue: combined and NSE-only ladders, cut-off share,
    │                      issue size (ipo_bids.py, ipo_offer.py)
    ├── capture ledger ... one snapshot per issue per pass when the book changed (signals.py)
    ├── deep dive ........ 19:00 sweep: research (Tavily) → extract (model) → hype, substance
    │                      → verdict → narrate (model) → verdict store (deep_dive.py); a closed
    │                      issue only on its final book, read again from NSE if needed (final_book.py)
    ├── grading .......... nightly 23:45: the audit's IPO lane, six horizons from listing
    │                      (core/audit/outcomes.py:469-575; M11 owns the lane)
    ├── dark ............. GMP (ipo_gmp.py: no caller), OFS split (backfill only), long view
    └── readers .......... brief and weekly review (IPO watch), the brief alone (lock-in flags),
                           M6 (the `past` list for its IPO slots), the watchdog (two checks)
```

TREES.md and the curated map (`M08-ipo.yaml`) have the flow. What follows is what they do not show.

### 1.1 One issue, in time

```
issue window (inclusive both ends): start ─────────────────── end (day T) ── listing (T+3 to T+6 days later)
08:00, 17:45 every day         open issue's ladder read (up to 10 a pass); a changed book is appended
Sat 12:30 (weekly discovery)   a third refresh; its rows land at "12" in the ledger (3 rows)
T-1, 19:00                     slot t_minus_1: research (6 Tavily calls), one model call per page,
                               narration; the book read is the 17:45 reading of T-1: interim
T, 17:45                       the last reading of the final book (NSE updates about 17:00)
every evening T+1 to listing   slot post_close, 19:00: from the cached dossier, no search;
                               evidenced=True; repeats are free (content dedup). On whichever of
                               NSE's lists the issue is, or none: its dates come from the cache, else
                               the two ledgers (for 14 days). A last reading from before 17:00 on T
                               is read again from NSE once; with no final book, no row that evening
listing day                    the issue sits on `past`, then has a listing date (cache `past` rows
                               carry no bids and no issue dates)
nightly 23:45                  grade_ipo_lane: 1, 5, 21, 63, 126, 252 trading days from listing,
                               against the issue price; `correct` only at day 1 of an evidenced
                               strong or weak lean
```

Cites: window and states `calendar.py:22-40`; slots `deep_dive.py::_slot_of`, `::candidates`; final book `final_book.py`; ledger rule `signals.py:119-135`; grading `outcomes.py:469-575`.

### 1.2 The three lists and what each row carries **[M]**

| List | Rows on 2 Dec | Issue dates | Bids and ladder | Listing date |
|---|---|---|---|---|
| `current` | 3 (all open today) | yes (3 of 3) | ladder on 3 of 3, total on 1 (the others had no total yet) | none |
| `upcoming` | 2 | yes | none | none |
| `past` | 73 | **none (0 of 73)** | **none** | 70 of 73; 3 undated: issues closed and not yet listed |

One row a symbol across the lists: 78. Today's states: 70 listed, 3 open, 2 upcoming, 3 unknown (the three undated `past` rows). The oldest listing in `past` is 112 days old, the newest 5, none over 120 (`_PAST_WINDOW_DAYS`, `ipo.py:29`); series are `EQ` on `current` and `EQUITY` on the other two (the feed names the field differently, `ipo.py:36`). An SME issue is excluded unless `discovery.include_sme` (`ipo.py:102-103`).

### 1.3 The figures **[M]**

| | |
|---|---|
| Ledger | 267 rows, 0 unparseable, 68 issue windows, 56 distinct days, 18 Aug 2026 to 2 Dec 08:00 IST; 1 to 6 rows a window (median 4); all in state `open`; 207 carry an all-exchange total, 60 carry a ladder with every figure empty (most likely an opening morning before any bid, section 1.2 shows two such issues today **[I]**) |
| Capture hours (IST) | 08:xx 72, 17:xx 192, 12:xx 3 (Saturday's discovery refresh). The evening pass catches the book NSE publishes at 17:00, so the morning pass is often the same book and is vetoed by the content rule [I] |
| Verdict store | 51 rows, 31 issues (11 with one row, 20 with two: the T-1 row, then the post-close row), 24 Sep to 29 Nov, every row written at 19:xx IST on 25 days |
| What the rows say | 30 rows at T-1 (lean weak 29, mixed 1); 21 post-close (strong 4, mixed 6, weak 11); 22 rows have no Substance index and no quadrant; where there is one: quiet compounder 8, froth 8, genuine star 8, ignore 5 |
| Coverage | demand 1.0 in the median row; froth 0.85, its ceiling while GMP stays dark; Substance features present: 3 in the median row |
| Narration | 44 by the model, 7 by the template: 3 "number not in facts", 2 empty response, 2 provider error (22 Oct) |
| Research | 31 dossiers (12 to 18 pages, median 15), 186 Tavily calls (6 each), 31 extraction caches (361 pages read), 1.05 MB |
| Model calls | `ipo_extract` 505 calls (470,630 tokens in, 59,551 out), 34 failed, all on 22 Oct; `ipo_narrate` 51 calls (68,827 in, 15,883 out), 2 failed, both on 22 Oct; one model, `deepseek/deepseek-v4-flash` |
| Scheduler record | 10 rows since 29 Nov, all `ok`; the deep dive had one issue due on 29 Nov and none on 30 Nov and 1 Dec |
| Audit lane | 79 rows for 29 issues: 29 at day 1, 27 at day 5, 23 at day 21 (none at 63 yet); `correct` True 9, False 5, None 65 |
| Month counters | Tavily 88 of 1,000; Serper 782 of 2,500 (GMP adds none: it is off) |

## 2. Data it keeps

All on the volume (`/app/data`), so it survives a redeploy. No user is in any of it, except the audit lane's rows, which M11 owns.

| Path | One row is | Written by | Read by | Size now **[M]** |
|---|---|---|---|---|
| `data/market_cache/ipo.json` | the whole calendar: `{fetched_at, degraded, current, upcoming, past}`, a row an issue with its enrichment (`ipo.py:92-132`) | `refresh_ipo_cache` (`ipo.py:384-390`; tmp + replace) | the brief and weekly review (`brief.py:1127`), the tracker (`ipo_tracker.py:78`, `:157`), the sweep (`deep_dive.py:320`), `listing_facts` (`listing.py:90-106`), the watchdog (`checks.py:535`, `:588`) | 0.028 MB, 78 symbols; **not in the nightly backup** (`market_cache` is excluded, `backup.py:68`) |
| `data/ipo/ipo_signals.jsonl` | one `IpoSignalSnapshot`: symbol, `captured_at` (UTC), state, issue dates, `combined` and `nse_only` ladders, cut-off share, and four fields no code fills (`gmp`, `gmp_pct`, `gmp_sources`, `news_volume`; 0 of 267) (`signals.py:50-68`) | the refresh, via `_capture_signals` (`ipo.py`), only a ladder that pass read; the sweep and the rebuild, a closed issue's final book (`final_book.py`) | the sweep (the book, and a closed issue's dates), the brief's "since last update" (`brief.py:1085-1120`), the watchdog (`checks.py:652`) | 0.144 MB, 267 lines |
| `data/ipo/ipo_verdicts.jsonl` | one `IpoVerdictRecord`: the verdict, the whole hype and substance readings, the narration, `written_at` (`verdicts.py:65-76`) | the sweep (`deep_dive.py::analyse`); the rebuild, `scripts/ipo_post_close.py --write`, by hand | the audit lane (`outcomes.py:515`); the sweep (which closed issues have their row); no screen | 0.326 MB, 51 lines |
| `data/ipo/research/<SYMBOL>_<close>.json` | one issue's dossier: 6 queries, 12 to 18 pages with URL, domain and up to 6,000 characters (`research.py:135-208`) | the sweep, the first time an issue is researched | the sweep (a cache hit costs nothing) | 31 files |
| `data/ipo/research/<SYMBOL>_<close>.substance.json` | the corroborated extraction, stamped with the dossier's `fetched_at` (`deep_dive.py:183-211`) | the sweep, only if at least one page was read | the sweep | 31 files; the folder 1.05 MB, never pruned |
| `data/ipo/ipo_history.jsonl` (the "spine") | one listed issue with its outcomes at six horizons (`history.py:31-52`) | `scripts/ipo_backfill.py`, by hand | `listing_facts` (`listing.py:75-87`), the backfill | **absent on production** [M]. The code calls it the only copy (`ledger.py:1-12`); it is not on this box either, so it lives elsewhere [I] |
| `data/ipo/manual_capture_2026-08-13.json` | a copy of the calendar cache taken by hand on 13 Aug | a person, once | nothing: no code names it | 0.016 MB, an orphan |
| `data/archive/ipo/` | what a prune or an upsert removed (LOG-2) | `signals.py:190`, `verdicts.py:214`, `history.py:85` | nothing | **absent**: nothing has been pruned or replaced |
| `data/portfolio/<user>/advice_outcomes.jsonl`, lane `ipo` | one graded horizon of one verdict (`outcomes.py:555-571`) | the nightly audit | nothing: the audit's report drops lane `ipo` (`report.py:141`) | one account holds them: 79 rows |
| `data/logs/api_usage.json` | the month's Tavily and Serper counts | `record_call` | the watchdog, the budget read | Tavily 88 of 1,000 |
| `telemetry.db` `job_runs`, `llm_calls`, `app_logs` | see section 3 | | | |

What a verdict row carries beyond the verdict: every feature that went into the two indices, so a later change of anchors can ask what the verdict would have been (`verdicts.py:15-24`). The anchors themselves are in `config.yaml`, not in the row. A research dossier is cached per `(symbol, close_date)`, so an extended close date opens a second dossier and a second verdict (`research.py:104-106`, `verdicts.py:9-13`); no issue has been extended so far (no symbol has two close dates, 31 of 31 **[M]**).

**Who else leans on M8.** The brief's lean (`brief.py:377-405`) is not the research verdict: it is a throwaway demand label ("STRONG", "MODERATE", "SOFT DEMAND") from size-tiered bands in `delivery.brief_ipo_size_tiers` and says so in its docstring. M6's `ipo_tracker.py` scores listings of the last 90 days from the cache's `past` list (EQ series, five sessions on the tape, a price and liquidity floor) and the weekly discovery run takes up to 2 of them as deep-dive slots (`core/discovery/__init__.py:136-145`); it also computes the lock-in dates. Both depend on `past` holding what M8 refreshes.

**Growth.** The folder is 1.54 MB after 106 days; the research caches add about 34 KB an issue and the ledger about 0.55 KB a row (1.4 KB a day) **[I]**: roughly 8 MB a year, against 4,051 MB free on the volume **[M]**. The ledger is read whole on every append (`signals.py:119-135`), cheap at 267 rows.

## 3. Logs it writes

The console is kept (LOG-1): the archive on the volume holds every INFO and above line from 30 Nov.

| Log | What | Survives a redeploy? | Where to read it |
|---|---|---|---|
| **Console, INFO** | the scheduler's two result lines (`[Scheduler] IPO refresh — current=N upcoming=N past=N degraded=… ladders=x/y`, `scheduler.py:850-855`; `IPO deep dive — on=… candidates=… skipped={…}`, `:887-893`); `[ipo] captured N signal snapshot(s)` (`ipo.py:369`); one `[ipo_deep_dive] SYM close=… slot=… docs=… demand=… lean=… evidenced=… written=…` line per issue analysed (`deep_dive.py`); `[ipo_final_book] SYM … final book read again from NSE`; prune lines (`signals.py`, `verdicts.py`); the job banners | yes, from 30 Nov | `data/logs/console/<date>.log[.gz]`: 6 scheduler lines in the three files of 30 Nov to 2 Dec, no per-issue line (none was due); 6 per-issue lines in Railway's saved logs of 30 Oct to 30 Nov **[M]** |
| **Console, WARNING** | NSE lists failed, stale cache kept (`ipo.py:328`); a ladder failed (`ipo_bids.py:193`); cache write failed (ERROR, `ipo.py:390`); a capture or prune failed (`ipo.py:289`, `:377`); a closed issue has no final book yet (`final_book.py`); the cap dropped an issue that still lacks its row (`deep_dive.py`); a stage failed (`deep_dive.py:288`, `:367`, `:371`); extraction and narration failures, a rejected narration, a cut-off answer (`extract.py`, `narrate.py`) | yes | the same, and `telemetry.db` `app_logs` (**WARNING and above only**): 28 `NSE object has no attribute '_req'` lines on 21 to 23 Sep (4, 4, 20), 7 stale-cache lines (18 Jul to 19 Sep, each a Saturday), the provider-error lines of 22 Oct (36 failed model calls), 3 "number not in facts", 2 "kept to the last sentence"; **none after 22 Nov** **[M]** |
| **`job_runs`** (telemetry) | a row a run of `ipo_refresh_am`, `ipo_refresh_pm`, `ipo_deep_dive`: status; `expected` and `produced` are ladders or issues (`scheduler.py:838-918`) | yes | since 29 Nov: 4 + 3 + 3 rows, all `ok` **[M]**. Status words: refresh `failed` (lists unread), `partial` (an open issue's ladder unread); sweep `failed`, `partial` (also when only a final book is missing, "N without a final book"), `skipped` (switch off) |
| **`llm_calls`** (telemetry) | one row a model call, callers `ipo_extract` and `ipo_narrate`: tokens, latency, success | yes | 505 and 51 rows since 23 Sep, section 1.3 **[M]** |
| **The verdict and the ledger themselves** | each verdict row is the record of that evening's reading (features, indices, basis sentences, the narration, its model and fallback reason); each ledger row is a reading | yes | `data/ipo/` |
| **`scheduler_job_outcomes.json`** | the last run of each job with a `detail` | yes | `GET /scheduler/status` |
| **Tavily's counter** | one call per search (`tavily_fetcher.py`) | yes | `data/logs/api_usage.json` |

**What is lost.** A refresh or sweep killed by a restart writes nothing: the ledger appends happen after the lists are read and the cache is written last (`ipo.py:293-393`); the T-1 verdict row of a missed 19:00 cannot be made later, because the next evening the issue is on its close day and no slot fits (`deep_dive.py:21-24`; `misfire_grace_time` 3,600 s lets a restart within the hour run it **[C]**). Before 29 Nov nothing recorded a run's status. The sweep's issue list (`issues`) is in the console line only; the over-cap list is in the job's outcome detail (`scheduler.py:901-905`). Nothing is written by `print()` **[C]**.

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md): every delete below is listed there (that table's line numbers are those of step A; today the two prunes' archive calls are `signals.py:190` and `verdicts.py:214`), and one row's wording is added to.

| What | Rule | Where it goes | Today **[M]** |
|---|---|---|---|
| Rows of `ipo.json` | each refresh writes the whole file from NSE's three lists (`ipo.py:379-390`): an issue NSE no longer lists is gone, and so is a listing older than 120 days | nowhere. It is a cache of public data (DELETIONS, "Caches of public or fetched data"), but **the refresh never re-reads a closed issue's ladder**: it asks only for open issues (`ipo.py:217`) and the `past` rows carry none (0 of 73). The ledger keeps the last reading; the final book of a listed issue can be re-read one call a symbol (`scripts/ipo_backfill.py:213-217`) | rows leave `current` after the close; 112 days is the oldest listing kept |
| Ledger rows older than 400 days | `IpoSignalStore.prune`, run after every capture (`ipo.py:371-377`; `signals.py:160-199`); a no-op for 0 or less; refuses if any line is unparseable | `data/archive/ipo/ipo_signals.jsonl` first (`signals.py:190`), then removed; no archive, no prune | 0 of 267 rows past 400 days; the first can go on 22 Sep 2027 |
| Verdict rows older than 1,200 days | `IpoVerdictStore.prune`, after each sweep (`deep_dive.py:363-367`; `verdicts.py:189-223`); same refusals | `data/archive/ipo/ipo_verdicts.jsonl` first (`verdicts.py:214`) | none; the first can go on 6 Jan 2030 |
| A replaced history row | `IpoHistoryStore._rewrite` on an upsert (`history.py:73-88`) | `data/archive/ipo/ipo_history.dropped.jsonl` | no spine on production |
| Research and extraction caches | `_store` and `_store_substance` write over a file with the same name (`research.py:124-132`, `deep_dive.py:202-211`); a dossier is fetched again only when none with pages exists, an extraction only when the dossier's `fetched_at` moved | nowhere, but a dossier with pages is a cache hit, so a replacement is not expected | 62 files; whether any was replaced is not measured; never pruned |

The ledger and verdict files are rewritten whole by their prune only (`tmp` + replace); the cache and the two research files are written by `tmp` + replace each time (`ipo.py:386-388`). The backup carries `data/ipo/` and `data/archive/`; it skips `market_cache` (`backup.py:68`).

## 5. When it runs

All three jobs are registered under `ipo.enabled` with `misfire_grace_time` 3,600 s and `coalesce`, in the scheduler's recording wrapper (`scheduler.py:554-617`, `_add_job`). **None skips an NSE holiday or a weekend**: IPO windows are for trading days, but the jobs run daily and read what NSE shows **[C]**.

| When (IST) | Job | What it does | Took **[M]** |
|---|---|---|---|
| daily 08:00 | `ipo_refresh_am` | lists, ladders of open issues, ledger, prune | 7 to 19 s |
| daily 17:45 | `ipo_refresh_pm` | the same, after NSE's 17:00 bid update; before Sunday's 18:00 review | 3 to 8 s |
| daily 19:00 | `ipo_deep_dive` | the sweep, at most 5 issues: T-1 first, then closed issues that lack their row, then the re-reads of stored ones, larger issues first in each (`deep_dive.py::candidates`); then the verdict prune | 42 s for one issue (29 Nov) |
| Sat 12:30 | the weekly discovery run | refreshes the cache again and takes up to 2 recent listings for deep dives (`core/discovery/__init__.py:136-145`); not recorded as an IPO job in `job_runs`. `POST /discovery/run` starts the same run (it did so on 2 Dec at 09:47) | |
| nightly 23:45 | `audit_nightly` | grades the IPO lane (M11) | |
| 06:30 | `ops_watchdog` | the two IPO checks and the gate milestone | |
| Mon to Fri 08:50, Sun 18:00 | brief, weekly review | read the cache and ledger for the IPO watch | |

A sweep shares 19:00 with `bhavcopy_daily_sync` on weekdays; they share no store (`scheduler.py:602`). Nothing else starts a refresh or a sweep (grep of `core/`, `services/`, `scripts/` **[C]**); `scripts/ipo_backfill.py` is the manual way to make the spine, and `scripts/ipo_post_close.py --write` the manual way to write a closed issue's missing verdict: run it clear of 08:00, 17:45 and 19:00, which write the same two ledgers.

## 6. Settings

Production runs `config.yaml` as it stands; no Railway variable has IPO in its name **[M]**. Names of the keys that exist: `TAVILY_API_KEY`, `TAVILY_API_KEY_1`, `TAVILY_API_KEY_2`, `SERPER_API_KEY`; **`SERPER_API_KEY_IPO` does not exist**, which is why GMP cannot run.

| Setting (`config.yaml` `ipo:` unless noted) | Value | What it changes | If the key is missing |
|---|---|---|---|
| `enabled` | true | the three jobs (`scheduler.py:563`, `:603`) | on (`base.py:1050`) |
| `refresh_hour` / `refresh_hour_live` / `refresh_minute_live` | 8 / 17 / 45 | the two refresh times (`scheduler.py:572-575`) | 8 / 17 / 45 |
| `bid_ladder_enabled`, `max_ladder_fetches` | true, 10 | one NSE call per open issue, at most 10 successful a pass; a failed read does not use the budget (`ipo.py:215-228`) | on, 10 |
| `signals_enabled`, `signal_retention_days` | true, 400 | the ledger and its prune | on, 400 |
| `cache_max_age_hours` | 48 | the watchdog's staleness limit | 48 |
| `gmp_enabled`, `gmp_min_sources`, `gmp_agreement_tolerance` | **false**, 2, 0.25 | GMP from a dedicated Serper key; `fetch_gmp` has **no caller** (`ipo_gmp.py:192`; grep **[C]**), so these three do nothing today | off, 2, 0.25 |
| `research_enabled`, `research_max_fetches`, `research_results_per_query`, `research_max_content_chars` | true, 6, 3, 6000 | one Tavily call per query kind, three pages each | on, 6, 3, 6000 |
| `research_min_sources`, `research_agreement_tolerance` | 2, 0.25 | a number needs two domains within 25% (`extract.py:354-390`) | 2, 0.25 |
| `research_extract_max_tokens`, `research_max_peers`, `_anchors`, `_proceeds`, `_flags` | 900, 5, 8, 5, 6 | the extraction prompt's caps | 900, 5, 8, 5, 6 |
| `demand_weights`, `demand_anchors` | qib 0.5, total 0.3, retail 0.2; anchors from 188 listings | the fitted index (`hype.py`) | **empty tables**: the index has no weights and goes dark (`base.py:1078-1084`) |
| `hype_weights`, `hype_anchors` | retail 0.35, skew 0.30, cut-off 0.20, **GMP 0.15 (never filled)**; cut-off and GMP anchors unfitted | the froth index | **empty tables**: the index goes dark |
| `substance_weights`, `substance_anchors` | five legs at 1.0; only `qib_x` fitted | the Substance index (`substance.py`) | **empty tables**: the index goes dark |
| `index_min_coverage` | 0.5 | an index resting on less is empty | 0.5 |
| `short_strong`, `short_weak`, `froth_high`, `quadrant_high` | 70, 30, 50, 50 | the lean's cuts and the grid's | 70, 30, 50, 50 |
| `short_cohorts`, `short_bands`, `short_bands_high_froth` | n 76, 47, 62; positive 92%, 72%, 34% | the history the basis sentence quotes; move a cut and these must be re-measured (`config.yaml` says so) | **empty**: the basis sentence quotes no hit-rate |
| `verdict_retention_days` | 1200 | the verdict prune | 1200 |
| `deep_dive_enabled`, `_hour`, `_minute`, `_lead_days`, `_max_issues` | true, 19, 0, 1, 5 | the sweep: slot T-1, cap per sweep | on, 19, 0, 1, 5 |
| `narrate_enabled`, `narrate_max_words`, `narrate_max_tokens` | true, 220, 600 | the note; off means the template | on, 220, 600 |
| `discovery.ipo_enabled`, `ipo_listing_window_days`, `ipo_max_deep_dives`, `ipo_lockin_warn_days`, `ipo_qib_weight` | true, 90, 2, 7, 3.0 | M6's use (the tracker, 2 dive slots, the flag window) | **off** (`base.py:1041`): M6's IPO stage does not run |
| `delivery.brief_max_ipos`, `weekly_max_ipos`, `brief_ipo_*`, `brief_ipo_size_tiers` | 3, 6, bands | what the brief and review show and how the demand label is cut | 3, 6; size tiers empty: the demand label falls back to the three scalar bands (`brief.py:418`) |
| `audit.ipo_lane_enabled`, `ipo_horizons_td` | true, [1, 5, 21, 63, 126, 252] | the lane; off or empty falls back to the default list (`outcomes.py:414-430`) | on; the default horizons |
| `config/milestones.yaml` `ipo_verdicts_visible_gate` | deadline 2027-03-31, `manual_confirmation` | stays pending until the owner deletes it; **past its deadline it re-sends a critical alert every 7 days** (file header) | n/a |

The model is the bulk one, `LLM_MODEL_BULK` (`extract.py:301`); production's calls show `deepseek/deepseek-v4-flash` **[M]**.

## 7. How it fails

"What alerts" means a message to the owner. `job_runs` holds a status; nothing reads it for an alert. The generic paths are two: a WARNING reaches `app_logs` and, as a new or regressed issue, the daily error-backlog notice; model-call failures feed the generic LLM alert.

| Failure | What happens | What alerts | Seen |
|---|---|---|---|
| **NSE's lists unreachable** (any of the three calls raises) | the old rows are kept; `degraded` true; **`fetched_at` is stamped now** (`ipo.py:327-332`, `:379-383`); no ladder, no ledger row; the job row says `failed` | no IPO-specific alert. The WARNING lands in `app_logs` and the generic error-backlog notice (`error_backlog_triaged`: once a day while a new or regressed issue is untriaged, `milestones.yaml:152-166`). The watchdog's `ipo_cache_fresh` reads `fetched_at`: reproduced, it stays satisfied **[L]**. The brief and M6 keep reading the last lists | 7 times, each on a Saturday, 18 Jul to 19 Sep; none since **[M]** |
| **An open issue's ladder cannot be read** | the previous ladder is carried forward and the row dedups; no new reading for that pass, gone for good; `partial` "bid ladders x of y" | the WARNING and the generic backlog notice only; `ipo_signals_accruing` fails only if an open issue has **no** snapshot ever (`checks.py:588-680`) | 28 `_req` failures on 21 to 23 Sep (before `job_runs`); 0 since |
| **NSE serves a 0.00 total** with no category rows | the total is dropped to unknown (`ipo_bids.py:125-141`, `ipo.py:110-111`); an unknown is not a zero | nothing | 0 shown: the 60 empty-ladder rows are more likely opening mornings [I] |
| **The 19:00 sweep does not run on T-1** | the issue gets no T-1 row; no later slot fits | nothing (the job row says `ok` or `partial`) | once, 23 to 24 Sep: one issue has a post-close row and no T-1 row, on the day of 20 ladder failures **[I]** |
| **An issue leaves `current` before the sweep of T+1** | the sweep takes its dates from the ledgers and writes the row; 14 days after the close it stops and counts `not_listed_in_14_days` | nothing needed | common: 17 of 39 issues closed from 24 Sep to 9 Dec had no row while the sweep read the cache alone **[M]** |
| **The close day's 17:45 refresh fails** | the ledger's last book is from before the close; the sweep asks NSE once for the final one. No answer, or a book stamped before 17:00 of the close day: no row, and the next evening asks again, for 14 days | the job row says `partial`, "N without a final book", and its witness gets a fail ping ([runbook](M12-witness-runbook.md)) | 3 and 4 Dec: three refreshes in a row failed |
| **Tavily unconfigured, dead or empty** | the dossier is degraded, nothing is cached (an outage must not poison the window); the extraction is skipped; the verdict rests on the ledger alone, and a later sweep tries again (`research.py:109-123`, `:198-207`) | nothing | `degraded` 0 of 31 dossiers |
| **The model provider fails** | an unread page counts as nothing; a call whose pages all fail leaves no extraction cache and the next sweep asks again; the narration falls back to the template | no IPO-specific alert; `llm_calls` has the rows, and ten failures in a row or a credits refusal raise the generic LLM alert (`ops_alerts.py:83-110`) | 22 Oct: 34 extraction and 2 narration calls ("User not found."), the same incident as M7's |
| **The narration is rejected** (a number not in the facts, an empty reply, advice words) | the template is stored instead, from the same facts (`narrate.py:325-341`, `:512-546`) | a WARNING in `app_logs` only | 5 of 51 rows |
| **A ledger or verdict line cannot be parsed** | reads skip it; appends continue; the prune and the history rewrite refuse (`LedgerIntegrityError`) and the caller logs a WARNING | the WARNING only | 0 unparseable lines |
| **The history spine is absent** | `listing_facts` falls to the cache; an issue off NSE's lists is `awaiting_listing` for good, and the 126 and 252-day grades cannot be reached once the cache forgets the listing | nothing | no spine; 1 evidenced issue is on none of NSE's lists 33 days after its close |
| **The 180-day lock-in** | the flag cannot fire (section 1.2: the cache holds 120 days) | n/a | B-171 |
| **The volume is full** | an append raises: caught and logged in the refresh (`ipo.py:289`) and counted as an error in the sweep (`deep_dive.py:286-288`) | the job row goes `partial` or `failed`; nothing else | 4,051 of 4,614 MB free |

The gate's own risk is in section 9: a milestone left standing past its deadline (31 Mar 2027) alerts the owner every 7 days until it is deleted or re-dated.

## 8. Check it in production

`railway ssh` from the StockAgent folder, read-only, at the owner's standing word (CLAUDE.md section 9). The script, with its output of 2 Dec, is `analysis_data/mod8-reads-1202/m8_checks.sh` (git-ignored; each part is a short Python read with logging off, SQLite `mode=ro`, no product module imported). They print counts and dates; the symbol mask of probes 3 and 4 and of check 7 lets 1 to 3-letter symbols through: widen it to `{2,}` before the next run.

| # | Check | Healthy looks like | 2 Dec **[M]** |
|---|---|---|---|
| 1 | the cache: `fetched_at` age, `degraded`, rows by list, past rows without a date, oldest listing | age under 18 h; `degraded` False; oldest listing under 120 days | 5.1 h; False; 3 / 2 / 73; 3 undated; 112 d |
| 2 | `job_runs` for the three jobs, newest 9, and the count by status | `ok`; `partial` or `failed` is a missed reading | 10 rows, all `ok` |
| 3 | the ledger: rows, symbols, newest row, open issues with no row | none missing; the newest row from the last refresh that changed a book | 267 rows, 68 symbols, 0 missing |
| 4 | the verdict store: rows, keys, newest write, keys whose newest row is evidenced, keys with only a T-1 row | a new row the evening after each close. `python -m scripts.ipo_post_close` (a dry run) names every closed issue whose newest row is not on a final book: `due` 0 after that evening's sweep | 51 rows, 31 keys, newest 29 Nov; **21 evidenced, 10 T-1-only** |
| 5 | the audit lane: rows by horizon and by `correct` | day 1, 5, 21 rows for each listed issue; horizons 63 from late Dec | 29 / 27 / 23; True 9, False 5, None 65 |
| 6 | the two model callers, last 7 days | failed 0 | 17 calls on 29 Nov, 0 failed |
| 7 | the IPO code's warnings since 30 Nov (`app_logs`) | none | none |
| 8 | the scheduler's IPO lines in the console archive | `degraded=False`, `ladders=x/x`; the sweep's `no_final_book=0`, and its `skipped` names `not_listed_in_14_days` only for a withdrawn issue | 30 Nov to 2 Dec: all `degraded=False`; `no_close_date` 72 to 73 (every `past` row) |
| 9 | Tavily's month counter; folder sizes | Tavily under 1,000; the folder growing slowly | 88 of 1,000; 1.54 MB; `data/archive/ipo` empty |

The watchdog's own two IPO checks run in the product at 06:30 (`ops_watchdog`); their verdict is in the watch report, which this deep dive did not read. The reproduction behind B-167 ran the real `ipo_cache_fresh` on the build box against a temporary cache whose NSE read had failed: it passed.

## 9. Open questions

Each is a BACKLOG entry, except the owner's own call at the end.

- **B-167: a dead feed or a failed sweep raises no IPO alert.** (a) A refresh whose three NSE calls all failed stamps a fresh `fetched_at` (reproduced), so `ipo_cache_fresh` passes. (b) `_ipo_refresh_job` and `_ipo_deep_dive_job` return a status and call no `alert_job_*`; the scheduler's crash alert needs a job that raises (`scheduler.py:696-706`). (c) `ipo_signals_accruing` passes when any snapshot ever exists for an open issue. (d) A missed T-1 sweep cannot be re-run (seen once, 23 Sep). (e) A sweep that finds an issue closed and vanished is `ok` with 0 due. (f) What does reach the owner is generic: the error-backlog notice for a WARNING, the LLM alert for model failures. Seen: 7 stale-cache warnings, 28 ladder failures in 2026. Fix: stamp `fetched_at` only on a good read (or add `last_good_at`), a watchdog check on `job_runs`, and a gap line when a closed issue is in the ledger and has no post-close row.
- **B-168: closed issues without the post-close row. Fixed by FIX-063** (section 1, point 3): the sweep takes a closed issue's dates from the ledgers too, judges it on a final book only, and the missed rows are rebuilt by `scripts/ipo_post_close.py`.
- **B-169: the 126 and 252-day grades cannot be reached on production.** No spine on the volume and a cache that forgets a listing after 120 days: the first verdicts' issues listed about 29 Sep 2026 [I], their 126th session falls in late March or early April 2027 (126 sessions is about 176 days, more with holidays), and the cache forgets a listing 120 days after it, in late January 2027. Where the spine lives and whether to put a copy on the volume is the open part; cheaper, the lane's own day-1 row already keeps the listing date (`graded_on`) and the issue price (`entry_close`, `outcomes.py:555-566`), so the later horizons could read those.
- **B-170: legs production never fills.** The QIB sub-rows (`fii`, `dom_fi`, `mutual_fund`) are 0 of 207 in the combined ladder: the recorded payload gives them a bid quantity and a blank multiple (`test_ipo_bids.py:13-16`), and the reader takes multiples only, so `mutual_fund_x` (a Substance leg) is dark by construction; `fii_x` and `dom_fi_x` are captured, never scored (`hype.py:46-48`), and the NSE-only ladder's two were not measured. `gmp` and `news_volume` are 0 of 267, `ofs_share` 0 of 51, `peer_pe_discount` 1 of 51, `pat_growth` missing in 8, `revenue_growth` in 22: of five equal legs only `qib_x`, `pat_growth` and `revenue_growth` are ever read, so a row missing one has coverage 0.4 and no index. The open choice is whether to store shares bid for the sub-rows (`substance.py:25-30` says so) or drop the leg.
- **B-171: the 180-day lock-in flag cannot fire.** `upcoming_lockin_alerts` looks back 200 days (`ipo_tracker.py:151-185`) but the cache's `past` list holds 120.
- **The owner's call: the verdict gate** (`ipo_verdicts_visible_gate`, 31 Mar 2027: the owner moved it on 10 Dec and asked for B-168 first). `python -m scripts.ipo_post_close --tally` prints the count. What the forward rows showed on 2 Dec, counts only: 15 evidenced claims, 14 gradable at day 1 (the 15th, a weak lean, is on none of NSE's lists). **Strong:** 4 of 4 listed at or above the issue price. **Weak:** 5 of 10 listed below it. At day 1 the benchmark leg is zero (the lane's exit day is the listing day, `outcomes.py:544`; `benchmark.py:178-183`), so "excess" here is the listing-day return on the issue price, the same measure as the history behind `short_cohorts` (positive: strong 92%, weak 34%, so 66% below). 14 claims are too few for a rate. The entry stays pending, and alerts weekly after its deadline; the verdicts stay dark until it is judged.
- **Smaller notes, not entries.** The T-1 lean is weak in 29 of 30 rows (the QIBs bid on the last day), which the design says (`verdict.py:26-32`): the T-1 slot's value is the sourced note, and the gate does not count it. The lock-in dates count from the listing date; the regulation counts from allotment, a few days earlier **[I]**: check before anyone acts on the flag. `ipo_verdicts.jsonl`'s docstring says the watchdog may read it (`verdicts.py:3-5`); it does not. `manual_capture_2026-08-13.json` is an orphan to delete or keep. At the later horizons the lane's return runs from the issue price but its benchmark from the listing day (`outcomes.py:549-550`), so their "excess" is not a like-for-like figure; they claim nothing today.
