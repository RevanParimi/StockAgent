# FIX-098 — implementation receipt (in progress)

Card: [FIX-098](../stories/FIX-098.md) · lane: decision path (the figures every analysis scores) · branch `story/FIX-098`.
Session 1: autopilot `1231-0540-p18`, Opus 5.6, 31 Dec 2026. Production was read only (four probes; output in the ignored
`analysis_data/fix098/`), at the owner's standing word, CLAUDE.md section 9.

## What the four facts are

| Buy | The text said | True | How it passed |
|---|---|---|---|
| VRLLOG, 22 Dec | a ₹2,800 Cr buyback | **wrong:** ₹280 Cr at ₹320, up to 87.5 lakh shares, 5% of the company (its own call of 5 Nov) | a headline a search returned on 5 Dec had the misprint. From 19 Dec the analyses say ₹280 Cr; the shelf idea keeps the first text |
| WELSPUNLIV, 23 Dec | EBITDA margin 30.6%, revenue +25.5% YoY | **wrong:** 12.9% and +16.9% (its Q2 call and results) | our code, both (below). The right margin was in a search result beside it |
| DALMIASUG, 23 Dec | Q2 FY26 in one text, Q2 FY27 in the other | Q2 **FY27** (quarter to 30 Sep 2026) | the model's slip |
| DALMIASUG, the same texts | revenue +52% YoY | **wrong:** +7.3% (₹1,060.81 Cr against ₹988.72 Cr) | our code |
| DALMIASUG | a ₹700 Cr buyback at an 18.28% premium | **another company's:** Dalmia Bharat Ltd, the cement maker, 23 Nov 2026 | a post naming the sugar company carried the cement company's news |
| DALMIASUG | estimate "just upgraded", ₹38.10 to ₹45.50 | **an old article** (inference: it calls ₹45.50 a 4.8% fall, so from about ₹47.8 trailing; trailing is ₹30.68 now) | the search result has no date |
| NITINSPIN, 28 Dec | 11.6x forward P/E against peers at 2.63-6.65 price-to-book | the case holds two right facts (P/B 2.55 against peers' 2.63-6.65; 11.6x forward P/E). The written reason mixed them | wording. Its "+23% YoY" is ours: the company grew 29.6% |

Not known yet: whether a buy would have been refused with the right figures. No score was run again.

## The cause in our code (`services/data/fetchers/fundamentals.py`)

1. **"Revenue YoY" was not a year.** It compared the newest quarter with the oldest of the four read, three quarters back. Written
   down on 26 Sep (SA-002's review, N1), rated low and routed to SA-045, which has not run; so every analysis went on reading it.
2. **"EBITDA" was Yahoo's "Operating Income" row**, or gross profit without it.

Measured 31 Dec on Yahoo's statements of the 106 shelf and held stocks that have one (110 asked; 4 are funds):

- 66 have a year-ago quarter. The old figure is off by 9.2 points at the median, by over 10 points in 31, and has the wrong sign in
  4 (three are held: EIHOTEL, HAL, SBIN). The other 40 have no year-ago figure at Yahoo and still showed a "YoY".
- 88 have an EBITDA with depreciation. The old margin was lower than it by 4.4 points at the median, and higher by over 3 points
  only in WELSPUNLIV.

## Step 1, built (`2d823acf`, not merged)

- Growth finds the quarter before and the same quarter last year by date; without the figure it is "not available".
- The year-ago figures stand in the text, since the model called the oldest quarter "a year ago" itself (VRLLOG's EBITDA).
- The profit line goes by its row's name: EBITDA (only beside a depreciation row), else EBIT, operating income, gross profit.
- Tests: `test_growth_and_margin_fix098.py`, 18, on the companies' figures; seen failing first. Older expectations that pinned the
  wrong labels were corrected in the FIX-003 and FIX-059 files. The four files: 256 passed.
- `autopilot.sh proof main..story/FIX-098`: `proven  FIX-098: fails without the fix, passes with it`.
- **Not run: the full suite, the guards on the branch, the fresh review.**

## Step 2, built (`93d93281`, not merged; session 2: autopilot `1231-0550-p19`, Opus 5.6)

- **Another company's buyback.** The NSE prefetch now says when this company last filed a buyback (`nse_data["buyback"]`), from every
  row NSE sent, not the ten kept for the prompt. With none in 12 months, a news line that names a buyback carries a mark: "Do not
  count it". Read live on 31 Dec: DALMIASUG none in 656 filings; VRLLOG, WELSPUNLIV and Dalmia Bharat (DALBHARAT) each have theirs.
- **An impossible amount.** An amount said of the buyback itself is taken out when it is over half the book value and over a tenth of the
  market value. VRLLOG: the limit is about ₹629 Cr, so ₹2,800 Cr goes and the true ₹280 Cr stays.
- Both the company news and the second search's excerpts are checked; the search shadow keeps the raw rows. What was done stands
  in the section's provenance.
- **Still passes:** a misprint under the limit, any other wrong figure in the news, an undated old article.
- Tests: `test_buyback_claims_fix098.py`, 33, on the dives' own lines; seen failing first. The 40 related test files: 1,759 passed (31 Dec, 06:27).
- `autopilot.sh proof main..story/FIX-098`: `proven  FIX-098: fails without the fix, passes with it` (both steps under one id).
- One small test run (33 tests, 2 s) overlapped the start of the DATA-1 chat's suite: it had started a minute before, unseen.
- **Not known yet:** whether the analyst obeys the mark, and whether a buy would have been refused (the replay is written, not run).

## Left

See [the resume file](FIX-098-resume.md).
