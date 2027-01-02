# PR-023 — accounting red flags (receipt; measured, steps 1 and 2 of 3 built)

Lane: **decision path** (the card: it grades ideas, and a flag may later stop a buy). Report only, by the owner's promotion of 25 Dec 2026.
Autopilot 0102-1350-p15 (Opus 5.6, 2 Jan 2027) read the store, measured three of the five rules and wrote this sheet, then reached its context
budget. Autopilot 0102-1355-p16 (Opus 5.6, 2 Jan 2027) measured the other two rules and wrote step 1 with its tests on `story/PR-023`, then reached its own.
Autopilot 0102-1456-p20 (Opus 5.6, 2 Jan 2027) ran step 1's tests, checked it on the saved filings and built step 2. Step 3 is not begun; no full
suite has run on the story yet.

## Measured, 2 Jan 2027, about 13:50 IST

Source: production's own store (`data/financials`, 86 companies, read-only, yearly rows only), copied to `analysis_data/pr023/years.json` (outside git, this
box only). Script: `m1.py` beside it, which reads through `as_known_on`. Company-wide figures as known on 2 Jan 2027; 6 are banks, 1 has no yearly figure,
79 are left.

| Rule, at the card's threshold | Latest year (Mar 2026 for most): could be checked | Raised | A year earlier |
|---|---|---|---|
| 1. Cash from operations under 60% of net profit, 3 years added up | 74 of 79 (3 made a loss over the 3 years, 2 lack a figure) | **11** (15%) | 11 of 72 |
| 2. Receivables growing over 15 points faster than sales, each of 2 years | 66 of 79 | **6** (9%) | 6 of 62 |
| 4. Debt up while cash from operations is negative, 2 years | 66 of 79 | **0** (1 company had two negative years, its debt did not rise) | 0 of 62 |
| 3. Other income over 30% of profit before exceptional items and tax | 76 of 78 (2 made a loss) | **11** (14%) | 7 of 70 |
| 5a. The statutory auditor resigned in 12 months (to 2 Jan 2027) | 86 of 86, 9,638 announcements | **2** (BLSE, MANKIND) | not asked |
| 5b. A qualified opinion on the year | 96 of 101 filings say (5 "Not applicable") | **0** | 0 of 85 |

- Rule 1's middle value is 1.17; a tenth are under 0.51 (the script's own cut points). At 0.50 it raises 7, at 0.70 still 11: **0.60 sits in a gap, keep it.**
- Rule 2 at 10 points raises 9, at 20 points 3: **keep 15.** MEDANTA is raised with receivables of only 34 days of sales: a small base. The builder decides
  on a least size (for example 45 days of sales) after looking, and writes the choice here.
- Rule 1 raises TVSMOTOR (0.56) because its group lends (TVS Credit: loans given count as cash going out). That is not a warning sign. An Ind-AS filing
  does not say "lender", so the exemption by format misses it.
- Cash from operations and the balance sheet are in NSE's filings from the year to March 2022 or 2023 on: three years are there now, five are not.

**In the 84 saved filings** (`analysis_data/pr021/m30`): `ProfitBeforeTax` and `ProfitBeforeExceptionalItemsAndTax` are in the Ind-AS ones. The auditor's
opinion is a line, `DeclarationOfUnmodifiedOpinionOrStatementOnImpactOfAuditQualification`: 29 "Declaration of unmodified opinion", 23 "Not applicable",
2 "Statement on impact of audit qualification" (that one is the qualified opinion).

**Rules 3 and 5, measured about 14:00 IST** on what `analysis_data/pr023/fetch.py` saved (191 yearly filings of March 2026 and March 2025, and 12 months of
NSE announcements of the 86 companies; none failed). Scripts beside it: `figs.sh`, `m2.py` (rule 3, the opinion, loans), `m3.py` (auditors). The figures were
taken line by line from the filings, not through the product's reader.
- **Rule 3 reads the profit before exceptional items.** After them, a one-off loss makes other income look large (DEEPINDS 50%, before it 20%) and a large one
  hides it (TMPV: a loss of ₹2,069 crore after, and other income 2.8 times the ₹2,073 crore before). The middle value is 14%, a tenth are over 39%.
  **Keep 30%.** A company with a loss before exceptional items cannot be checked.
- **Loans given tell a group that lends from the rest:** TVSMOTOR 54% of total assets (55% a year before), the next ZENTEC 15% (11%), then under 6%. Step 2
  exempts from rule 1 a company whose loans given are a third of its total assets or more.
- **Auditors:** `sale_kind` finds the two resignations and passes over the two that are a subsidiary's (FLUOROCHEM's, and a second of MANKIND's). 84 of 86
  companies have announcements from January 2026 on; the other two (BLSPOLY, MONOMARK) begin in November and December 2026.
- Quarterly filings also fill in the opinion's line (POLYCAB, September 2026). A quarter is reviewed, not audited, so only a year's is taken.

## Build sheet

**Decisions taken**
1. **The deep dive's prompt does not change**, though the card's text of 15 Nov says the flags are shown in its context. The promotion note says no flag lowers
   a conviction, and a flag in the prompt could. The flags go beside the idea, in the written case and in the brief; the model reads none of them.
2. **Rule 4 as the sum over two years:** cash from operations negative in each of the last two years, and debt at the end above debt two years before.
3. **A rule answers one of four:** raised, clear, not checked (and why), exempt (and why). "Not checked" never reads as "clear".
4. **Dated by construction:** the figures come from `as_known_on(rows, moment)` only; each answer names its periods and the latest filing time it used.

**Step 1, the data (`services/data/financials`): `story/PR-023` `2ac403d0`.** Its tests passed on their first run (275 with LEARN-1's). The product's own
reader over the 191 saved filings (`analysis_data/pr023/m4.py`) gives the counts measured line by line: rule 3 raises 11 and 7, the opinion 96 and 85, loans
of TVSMOTOR 53.6% of its assets. Where it differs from the plan below, and why:
- Three figures, of a year only (`YEAR_FIELDS`): `profit_before_exceptionals`, `loans_given`, `total_assets` (the loans need something to be a share of). A
  quarter's row keeps its figures, so LEARN-1's judge, which already reads quarters from the store, reads what it did before.
- The auditor is asked for by its own function (`auditor.py`: `read_auditor`, `auditor_left`), not by `fill`: one request a dive in step 2, none for every
  other analysis, and PR-021's row and watch stay as they are.
- A second reading keeps the time the document was first known by, and replaces nothing when it lacks the year the first one gave.
- B-409: of two columns that say the same days, the one whose length that is stands, even blank. It holds for a year as for a quarter.
- `PR-021-W1` will see about 8 more documents asked for a company, once.

The plan it was written from:
- `filings.py`: a figure `profit_before_tax` (`ProfitBeforeTax`; look at the one before exceptional items too, and say which and why), the opinion line as its
  own row key `opinion` ("unmodified", "qualified" or absent; it is no number), and `loans_given` (current and non-current loans) if it tells TVSMOTOR from
  the rest in the saved filings. **B-409 first:** within one document the quarter's own column wins (its trigger is "before anything reads the store").
- `store.py`: documents carry the reader's version. A document with a yearly row read by the older one is asked again (about 8 a company, at its next
  analysis) and its rows replaced by the fuller reading, same document and same time. The module says "rows are only added": say why this is no exception
  to the promise (the same filing, the same day).
- `shadow.py` `fill`: one more request a company, its NSE announcements since the last read (12 months the first time), kept as `auditor` = {from, to,
  left: [{published_at, text}]} where `sale_kind(title, text)` says `auditor` (core/events/sale_kinds.py, tried on 181,786 filings). A 12-month answer
  needs the 12 months covered, else "not checked".
- The recorded block must stay as it is (`PR-021-W1` is reading it): `block.py`'s own label list keeps the new fields out. Pin it with a test.

**Step 2, the rules and the record (`core/discovery/red_flags.py`)**
- Pure `check(answer, auditor, moment)` (the auditor as `auditor_left` gives it: what it found is told even when `unread` says the months were not all read); thresholds are constants with a rules version, not settings. Banks, lenders and insurers are exempt from 1 to 4 by
  name of rule.
- A last stage of `run_discovery_cycle`, as `challenge_buys` is: for each dive bring the company's file up to date (`fill` asks nothing when it is), check,
  append one row to `{DISCOVERY_DATA_DIR}/red_flags.jsonl` (`dive_ref`, rules version, moment, the five answers), and put the raised ones on the shelf idea
  (`ShelfIdea.red_flags`, a new field, default empty). It needs a time limit, and a failure costs only the row.
- Switch: `discovery.red_flags` (off is the rollback).

**Step 2 as built, `b30bf987`** (`core/discovery/red_flags.py`, 65 tests). Where it differs from the plan above, and why:
- **Six rules, not five:** the auditor's resignation and the qualified opinion answer apart, so that one not read does not hide the other.
- **Rule 2's least size is 45 days of sales:** of the six raised only MEDANTA (34 days) goes; the next is SOLARINDS at 69.
- **Rule 1 with low cash and the loans unknown is "not checked":** it could be a group that lends.
- **Old or unread figures are "not checked":** a newest year over 500 days old, or a newer year NSE lists and nobody has read.
- A rule of several conditions is clear as soon as one is known to fail, and raised only when all are known to hold.
- The shelf's field is `accounting_flags` (with `accounting_flags_on`, the day): `red_flags` already means something else on the IPO and results pages.
- Past `discovery.red_flags_max_minutes` (5) NSE is asked no more and the figures held are checked, so every dive has its row. The run stays inside the 150
  minutes the push window allows for it (113 measured, 20, 10 and 5 more).

**On production's figures** (`analysis_data/pr023/m5.py`, 86 companies, as known on 2 Jan 2027, the two March filings read by the new reader):

| Rule | Raised | Clear | Not checked | Exempt |
|---|---|---|---|---|
| `cash_behind_profit` | 10 (the 11 measured, less TVSMOTOR) | 63 | 6 | 7 |
| `receivables_ahead_of_sales` | 5 (the 6 measured, less MEDANTA) | 70 | 5 | 6 |
| `other_income_share` | 11 | 65 | 4 | 6 |
| `debt_up_cash_negative` | 0 | 76 | 4 | 6 |
| `qualified_opinion` | 0 | 81 | 5 | 0 |

**Tests of 2 Jan, on `b30bf987` or the same code:** the story's own 65 and 275; 5,174 in the 115 files that name discovery, the shelf or the push window;
1,373 in the map, settings and document files; guards clean (`check_github_ci` is red for `e9f14e5`, known). `autopilot.sh proof main..HEAD`: "proven PR-023:
fails without the change, passes with it (226 passed)", 0 not proven.

**Step 3, shown and graded**
- Brief: `_enrich_discovery_adds` takes the idea's raised flags as one plain line with its figures. Case: `InvestmentCase` gets the idea's flags copied by
  code; the case's model is not told. The case panel in `portfolio.jsx` shows them (`npm run ui:screens` before and after).
- Audit report: `red_flag_table` beside `challenge_table` in `core/audit/ideas.py`, joined by the dive's reference: flagged against not flagged, at 30 sessions,
  30 or more flagged, "did worse" at 2 points or more. Write the rule in the docstring before any grade is read. A dive with a rule not checked and none
  raised is counted apart.
- Records: KT section 8, testing guide, CODEBASE, M2, M3 and M11 pages, map and Atlas, the watch.

**Tests first:** each rule on both sides of its threshold; missing data for each rule gives "not checked" and its reason; a bank exempt by rule name; the
answer for a day unchanged when every later filing is removed, altered or added; the analysis prompt byte for byte the same with the switch on and off;
conviction, verdict, shelf order and buys the same with flags raised.

**Not in this story** (BACKLOG when step 2 is in): flags for the dives made before, worked out as known on their day, would fill the grades sooner; it needs
about 33 filings for each company not yet in the store.
