# M7 Company events: deep dive

Card [MOD-7](../planning/PI-2026-09/stories/MOD-7.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on 2 Dec 2026, after that morning's 08:15 run: production (commit `040f217`, live since 04:12 IST, Railway deploy `b8643fd5`), Railway's saved logs of 30 Oct to 30 Nov (git-ignored, on the build box) and the console archive on the volume (30 Nov onward). Counts, dates, hours, status words and setting names only: no ticker, price, money figure, user id or event text was printed |
| **[C]** | Read from the code at `1b25060` (main). Production runs `040f217`; the two differ in no file of M7 or of its readers in section 2 (`git diff --stat 040f217 1b25060` over them is empty **[L]**; what differs is SHADOW-1's setting, FIX-047's helper in `scheduler.py` outside the feed's job, and discovery files), so what is read here is what runs |
| **[L]** | Reproduced on the build box with the real function; no model or network call |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

**The newest run measured is Wed 2 Dec 08:15** (the 54th). Its 18:30 run had not happened. PR-037's
catch-up ended at 11:40 the same day, after that run: the shelf then went from 39 to 45 active ideas,
so the nine ideas it added are first tracked at 18:30, and the coverage counts in 1.3 for "shelf" are
of the shelf as it stands now, not as the 08:15 run saw it (11 shelf-only stocks then, 18 now).

## Read this first

M7 keeps a dated, sourced record of what happened to each company the product tracks: results,
orders, rating changes, regulatory action, and from NSE's disclosure lists insider trades, big stake
changes, promoter pledges and quarterly shareholding. It buys nothing. It is an input: the exit rule
reads its negative events (M5), the investment case reads it to challenge a holding's pillars (M5),
the morning brief's "Your stocks" and `GET /events/{symbol}` show it, and the weekly screen (M6)
borrows its parsers. Four things hold the rest together.

1. **Two runs a day, about seven minutes each, and the run never raises.** At 08:15 and 18:30 on
   NSE trading days the feed visits up to 90 stocks, held first, then watched, then the shelf's
   active ideas (`feed.py:92-122`, `:263-281`). A run took 5.8 to 8.1 minutes in the newest 14
   **[M]**. Per stock it reads NSE's announcements and board meetings, four NSE disclosure lists and
   one news search, sends the **new** items to a model (`events.model`) that types them, and stores each item once
   (`feed.py:333-425`). A source that fails is skipped and asked again next run; the run's own failure
   is caught and written into its record (`feed.py:233-260`).
2. **The model's reading of an NSE filing is an input to a sale.** An event can count against a
   holding only from NSE (`advisor.py::CASE_EVENT_SOURCES`): an announcement, a board
   meeting or a disclosure. News never can. The evidence exit rule, live in production
   (`advisor.exit_rule: evidence`, `config.yaml:646`; switched on 14 Nov, PR-015, and recorded in the rows from 20 Nov **[M]**), sells on any **high-materiality negative** NSE
   event of the last 5 sessions once the stock has been held 10 sessions, and on one of its first days, which
   is kept until then (`exit_shadow.py::recent_negative_events`; `advisor.py::case_broken_reasons`). For an announcement, "negative" and "high" are the model's
   words; each stored event names its model (`classifier`). They are not enough: NSE's own words must also name a
   thing to sell on, such as the auditor or the chief executive leaving (`sale_kinds.py`; `exit_shadow.py::what_sells`), else the filing is
   watched. One event filed twice is told once (`sale_kinds.py::same_event`): words only, no sale rests on it. News
   filed before the purchase never sells, but the same news filed again after it can. 17 announcements and 1 SAST filing read high and negative in
   six weeks; 9 events reached the exit shadow, in 24 rows for 7 stocks. The 8 rows that say SWITCH were all
   made in `shadow` mode, where the old rule acts; the 9 rows made in `evidence` mode say HOLD (8) or ADD (1).
   So no NSE label had sold a holding by 2 Dec **[M]**; two did after (EMCURE 7 Dec, MOTILALOFS 16 Dec), and
   neither filing may sell now (TECHNICAL_DESIGN section 6 has the kinds). Those labels were the bulk tier's
   (`deepseek/deepseek-v4-flash`). **Changed by PR-012 (10 Dec):** a bench on 153 labelled items chose
   `deepseek/deepseek-v4.1-flash-1017`; MODEL-1 (23 Dec) moved it to
   `deepseek/deepseek-v4.1-flash-1214`, level on the same items (section 7).
3. **The news search reaches only the first 30 stocks, the same ones in both runs** (unless the 17:47
   pipeline changed the holdings between them). A run may spend 30 of the day's 60 searches (`feed.py:283-288`), in the order held, watched, shelf (`feed.py:92-122`, `:299`).
   `portfolio.max_holdings` is 30 (`config.yaml:551`): on 1 Dec at 18:30 the held group reached 30, so
   since then every search goes to a holding and the 28 other searchable stocks get filings and
   disclosures but no news (a 29th, TATAMOTORS, is skipped altogether) **[M]**. News cannot sell; it feeds the brief and the pillar challenges.
   B-163.
4. **A degraded feed has no alarm.** The 18 runs from 16 to 27 Nov were all `partial`: every run
   refused the insider and shareholding documents of some stocks at the host check (about 5 stocks a run
   from 16 to 20 Nov, 31 to 32 from 23 Nov as the tracked set grew), so no insider or shareholding event
   could be stored for them (330 documents refused in all). A refusal logs nothing and no check reads the
   feed's record. It was found through the weekly screen, not through the feed, and fixed by FIX-036
   (28 Nov, live 30 Nov); the five runs since are `ok` **[M]**. The scheduler's crash alert needs a job
   that raises, and this one never does. Two weaker signals exist: a WARNING line reaches the owner
   only through the error backlog's daily notice, and the morning brief adds one line when the newest
   run was `partial` (`brief.py:986-987`), which every brief of those 12 days would have shown **[I]**
   (section 7). B-164.

**What this deep dive found, each a BACKLOG entry** (nothing reaches a buy, sell, size or grade that
today it did not; no code changed):

| Entry | In one line | Reaches money? |
|---|---|---|
| **B-163** | A news search reaches the first 30 stocks in held, watched, shelf order, the same ones in both runs unless holdings changed. Since 1 Dec 18:30 that is the 30 holdings; watched and shelf stocks get no news. The 18 shelf-only stocks have 4 news events in all | no (news cannot sell; the brief and the API show less) |
| **B-164** | A degraded or dead feed raises no alarm (a one-line hint in the brief aside): 18 `partial` runs in a row went unnoticed for 12 days; the exit rule cannot tell "no negative event" from "the feed did not run"; the run record counts events stored, not rows read, so "0 pledge events in 54 runs" cannot be told from a dead endpoint | latent (a silent gap in the evidence rule's input; a gap leans toward not selling) |
| **B-165** | What is the 18:30 run for? It stored 624 of the 1,326 events, but on the scheduled path nothing reads the store between 18:30 and 08:15 except the API, and the 08:15 run would store the same items (two manual paths do read it, section 5); it costs 30 searches and about 14 model calls a trading day | no (cost and a choice) |
| **B-166** | An unreadable shareholding quarter is cached as unread and never fetched again, so that quarter's FII, DII and fund figures are lost for good; 3 of 145 quarters today | latent (an ownership event can be high and negative, `disclosures.py:830-831`) |
| PR-012 (card) | As read on 2 Dec, the label that can sell had not been benched; the bench ran on 9 Dec and chose the model (section 7) | latent |

Also measured and recorded below: no run has failed or hit the symbol cap; 0 `nse_failed` rows in 54
runs; the classifier's 22 failures were one run on 22 Oct (the provider answered "User not found.");
the store is 0.86 MB; 22 of its 77 stock files belong to stocks no longer tracked; and TATAMOTORS is
skipped for identity in all 54 runs.

## 1. In one tree

```
M7 Company events: record what happened to each tracked company
└── 7.1 Company-event feed ... run_event_feed: which stocks, which items, typed, stored once
    ├── stocks ............... held, watched, shelf (feed.py:92-122), cap 90
    ├── sources .............. NSE announcements, board meetings (sources.py), news (Serper),
    │                          four NSE disclosure lists (disclosures.py, nse_disclosures.py)
    ├── typing ............... one model call (events.model) per 12 items, grounded (classify.py);
    │                          disclosures typed by fixed rules, no model
    ├── what may sell ........ NSE's own words of an announcement, no model (sale_kinds.py; read by M5)
    ├── store ................ data/events/<SYMBOL>.jsonl, state.json, runs.jsonl, ownership/
    └── readers .............. exit rule, case review (M5), brief (M9), GET /events
        (the weekly screen, M6, borrows M7's parsers but reads no stored event)
```

TREES.md and the curated map (`M07-events.yaml`) have the flow. What follows is what they do not show.

### 1.1 One run, in time

```
08:15 (or 18:30) IST, Mon-Fri, not on an NSE holiday        scheduler.py:1900-1950
├── tracked_symbols: every active user's holdings, watchlist, then the active shelf          feed.py:92-122
│   each stock once, sorted inside its group; invalid names and identity-unresolved ones
│   (TATAMOTORS in all 54 runs) are named in the record and left out                         :268-277
├── cap 90, then the news budget: min(60 - used today, ceil(60/2)) = 30 a run                :278-288
├── one NSE client for the run                                                               :293-297
├── for each stock (a 0.5 s pause after each NSE call; the run takes about 7 minutes [M])                :299-305
│   ├── announcements (7-day window) + board meetings; a row naming another code is dropped    nse_announcements.py:313-352;
│   │                                                                                           sources.py:143-145, :180-182
│   ├── the four disclosure lists the settings allow (insider, SAST, pledge, shareholding)    nse_disclosures.py:143-163
│   ├── one news search while this run's budget lasts; an HTTP 400 ends the run's searches      feed.py:349-357
│   ├── the clock is read once now: every time below is against it                             :360
│   ├── items: announcements, board meetings, news that names the company                      sources.py:135-284
│   ├── new = not stored and not on the 30-day "not about this company" list; newest first, 24  :386-393
│   ├── classifier: one call per 12 new items; drop the ungrounded; store the rest             :398-418
│   └── disclosures typed by rules; each new insider filing's XBRL read (10 a stock); a
│       quarter's shareholding XBRL read once and kept                                         :421-425, :428-530
├── state.json written (in a finally), then the dossier ingestor for each stock with a new
│   qualifying filing (results, earnings, call, guidance, presentation, investor meet,
│   analyst, dividend, board-meeting outcome: `event_ingestor.py:45-48`) that is a managed stock          :306-313, :546-567
└── status: partial if any NSE, news, model or disclosure failure; run record appended        :314-315, :256-259
```

A run is not locked against another: no route or script starts the feed, so the only starters are the
two scheduled jobs (grep over `core/`, `services/`, `scripts/`) **[C]**.

### 1.2 Reading an NSE time: three rules worth knowing

- **The date is when NSE published it, never when we fetched it.** An announcement's `an_dt`, a board
  meeting's filing time (never its meeting day), a news article's Serper age counted back from the
  stock's own fetch (`sources.py:1-50`, `:135-241`). An article gets a date, not a time: all 537 news
  events have a date-only `published_at`, all 789 NSE ones (filings and disclosures) a date and time **[M]**.
- **A time ahead of the clock is left for a later run.** A filing timed more than 10 minutes after
  the fetch is counted (`nse_rows_ahead`) and not stored (`sources.py:115-118`). 0 in 54 runs **[M]**.
- **Decision-clock rule (FIX-031).** The 16:30 job on day T reviews session D, the trading day
  before, at D's 15:30 close (`scheduler.py:999`). An event counts for D only if published before
  D's close, and keeps counting for 5 closes (`exit_shadow.py:186-218`); one published after the buy also counts
  while `case_broken` waits, then for 5 closes from session 10. A date-only article counts as
  made at its day's close (`:169-183`). Reproduced **[L]**: an event published 18:45 on Mon 9 Nov
  counts for the review of Wed 11 Nov (Tue 10 Nov was a holiday) and not Mon 9 Nov; one at 15:29 counts
  for both. So on the scheduled path every NSE filing published before D's close is already stored when T's
  16:30 job reads it, by the 08:15 run of T (its 7-day filing window reaches back far enough). News depends
  on the 24-hour window and the top 5. Two manual paths read later: the owner's `POST /portfolio/run-advisor`
  after 15:30 reviews session T itself (`portfolio_api.py:578-616`), and a manual add writes its case with
  `as_of` now (`portfolio_api.py:212-236`, `cases.py:1057-1060`); both can see what only the 18:30 run stored.

### 1.3 The figures **[M]**

| | |
|---|---|
| Runs on file | 54, 22 Oct 18:30 to 2 Dec 08:15; 27 morning, 27 evening; none on a weekend; the two weekdays with none are 10 and 24 Nov (NSE holidays [I]) |
| Status | 34 `ok`, 20 `partial`, 0 `failed`. Partial: 22 Oct pm (the model provider's "User not found." on all 22 calls), 30 Oct pm (one SAST list), and the 18 runs of 16 to 27 Nov (documents refused) |
| Run time | 5.8 to 8.1 minutes (newest 14) |
| Stocks | 59 tracked on 2 Dec 08:15 (30 held, 18 watched, 11 shelf-only), 58 used, 1 skipped (TATAMOTORS, identity); never over the cap of 90; the high was 63 |
| Items | 6,672 fetched, 1,509 new, 0 cut by the 24-a-stock cap; 105 judged "not about this company" |
| Typing | 716 calls (694 ok, 22 failed), 1,278 events stored, 37 dropped as ungrounded, 0 invalid, 0 duplicate |
| Disclosures | 48 events: 31 ownership, 10 deal, 7 insider, **0 pledge**; 482 documents fetched, 330 refused (all 16 to 27 Nov), 3 unreadable, 0 over the cap of 10 |
| News | 1,595 searches, 1,300 articles returned (0.8 a search; 5 asked for), 10 dropped as redirect links (FIX-021), 659 for not naming the company, so at most 631 kept; 537 news events stored |
| Store | 77 stock files, 1,326 events (537 news, 720 NSE announcements, 21 board meetings, 31 ownership, 10 deal, 7 insider), 0.86 MB; median 9 events a file, most 72 |
| What the events say | direction: 866 neutral, 347 positive, 113 negative; materiality: 612 low, 358 medium, 356 high; category: 664 `other` (half), 175 results, 115 corporate action, 91 deal, 84 regulatory |
| High and negative | 71: 53 news, 17 NSE announcements, 1 SAST filing; 24 stocks; the 18 from NSE can sell |

The store holds the stocks as they were tracked over six weeks. Coverage of the stocks tracked **now**:

| Group | Stocks | With any event | With one in the last 7 days | With a news event | Events (news) |
|---|---|---|---|---|---|
| Held | 30 | 30 | 27 | 26 | 445 (200) |
| Watched only | 18 | 17 | 14 | 17 | 668 (307) |
| Shelf only | 18 | 8 | 8 | 2 | 52 (4) |

The watched stocks' news is from the weeks the held group was smaller (11 on 23 Nov); it stops
growing from 1 Dec 18:30 (section 7). 11 tracked stocks have no file yet; nine of them are probably the ideas
the catch-up added on 2 Dec [I].

## 2. Data it keeps

All on the volume (`/app/data`), so it survives a redeploy. **No user is in any of it** (the store
holds market facts; `store.py:1-22`).

| Path | One row is | Written by | Read by | Size now **[M]** |
|---|---|---|---|---|
| `data/events/<SYMBOL>.jsonl` | one `CompanyEvent`, appended once per source item (`schemas/events.py:54-77`) | the feed (`store.py:86-106`), under `data/events/.lock` | each beside the other promoters' filings (`disclosures.py::beside_other_promoters`): the exit rule (`exit_shadow.py:467-515`), the case bundle and pillar review (`cases.py:398-410`, `:415-440`, `:899-950`; `pipeline.py:495-520`), the brief (`brief.py:840-930`), `GET /events/{symbol}`; as it was filed: `scripts/explain_trades.py:44-50` | 77 files, 1,326 lines, 0.86 MB |
| `data/events/state.json` | `{queries: {day, used}, seen: {symbol: {item id: day}}}`: today's search count and the items the model called "not about this company" | the feed, at the end of a run (`store.py:136-148`) | the next run | 0.004 MB; 30 searches used today, 89 items on the list for 33 stocks |
| `data/events/runs.jsonl` | one run's record, 45 keys (`feed.py:212-230`), appended at the end of a run | the feed (`store.py:178-182`) | the brief's "has the feed run since the last brief" (`brief.py:733-758`) | 54 lines, 0.087 MB |
| `data/events/ownership/<SYMBOL>.json` | `{quarter end: {fii, dii, mf, read}}`, the newest 8 quarters | the feed (`store.py:164-176`) | the feed (a quarter's XBRL is fetched once) | 71 files, 0.011 MB; 2 or 3 quarters each, 3 of 145 unread |
| `data/archive/events/ownership/<SYMBOL>.dropped.jsonl` | a quarter the trim dropped | `save_ownership` (LOG-2 step C1) | nothing | **absent**: no file has passed 8 quarters |
| `data/scheduler_job_outcomes.json` | the last run of each job, with its `detail` (`scheduler.py:1925-1947`) | the scheduler | `GET /scheduler/status` | not read |
| `telemetry.db` `job_runs`, `llm_calls`, `app_logs` | see section 3 | | | |

What one event holds (`schemas/events.py:54-77`): `id` (the source item's identity: `nse:<seq_id>`,
`nsebm:<hash>`, `news:<hash of the URL>`, `nsepit:<appId>`, `nsesast:<id>`, `nsepledge:<id>`,
`nseshp:<quarter end>`), `symbol` (the app's, never the model's), `what` (one sentence: at most 280
characters from the model, `classify.py:48`; a rule's sentence is longer, 431 at most **[M]**),
`category`, `direction`, `materiality`, `source`, `source_url`, `title`, `published_at`/`published_raw`,
`occurred_from`/`occurred_to` and `facts` (a disclosure's figures), `fetched_at`, `classifier` (the
model's name, or `rules`). All 1,326 stored events have a `published_at` **[M]**.

**Who else leans on M7's code, not its data.** The weekly screen's insider signal (M6) imports
`insider_id`, `market_net`, `parse_pit_xml`, `quarters_from_list`, `is_revision`, `Trade`,
`MPS_PROMOTER_CAP` and `nse_stamp` from M7 (`discovery/insider.py:67-71`), and the pledge guard uses `pledged_share_of_promoter`
(`discovery/guards.py:51`). A change to `core/events/disclosures.py` or `sources.py` changes the
screen. The dossier ingestor (M4.4) is started by the feed (`feed.py:198-200`) and is the other
way out of M7: it fetches NSE itself and makes its own model calls, under the caller
`event_ingestor`, not `company_events`.

**Backup.** `data/events` is not in the backup's excluded folders (`backup.py:68`), so the nightly
archive carries it **[C]**.

**Growth.** The store grew 0.86 MB in six weeks and `runs.jsonl` 0.087 MB: about 7 MB and 1 MB a year **[I]**,
against 4,051 MB free on the volume **[M]**. A stock's file is read whole for each check (`store.py:65-84`),
which is cheap at 72 lines.

## 3. Logs it writes

The console is kept (LOG-1): the archive on the volume holds every INFO and above line from 30 Nov.
What is lost is what the feed never wrote.

| Log | What | Survives a redeploy? | Where to read it |
|---|---|---|---|
| **Console, INFO** | the run line (`[events] am run: N of N stocks, N new items, ... status ok`, `feed.py:324`), the search-usage line (`:319`), one `[events] SYM: same-day ingestion under <sector> -> N` per stock (`:566`), the scheduler's banner and the holiday skip (`scheduler.py:1914`, `:1917`) | yes, from 30 Nov (console archive); Railway's saved logs hold 30 Oct to 30 Nov on the build box | `data/logs/console/<date>.log[.gz]`: 25 feed lines in the three files of 30 Nov to 2 Dec; 138 in the saved logs of 30 Oct to 30 Nov, all INFO **[M]** |
| **Console, WARNING and ERROR** | classifier call failed or not JSON (`classify.py:155`, `:160`); NSE client unavailable (`feed.py:296`); one stock skipped (`:304`, with its traceback); the run failed (`:253`, ERROR); managed list unreadable, ingestion failed (`:553`, `:564`); an unreadable store line or file (`store.py:80`, `:127`, `:160`); the NSE fetchers' failures (`nse_announcements.py:347`, `nse_disclosures.py:67`, `:139`); Serper's (`serper_errors`) | yes | the same; also `telemetry.db` `app_logs`, **WARNING and above only**: 22 rows with the `[events]` prefix ever, all on 22 Oct 18:30 (`classifier call failed ... 'User not found.'`), none since; the 30 Oct SAST list failure logged under `[nse_disclosures]` and was not counted **[M]** |
| **`runs.jsonl`** | the whole record of a run, 45 keys (counts and lists): which stocks were skipped and why (`identity_skipped`), which failed (`nse_failed`, `disclosures_failed`: stocks named), the groups, searches, calls, what was stored and dropped, the dossier ingestions | yes | `data/events/runs.jsonl` |
| **`job_runs`** (telemetry) | one row a run: status and `produced {symbols, events}`; `expected` is empty (`scheduler.py:1942-1947`) | yes | `telemetry.db`, from 29 Nov: 5 rows, all `ok` **[M]** |
| **`llm_calls`** (telemetry) | one row a classifier call, caller `company_events`: tokens, latency, success | yes | 716 rows since 22 Oct (694 ok, 22 failed); 401,318 tokens in, 93,161 out; mean 2.0 s; one model, `deepseek/deepseek-v4-flash` (the bulk tier, before `events.model`); 157 of 2,070 calls in the last 7 days **[M]** |
| **`scheduler_job_outcomes.json`** | the last run of each job, with a `detail` of 14 fields | yes (a file on the volume) | `GET /scheduler/status` |
| **Serper's counter** | `record_call("serper")` after each successful search (`news.py:234`), which the run's line prints | yes (`api_usage`) | the month's count: 30, 366 and 481 in the last three runs (the jump on 1 Dec is the monthly forecast's searches [I]) **[M]** |

**What is lost.** A run killed by a restart leaves no record: `runs.jsonl` and `state.json` are
written after the stock loop (`feed.py:306-310`, `:256-259`), though every event stored before the kill
stays (the store appends per batch) **[C]**. A failure the feed counts without naming stays a count
(`items_unrelated`, `events_ungrounded`: which items is not kept; the dropped answer's text is not
kept either). The per-run list of **rows read** is not kept for any source, only what was stored
(`disclosures_stored`), which is why "0 pledge events" is unreadable (B-164). No `print()` is in M7's
code **[C]**.

## 4. What it deletes

The feed deletes nothing from the store: no `unlink`, `rmtree`, truncate or rename is in `core/events/`
(grep **[C]**), and nothing else writes to `data/events` (grep). Three things are written over or
trimmed; each is checked against [DELETIONS.md](DELETIONS.md).

| What | Where | Rule | Kept first? | In LOG-2's list? |
|---|---|---|---|---|
| The "not about this company" list, and a stock with none left | `state.json`, `store.py:136-148` | an item older than `events.seen_days` (30) is dropped each run; the file is written over (atomic) | no: bookkeeping. The only cost of a lost entry is one more model call asking again; the 30-day edge shows in the file (seen dates 2 Nov to 2 Dec) **[M]** | yes: "Working memory" row and the "Bookkeeping" row. The "Working memory" row's cite `events/store.py:130` was stale, now `:138-143`: **corrected** |
| A stock's shareholding quarters past the newest 8, or a quarter read again | `ownership/<SYMBOL>.json`, `store.py:164-176` | newest 8 kept | **yes** (LOG-2 C1): appended to `data/archive/events/ownership/<SYMBOL>.dropped.jsonl` first; when that fails the file is not rewritten (`record_archive.keep_before_rewrite`, `record_archive.py:289`) | yes: the "Trims" row. Its cite `store.py:158` was stale, now `:164-176`: **corrected**. Not yet reached: 3 quarters a stock at most **[M]** |
| `state.json` and each `ownership/<SYMBOL>.json`, rewritten whole | `atomic_write_json` | every save | the quarters: C1 above. `state.json`: no | yes (as above) |

**The store itself has no retention** (KT section 4, last limit): no event, no `runs.jsonl` line, and
no stock file is ever removed, including the 22 files of stocks no longer tracked **[M]**. That is the
deletion policy LOG-2 asks for, and the growth is small (section 2). Nothing in M7 is missing from
LOG-2's inventory.

## 5. When it runs

| Job | When | What starts it | Gate |
|---|---|---|---|
| `company_events_am` | Mon-Fri 08:15 IST | the scheduler (`scheduler.py:374-401`; `misfire_grace_time=1800`, `coalesce=True`) | `events.enabled`; skipped (`skipped_by_gate`) on a day that is not an NSE trading day (`:1913-1916`) |
| `company_events_pm` | Mon-Fri 18:30 IST | the same | the same |
| the dossier ingestor, from inside a run | when a run stores a new qualifying NSE announcement (results, earnings, concall, guidance, presentation, investor meet, analyst, dividend, board-meeting outcome, financial statement: `event_ingestor.py:45-48`) for a managed stock | `feed.py:312-313`, `:546-567` | `events.ingest_on_results`; `rl.event_ingest_enabled` (default true; no variable set **[M]**) |
| readers | 08:50 brief; 16:30 review and the pipeline after it (about 17:47, M5); any `GET /events/{symbol}` | | |

```
Mon 08:15 ──► feed ──► 08:50 brief reads events since the last brief (Mon's covers Fri evening to Mon)
              ...
Tue 16:30 ──► review of session Mon, at Mon's 15:30 close ──► pipeline ~17:47: exit rule reads
              every stored event published before Mon's close (the 08:15 Tue run stored them)
Tue 18:30 ──► feed again: stores Tue's filings; on the scheduled path nothing reads them until
              Wed 08:50 / Wed 16:30, and Wed 08:15 would have stored the same items
```

**Weekends and holidays.** No run on Saturday or Sunday: Monday's 08:15 reaches Friday's filings by the
7-day window, but news only 24 hours back (`events.news_recency: qdr:d`), so weekend news is missed
(KT section 4 limit). 7 NSE announcements were published on a Sunday and 53 on a Saturday **[M]**; they
are stored on the Monday. Each NSE holiday is a day without a run (the two weekdays with none
are 10 and 24 Nov **[M]**).

**Why two runs.** The evening run was set "after the close and the 16:30 review" (`config.yaml:741`).
By the decision-clock rule in 1.2 the scheduled exit rule does not need it, the brief does not need it (the
08:15 run precedes the 08:50 brief), and the news window overlaps (B-165). It is the backup when the
morning run fails (also for one stock's failed source or one failed model batch, which the next run asks
again), and it makes the API fresher in the evening. What reads its events earlier than the morning run
would have stored them: the owner's manual advisor run after 15:30, a manual add's case, `GET /events` and
`scripts/explain_trades.py`. Dropping it would put about twice the items through each run against the
24-a-stock cap.

## 6. Settings

`config.yaml:737-757`. No `EVENTS_*` variable is set on Railway's service (read from the container's
environment names, and the variable list by name **[M]**), so production runs the file's values.

| Setting | File | Fallback in `base.py` | What it changes |
|---|---|---|---|
| `events.enabled` | true | false (`:1016`) | the feed and its two jobs; off: `status disabled`, no job registered (`scheduler.py:378`) |
| `events.morning` / `evening` | 08:15 / 18:30 | same | the two cron times; an invalid one logs and that job is not scheduled (`:395`) |
| `events.max_symbols` | 90 | 60 | stocks per run, held first (PR-036). 59 tracked, 63 at most **[M]** |
| `events.news_queries_per_day` | 60 | 60 | the day's searches; a run takes `min(60 - used, 30)`. It is the whole of the feed's Serper use: 60 of the about 146 a day HANDOFF counts for Serper [I] |
| `events.news_articles_per_query` / `news_recency` | 5 / `qdr:d` | same | what a search asks for; it returns 0.8 articles on average **[M]** |
| `events.lookback_days` | 7 | 7 | NSE filing window |
| `events.max_items_per_symbol` / `max_items_per_call` | 24 / 12 | same | items a stock sends each run (newest first); items in one model call. 0 stock-runs hit the first **[M]** |
| `events.seen_days` | 30 | 30 | how long a "not about this company" answer is kept |
| `events.ingest_on_results` | true | true | a results-type filing runs the dossier ingestor that run |
| `events.disclosures.insider` / `sast` / `pledge` / `ownership` | true, true, true, true | false | the four disclosure lists; the run's `disclosure_sources` shows all four **[M]** |
| `events.ownership_move_points` | 1.0 | 1.0 | a promoter, FII, DII or fund share must move this much for an ownership event |
| `events.max_documents_per_symbol` | 10 | 10 | insider XBRL documents read a stock a run |
| `events.model` | `deepseek/deepseek-v4.1-flash-1214` | "": the bulk tier (`llm.model_bulk`), also the rollback | the classifier's model (PR-012, MODEL-1). **A change changes what the exit rule reads: make it only with `scripts/role_bench.py` on the labelled set** |
| `advisor.exit_rule` / `advisor.min_hold_sessions` | `evidence` / 10 | `shadow` (read in `exit_shadow.py:150`) / 10 | whether the events can sell (M5) |
| `delivery.brief_max_company_items` / `brief_company_min_materiality` | 8 / medium | same | how many event lines the brief shows, and the lowest materiality |
| code constants | | | `CASE_EVENT_SESSIONS = 5` (`exit_shadow.py:112`); a case's event window 60 days and 10 events (`cases.py:91-92`); an event is also dropped when its sentence cites a figure its item lacks (`classify.py:73-84`) |

## 7. How it fails

| Failure | What happens | What alerts | Seen |
|---|---|---|---|
| NSE refuses or times out for a stock's announcements | that endpoint's list is empty and named in `nse_failed`; the other endpoint's rows are kept; the run is `partial`; next run asks again (the 7-day window brings the filings back) `feed.py:341-343`, `nse_announcements.py:313-352` | a WARNING line (`nse_announcements.py:347`), which reaches the owner only through the error backlog's daily notice (`checks.py:723`, milestone `error_backlog_triaged`); the run record | 0 in 54 runs **[M]** |
| NSE's client cannot be made | every stock's filings and disclosures are skipped, news and typing go on; `nse_failed["*"]`; `partial` (`feed.py:293-297`) | WARNING line | not seen |
| An insider or shareholding document is **refused** (an error) | the stock is named in `disclosures_failed`, `partial`, asked again next run (`:442-466`). When the shareholding list fails, the stock's insider filings wait (`:442-445`) | nothing, and no log line: `fetch_document` logs only when the request raises, not when the host check refuses (`nse_disclosures.py:123-141`) | **330 refused in 18 runs, 16 to 27 Nov, about 5 stocks a run to 20 Nov, 31-32 from 23 Nov**: the host check allowed only `nsearchives.nseindia.com`, and NSE's lists had moved to `.nseindia.in`; FIX-036 allowed both (`nse_disclosures.py:39`). The run record said `partial` the whole time **[M]** |
| An insider or shareholding document is **unreadable** (it came, but did not parse) | counted only (`documents_unreadable`, `feed.py:460-463`, `:514-517`): not named, the run stays `ok` (the 30 Nov 08:15 run had 2). An unreadable insider filing is fetched again each run while it is in the 7-day window and counts against the cap of 10; an unreadable shareholding quarter is cached as `read: false` and **never fetched again**, so its FII, DII and fund figures are lost for good (`:502-525`). [L] | nothing | 3 of 145 quarters, all permanent **[M]** |
| Serper's credit is spent (HTTP 400) | the run's searches stop (`news_exhausted`); filings and disclosures go on (`:352-353`) | the usage line; the watchdog's Serper counter and the daily budget read (`provider_budget`) | 0 runs **[M]** |
| A news result has no link, or only a Google redirect | dropped and counted (`news_redirect_links`, FIX-021) | nothing | 10 in 1,300 articles |
| The model call fails or answers non-JSON | that batch stores nothing, `llm_failed`, `partial`; its items are asked again next run (`classify.py:152-163`) | WARNING | 22 calls, all in the 22 Oct 18:30 run (the provider's authentication error); none since. The 22 Oct run stored nothing; the next morning's did |
| The model's answer cites no item, a figure its item lacks, or an unknown category | the answer is dropped and counted (`events_ungrounded`, `events_invalid`); the item is asked again next run, until it leaves the 7-day window (`classify.py:165-203`) | nothing | 37 dropped in 54 runs, 0 invalid, 0 duplicate |
| The model calls a real filing "not about this company" | it is remembered 30 days and never typed again (`feed.py:412-413`) | nothing | 105 in 54 runs; whether any was wrong is unread |
| **The label is wrong in the direction that sells** | a routine filing read as high and negative is watched, unless NSE's own words name a thing to sell on (`sale_kinds.py`): of the 23 such filings stored by 26 Dec 2026, 2 may sell. The words can be read wrongly too: they were written against NSE's whole list of five months (76,706 filings) and corrected on that of 2026 to 25 Dec (181,786). A filing's text is kept whole, up to 4,000 characters (`classify.py`), since its last words can decide | the exit shadow records the filing under `watch_event_ids`; a share sale whose size is not known is a named gap | 17 NSE announcements and 1 SAST filing high and negative **[M]**. 9 events were named by 24 shadow rows of 7 stocks, 8 rows SWITCH (all dated 2 to 18 Nov, from two `management` filings of 2 Nov and two `regulatory` ones of 11 Nov); 5 of the 9 events are `management` (a manager appointed or leaving). Whether those labels were right is unread here. **The bench (PR-012, 9 Dec, 153 labelled items, 2 of them truly high and negative):** the model chosen then (1017) read 3 items high and negative that the labels do not, none of them routine, and missed 1 of the 2 (filings of one event; it read the other); the bulk tier read 5 wrongly and missed none. **Again on 15 Dec, with 1214, the model now set (MODEL-1):** 1214 and 1017 both read none wrongly and missed 1 of the 2; the bulk tier read 1 wrongly and missed 1 |
| A stock's identity does not resolve | skipped and named in `identity_skipped` (`feed.py:273-276`); no events | the run record only | **TATAMOTORS, in 54 of 54 runs [M]**. It is not among the 30 held stocks. Its other code: `NSE_SYMBOL_OVERRIDES` (`nse_announcements.py:62`) is checked against the NSE code, which resolves to `TMPV` and is not on it **[L]**. Were it ever held, the advisor holds any holding with an identity issue (`advisor.py::decide`), so its lack of events would sell nothing |
| **The feed stops, or degrades for days** | the store goes stale; `exit_evidence` reads the stored events and names a gap only when `EventStore.load` raises, never a missing run, a missing file or an unreadable line (`exit_shadow.py:498-515`); the brief says "has not run since the last brief" (`brief.py:733-758`) | **no alarm**: `run_event_feed` never raises, so the scheduler's crash alert (`scheduler.py:696-706`) fires only if the job body itself fails outside it (`test_job_runs_sa036.py:796-802`); `_company_events_job` calls neither `alert_job_zero_output` nor `alert_job_partial_output` (other jobs do); `AFTER_RUN_HOOKS` is empty; no watchdog check reads the feed (`checks.py`, 16 checks). A degradation that logs nothing (a host-check refusal, an empty list, a missed run) reaches no one. A WARNING reaches the owner only through the error backlog's daily notice; the brief shows one line on a `partial` run (`brief.py:986-987`) **[C]** | the 12 days of 16 to 27 Nov: unnoticed; found through M6's insider signal |
| The scheduler is down at 08:15 or 18:30 | `misfire_grace_time` 1,800 s, `coalesce`; past that the run is missed and no row says so | nothing | not seen: 54 runs on 28 days |
| A restart during a run | `runs.jsonl` and `state.json` for that run are not written; stored events stay; that run's searches are not counted (`state.json` is written after the loop), but the next run's budget is `min(60 - counted, 30)` and only two jobs run a day, so the day stays within 60 (`:283-288`) | nothing | not seen [I] |
| The shelf or a portfolio is unreadable | its stocks are left out of the run (`feed.py:104-114`) | WARNING | not seen |
| Two writers | the lock covers each append and write; no run is locked against another (only the scheduler starts one) | | not seen |
| The ownership archive cannot be appended (the trim needs it first) | `save_ownership` raises; the stock's SAST, pledge and insider events of that run are lost (named in `nse_failed` as `run: ...`) and the same repeats each run until the archive works. Reproduced: a 2.5% promoter SAST sale, high and negative, was not stored **[L]**. It needs a stock with more than 8 quarters first, so none yet (section 4) | WARNING line | not seen |
| `state.json` cannot be written | the run reads `failed` although its events are stored; the "not about this company" list and the search count are lost, so the next run asks again and may spend more searches that day than counted | ERROR line (`feed.py:253`) | not seen |
| The dossier ingestion raises | named in the record (`ingest`), the run stays `ok` (`feed.py:563-565`) | WARNING line | not seen |
| Serper answers `no_key` or another non-400 error | the stock is named in `news_failed`, the run reads `partial`; the search still counts against the budget | the run record | not seen |

**Tests that pin M7**: `test_company_events_pr006.py` (65), `test_disclosures_pr011.py` (64),
`test_exit_evidence_pr009.py` (39), `test_brief_your_stocks_pr008.py` (18), `test_insider_fetch_fix036.py`
(13), `test_serper_redirect_fix021.py` (11), `test_trims_archived_log2c.py` (the ownership trim), and the
job's status mapping in `test_job_runs_sa036.py:786-800` **[C]**. None runs the news order across
more than 30 stocks or reads the feed's age in the exit rule.

## 8. Check it in production

Read-only; each prints counts or words. Run from StockAgent as in MOD-5 and MOD-6
(`railway ssh "echo $(base64 -w0 script) | base64 -d | bash -s"`). **Tested as written on 2 Dec**, all
eight on production. The script is `analysis_data/mod7-reads-1202/m7_checks.sh`, its output
`out/m7_checks.txt`. What each should show:

1. **The last six runs**: `ok` (or `partial` with a named reason), 58 to 66 stocks of 59 to 66 tracked,
   `news used 30`, `failed 0`, calls and events in the tens (a run stored 9 and 13 in the newest 14), `nse_failed 0`, `identity_skipped 1`, `error None`.
2. **The job record**: one `ok` row a run, `produced {symbols, events}`; `skipped_by_gate` on a holiday.
3. **The store**: 77 stock files and 1,326 events on 2 Dec, growing by 9 to 50 events a run; the newest stored time is the last run's.
4. **Who gets a news search**: `searches` equal to the budget, the groups: while `held` is 30 or more,
   every search is a holding's.
5. **Disclosure health** over the last 10 runs: `documents failed 0` and `stocks with a failed source 0` since
   30 Nov. Any refused document is the host check again (the first runs of that fault had about 5, not 31).
6. **The classifier's calls** a day: about 15 to 45 (44 on 23 Nov), 0 failed.
7. **Warnings since 30 Nov**: `none`.
8. **The console archive's feed lines** (3 to 7 a file) and the folder's size (about 1.5 MB on disk).

```bash
# command 1 shown; the script holds all eight
python -B - <<'EOF'
import json
rows = [json.loads(l) for l in open("data/events/runs.jsonl") if l.strip()]
n = lambda v: len(v) if isinstance(v, (list, dict)) else v
print("runs on file", len(rows), "first", rows[0]["started_at"][:16], "last", rows[-1]["started_at"][:16])
for r in rows[-6:]:
    print(r["started_at"][:16], r["slot"], r["status"], "stocks", r["symbols_used"], "of", r["symbols_tracked"], r["by_group"],
          "| news used", r["news_queries_used"], "not searched", r["news_not_searched"], "failed", n(r["news_failed"]),
          "| new items", r["items_new"], "calls", r["llm_calls"], "failed", r["llm_failed"], "stored", r["events_stored"],
          "| disclosures", r["disclosures_stored"], "failed", n(r["disclosures_failed"]), "| nse_failed", n(r["nse_failed"]),
          "identity_skipped", n(r["identity_skipped"]), "ingest", n(r["ingest"]), "error", r["error"])
EOF
```

**What to read after the 18:30 run of 2 Dec:** the nine ideas the catch-up added are tracked for the
first time, so `symbols_tracked` rises to about 66 and `items_new` is high (each new stock reads 7 days of
filings; 214 of the 720 stored announcements were stored more than a day after publication, mostly such
first reads and weekends **[I]**).

## 9. Open questions

Each is a BACKLOG entry (or an existing card), so it is not lost.

1. **B-163 News reaches only the first 30 stocks, the same ones in both runs unless holdings changed between them.** `feed.py:299` walks the plan
   in held, watched, shelf order and `news_queries_used` stops at the run's budget of 30. The held group
   has been 30 since 1 Dec at 18:30 (`max_holdings` 30), so since then no watched or shelf stock is
   searched; before it, watched stocks got what the smaller held group left (11 held on 23 Nov, 26 on 30
   Nov). The two runs of a day send nearly the same 30 queries over a window of 24 hours, so the evening search
   probably repeats most of the morning's articles [I] (`news_results` ran 10 to 40 a run over the newest
   14 **[M]**; article overlap was not measured). The 18 shelf-only
   stocks have 4 news events in all; a watched one averages 17. Fix, either one: start the next run where
   the last stopped (rotate), or spend the day's 60 once in the morning run over every tracked stock. News
   cannot sell and the held stocks are always first, so no buy, sell, size or grade changes.
2. **B-164 Nothing tells the owner the feed is degraded or dead.** (a) 18 runs in a row were `partial`
   for 12 days, 330 documents refused, with no alert (section 7); FIX-036 was found from the weekly screen,
   not from the feed. (b) The exit rule reads "no negative event" the same when the feed has not run: a
   missing run adds no gap to `ExitEvidence`. The crash alert cannot fire for a job that never raises;
   a WARNING reaches the owner only through the error backlog's daily notice, and the brief shows one line
   on a `partial` run; a refusal that logs nothing, an empty list or a missed run reaches no one. (c) `runs.jsonl` and the job row count events stored per
   kind, not rows read, so "pledge 0 in 54 runs" and "insider 7" cannot be told from a dead endpoint or a
   parser that never matched. Fix: a watchdog check on `job_runs` (a trading day with no `company_events`
   row, or `partial` on two runs in a row), a gap line in the evidence when no run in the last 2
   sessions was `ok`, and a rows-read count per source in the record. Kept a BACKLOG entry, not a card:
   no decision is shown to change (a gap leans toward not selling); the Opus check suggested promoting the
   detection half (the watchdog check) to a light card, which waits for the owner's word. Its trigger is a
   run read by hand (section 8, checks 1 and 5), since the alarm it proposes is what would otherwise see it.
3. **B-165 What is the 18:30 run for?** It stored 624 of the 1,326 events (47%), but by 1.2 and section 5
   nothing on the scheduled path reads them before the 08:15 run would have stored the same items; only the
   API, the owner's manual advisor run after 15:30, a manual add's case and `scripts/explain_trades.py` do. It costs 30
   searches and about 14 model calls a trading day (370 of the 716 calls). It is also the backup when the
   morning run fails or a source fails for one stock. An owner choice: keep both, move the evening run before the 16:30 review (no gain
   by 1.2), or drop it and let the morning run take the whole day's 60 searches (which would also cover B-163).
4. **PR-012 (existing card):** as read on 2 Dec, the label that can sell, "high and negative" on an NSE
   filing, had not been benched (the bench ran on 9 Dec: section 7). PR-009 built the shadow; the owner switched the evidence rule on 14 Nov (PR-015,
   `config.yaml:640-646`) and the rows record `evidence` mode from 20 Nov. The advisor's own comment calls on
   that bench (above `advisor.py::CASE_EVENT_SOURCES`). Nothing new to enter; this deep dive adds the counts: 17
   announcements in 6 weeks, 9 events in the exit shadow's rows (15 rows in `shadow` mode, 9 in `evidence`
   mode), 5 of them `management`. All 8 SWITCH rows are `shadow` mode: no NSE label has sold a holding yet
   **[M]**. Rows dated before 14 Nov also counted an event by its day, so a filing after the close counted
   the same day (FIX-031 changed it) **[M]**.
5. **B-166 One bad answer loses a quarter for good.** A shareholding quarter whose XBRL did not parse is
   stored as `read: false` and never fetched again (`feed.py:502-525`, reproduced **[L]**); an ownership
   event can be high and negative (`disclosures.py:830-831`). 3 of 145 quarters are unread **[M]**. Fix: leave
   an unparsed quarter out of the cache so the next run asks again, with a count so it cannot loop on a
   bad document.
6. **Not entries (known and held):** TATAMOTORS's identity (KT section 1, M2): it is not held; were it held,
   the advisor would hold it, so a missing event sells nothing; the store's missing retention (KT limit, LOG-2: kept, small); the weekend
   news gap (KT limit).
