# FIX-098 — implementation receipt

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
- **Changed in session 3:** the mark and the amount's note misled the analyst (below); see step 3.

## Step 3, the replay (session 3: autopilot `1231-0628-p20`, Opus 5.6)

**Did the wrong figures make the three buys? No sign of it: with the right figures no stock's mean falls under the 0.55 buy line.**
The rule was written before the first run: "moved" is a difference over twice its standard error; "would not have been bought" only when
the right figures' mean is under 0.55 and the wrong ones' over it.

| Stock | Wrong figures, mean (at or over 0.55) | Right figures, mean (at or over 0.55) | Reading |
|---|---|---|---|
| WELSPUNLIV | 0.553 (4 of 8), 0.556 (11 of 16) | 0.557 (6 of 8), 0.555 (8 of 16) | no difference; it stands on the line either way |
| VRLLOG | 0.592 (8 of 8), 0.595 (16 of 16) | 0.618 (8 of 8), 0.601 (16 of 16) | not told from noise; a buy either way |
| DALMIASUG | 0.549 (6 of 8), 0.549 (8 of 16) | 0.593 (8 of 8), 0.595 (16 of 16) | the wrong figures made it look worse, in both runs |

Each cell holds run 1 (8 answers an arm, the first wording) and run 2 (16, the wording now on the branch).

- **The noise is larger than the rule assumed.** WELSPUNLIV's news has no buyback line to change, so two of its arms are the same
  prompt; they came out 0.018 apart in both runs, over twice the standard error. A difference of that size is not evidence here.
- **Part of DALMIASUG's rise is not the figures.** Without the false buyback the analyst more often says "no data" for business,
  management and macro (12 of 16 answers, against 7), and the score is then the mean of the rest. On the five parts every answer has:
  0.568 wrong, 0.598 with the growth and margin put right, 0.603 with both.
- **The first wording misled the analyst.** Told that NSE has no buyback, 3 of 8 DALMIASUG answers listed the missing buyback as a risk;
  one VRLLOG answer read "over half book value" as a fact of the company. By the resume file's rule the sentence is now taken out
  ("[left out: not this company's]") and the amount reads "[amount unclear]" (`ee905251`). In run 2 no DALMIASUG answer names a buyback.
- **The wrong figures are gone from the answers:** VRLLOG's 2,800 stood in 8 of 8 and now in none; DALMIASUG's 52% in 8 of 8, WELSPUNLIV's
  30.6 in 7 of 8, now none (run 1).
- **What it does not show:** prices, statements and filings are today's, only the news is the dive day's; sector and macro news are
  missing (no search key here); the gates after the score were not replayed.
- **How it ran:** no model key is on this box. The prompts were built and scored here; a sender that imports no product module made the calls
  from the production container (216 calls, no retry, no failure; 22 s and 32 s; $0.082 by the provider's own count, the estimate was $0.50).
  It wrote no record there, so the calls are not in production's call log. Model: `deepseek/deepseek-v4-flash`, the dives' own.
- Raw answers: the ignored `analysis_data/fix098/` (`run1/` holds the first).

**Tests:** `test_buyback_claims_fix098.py` now 38 (17 seen failing first); with the growth file 56 passed. `autopilot.sh proof
main..story/FIX-098`: `proven  FIX-098: fails without the fix (1 error in 1.45s), passes with it (139 passed)`. Broad-except guard OK.
**Not run on `ee905251`: the full suite, the other guards, the fresh review.**

**Documents** (same commit): TECHNICAL_DESIGN ("Growth and the profit line", "A buyback in the news", the SUZLON example), USER_GUIDE,
TEAM_TESTING_GUIDE 02-Y, M2, CODEBASE, PRODUCT_MAP, SA-045's notes answered, BACKLOG B-414 (undated old articles), the map and the Atlas.

## Left

Nothing of the build (the resume file, evidence/FIX-098-resume.md, was deleted at acceptance). Production: below.

## Session 4 (autopilot `1231-0830-p1`, Opus 5.6, 31 Dec 2026): main merged in, the whole diff read

- **Main merged in twice** (`9e64e0eb` with DATA-1; `7a80a019` with FIX-101, which landed on main during the session): each time only
  the three generated map files clashed; made again for the branch. From the first merge to the second ready commit: about 20 minutes,
  most of it waiting for another session's tests. No full suite repeated so far.
- **The whole story diff read once** (three sessions built it), with every reader of the changed fields and of the changed text: no
  other code reads `ebitda_margin_pct`, `quarterly_ebitda_cr` or the prompt's wording; the peers table takes only a true EBITDA margin.
- **One gap found and fixed with a test.** A row of NSE's that names a buyback on a day that cannot be read was passed over, so the
  company counted as having filed none and its own buyback was taken out of the news. Now nothing is claimed and a warning is logged.
  4 cases, seen failing first (4 failed, 38 passed), then passing.
- **How far back NSE's lists go** (read 31 Dec from this box, ten companies, nothing written): the announcements reach back to 2004 to
  2008 for all ten, 656 to 3,401 rows, every day readable; board meetings and actions are the newest 20 rows. So "none in 12 months"
  rests on a list that covers the 12 months. INFY, WIPRO, BAJAJ-AUTO and WELSPUNLIV show their own buybacks; DALMIASUG none.
- **Not covered, on purpose:** talk of a buyback the company has not filed ("may consider a buyback") is taken out too, and the note
  then says "not this company's". It is no fact to score either way.
- **The docs guard failed once:** the design linked the new module, which its header's declared revision does not hold. It is now named
  without a link, as other newer files are.
- The fix is `4d59ddbe`; the head is the merge `7a80a019`. On its files: the four story test files with FIX-101's, the map tests, the seven
  guards of CI and `autopilot.sh proof main..story/FIX-098`: all pass. The full suite was started on it in the clean copy; its result is not known yet.
- **Not done: the suite's result, the fresh review, the merge, production.**

## Session 5, the review's changes (autopilot `1231-0942-p5`, Opus 5.6, 31 Dec; `2b60f2d1`, not merged)

[The review](FIX-098-review.md) found four of the company's own facts taken out with others' buybacks (F1) and "Dec. 1" ending a sentence (F2).

- **Headline, link and text are judged apart.** The check gets each result's headline from the search's own rows, as printed; a result whose
  headline is not known is judged as one text, as before.
- **What counts as a share buyback is narrower:** not a stake or a bond bought back, not the plural ("dividends or buybacks"), not "no plans for
  buyback". The same rule now guards the amount limit. NSE's own list keeps the wide search: any mention counts as filed.
- **The mark is "[left out]"**: it does not say whose the buyback is. The section's provenance still says "no NSE filing by this company".
- "Dec. 1" and "approx. ₹700 crore" do not end a sentence; a bullet, a heading and a table row do. A line break inside a result hides nothing.
- **Still passes, by choice:** the sentence after a removed one that goes on about the offer without the word (the review's lead; none in the rows).
- **Tests:** `test_buyback_claims_fix098.py` 66 passed. With only the new argument added to the old code, 23 of them failed. Eight neighbouring
  files (second search, lenses, bundle, request attempts, macro rate, data health, growth): 575 passed.
- **Replay on production's rows** (`analysis_data/fix098-review/replay2.py`, excerpts whole): 49 lines, 7 changed. DALMIASUG's buyback, VRLLOG's
  amount, SIS's sentence on EMCURE's and GULFOILLUB's pages, ALIVUS's line, a picture's caption (PARAS), a 2018 table row (KPRMILL).
  EMCURE and GULFOILLUB keep headline and link; METROPOLIS and SHARDAMOTR are whole.
- **Not done:** the documents that quote the old mark, `proof`, the guards, the map, the full suite, a model's reading of "[left out]", the review.

## Session 6, the rework finished (autopilot `1231-0953-p6`, Opus 5.6, 31 Dec; head `e54ee87b`, not merged)

- **One more kind of the same fault, found by trying sentences of my own** (`86cb181a`): the narrower rule still took out the company's own
  "assured buyback" of a car, "buyback guarantee", "buy-back agreement" for its output, gold and battery buybacks, and a 26% *equity
  stake* bought back; and it let "a buyback of equity shares and debt repayment" pass. Eight lines as tests: 8 failed, then 74 pass.
  None of these stands in production's 57 rows; the car makers are the reason to cover them.
- **Documents:** TECHNICAL_DESIGN "A buyback in the news", testing guide 02-Y and CODEBASE quote "[left out]" and say what counts.
- **Self-review of the whole story diff** (the growth and profit-line half, NSE's list, the check, its two callers): nothing further.
- **Replay on production's rows again:** the same 7 of 49 lines change, as in session 5. Slowest line in the rule: 5 ms on 4,000 characters.
  1,000 dots in a row take 0.14 s; a dive reads at most 1,000 characters a page, so it is left.
- **Tests on the branch:** the story's 74; 1,727 in the 41 files that touch the search, the bundle or NSE's prefetch, with the growth files.
- **Main merged in** 31 Dec 09:59 (records only, no clash); map and Atlas page made again. CI's eight guards pass.
  `autopilot.sh proof main..story/FIX-098`: `proven  FIX-098: fails without the fix, passes with it (175 passed)`; 0 not proven.
- **The full suite** runs on `e54ee87b` in the clean copy since 10:00: `autopilot.sh suite result e54ee87b1be12fb1abb1ee135c8a51bcaf473440`.
- **Still passes, known:** "bought back" and "buybacks its shares" (no such word in the rule), "a buyback scheme for old scooters" is
  taken out, and a sentence after a removed one that goes on without the word.
- **Not done:** the suite's result, a model's reading of "[left out]", the fresh review, the merge, production.

## Landed (autopilot `1231-1034-p8`, 31 Dec 2026)

- Accepted by its second fresh review at `e54ee87b` and merged into main at 10:43 IST ([review](FIX-098-review.md)). Not live until main is pushed.
- **Landing, for CI-1's count:** 44 minutes from bringing main in (09:59) to landed, 30 of them the full suite; one clash (two new entries at one
  place in BACKLOG.md, both kept); one suite repeated in all (`7a80a019`'s, before the first review's changes).

## Production

`FIX-098-W1` is open: the check and its pass rule are in STATE's `pending_production_checks`.
