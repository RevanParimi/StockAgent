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

- **Implementation** (autopilot `1128-1303-p6`, code-server, Opus 5.5 at xhigh, Sat 28 Nov 2026
  from about 13:03 IST, outside a push window). PR-038-R1 came first in the owner's order but is
  barred on a Saturday 12:00-15:00 IST, so the order's fallback, FIX-034, was taken. Baseline
  **`02a3ba0`** (`main`, 5 commits ahead of `origin/main` `2b5cc4c`). Production was not read;
  nothing pushed, deployed, run or sent.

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
