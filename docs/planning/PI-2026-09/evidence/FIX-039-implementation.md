# FIX-039 — implementation receipt: the bulk and block deal cache holds the whole four weeks, or says it does not

**Story:** [FIX-039](../stories/FIX-039.md), P1, found by [MOD-2](MOD-2.md) (1 Dec 2026).
Profit-path step: **invest** (which companies the weekly screen puts forward to be researched
and bought).

**Lane: decision path** (the card's: the screen's rank decides which companies are researched and
can be bought that week). **Status after this phase: `review_required`.** The next fresh
conversation performs the hard review from `REVIEW.md`; this phase's self-review does not count
as it.

## Phase

- **Implementation** (autopilot `1203-1240-p4`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026
  from 12:40 IST). Baseline **`91d7e1b`** (`main`). **Revision for review: `e653979`** on
  `story/FIX-039` (local only, one commit). Only a fresh review's acceptance merges it.
- **Production:** not read, nothing written, pushed, deployed, run or sent. No paid call. Step 1
  read NSE's public deal report from this box (13 requests, then 6 in one run of the new fetch
  into a scratch file; row counts and dates only; nothing stored in the repository).
- Box check "nothing new" at the start; the daily health line for 2 Dec was already written.
  `origin/main` is `125b673`, CI green (run 47000559473, recorded in HANDOFF by MOD-12's deploy).

## Step 1: the cap, confirmed [measured, NSE's public report, 3 Dec]

| Ask (the JSON answer the fetch read) | Rows | Dates in the answer |
|---|---|---|
| bulk deals, 27 Nov only | **70** | 27 Nov (the CSV download of the same day: **115**) |
| bulk deals, 23 to 27 Nov | **70** | 23 Nov only |
| block deals, 2 to 27 Nov | **70** | 3 to 17 Nov |

NSE's JSON answer stops at **70 rows, oldest first**, even for one day, so a request per day
would not do either. **The way to the whole window:** the same report's CSV download
(`csv=true`, the site's own download button). For 5 Nov to 3 Dec it answered **2,134 bulk rows
on 19 sessions** (3 to 194 a session; 115 on 27 Nov, as the one-day download) and **366 block
rows on 15 sessions**, oldest first, a header and no rows for a day without deals. Paging is not
offered by the JSON answer (its only key is `data`); NSE's daily archive files hold only the
latest day.

## Step 2: what was built

| Where | Change |
|---|---|
| `bulk_block._ask` | Reads the CSV download (`nse._req`, as `surveillance.py` and `nse_disclosures.py` do); an answer that is not the report's CSV (no `Date`, `Symbol`, `Buy / Sell`, `Quantity Traded` columns) raises, so the fetch fails and keeps the last cache as before |
| `bulk_block._fetch_kind` | **Shows each kind whole before calling it so.** After the window's answer it asks again from the window's start to the first day present and from the last day present to the window's end. A row limit of any size that keeps the oldest rows shows on the second ask as more rows on that day or rows after it; one that keeps the newest shows on the first. A kind not shown whole keeps **only the deals of the days it shows whole** (oldest first cut: the days before the last day present; newest first: after the first) and records which; an answer of one day is never shown whole when the window is longer (the limit could end inside that day) |
| `bulk_block.refresh_bulk_block` | The cache records `window` (from, to), `kinds` (per kind: rows, kept, asks, whole, covered from and to, why, unreadable rows) and `complete`; `degraded` is true when a kind is not whole. A failed fetch keeps the last cache with **its own** `fetched_at` (it used to stamp a new one) and adds `refresh_failed_at` and `refresh_error`. One INFO line a kind when whole, a WARNING when not |
| `bulk_block.usable_bulk_block` | What the screen and the IPO tracker read: no cache, or one that does not say what it covers (**every cache written before FIX-039**, production's included), is dark; a kind not shown whole is named as a check, and the signal is dark when a kind covers less than **three quarters of the window's days** (`MIN_COVERED_SHARE` 0.75); a failed refresh and unreadable rows are named too |
| `screen.run_screen` | Reads the cache through `usable_bulk_block` and adds its checks to `degraded_checks` (`bulk_block: ...`); they reach the weekly job's `dark_checks` log line |
| `ipo_tracker.build_ipo_candidates` | `bulk_accum` (15%) is left out, flag `bulk_dark`, when the cache is not usable, as `subscription` is when missing (renormalised over the rest; it used to score 0 for every listing) |

**Asks and run time [measured]:** at most **6 asks** a run (3 a kind; 1 for a kind with no
deals), against 2 before. The new fetch, run once against NSE into a scratch file: **3.9 s**,
both kinds whole, 2,134 + 366 deals kept, **121 net buyers** (the cut cache of 28 Nov named 29
companies, 13 of them net buyers).

## Step 3: how past screens read [code inspection]

They stay as recorded: the 27 Nov screen and earlier read the cut cache as complete (all 60
candidates had the same `bulk_block` rank, 0.4986); nothing rewrites a screen. From the deploy,
production's cache of 28 Nov (no coverage record) is **not read**: the first screen after the
deploy leaves `bulk_block` dark unless the same run's fetch succeeds, which it does before the
screen (the cycle fetches, then screens).

## Tests [local reproduction]

- **New:** `tests/unit/test_bulk_block_fix039.py`, **19 tests**. The fake is NSE's report as
  measured, not the fetcher inside out: a book of deals per kind; an answer holds the asked
  dates' rows oldest first in the CSV download's form (BOM, headers ending in a space,
  `27-NOV-2026`, Indian digit grouping); a row limit keeps the first or the last rows; its JSON
  route answers at most 70 rows, oldest first. Each test judges the cache against the book: every
  day of the window held whole, or the record says which days it covers, every covered day is
  whole and nothing else is held (the card's acceptance), for caps of 70, 333, 1,000 and 2,150
  kept at either end, a cut on a day boundary, an empty kind, a failed fetch, production's
  cache of 28 Nov; the real screen leaves a cut cache dark and names it, reads a whole one and
  ranks a buyer on the window's last day and one on its first above two without deals; the IPO
  tracker scores `bulk_accum` only from a covered cache.
- **All 19 fail on the baseline `91d7e1b`** (run in a detached worktree of it, the clock frozen
  at the weekly run's in both). On the substance: the cut cache is read as live (`bulk_block`
  not dark), and **the company that bought 500,000 shares on the window's last session ranks
  with the companies that bought none: 0.5 against 0.5** (the card's example).
- **Changed:** `tests/unit/test_discovery_fetchers.py`, its two fetch tests now fake the CSV
  download; the stale test's one deal became two on two days (a one-day answer is not shown
  whole, B-203).
- **Existing tests near the change** (the discovery screen, signals, fetchers, IPO tracker,
  cycle, scheduler job, price view, insider, disclosures, idea supply, surveillance, operator
  notices and settings, with the new file): **347 passed**. The Atlas's logic tests (node):
  **65 passed**. The map's tests (`tests/unit/architecture_map`): **204 passed**.
- **Guards:** broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (55
  open), docs check no errors; architecture map regenerated (`model.json`, `TREES.md`: the
  commit stamp only); the Atlas rebuilt (`atlas.html`).
- **Full suite** (`scripts/ci/guarded_suite.py`) on `e653979`: **PASS**. Main step 9,186 passed,
  5 skipped, 1 xfailed (423 s, peak anon 1,362 MB); browser step 62 passed (951 s, peak anon
  1,834 MB, the map's browser suite); no process left behind. Start anon 892 MB, 893 MB between
  the steps.

## Documents

`docs/TECHNICAL_DESIGN.md` (section 1's gap (2): measured, fixed in the code, not deployed;
section 8's screen signals: how the deals are read and when the signal is dark; the IPO tracker's
`bulk_dark`), `docs/modules/M2-data.md` (the card row and the failure table),
`docs/modules/M6-discovery.md` (a failed fetch's `fetched_at`; line references), the Atlas's
answer to "Is the bulk and block deal list complete?" (M2), BACKLOG **B-203** (new). The PDF is
not rebuilt (AGENTS.md).

## Self-review [code inspection; not the fresh review]

- **The proof's premise:** a limit keeps one end of the date-ordered list (measured for the JSON
  answer: the oldest 70). The second ask's true rows are a superset of the first answer's rows on
  that day; when the first answer held rows of more than one day, its rows on the last day are
  fewer than any limit it met, so a cut shows as more rows. A limit that cuts by some other order
  (by symbol, say) would not show; none is seen (the CSV is date-ordered).
- **Data changing between asks** (a weekday run after NSE adds the day's deals) shows as a cut at
  the last day: that kind keeps the days before it and stays readable (over three quarters). The
  weekly run is Saturday 12:30 IST.
- **A failed ask** (HTTP error, a page that is not the CSV) fails the fetch: the last cache is
  kept and judged by its own record. A stale whole cache stays readable, named
  `bulk_block: refresh failed ...` (as before: spec section 8's live-but-stale); its age is not
  limited (unchanged behaviour).
- **What the screen ranks on is unchanged** for a whole cache: the same deals, the same signal
  (`sig_bulk_block`), the same weights; only which deals are present changes.
- **The IPO tracker:** with the cache dark, `bulk_accum` is left out instead of 0 for every
  listing. The IPO candidates are ordered only among themselves (`DISCOVERY_IPO_MAX_DEEP_DIVES`),
  so this changes their order only where `subscription` is also missing (a different
  denominator), as the tracker's dark pattern already does.
- **Not done:** paging past a cut, and showing a one-day answer whole (B-203, with its trigger).

## Review input

- Baseline `91d7e1b`, revision `e653979` (`story/FIX-039`, local only, one commit).
- `git diff 91d7e1b e653979 | sha256sum` = `88b9b97ffcab7e18e069f8758041684e98d72417e3ebc8a3274993f8d000897e` (13 files, +626 −55).
- Manifest [FIX-039-manifest.json](FIX-039-manifest.json) (per file, git blob and SHA-256):
  review-input SHA-256 `9fab7ade669476ebdb70fed03d16344d3340e627739bb53975de7a621df84dc4`; `kt_manifest.py verify … --rev e653979`: mismatches [].

## Production watch (proposed, added with acceptance)

`FIX-039-W1`, read-only, from the first Saturday 12:30 IST `discovery_weekly` run after the
deploy, for 2 runs: counts only. From `data/market_cache/bulk_block.json`, per kind: `whole`,
`rows`, `kept`, `requests`, covered dates (pass: both kinds whole, or a kind's `why` names a cut
and the screen names it). From that run's screen file: `bulk_block` in `dark_signals` or not, the
`bulk_block:` checks, and the number of distinct `bulk_block` ranks among the candidates (pass,
when the signal is live: more than one; the 27 Nov screen had one for 60). From `app_logs`, the
`[bulk_block]` WARNING lines (counted).
