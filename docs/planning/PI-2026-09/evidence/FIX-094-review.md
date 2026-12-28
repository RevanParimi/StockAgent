# FIX-094: fresh-session reviews

**Second review: accepted at `fe8ccd00` (`story/FIX-094`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`** (its section is the last one). The first review follows.

**Verdict: changes requested, at `9b6e12fd` (`story/FIX-094`).** One finding is high: a sale by hand can now sell half the shares, for good, where the code before refused it. Fresh session, not a builder: autopilot `1227-1556-p17`, Opus 5.6 at xhigh, 27 Dec 2026.
Lane: decision path (money credited by a hand sale).

## Input

`git diff c4ccceed..9b6e12fd` (sha256 `b4a0edab6d08fdb2`, first 16), 12 files, three of them product files. `main` has no newer code. The whole diff, its callers and the story's tests were read.

**Nothing was run but two read-only probes of NSE's public list:** the runner was testing a push, and the context budget ended the phase first. So finding 1 rests on the code and on NSE's measured answers; its reproduction is written, not run.

## Finding 1, high: a stock's own list is cut at its 20 newest rows, and the sale takes it for whole

- **Where:** `core/portfolio/corp_actions.py`, `rows_to_sell`: `if rows: return {code: rows}, ""`. Any row at all makes the list an answer.
- **Measured at NSE, 27 Dec 2026** (`analysis_data/fix094/rev/probe_nse.py`, `probe_own.py`). `read_corp_actions` asks without dates and gets 20 rows at most:

| Stock | Asked without dates (as the product asks) | Asked from 1 Jan 1995 to 24 Dec 2026 | Bonuses only the second has |
|---|---|---|---|
| TCS | 20 rows, from 25 May 2022 | 90 rows, from 6 Jul 2005 | 2006, 2009, 31 May 2018 |
| WIPRO | 20, from 20 Jun 2019 | 51, from 29 Jun 2005 | 2010, 2017, 6 Mar 2019 |
| INFY | 20, from 4 Sep 2018 | 49, from 1 Jun 2005 | 2006, 2014, and a longer row of 15 Jun 2015 that names a bonus or a split |
| ITC | 20, from 3 Jun 2015 | 31, from 18 Jul 2005 | 2010 |

- **What it costs:** 100 TCS typed as bought in January 2018, before the 1:1 bonus of 31 May 2018, are 200 shares. At ₹3,000 they are worth ₹6,00,000. With the market's list out of reach the sale books 100 shares, ₹3,00,000, and the holding is gone. Before this story it was refused (503) and nothing was lost.
- **It needs no failure at NSE.** Opening the screen with a 1992 holding starts the read since 1995, 41 s. A Remove pressed in its first half minute waits 10 s, gives up ("still being read") and asks for the stock's own list. That is the story's own case.
- **Why no test saw it:** the stand-in for NSE (`_Nse.actions` in `test_corp_actions_unread_fix075.py`) gives a stock's own rows without the cut.
- **Who is hit:** a holding added by hand or imported with a date older than its 20 newest rows. Production has none (25 Dec). A position the autopilot bought has its older bonuses booked already.

**What the change must hold:** an own list answers a sale only when it reaches back to the first purchase (`first_bought`, or 1 Jan 1995 if that is later). Two ways:
1. **Recommended:** ask for the stock with dates, from 1 Jan 1995 to today. One request gave the whole history of all five stocks tried. Not measured yet: a fund (GOLDBEES, NIFTYBEES), and whether a dated answer has a cut of its own above 90 rows.
2. At the least: refuse when the list has 20 rows or more and its first ex-date is after the first purchase (`idea_lanes.LIST_CUT_ROWS` names the same cut, from FIX-049).

Tests: the stand-in cut at 20 rows; the sale with the market's list down, and during the screen's long read, sells 200 shares or is refused. The documents say what the list holds.

## Other findings

| Severity | Finding | Disposition |
|---|---|---|
| Low, older than this story | The evening sync reads the same cut list and takes it for whole, so a holding added with an old date misses its older bonuses in the book (the screen, on the market's list, has them) | [BACKLOG](../BACKLOG.md) B-395 |
| Low | B-394 is right by the code: removing a holding typed with the year 205 books every bonus and dividend since 1995 | Stays in the BACKLOG: no such row exists, and the sync does it already |

## Read, and no fault found

- **The floor of 1 Jan 1995:** NSE gave no row for 1993 and 1994; its first are 4 Jan and 22 Feb 1995. The floor is in both readers (`actions_between`, `known_actions`), and the list kept and the one stored are judged by it.
- **`_lists_rows_to` from the end:** NSE's answer for 2026 (2,096 rows) is oldest first, so the newest are at the end; every row is still read when none fits.
- **Two locks:** never taken one inside the other; each question has its own name in `_ask_failed`.
- **Which list failed:** no rows beside an unread stock means the market's list did not answer, since one that answers names at least one stock.
- **A list kept that starts in 1995** is not swapped for the shorter stored one within a day.
- **The four stocks compared** (TCS, RELIANCE, HDFCBANK, OLAELEC): each own list holds every row the market's list has for it in 2026.

## For the next session (written, not run)

`analysis_data/fix094/rev/test_rr_fix094.py`: copy it to `tests/unit/`, run it on `9b6e12fd`, take it out after. F1 (three cases) should fail there; F2 prints what the sync books. C1 to C10 are the rest of the contract: the card's book, a close from before the ex-date, a sale after a sync, lots of 1992 and 2026,
two sales at once, a refusal and then a sale, the first and second open, what an open costs, and 40 random books against a model of its own. No planted fault of the reviewer's was tried.

## Production verification

Not started: nothing of this story is merged.

# Second fresh review, at `fe8ccd00`

Fresh session, not a builder and not the first reviewer: autopilot `1227-1723-p20`, Opus 5.6 at xhigh, 27 Dec 2026.

## Input

`git diff c4ccceed..fe8ccd00` (sha256 `56470aba530e1922`, first 16, as the receipt says), 12 files, three of them product files. `main` has no newer code. The whole diff, its callers, the story's tests and the documents' passages were read.

## Finding 1 of the first review: how the code answers it now

- `known_rows_of(code, on, since)` takes a list of fewer than 20 rows for whole, and one of 20 or more only when its first ex-date is not after the first purchase. Else NSE is asked with dates, and that answer counts only if it holds NSE's newest rows as well. Else the sale is refused.
- The cut inside one day is safe: what counts went ex after the purchase, so a list that starts on the day of the purchase misses nothing that counts.
- The cut list is kept as cut and the whole one as whole, so a list read for a new purchase never answers for an old one. A list kept yesterday does not answer today.

## Measured at NSE by this reviewer (public list, read only; `analysis_data/fix094/rev2/probe2.py`)

| Question | Result |
|---|---|
| Is a list of 10 to 19 rows, asked without dates, whole against the market's list since 1995? | 40 of 40 |
| Renamed or odd codes (TMPV, LTM, SAMMAANCAP, UNITDSPR, J&KBANK, BOSCH-HCIL): does the list with dates hold every row of the market's? | yes, all |
| Trusts with over 20 rows (EMBASSY 30, INDIGRID 39, MINDSPACE 24): the same | yes |
| Funds (GOLDBEES, BANKBEES, LIQUIDBEES): rows with dates | none, as the builder says; without dates 1, 9 and 1 rows, so never cut |

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low, older than this story | NSE's list begins in 1995 but hardly names a large company before June 2005 (INFY from 1 Jun 2005), so a purchase of 2000 gets no bonus of 2004, in any list | [BACKLOG](../BACKLOG.md) B-396 |
| Low, older than this story | A small company that moved to the main board: its bonus from before is in NSE's `sme` list alone (NPST, 2 Feb 2024) | Added to B-380 |

No finding of this story's own. Neither one above costs anything today: no holding was ever added by hand in production (25 Dec, both books).

## Tests, on `fe8ccd00` in a worktree of its own (17:34 to 17:45 IST, under the box's lock, not through the memory guard)

- **The reviewer's own cases** (`rev2/test_rr2_fix094.py`, git-ignored; the expected money worked out from the history, not by the product's code): 240 random books of 0 to 60 rows, one or two purchases from 1990 on, the market's list up or down, one of the stock's two
  questions failing, a close of Thursday or Friday. Each sale credits the right shares and dividends, or is refused with nothing written, and it is refused only when it must be. Also: a cut inside one day, rows without a day and days to come, the kept list read by the other
  readers and on the next day, eight sales at once (each stock asked for twice at most, 248 ledger rows, none lost), and a sale after the sync booked a part (100, 200, 400). All pass.
  At first nine of them failed on the test's own setup (Friday's price list not put in place; a ledger reader that stops at 200 rows); no product code was at fault.
- The story's file: 50 pass. The first reviewer's: 95 pass, the three of finding 1 among them. FIX-079's and FIX-075's files: 116 pass.

**Not run by this reviewer:** the planted faults (the builder's 34 of 34 are taken as reported; eight more are written in `rev2/mut2.py`), the eight guards and the proof (the builder's run was on this very commit), and the full suite, which is the condition.

## Verdict

**Accepted at `fe8ccd00`, if the full suite passes on a commit that holds it.** The card's four "Done when" lines hold: the first three in the story's tests, the fourth in both reviewers' cases as well.

## Production verification

Not started: nothing of this story is merged. Watch `FIX-094-W1` comes with the merge.
