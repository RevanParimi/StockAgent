# FIX-034 — implementation receipt

**Story:** [FIX-034](../stories/FIX-034.md): the screen and the dive read each share's own price
history. Written from PR-041's production check of 28 Nov 2026; BACKLOG B-57 is promoted into it.
Profit-path step: **invest** (what the screen offers to buy, and the stop a deep dive sets).

**Lane: decision path.** Reason: it changes which stocks the weekly screen offers (the cut that
deep dives and buys start from) and the invalidation level a dive or a watchlist BUY sets, which
the autopilot's stop reads (AGENTS.md step 4). **Status after this phase: `review_required`.**
The next fresh conversation performs the hard review from `REVIEW.md`; this phase's self-review
does not count as it.

## Phase

- **Implementation, part 1** (autopilot `1128-1303-p6`, code-server, Opus 5.5 at xhigh, Sat 28 Nov
  2026 from about 13:03 IST, outside a push window). PR-038-R1 came first in the owner's order but is
  barred on a Saturday 12:00-15:00 IST, so the order's fallback, FIX-034, was taken. Baseline
  **`02a3ba0`**. Step 1, the view, the list and the readers: the wip commit `c6abe02`.
- **Implementation, part 2** (autopilot `1128-1537-p2`, code-server, Opus 5.5 at xhigh, Sat 28 Nov
  from about 15:37 IST, outside a push window). The branch rebased onto **`c4f8ac1`** (`main`, docs
  only since `02a3ba0`; no file in common): `d740231` (part 1), `731a5d2` (the map's model, BACKLOG
  B-57's note and B-70, the job in KT section 9 and `CODEBASE.md`), `6c076fb` (KT section 8 named
  the raw readers wrongly; this receipt moves to `main`). **Revision for review: `6c076fb`.** Only
  a fresh review's acceptance merges it into `main`.
- Production: nothing read, pushed, deployed, run or sent in either part. The records commit on
  `main` is documentation only.

## Step 1: the measurement, before any code changed

Written before the first line of code changed (the card's first acceptance criterion).

**How.** NSE's public files on the code-server, read-only: the delivery file for each of 272
sessions from 20 Oct 2025 to 27 Nov 2026 (169 from PR-041's check, 103 fetched now, 0 failed),
NSE's corporate-action list for 1 Oct 2025 to 31 Dec 2026 (one request, 2,339 rows, 3 with
ex-dates after 28 Nov) and the UDiFF listing of 27 Nov (3,752 securities). PR-041's check showed
production's 169 stored sessions since 20 Mar equal the public files; the earlier 103 were not
compared. The screen's own code ran twice on the same window: as stored, and with one equity row
a stock a day and every split or bonus `action_record` reads in full with an ex-date on or before
27 Nov applied (prices divided, share volume and delivery quantity multiplied, turnover
unchanged). The adjustment is the script's own, so it can check the implementation later.
**Not read in either arm:** `bulk_block` and `insider_buying` (dark in both, the weights
renormalised) and the guards that ask NSE or Yahoo per symbol (surveillance, float mcap, pledge:
every symbol passes them in both). So the cut below is the screen's ranking with the store's own
gates (series, price, liquidity, circuit streak). Script `analysis_data/fix034/scripts/measure.py`
(sha256 `10f89331c31cd04d`), output `measure-out.txt` (`9e89cdad34cb432d`), both ignored.

**The cut (top 60).** 55 in both. With the view:

| enters | rank as stored → with the view | | leaves | rank as stored → with the view |
|---|---|---|---|---|
| MBAPL (5:1 split, 3 Jul) | 1,065 → **5** | | AGIIL | 50 → 85 |
| KRISHANA (5:1 split, 3 Jul) | 1,088 → **10** | | MOTHERSON | 54 → 79 |
| ANANDRATHI (1:1 bonus, 3 Jun) | 796 → **23** | | ADANIPORTS | 56 → 80 |
| NUVAMA (5:1 split, 26 Dec) | 579 → **34** | | KARURVYSYA | 59 → 83 |
| TRENT (1:2 bonus, 4 Jun) | 581 → **48** | | TORNTPHARM | 60 → 82 |

The shortlist of 120 shares 114 names; MCX (5:1 split) also enters it, at 91.

**Companies on the screen (2,154: series EQ, at least Rs 20) with an action inside each signal's
window:**

| window | split or bonus | a change no ratio converts |
|---|---|---|
| momentum 12 months and the 52-week high (252 sessions) | 60 | 38 |
| momentum 6 months (126) | 33 | 20 |
| 3-month relative strength (63) | 14 | 12 |
| volume ratio (60) | 14 | 11 |
| delivery surge (25) | 4 | 3 |
| the dive's average range (21) | 4 | 3 |

Of the 60 split or bonus stocks, 56 rank higher with the view, 3 lower (AASTHA, BHARATRAS,
BUILDPRO, passed by the others; AASTHA and BUILDPRO lack 252 sessions for momentum) and 1 the same
(CUPID, first both ways). E.g. KMEW's momentum is −9.7 as stored and +29.8 with the view, rank
1,650 against 191; BLSE's rank is 1,378 against 172.

**Other series** (B-57): 309 rows of 39 stocks shared a stock's day with its equity row in the
272 sessions (M&MFIN's debentures N3 99, AARTISURF and RADIOCITY partly paid P1 65 and 55, IDEA
same-day settlement T0 21, YESBANK 12, others 1 to 4). No two equity rows shared a day. NSE's
corporate-action list carries a series too: EQ 2,153 rows, InvIT 96, government securities 63,
REIT 27.

**Changes no ratio converts** (equity rows on both sides of the ex-date; the move is the ex-day
close against the stock's previous close, both in the view's basis):

| kind | rows | ex-day move 5%+ | 10%+ | 20%+ |
|---|---|---|---|---|
| rights issue | 47 | 27 | 18 | 5 |
| demerger | 13 | 10 | 9 | 7 |
| scheme of arrangement | 2 | 1 | 0 | 0 |
| a share-count row not read (SIYSIL, TVSHLTD: bonuses of NCRPS) | 2 | 1 | 0 | 0 |
| a row of no known kind (HONDAPOWER, MAHSCOOTER: misspelt dividends) | 2 | 0 | 0 | 0 |

Largest: BHAGYANGR −90.9%, VERANDA −86.0%, INDIAGLYCO −78.8%, SADHNANIQ (rights) −70.4%, VEDL
−64.9%, TRIVENI −41.6%, GENESYS (rights) −30.3%.

**One-day moves with nothing on NSE's list** (close against the stock's previous equity row):

| move | all equity rows | companies on the screen |
|---|---|---|
| 20% or more | 217 | 25 |
| 25% or more | 142 | 6 |
| 50% or more | 28 | 1 (CCAVENUE) |

The six over 25% on the screen: CCAVENUE +840% (19 Oct: the 10:1 merge, the file's previous close
restated 900% above the stored one), BIOFILCHEM +44% and SERVOTECH +26% (2 Feb: the 1 Feb Sunday
session the store lacks, file's previous close 20% above the stored one), POLICYBZR −36%,
VIVIANA −34% and OLIL −33% (no restatement: read as real moves). Rows whose file previous close
differs from the stored close by 25% or more: 3, none on an action's day (CCAVENUE; two rights
entitlements off the screen).

**The dive's range** for the screen's companies with an action in the last 21 rows: KMEW 29.4% →
5.5% (stop 22.0% → 16.6% under the close), CONCORDBIO 11.4% → 5.0% (22.0% → 15.0%), PASHUPATI
25.3% → 9.1% and VGL 24.6% → 7.4% (both still at the 22% cap), BONLON, EVONILE and SMLMAH
unchanged (a rights issue: no ratio).

**The thresholds, decided on this measurement** (step 4):

- A change on NSE's list that no ratio converts **ends the history the signals and the levels
  read when the stock moved 10% or more either way on its ex-day.** Under 10% (29 of 47 rights
  issues, 4 of 13 demergers, both schemes, both NCRPS bonuses, both misspelt dividends) the
  change is smaller than a session's large move, so it is read through and named.
- With nothing on the list, a session **at most half or at least double** the previous close ends
  the history read. Only CCAVENUE does so among the screen's companies (26 off it); POLICYBZR's
  −36% stays a fall. **A move of more than 25%** with nothing listed is named and read as it is;
  25% is above NSE's widest daily band (20%), so a stock with a band cannot do it in one session.
- **A third arm with these rules** (`ARM C` in the output) leaves the cut exactly as the second
  (60 of 60); the 17 companies whose history they cut inside 252 sessions are CCAVENUE, EVONILE,
  GENESYS, GUJENERGY, INDIAGLYCO, JAYKAY, KMSUGAR, KRISHIVAL, MAHAPEXLTD, NACLIND, SICALLOG,
  SMLMAH, STALLION, TIL, TRIVENI, VEDL and VINEETLAB.

## Steps 2 to 5: what was built [code]

- **The view** (`core/discovery/price_view.py`, `read_view(window, actions, as_of)`): one row a
  stock a day from its equity series (EQ, then BE, BZ, SM, ST, SZ; other rows left out and
  counted); each split and bonus `action_record` reads in full with an ex-date on or before
  `as_of` converted (prices divided, the ex-date's previous close too unless the file restated
  it; share volume and delivery quantity multiplied; turnover and delivery % unchanged); rows
  after `as_of` dropped, so the last session's prices are always the file's. What no ratio
  converts ends the history read (`basis` below 0, left out of `current`) at the thresholds step 1
  set, and is marked; `checks` names a missing, late-starting or old list.
- **The list** (`services/data/fetchers/corporate_action_list.py`): NSE's corporate-action list
  for every equity from the store's first session (`EodStore.earliest_day`, new) to today, at
  most 365 days a request, cached whole in `data/discovery/corporate_actions.json`; a failed
  request or write leaves the cache as it was, never a partial list. Refreshed by the weekday
  19:00 `bhavcopy_daily_sync` (after the sync, in its own `try`) and by the Saturday cycle (after
  the sync; an error goes to the cycle's `errors`). The cycle's summary adds `price_marks` and
  `corporate_actions` and keeps `price_basis:` out of `dark_checks`.
- **The readers moved** (step 5; every reader of `EodStore` listed):

  | reader | reads |
  |---|---|
  | `screen.run_screen` (universe, signals, guards, the bulk and block deals) | the view as of the last session; deals in today's shares; marks named while inside 252 sessions |
  | `deep_dive.run_deep_dives` (entry band, stop) | the view of 90 sessions |
  | `candidates.watchlist_idea` (a watchlist BUY's band and stop) | the view as of the last close the analysis could read: a split after it leaves the band in the analysis's rupees, as a dive's |
  | `delivery/weekly._latest_closes` | one equity row a day only: a last close is the file's own, so no ratio applies |
  | `scripts/missed_risers.py`, `scripts/screen_cut.py` | returns from the view as of the last stored session; the floors from each day's own rows, as the screen ran on them; a return across a change no ratio converts is left out and counted |
  | `ipo_tracker.build_ipo_candidates` | **raw, unchanged**: it reads the EQ series only, and its main score sets today's close against the issue price, which the store does not hold, so the view would not convert it |
  | `executable.panel_fn` (the executable-price check, PR-016, and the auditor's idea lanes, PR-017) | **raw, unchanged**: one session's bar, equity series first; both put a later price into the entry's basis across the stock's own actions with the exit grading's fail-closed rules (FIX-016, FIX-018) |
  | `scripts/ipo_backfill.py` | **raw, unchanged**: a hand-run backfill of listing-period IPO history, read by no buy |

- **Step 3's choice, the stock with an unreadable row or a change no ratio converts: kept and
  marked, with the history before it cut only when the price moved 10% or more on its ex-day.**
  Left out instead, VEDL (demerger, −65% on 30 Apr) could not be offered for 252 sessions, to
  about April 2027. Kept and marked, its momentum ranks neutral (0.5 of its 0.30 weight) until it
  has 126 sessions of its own prices, not last, and a dive reads its own range. The stop is where
  money shows: KMEW's dive stop moves from 22.0% to 16.6% under the close, so on a 3.2% position
  of Rs 1 crore (Rs 3.2 L) the loss the stop allows falls from Rs 70,400 to Rs 53,120. SIYSIL's
  and TVSHLTD's unread NCRPS bonus rows moved under 10%: read through and named, their history
  kept.
- **Documents:** KT section 8 (the view), section 3 (`data/discovery/`), section 9 (the job), the
  two reports' paragraphs and section 12's table; the testing guide 06-S and new **06-T**;
  `PRODUCT_MAP.md`; `CODEBASE.md`; BACKLOG B-57's note and **B-70** (below). The architecture
  map's model names the two files, the cache (`S.corp_actions`) and both jobs; model, trees and
  page regenerated (`check.py`: match).

## Tests

`tests/unit/test_price_view_fix034.py` (18 tests). Each invariant is built from numbers worked
out in the test, not from the view's code: a 5-for-1 split with the same rupees traded gives
the same momentum, nearness to the high, volume ratio, delivery surge, average range and entry
levels as no split (and read raw, momentum falls by more than 1.0); KMEW's ex-date previous
close reads Rs 628.66, once, and a file that restated it is not divided again; debenture,
partly paid and T0 rows change no signal, guard or row; an NCRPS bonus and a preference-share
bonus change no price; an ex-date after the last session changes nothing, and one on it leaves
that session as filed; a −65% demerger is marked, cut and named, a −5% one read through; with
nothing listed, +840% cuts, −36% is named and read, a 20% circuit is neither; the screen names
a missing and an old list and ranks the split stock as unsplit; bulk deals in today's shares;
the watchlist band before and after a split; the stored files' digests unchanged; the list read
a year a request and cached whole, and a failed read leaves the cache. Plus the two reports'
tests (`test_screen_cut_pr041.py`, `test_missed_risers.py`) with the list and without it.
`tests/conftest.py`: an autouse fixture points the list's cache at each test's own folder and
gives no NSE client, so no test reads `data/discovery` or the network.

- Focused, on the final code: the three files above, 78 passed.
- `tools/architecture_map/model/check.py`: match. `scripts/docs/check_kt_docs.py`: errors [].
- Full suite: **`731a5d2`: PASS** through the memory guard (`scripts/ci/guarded_suite.py`, `.stockai` Python 3.13.5, hermetic): main step 8,129 passed, 5 skipped, 1 xfailed, 0 failed (5m47s, peak anon 1,467 MB); browser step 61 passed (13m07s, peak 2,042 MB). `6c076fb` differs from it only in KT section 8's last sentence and the receipt's removal; on it the KT check (errors []), the map's guard (match), the broad-except guard (OK) and the tests that read the KT document (123 passed) ran again.

## Self-review [code inspection; not the fresh review]

- **The list's freshness for the weekday watchlist.** The 19:00 job asks up to that day, so a
  list read on D-1 covers ex-dates to D-1. A watchlist BUY reads the view as of the last close its
  analysis could read, which is D-1 or earlier at the 16:25 review of D (an analysis after D's
  close counts from D+1's review). So the list covers it whenever the job ran the evening
  before; when it did not, the view logs `corporate_actions: the list was read on ...` for that
  stock. The screen and the dives run after the Saturday cycle's own refresh.
- **The first row after a cut keeps the file's previous close**, in the old basis. Only the
  upper-circuit streak guard reads that column (the dive's range uses the close before, which a
  cut leaves out), and a demerger's ex-day reads as a fall there, so no streak; unchanged from
  before.
- **Memory (BACKLOG B-70).** On a made-up window of 1.98 million rows (550 sessions of 3,600
  stocks, 214 MB) the view took 0.6 s and raised the process's peak by about 750 MB, against
  about 310 MB for two plain copies. Production's store holds fewer sessions today; the entry's
  trigger is a memory warning on Railway or a store past 400 sessions.
- **An undated bulk or block deal of a converted stock** keeps its own shares and is logged; the
  cache's deals carry an ISO date from `bulk_block.py`, so none is expected.
- **`degraded_checks` grows by one line a marked company** inside 252 sessions (step 1 counts
  about 45 among the screen's companies). The watchdog's guard-source check matches whole names
  (`surveillance`, ...), so `price_basis:` lines do not trip it.

## Review input

- Baseline `c4f8ac1`, revision `6c076fb0265f186173035dd74903fc83c10136a3` (`story/FIX-034`, local
  only; three commits: `d740231`, `731a5d2`, `6c076fb`).
- `git diff c4f8ac1 6c076fb | sha256sum` =
  `75667787e6f3117bedd62b40e6031fb0902da1dccf4169966fc8b27434963561` (27 files, +1,486 −140).
- Manifest [FIX-034-manifest.json](FIX-034-manifest.json) (27 files, git blob and SHA-256 per
  file): review-input SHA-256 `f35fd2a07d0cc2947f77a1a122d791ac02a7caa3978e21f63dcf48ce51d18774`;
  `kt_manifest.py verify … --rev 6c076fb`: mismatches [].

## Limits and what the reviewer should look at

- **Measured locally from NSE's public files, not on production**: production's 169 sessions
  from 20 Mar equal them (PR-041); its earlier rows were not compared.
- **The thresholds (10% on a listed change, half or double with nothing listed, 25% named) were
  set on step 1's measurement**, one period of 272 sessions.
- **Adversarial checks suggested:** two splits of one stock inside the window; a split whose
  ex-date is a holiday or a day the store lacks; a bonus on the first session read; a stock that
  moves from EQ to BE across a split; a demerger on the last session; the list fetched with a
  wrong series filter; a 1:1 bonus listed twice under two subjects on one day; a watchlist
  analysis made on a Saturday.

## Production watch (proposed, after the first weekly run with it)

`FIX-034-W1` (read-only): after the first Saturday run after the deploy, the run's summary shows
`corporate_actions.fresh` true with rows, and `price_marks`; the screen file names no
`corporate_actions:` check; KMEW, MBAPL and KRISHANA's momentum and 52-week ranks read their own
rise (not the bottom); M&MFIN's close is its share's; and the list of `price_basis:` names is
read against NSE's list.
