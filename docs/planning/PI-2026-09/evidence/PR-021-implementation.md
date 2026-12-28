# PR-021 — reported financials, kept with the date each became public (receipt; measured and designed, no code yet)

Lane: **decision path** (the card: it feeds the analysis later; now store, dated reader and shadow block only). Autopilot 1228-0929-p34
(Opus 5.6, 28 Dec 2026) measured the sources and wrote this design, then reached its context budget: **no code is written, no test run**.
The building session checks it against the code, builds on `story/PR-021` from main, adds tests and results here, stops at `review_required`.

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

## Design

**`services/data/financials/`**, three modules (map: M2.4), and two list functions in `nse_disclosures.py`.

- **`filings.py`** (pure): document text → rows. A row: basis, `quarter` or `year`, period start and end, `published_at`, source, document,
  format, `figures`, and `missing` (field → why). Refuses a document whose `Symbol` is not the company asked for. Reuse
  `core/events/disclosures.py`'s DTD refusal.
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

**Tests:** the invariant (no row published after D, over random D and every fixture company); each trap above on a cut-down real document in
`tests/fixtures`; a restated figure is a new row and the old one is still read before its date; a field that is missing is named; today's
prompt is byte for byte the same with the shadow on; a failed or slow NSE changes no analysis.

**Records owed with the code:** `CODEBASE.md`, KT sections 3 and 4, M2 and M11 module pages, testing guide, map (M2.4, `stores.yaml`,
both pages rebuilt), watch `PR-021-W1` (two weeks of rows: coverage, agreement with today's text, block size), EDGE-ROADMAP's row.

**Open for the builder:** NSE is asked at most 3 times a second across the whole process, so a first fill (about 33 documents, 11 seconds or
more) shares that with the next dive's own requests; check that it delays none of them by more than a second or two.
