# ATTR-1 receipt — where the September-November gap to the NIFTY 50 came from

**Accepted by its fresh review** ([ATTR-1-review.md](ATTR-1-review.md); merged as `f6042fe`):
the headline numbers re-derived; stage 3's figures restated there without funds (F1). Card [ATTR-1](../stories/ATTR-1.md), the owner's word
of 1 Dec 2026 ("run the attribution"; CLAUDE.md section 9). Profit-path step: **measure** (for
invest, hold and sell). Audit: [decision-path audit](../../../audit/2026-12-01-decision-path-audit.md),
gap 1.

**Lane: decision path** (the card's): an analysis that decides the next changes to what is
bought and sold. The code is on `story/ATTR-1` (`f2cc957`, base `7ba0d52`); a fresh session
reviews it and re-derives the headline numbers (AGENTS.md step 4, REVIEW.md). Diff digest
`b784877be187f8db` (sha256, first 16, of `git diff --binary 7ba0d52 f2cc957`); review-input
manifest [ATTR-1-manifest.json](ATTR-1-manifest.json) (10 files, `review_input_sha256`
`2b05ebf3`; verify with `scripts/docs/kt_manifest.py verify`).

Autopilot `1201-1936-p1` on the code-server, Opus at xhigh, Tue 1 Dec 2026 from about 19:36 IST.

## The answer

**The ideas' gap to the NIFTY 50 came from the size of the stocks the product can pick, not from
the screen; the deep dive added nothing measurable and may cost against simply taking the
screen's top ranks; and the book's own gap is almost all its idle cash.**

1. **Universe (size): lost it.** For the screens run from 29 Aug (7 matured at 30 sessions), the
   whole floor-passing universe (about 1,060 stocks a week, 54% micro, 23% small, 14% mid, 9%
   large by count) trailed the NIFTY 50 by **-7.71 points** (median -7.32; ahead in 1 of 7
   screens). Its size-matched index explains **-7.14** of it (93%); the universe against that
   index is -0.57. In July and August the same universe **beat** a falling NIFTY 50 by +3.46,
   of which size +4.25. The sign follows the size cycle, not any choice of the product.
   *How sure:* strong for this period (7 screens, about 7,400 stock-windows, size alone explains
   93%), but it is one regime switch, about two independent periods: it says size drove the
   result, not that small companies will keep trailing.
2. **Screen: earned money, in both periods.** The cut beat its universe by +2.98 (Jul-Aug, 7 of 7
   screens) and +2.17 (from 29 Aug, 5 of 7) at 30 sessions; against the rest +2.69 over all 14
   screens, median +3.00, 12 of 14 (PR-041's corrected figures: +2.80, +3.08, 12 of 14). Against
   its own size-matched index +2.25. *How sure:* as PR-041; this is the one stage with a measured
   edge.
3. **Deep dive: cannot be told; it leans negative against the screen's own ranking.** *(Review F1: with the funds in the cut before 23 Oct left out, shelved less top N is -9.17 at 30 sessions, 22 stocks; see the review.)* The stocks
   the run shelved against the cut they came from: **+0.46** at 30 sessions (median -0.15; 9
   screens, 26 stocks) and -0.12 at 10 (14 screens, 55 stocks). Against the cut's top N by screen
   rank (N = the number shelved): **-3.58** at 30 (median -4.84, ahead in 4 of 9) and -2.61 at 10
   (median -3.04, 4 of 14). Conviction does not rank: from 29 Aug at 30 sessions, against the cut,
   0.55-0.62 -1.18 (n 37), 0.62-0.70 -4.09 (n 17), 0.70 and above -7.09 (n 2); at 10 sessions the
   top band led (+2.71, n 6). *How sure:* weak; 26 stocks at 30 sessions, 6 of them from 29 Aug.
4. **The book: its gap is idle cash.** From 28 Aug to 30 Nov the book trailed its own equity held
   in the NIFTY 50 by **-7.86 points** (each step on its own equity): **idle cash -7.50**, holdings
   -0.36. It held 69% cash on average (Oct 82%, Nov 68%; the Rs 90 lakh of 19 Nov waited while the
   NIFTY 50 rose 13.4% in November). In rupees: -Rs 3,36,561 = idle cash -Rs 2,43,654 + holdings
   -Rs 92,907. Entries cost nothing: 39 idea buys paid -0.17% against the idea's entry (median
   -0.55; 3.3 sessions late on average). Exits are mixed: 18 sales held on 30 sessions more would
   have made +1.10% (median -1.54), +1.88 against the NIFTY 50 (median -0.16). *How sure:* the
   cash figure is arithmetic on the book's own records (95 value points); the trade figures are
   small samples.

Why the book was mostly cash in September and October: few ideas reached the shelf (1 or 2 a week,
of about 19 dives), so little was bought (1 buy in September, 2 in October) while sales went on.

**Against PR-038's -13 points.** PR-038 measured each BUY dive's would-be buy inside its band, up
to 30 days after the dive and re-dives included (n 24 at 30 sessions). Here every idea shelved on
a run day, entered at the next close, trails the NIFTY 50 by -5.59 at 30 sessions from 29 Aug
(n 6) and -1.22 at 10 (n 43), and **beats its size-matched index**: +3.34 (n 6, 4 of 4 screens)
and +1.00 (n 43). The same size effect, on a different unit.

## Recommendations (labelled as recommendations; the owner and FLOOR-2's own phase decide)

**For FLOOR-2's rule.**

- R1. Judge edge against **both** yardsticks: step the active share **up only when the active
  picks beat the NIFTY 50 and their size-matched index**, and **down whenever they trail the NIFTY
  50**. Against the NIFTY 50 alone the share would follow the size cycle (+4 points in Jul-Aug,
  -7 in Sep-Oct); against the size-matched index alone it would hold the book far behind the
  owner's market in a small-company slump.
- R2. **Start at the floor.** The card's example range, 40% to 80% of equity, with the rest in the
  ETF (FLOOR-1). Since 29 Aug the picks trailed the NIFTY 50 and the dive has no measured edge,
  so the rule's first target is 40%.
- R3. A rolling window of **60 sessions**, read monthly, a step of **10 points** a month, and a
  **dead band of 1 point** each way (PR-041's bar), so a month of noise does not move the share.
  At 30 sessions one screen's universe moved -17 to +5 points against the NIFTY 50 here, so a
  shorter window would chase size.
- R4. Measure the picks the way this report does (equal weight, entry at the close after the
  shelving), so the rule's figures and this receipt's can be compared.

**For the audit's step 4 ("fix what step 1 finds").**

- R5. **Size first, as a measured yardstick:** add the size-matched index beside the NIFTY 50 in
  the scorecard and the auditor (the audit's step 3), reusing this report's construction. Skill is
  the picks against that index; the owner's bar stays the NIFTY 50, which FLOOR-1 and FLOOR-2
  protect.
- R6. **The size mix is an owner's choice, made explicit:** the floors admit about 1,060 stocks,
  about 77% small and micro by count, so every idea carries that bet by default. Options, each to be
  tested in shadow before any change: keep it (FLOOR-1/2 bound the cost), or cap micro companies in
  the cut, or rank within size buckets. No change to the screen now: it is the one stage with a
  measured edge.
- R7. **Test the dive as a veto in shadow:** shelve the cut's top N by screen rank unless the
  dive rates it below the floor or abstains, beside today's shelf, graded forward by PR-017's
  lanes, with a rule fixed before the data (at least 8 matured screens at 30 sessions, mean and
  median lead above +1 point, ahead in at least 60%). Today's evidence (-3.6 points, 26 stocks)
  is too thin to change the live dive.
- R8. **Idle cash is the book's largest measured loss:** FLOOR-1 is its direct fix. Entries and
  exits show no cost worth a change now.

## What was built (on `story/ATTR-1`)

| Path | What |
|---|---|
| `scripts/attribution.py` (new) | the report: stages 1 to 5, per screen and pooled (all, before and from a split date) at 10, 30 and 60 sessions; text or `--json`. Reuses `screen_cut`'s entry, rest and price view, `missed_risers`' readers |
| `tests/unit/test_attribution_attr1.py` (new) | made-up markets, every expected figure worked out from fixed rates: 15 tests |
| KT section 8, PRODUCT_MAP, guide 06-V | the report |
| architecture map: M11.2's curated file, `model.json`, `TREES.md`, both pages | the new script, regenerated and rebuilt |

## Decisions (taken as recommended, CLAUDE.md section 2)

- D1. **Entry and horizons are PR-041's** (the close of the first session after the run; 10, 30,
  60 sessions; chained returns in FIX-034's price view), so stage 2 re-derives PR-041.
- D2. **The universe** is the cut, the rest inside the floors and the guards' rejected, equally
  weighted: what the screen could have picked.
- D3. **Size buckets** from today's NSE lists: NIFTY 100 (large), MIDCAP 150, SMALLCAP 250; any
  other stock is micro and counts as the NIFTY MICROCAP 250. The card names four indices; the
  NIFTY 100 and MICROCAP 250 were added so every bucket has its own index.
- D4. **Dived** is a score-history analysis on the run's Saturday from 12:25 IST (PR-039's
  `analysis_kind`), the later one where a stock was dived twice; **shelved** is an `added` or
  `redived` event that day. The history begins 26 Aug, so the split date is 29 Aug (the first run
  with dives on record): the earlier screens have shelved groups only.
- D5. **The groups are of the cut** (the card's comparison); every idea shelved that day,
  re-dives and IPOs included, is shown apart. A shelved stock with no dive on record is neither
  dived-not-shelved nor not-dived.
- D6. **Pooled each screen equally**, with stock-by-stock pools (each return less its own
  screen's cut mean) for the small groups.
- D7. **The book against its own equity in the NIFTY 50**, step by step between value points:
  excess = profit less equity times the index's move; idle cash = cash times minus the move;
  holdings = the rest. Rupees follow the money; points weigh each step on its own equity, so the
  Rs 90 lakh of 19 Nov does not dominate them.
- D8. **Idea buys** are autopilot BUYs with verdict DEPLOY or SWITCH, against the latest shelving
  on or before the buy; ADDs and the July seed are counted, not graded.
- D9. **Public prices with Sunday 8 Nov:** the root holds NSE's delivery files for every session
  (production's store lacks the 8 Nov special session, B-64), so the screen of 6 Nov enters on
  8 Nov and windows across it count it.

## The production read (at the owner's standing word, CLAUDE.md section 9)

Given 1 Dec ("run the attribution": read-only production records and public NSE prices, no
model calls). From the StockAgent folder (`railway status`: carefree-renewal), about 19:40 IST:

    railway ssh "echo <base64 of analysis_data/attr1/attr1_probe.py> | base64 -d | (cd /app && python -B -)"

The probe (`attr1_probe.py`, sha256 `ce62892d95559283`, logging off first, imports only
`core.config`) copied in memory, as one gzipped tar printed in base64: the 21 screens from 10 Jul
to 27 Nov, `dives.jsonl`, `dives.json`, `shelf.json`, `shelf_events.jsonl`, `listing.json`,
`corporate_actions.json`, the book's `transactions.jsonl` and `value_history.jsonl`, the store's
550 session dates and the score history's ticker, time, score, verdict and data gate from 25 Jun
(2,230 rows, no text). SQLite opened `mode=ro`; nothing written; dry-run first on an empty folder
(no file created). Output `analysis_data/attr1/probe-out.txt` (ignored, `bd96c7f8dd7b61ee`).

**Public data**, fetched on the code-server (no account): NSE's delivery files from 1 Mar to 1 Dec
(185 sessions: production's 184 and 8 Nov); six index series from NSE's historical endpoint
(NIFTY 50 equals Yahoo's `^NSEI` from PR-038 on 97 of 97 shared days; 9 Oct to 17 Nov +12.73%,
the audit's 12.7%); member lists NIFTY 100 (100), MIDCAP 150 (150), SMALLCAP 250 (251 as NSE
listed them), no overlaps. Production's floors equal the repository's (Rs 20, Rs 5 cr, 3, floor
0.55).

## Tests

- Focused: `tests/unit/test_attribution_attr1.py`, **15 passed** (4.95 s).
- Planted bugs: 22 one-line bugs, each run against the tests: **22 of 22 caught**. The first
  round caught 17; the five survivors (a shelved stock with no dive on record, a weekday shelving,
  the guards' rejected left out of the universe, a stock dived twice, an ADD graded as an idea buy)
  each got a test case.
- Guards: `check_kt_docs.py` errors `[]`; broad-except OK; deletions OK; watches OK; map
  `check.py` matches.
- Full suite through the memory guard on `f2cc957`: **PASS**. Main part 9,009 passed, 5 skipped, 1
  expected failure (433 s, peak anon 1,424 MB); browser part 62 passed (888 s, peak 1,940 MB).

## How to re-derive (for the fresh review)

On the code-server, from StockAgent, with the files under `analysis_data/attr1/` (ignored):

    git checkout story/ATTR-1
    .stockai/bin/python -B analysis_data/attr1/scripts/build_root.py analysis_data/attr1
    .stockai/bin/python -B scripts/attribution.py --root analysis_data/attr1/root \
        --indices analysis_data/attr1/public/index > /tmp/attr1.txt

| File | sha256 (16) | What |
|---|---|---|
| `attr1_probe.py` | `ce62892d95559283` | the production read above |
| `probe-out.txt` | `bd96c7f8dd7b61ee` | its output; `prod/` is it unpacked |
| `scripts/fetch_public.py` | `7d0b633cdc28fc42` | NSE delivery files for given days, member lists |
| `scripts/fetch_index.py` | `cb8e566ad25c7d75` | six index series, month by month |
| `scripts/build_root.py` | `ddacabaed0d84785` | the production-shaped root: `prod/` plus public files from 1 Mar (and `analysis_data/fix034/nse_dl`'s earlier days) |
| `report-final.txt`, `.json` | `0dd63ff1d02a3b85`, `69ae74bfe737f861` | the run behind every figure here (86 s, one CPU) |

Where `analysis_data/attr1/` is missing: rerun the probe (it reads only, at the owner's standing
word), the two fetch scripts and the build.

## Per screen at 30 sessions

Points; cut / universe / shelved of the cut / dived that day ("-" before the score history).

| screen | entry | cut | univ | shelved | dived | univ - N50 | size - N50 | cut - univ | cut - rest | shelved - cut | shelved - N50 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 10 Jul | 13 Jul | 40 | 1014 | 0 | - | +0.88 | +2.20 | +4.10 | +4.23 | - | - |
| 17 Jul | 20 Jul | 40 | 1013 | 3 | - | +2.36 | +4.11 | +1.67 | +1.69 | -0.59 | +3.44 |
| 24 Jul | 27 Jul | 40 | 1017 | 6 | - | +3.09 | +4.50 | +0.80 | +0.83 | -0.15 | +3.74 |
| 31 Jul | 3 Aug | 40 | 1024 | 3 | - | +4.18 | +5.57 | +3.18 | +3.48 | -5.99 | +1.37 |
| 7 Aug | 10 Aug | 40 | 1025 | 4 | - | +4.40 | +4.92 | +4.38 | +4.54 | -4.16 | +4.62 |
| 14 Aug | 17 Aug | 40 | 1030 | 4 | - | +4.71 | +4.40 | +1.84 | +1.96 | +8.59 | +15.14 |
| 21 Aug | 24 Aug | 40 | 1042 | 0 | - | +4.58 | +4.08 | +4.86 | +5.13 | - | - |
| 28 Aug | 31 Aug | 40 | 1043 | 0 | 20 | +3.63 | +2.64 | +4.75 | +4.97 | - | - |
| 4 Sep | 7 Sep | 40 | 1057 | 2 | 18 | -3.84 | -3.55 | +3.20 | +3.36 | -1.93 | -2.57 |
| 11 Sep | 15 Sep | 40 | 1061 | 1 | 19 | -4.07 | -3.68 | +4.25 | +4.50 | +1.41 | +1.59 |
| 18 Sep | 21 Sep | 40 | 1066 | 0 | 19 | -7.32 | -6.95 | +2.53 | +2.65 | - | - |
| 25 Sep | 28 Sep | 40 | 1076 | 1 | 19 | -12.00 | -10.61 | +1.86 | +1.91 | -0.08 | -10.22 |
| 1 Oct | 5 Oct | 40 | 1065 | 0 | 19 | -12.93 | -11.87 | -0.66 | -0.78 | - | - |
| 9 Oct | 12 Oct | 40 | 1072 | 2 | 17 | -17.44 | -15.93 | -0.74 | -0.79 | +7.03 | -11.15 |

Seven later screens (16 Oct to 27 Nov) have not matured at 30 sessions.

## Pooled, each screen weighted equally

Mean (median; screens, stocks; screens where the first side led).

**From 29 Aug** (runs with dives on record; NIFTY 50 +1.51 at 10, +4.25 at 30):

| stage | 10 sessions | 30 sessions |
|---|---|---|
| 1. universe - NIFTY 50 | -1.85 (-2.19; 12, 12,725; 4) | **-7.71** (-7.32; 7, 7,430; 1) |
| of it, size-matched index - NIFTY 50 | -1.73 (-1.89; 12; 4) | **-7.14** (-6.95; 7; 1) |
| of it, universe - size-matched | -0.12 (+0.01; 12; 6) | -0.57 (-0.39; 7; 1) |
| universe - NIFTY 500 | -1.16 (-1.76; 12; 4) | -4.94 (-4.59; 7; 1) |
| 2. cut - universe | +0.83 (+1.21; 12, 479; 10) | **+2.17** (+2.53; 7, 279; 5) |
| cut - rest (PR-041) | +0.86 (+1.27; 12; 10) | +2.26 (+2.65; 7; 5) |
| cut - its size-matched | +0.78 (+0.87; 12; 9) | +2.29 (+2.33; 7; 5) |
| 3. shelved - cut | +0.66 (-0.25; 9, 35; 4) | +1.61 (+0.67; 4, 6; 2) |
| shelved - cut's top N | -1.97 (-2.97; 9, 35; 3) | -5.28 (+1.72; 4, 6; 2) |
| shelved - not dived | +0.69 (+0.05; 9, 35; 5) | +1.01 (+0.71; 4, 6; 2) |
| shelved - dived, not shelved | +0.45 (+0.85; 9, 35; 7) | +4.54 (+0.33; 4, 6; 2) |
| shelved - NIFTY 50 | -0.72 (-1.48; 9, 35; 4) | -5.59 (-6.39; 4, 6; 1) |
| shelved - its size-matched | +1.42 (+1.17; 9, 35; 7) | +3.34 (+3.15; 4, 6; 4) |
| every idea shelved - NIFTY 50 | -1.22 (-3.65; 9, 43; 3) | -5.59 (-6.39; 4, 6; 1) |

**Before 29 Aug** (NIFTY 50 -0.33 at 10, -3.78 at 30; 7 screens): universe - NIFTY 50 +0.78 and
**+3.46** (7 of 7 at 30), of it size +1.16 and **+4.25**; cut - universe +0.95 and **+2.98** (7 of
7); shelved - cut -1.51 and -0.46 (5 screens, 20 stocks); shelved - top N -3.77 and -2.22.

**All 14 screens at 30 sessions:** cut - rest +2.69 (median +3.00, 12 of 14); shelved - cut +0.46
(-0.15; 9, 26); shelved - top N **-3.58** (-4.84; 9, 26; 4); universe - NIFTY 50 -2.13 (+1.62).
At 60 sessions, 8 screens (1 from 29 Aug): cut - universe +4.93 (median +5.23, 8 of 8 led);
shelved - top N -5.22 (5 screens, 20 stocks).

**Stock by stock, from 29 Aug, 30 sessions**, less the screen's cut mean: shelved +1.92 (median
+1.85, n 6); dived not shelved -1.59 (-2.17, n 59); not dived +0.39 (-1.22, n 214); top N +4.83
(+8.43, n 6). All screens: shelved +0.33 (-0.11, n 26), top N +2.75 (+3.16, n 26).

**Conviction, from 29 Aug**, less the cut mean (n): at 10 sessions below 0.55 -0.50 (114),
0.55-0.62 -0.41 (81), 0.62-0.70 -0.94 (56), 0.70 and above +2.71 (6); at 30 sessions -2.12 (75),
-1.18 (37), -4.09 (17), -7.09 (2).

**Size shares** (% of stocks with a return, all screens at 30 sessions, large / mid / small /
micro): universe 9.5 / 14.2 / 23.1 / 53.2; cut 7.3 / 12.2 / 26.0 / 54.5; shelved 0 / 15.4 / 30.8
/ 53.8.

## The book (`report-final.txt`, "THE BOOK")

| window | book | NIFTY 50 on its equity | gap | idle cash | holdings | points: gap = cash + holdings | mean cash |
|---|---|---|---|---|---|---|---|
| 11 Jul - 30 Nov | +51,191 | +4,07,162 | -3,55,972 | -2,45,888 | -1,10,083 | -9.80 = -7.75 + -2.05 | 58% |
| 28 Aug - 30 Nov | +71,798 | +4,08,360 | -3,36,561 | -2,43,654 | -92,907 | **-7.86 = -7.50 + -0.36** | 69% |
| July | -33,054 | +7,044 | -40,098 | -5,602 | -34,496 | -4.08 = -0.58 + -3.50 | 32% |
| August | +18,204 | -12,100 | +30,304 | +4,963 | +25,341 | +3.12 = +0.50 + +2.62 | 41% |
| September | +10,069 | -61,651 | +71,720 | +36,370 | +35,349 | +7.26 = +3.65 + +3.60 | 57% |
| October | -21,690 | +19,803 | -41,493 | -16,044 | -25,449 | -4.17 = -1.61 + -2.56 | 81% |
| November | +77,662 | +4,54,066 | -3,76,404 | -2,65,575 | -1,10,829 | -11.93 = -9.71 + -2.22 | 72% |

Rupees, price returns. The ledger: 47 autopilot buys, 16 seed buys, 21 autopilot sales, 1 manual
sale, 2 dividends, 1 deposit (Rs 90 lakh, 19 Nov); one idea buy had no shelving on record.

## Limits (the report prints them)

One market period with overlapping windows; today's size lists; equal weights against
capitalisation-weighted indices; dives known from 29 Aug only; a cut stock already on the shelf
or dived within the month counts as not dived; price returns only; the book's split treats value
points as the dates money moved.
