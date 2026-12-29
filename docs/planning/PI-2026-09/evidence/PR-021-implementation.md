# PR-021 — reported financials, kept with the date each became public (receipt; built, review required)

Lane: **decision path** (the card: it feeds the analysis later; now store, dated reader and shadow block only). Autopilot 1228-0929-p34
(Opus 5.6, 28 Dec 2026) measured the sources and wrote this design, then reached its context budget. Autopilot 1228-0936-p35 (Opus 5.6, the same day) checked it on the documents, corrected it (marked
**p35** below) and wrote step 1, `filings.py` with its tests: commit `44047a6c` on `story/PR-021`. **Its tests have not been run**: PR-024's suite
held the box. Autopilot 1229-2334-p2 (Opus 5.6, 29 Dec 2026) wrote steps 2 to 4,
commit `743137cf`, and reached its budget before a test ran ("Built, 29 Dec" below). Autopilot 1229-2343-p3 (Opus 5.6, 30 Dec 2026) read that
code, wrote its tests and fixed what they found, commit `44db1853` ("Tested, 30 Dec" below). Sessions 1230-0010-p4, 1230-0015-p5 and 1230-0020-p6 (Opus 5.6, 30 Dec)
reviewed it, wrote the documents and finished it: `95edfead`, status `review_required`.

## Measured, 28 Dec 2026: 30 stocks (10 named, 20 drawn at random from NSE's EQ list, seed 21)

Read-only requests from this box. Data and scripts: `analysis_data/pr021/` (outside git, this box only): the lists, 84 documents, Yahoo's statements.

| | NSE filings | Yahoo |
|---|---|---|
| 12 or more quarters | **19 of 30** | 0 of 30 (2 to 7 each) |
| 5 or more years | **18 of 30** | 17 of 30 (4 or 5 each) |
| Says when it was published | yes, to the second | no |

- **Order: NSE first, Yahoo fills whole periods NSE does not have.** Of the 11 short ones, 4 have no machine-readable filing at all
  (SIEL, THAKDEV, YOGI, BAYERCROP; Yahoo has 5 or 6 quarters of each), 2 are insurers (machine-readable only since the Mar 2025 quarter) and 5 were listed on NSE since May 2024.
- Where both cover one quarter on the same basis they agree (POLYCAB, GINNIFILA, SIRCA, RIR: 1.000; INDOCO's sales 0.975). Yahoo does not
  say consolidated or standalone, and its bank and lender sales are another figure (SBIN 0.54): never mix the two inside one period.

## What NSE gives [measured]

- **Old list** `corporates-financial-results` (`index=equities`, `symbol`, `period=Quarterly` or `Annual`): to the Dec 2024 quarter; XBRL
  from 2017 or 2018, older rows have `xbrl` ending `/-`. Published: `exchdisstime`, else `broadCastDate`.
- **New list** `integrated-filing-results` (`type=Integrated Filing- Financials`, `page`, `size`; rows in `data`): from the Mar 2025 quarter.
  Published: `creation_Date` (NSE's own time), else the later of `broadcast_Date` and `revised_Date`.
- **Formats** by file name: `INDAS`, `NONINDAS`, `BANKING`, `NBFC_INDAS`, `LI` (life), `GI` (general). Amounts are whole rupees whatever
  `LevelOfRounding` says.

**Traps, each needs a test on a real document:**

1. **The year-to-date column's dates are wrong in old filings.** Context `FourD` repeats the quarter's dates; the true period is in the facts
   `DateOfStartOfReportingPeriod` and `DateOfEndOfReportingPeriod` of that column (POLYCAB Dec 2024: context Oct to Dec, true Apr to Dec).
   Read by context, nine months' sales become a quarter's. Read the facts. Bank filings of 2018 and 2021 leave the start day out: their quarter
   column may take `fromDate` and `toDate` of NSE's list row (not tried yet), a year-to-date column without both days is skipped and named.
2. **A revision has `broadcast_Date` null** and its own `creation_Date`; 68 of 1,234 filings of 10 to 16 Nov 2026 were revisions. Dated by the
   original, it would show corrected figures before anyone had them.
3. **A blank column filed as zeros** (HINDALCO Dec 2021, `FourD`): sales, income, expenses and profit all 0 is "not given", not a zero.
4. **`fetch_document` refuses over 5 MB**; KOTAKBANK's and ADANIPORTS's Sept 2026 filings are 6.8 and 9.5 MB. Give it a limit argument (12 MB
   here) and parse with `iterparse`, clearing elements.
5. Column length decides the kind, not its name: 89 to 93 days a quarter, 365 or 366 a year; half-years and nine months are not stored.
   SWASTIKAIN's `OneD` is a half-year.
6. Two filings for one period are common (the Q4 file and the annual file, KISSHT twice in June 2026): equal figures add no row.
7. Facts with a dimension (segments, expense details) are never company totals: skip them.

**p35, found while writing the parser** (it ran as a script over the 84 documents: 83 give rows, SWASTIKAIN's half-year gives none):

8. **A document's own `Symbol` is the name of its day**: NSE lists Zomato's filings under ETERNAL, LTI's under LTM, TATAMOTORS's under TMPV.
   The design's rule "refuse another symbol" would have dropped those companies' whole past. NSE's list row names the company instead.
9. **The second column can be last year's quarter** (ADVANIHOTR and OLECTRA, March 2018: FourD is January to March 2017). Its own dates say so.
10. **Paid-up capital can be typed wrong**: AARON's March 2024 filing has ₹10,47,323.9 crore, 1 lakh times its own balance sheet's. No share
    count is given when the two differ by over 1%.
11. **The non-current receivables line is often left out** (12 of 38 balance sheets). In all 12 the other non-current financial assets add up to
    the sheet's total without it, so it counts as nil only when that sum shows it.

A missing day is taken from NSE's list row (quarter and year), and a period NSE does not list for the document is refused.
One document listed several times (at most 2 minutes apart in 194 cases) takes the latest time. The date is the machine-readable filing's: the PDF was often out
earlier (by a month in 2018), so a replay of the past may know a figure late, never early.

## Design

**`services/data/financials/`**, three modules (map: M2.4), and two list functions in `nse_disclosures.py`.

- **`filings.py`** (pure): document text → rows. A row: basis, `quarter` or `year`, period start and end, `published_at`, source, document,
  format, `figures`, and `missing` (field → why). **p35:** a document's own symbol
  is not checked (trap 8); a DTD is refused by its own check, since the shared reader builds the whole tree in memory.
- **Figures**, in rupees, only when the filing has the lines; nothing is estimated:

| Figure | Ind-AS and others | Bank | NBFC |
|---|---|---|---|
| sales | `RevenueFromOperations` | `InterestEarned` | `RevenueFromOperations` |
| operating profit | sales less `Expenses` plus `FinanceCosts` and depreciation | `OperatingProfitBeforeProvisionAndContingencies` | missing: interest is its cost of goods |
| net profit (minorities included) | `ProfitLossForPeriod`, `ProfitLossForThePeriod` | the same | the same |
| cash from operations | `CashFlowsFromUsedInOperatingActivities`, year rows only | same | same |
| receivables | current plus non-current | missing | `TradeReceivables` |
| debt | `BorrowingsCurrent` plus `BorrowingsNoncurrent` | `Borrowings`, never deposits | `Borrowings`, `DebtSecurities`, `SubordinatedLiabilities`, `Deposits` |
| other income | `OtherIncome` | same | same |
| share count | `PaidUpValueOfEquityShareCapital` over `FaceValueOfEquityShareCapital` | same | same |

  Insurers: sales `GrossPremiumIncome` or `GrossPremiumsWritten`, profit `ProfitLossAfterTaxAndExtraordinaryItems` or `ProfitLossAfterTax`;
  the rest missing by name. Checked by hand on POLYCAB Sept 2026: operating profit ₹1,422.5 crore from both sides of the statement.
- **`store.py`**: one file per company, `{data}/financials/<CODE>.json` (check the folder is on the volume), written atomically, rows only
  added. `as_known_on(rows, moment)`: rows with `published_at` at or before the moment (a date means the end of that day), then for each
  period the latest figures. A Yahoo row has no publication date: it counts as known from the moment we first read it. One basis per answer:
  consolidated when the company files it, else standalone. `coverage()`: companies, 12 or more quarters, 5 or more years, missing by field.
- **`shadow.py`**: like `search_shadow.py` (one daemon thread, bounded queue, returns at once, never raises, not in the guest lane), queued from
  `base_orchestrator.py` after the analyst returns. It lists the company's filings (new list at most once a day, old list once), reads new
  documents newest first (consolidated only where there is one; the annual file instead of the Q4 file), at most 40 a run, then builds the
  block **as known at the analysis's own moment** and appends run id, ticker, time, today's fundamentals text and the block to
  `data/logs/reported_financials.jsonl`. No new job, so no push window moves.
- **The block:** up to 8 years and 8 quarters in ₹ crore, each with its filing day; cash from operations over net profit for the last 3 and 5
  years; what is missing, by name. The analysis never reads it.
- **Settings:** `reported_financials.enabled` (true; false is the rollback), `max_documents_per_run` (40).

- **p35, settled for steps 2 to 4:**
  - Basis: decided on the rows known at that moment: consolidated when the newest consolidated period is within 200 days of the newest
    NSE period, else standalone. `shadow.py` applies the same rule to the list first and reads only that basis's documents.
  - A period's figures are taken field by field, each from the newest known row that gives it: a later filing that leaves a line out does
    not take it back. A new row is not added when, at its own time, the answer already holds the same figures.
  - The company's file also keeps the documents read (by file name) with their result, so none is read twice; a failed request is tried again.
  - The older non-Ind-AS format has no operating profit: it does not tell a lender from the rest.
  - Cash from operations over net profit is not shown for banks, NBFCs or insurers: it moves with loans and premiums.
  - **Yahoo's lines against 43 filing columns** (`analysis_data/pr021/yf30.json`), read where the profit agrees, so the basis is the same.
    6 quarters: sales 0.98 to 1.00 of the filing's, operating income plus depreciation 1.00, other income 1.00 to 1.07. 9 years: sales 0.92 to
    1.00 but RAMAPHO 0.72, cash 1.00 but SIRCA 1.30. Not to be used: yearly operating income (0.40 to 1.60) and other income, receivables (0.83
    to 0.87 for TCS, INDGN, POLYCAB), debt (60 times, POLYCAB), share counts (rewritten for later bonuses and splits, up to 10 times).
    So a Yahoo row has sales, net profit, quarterly operating profit and other income, and yearly cash; the rest is missing by name, and
    so are a lender's sales (CHOLAFIN 0.53 to 0.55). Ask Yahoo at most weekly, and only when NSE gives under 12 quarters or 5 years.

**Tests:** the invariant (no row published after D, over random D and every fixture company); each trap above on a cut-down real document in
`tests/fixtures`; a restated figure is a new row and the old one is still read before its date; a field that is missing is named; today's
prompt is byte for byte the same with the shadow on; a failed or slow NSE changes no analysis.

**Records owed with the code:** `CODEBASE.md`, KT sections 3 and 4, M2 and M11 module pages, testing guide, map (M2.4, `stores.yaml`,
both pages rebuilt), watch `PR-021-W1` (two weeks of rows: coverage, agreement with today's text, block size), EDGE-ROADMAP's row.

**Open for the builder:** NSE is asked at most 3 times a second across the whole process, so a first fill (about 33 documents, 11 seconds or
more) shares that with the next dive's own requests; check that it delays none of them by more than a second or two.

## Built, 29 Dec 2026 (steps 2 to 4, commit `743137cf`, no pytest run yet)

`store.py` (rows, `as_known_on`, `coverage`), `yahoo.py` (Yahoo's rows), `block.py` (the text), `shadow.py` (fill and record). Where they differ from the design above:

- **Every NSE document gives its rows, also when the figures equal an earlier filing's.** "Equal figures add no row" depends on the order of
  reading: figures 100, 90, 100 filed in turn, the middle one read last, would leave 90 as the latest. Only a Yahoo reading equal to the last one adds nothing.
- **The Q4 file is read too, not only the annual file:** about 7 more requests once per company, and no rule for a Q4 file corrected later.
- **A document that fails, or comes back as no filing (NSE's error page), is tried again, after the others;** three in a row end the run. One too
  large, or of an unknown format, is recorded and not asked again.
- **Yahoo rows read for the first time in a run are not in that run's own block:** they were not known at the analysis's moment. They show from the next analysis on.
- Yahoo's sales are taken only where its statement has an operating line and the company's own filings are not a lender's or an insurer's.
- NSE lists are asked before Yahoo: until both have answered once, Yahoo is not asked.

**Smoke run** (`analysis_data/pr021/smoke.py`: 30 companies, their saved lists, 84 documents and Yahoo statements, no network): every company got figures;
POLYCAB's Sept 2026 quarter reads as in "Design" (sales ₹9,899 crore, operating profit ₹1,422 crore). It says nothing about coverage: 4 documents a company are saved.

## Tested, 30 Dec 2026 (commit `44db1853`; the full suite has not run)

115 tests pass: 38 on the filings (`test_reported_financials_pr021.py`, written in step 1, run for the first time), 43 on the store, Yahoo's rows and
the block (`..._store_pr021.py`), 34 on the job and the analysis path (`..._shadow_pr021.py`); 232 with the search shadow's, the guest lane's and the
sector benchmark's.

- **The invariant** changes the future, not the filter: over the real filings, Yahoo's rows and 12 made-up histories, the answer for a moment is the
  same with every later row removed, altered, or added, and mentions no later time. A second test holds each figure to a slow reading of the rule.
- **Seven faults put in by hand, all caught:** no date limit; the basis from the newest row alone; Yahoo beside NSE's own period; a day ending at
  its start; the block read as of now instead of the analysis's moment; half a list taken for a whole one; no stop after three failures.
- **Found and fixed:** a document that names an unknown XML encoding raised `LookupError` out of `parse_filing`; it is refused now. The fill would
  have stopped at that document each time.
- **The block's "Not given" list** gives each reason once, with its figures; the '-' in the table says which periods. The longest block of the
  30-company smoke run is 1,018 characters (4 saved documents a company, so a full one is longer).
- The suite runs with the shadow off (`tests/conftest.py`); the shipped value is pinned from `config.yaml`.

## Self-review of the code, 30 Dec 2026 (fifth session, autopilot 1230-0010-p4, Opus 5.6; commit `cc0b6a6a`)

All five modules and the changes to existing files read against the design. Two gaps found and fixed. **Their tests are written and have not run:**
the runner's push test held the box.

- **A renamed company was asked for under its old code.** NSE lists nothing under ZOMATO, LTIM, TVSMOTORS or CANARABANK, so those analyses would have had
  an empty block for good. The job now asks under `nse_symbol(ticker, day)`, as the event feed and the close check do; that code names the
  company's file and heads the block, and the row holds both (`ticker`, `nse`). TATAMOTORS and HEXAWARE (identity unresolved: the gate abstains) give
  TMPV's and HEXT's figures under those names; a later story that lets an analysis read the block must decide about an identity break.
- **One empty answer closed the company's past for good.** The list to 2024 was never asked again once answered, also when the answer was empty: that is
  normal for 7 of the 30 companies (most listed since) and looks the same when NSE fails to say. In all 30 the quarterly and yearly halves are both
  there or both empty. It is now asked again every 7 days until it has given both quarters and years: 2 requests a week for such a company.

**NSE's 3 requests a second, settled by reading the library's code** (`mthrottle`): it is a counter, not a queue. Every third call of the process
sleeps to the next whole second and nothing is locked, so another caller's request waits at most 1 second, with the fill running or not; the fill changes
only which call pays. It asks at most twice a second (0.5 s after each document). Not measured: whether NSE itself slows down under the first
Saturday's fill (about 45 companies of about 33 documents, beside the dives). The watch reads it (`seconds`, `failed`, `errors`).

### Build sheet for the documents (nothing of it written yet)

The places are in the resume file; the facts to put there:

- **Job:** after each analysis that scored something (not in the guest lane), one daemon thread (`reported-financials`, queue 200). Order: lists, at most 40
  documents newest first, Yahoo at most weekly when NSE gives under 12 quarters or 5 years, then the row. Three failures in a row end the reading.
- **Stores:** `data/financials/<NSE CODE>.json` (rows only added, plus which lists and documents were read) and `data/logs/reported_financials.jsonl` (one row
  an analysis). Market facts, no user; both in the nightly backup (`EXCLUDE_DIRS` does not name them); nothing in the product reads the log, and only the
  job reads the store. No retention rule, no delete: nothing for DELETIONS.md but the file's bookkeeping, written over.
- **Settings:** `reported_financials.enabled` true (env `REPORTED_FINANCIALS_ENABLED`; code fallback false), `data_dir`, `max_documents_per_run` 40.
- **How it fails:** NSE away: the row says so in `fill.errors`, the next analysis tries again; a WARNING `[financials]`; no alert. A job that raises writes a
  `failed` row. A redeploy drops queued rows only.
- **Testing guide:** a new case after 02-W: three rows against NSE's results page (figure, filing day), a company with a revision, a renamed one, the two
  prompts byte-identical, no row with the switch off.
- **Map:** M2.4 gets the four modules, `submit_shadow` and `as_known_on`, the setting and one logic line; M3.1's logic a line beside "queue the search
  shadow"; M11.4's shadow list a line; `stores.yaml` one entry (writer and reader M2.4) and the log.

## Documents, map text and watch, 30 Dec 2026 (sixth session, autopilot 1230-0015-p5, Opus 5.6; commit `e57d548e`)

**No test has run on this commit or on `cc0b6a6a`:** the runner's push test held the box for the whole session. The generated map (`model.json`) and the
Atlas page are not made again yet either.

- **Self-review of the whole diff**, as the finishing rule asks: the five modules, the changes to existing files and the three test files. No fault found.
- **Written** from the build sheet above: `TECHNICAL_DESIGN.md` (a part in section 4, two rows in section 3), `CODEBASE.md`, the M2, M11 and M12 pages,
  `DELETIONS.md` (the file's bookkeeping is written over; its figures never are), testing guide case 02-X, EDGE-ROADMAP's row, and the map's curated parts
  (M2.4, M3.1, M11.4, the store, one Atlas question).
- **Where it differs from the build sheet:** the part stands after "The deep dive's second search", not before it, since the search shadow's text calls that
  "the next part".
- **Watch `PR-021-W1`:** first look 17 Jan 2027, deadline 14 Feb. Two weeks of rows: one for each analysis, no failed row, no later filing in a block, under
  5% of documents failed, and at least half the fully read companies with 12 quarters and half with 5 years (measured: 19 and 18 of 30). Block length, seconds
  a row and agreement with today's text are recorded without a pass rule.
- **For the later story that lets an analysis read the block:** decide first about a company whose identity is unresolved (TATAMOTORS, HEXAWARE), whose
  figures the store keeps under the successor's code.

## Finished, 30 Dec 2026 (seventh session, autopilot 1230-0020-p6, Opus 5.6; commit `95edfead`)

The whole story diff was read again (code, tests, documents, map): no fault in the code. Main's records merged in (`dd3d9729`; no code had moved).

- **The six cases that had never run:** four passed. The two renamed-company cases failed, and the fault was in the tests: the suite reads an empty registry of
  company names (`tests/conftest.py`), so no name could change. They read the shipped one now. A third test passed only because of that: it said a day before
  a renaming is asked under the old code. The registry gives today's code for any day, on purpose (NSE moves the whole past to the new code), so the
  test now asks for ETERNAL, and TECHNICAL_DESIGN's "on the analysis's day" became "today".
- **Shown to fail without the fixes:** on `44db1853`'s `shadow.py` the six rename and empty-list cases fail and the other 34 of the file pass.
- **Map:** the generator took the written text as it was. The page's build stopped until the two parts that gained a line (M2.4, M11.4) were read for a money
  rule: neither has one, so only their counts changed in `curated/atlas.yaml`. Map and Atlas made again.

| Check (on `95edfead`'s files) | Result |
|---|---|
| The story's three test files | 121 passed |
| Neighbours (map, watches, search shadow, second search, guest lane, event feed, backup, hermetic, sector benchmark and others) | 795 passed |
| Atlas logic test | 65 passed |
| Guards: map, KT documents, watches, handoff size, resume files, broad excepts, deletions | pass |
| `autopilot.sh proof main..story/PR-021` | proven: fails without the change (1 error: the module is absent), passes with it (160) |
| **Full suite** | started 00:52 IST in the clean copy; **result not known here**: `autopilot.sh suite result 95edfead` must exit 0 |

**For the reviewer:** base `0a7ddc1f`, code revision `95edfead`. A packet (card, diff, test and guard results, callers) is on this box, outside git:
`analysis_data/pr021/packet-95edfead.md`. Main's code moving first means a merge and a new suite.
