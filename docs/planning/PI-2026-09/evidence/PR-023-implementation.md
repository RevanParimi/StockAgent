# PR-023 — accounting red flags (receipt; measured and designed, nothing built yet)

Lane: **decision path** (the card: it grades ideas, and a flag may later stop a buy). Report only, by the owner's promotion of 25 Dec 2026.
Autopilot 0102-1350-p15 (Opus 5.6, 2 Jan 2027) read the store, measured three of the five rules and wrote this sheet, then reached its context
budget. **No product code is written and no test has run** (PR-026's suite held the box).

## Measured, 2 Jan 2027, about 13:50 IST

Source: production's own store (`data/financials`, 86 companies, read-only, yearly rows only), copied to `analysis_data/pr023/years.json` (outside git, this
box only). Script: `m1.py` beside it, which reads through `as_known_on`. Company-wide figures as known on 2 Jan 2027; 6 are banks, 1 has no yearly figure,
79 are left.

| Rule, at the card's threshold | Latest year (Mar 2026 for most): could be checked | Raised | A year earlier |
|---|---|---|---|
| 1. Cash from operations under 60% of net profit, 3 years added up | 74 of 79 (3 made a loss over the 3 years, 2 lack a figure) | **11** (15%) | 11 of 72 |
| 2. Receivables growing over 15 points faster than sales, each of 2 years | 66 of 79 | **6** (9%) | 6 of 62 |
| 4. Debt up while cash from operations is negative, 2 years | 66 of 79 | **0** (1 company had two negative years, its debt did not rise) | 0 of 62 |
| 3. Other income over 30% of profit before tax | not measured: the store has no profit before tax | | |
| 5. Auditor resigned, or a qualified opinion, in 12 months | not measured | | |

- Rule 1's middle value is 1.17; a tenth are under 0.51 (the script's own cut points). At 0.50 it raises 7, at 0.70 still 11: **0.60 sits in a gap, keep it.**
- Rule 2 at 10 points raises 9, at 20 points 3: **keep 15.** MEDANTA is raised with receivables of only 34 days of sales: a small base. The builder decides
  on a least size (for example 45 days of sales) after looking, and writes the choice here.
- Rule 1 raises TVSMOTOR (0.56) because its group lends (TVS Credit: loans given count as cash going out). That is not a warning sign. An Ind-AS filing
  does not say "lender", so the exemption by format misses it.
- Cash from operations and the balance sheet are in NSE's filings from the year to March 2022 or 2023 on: three years are there now, five are not.

**In the 84 saved filings** (`analysis_data/pr021/m30`): `ProfitBeforeTax` and `ProfitBeforeExceptionalItemsAndTax` are in the Ind-AS ones. The auditor's
opinion is a line, `DeclarationOfUnmodifiedOpinionOrStatementOnImpactOfAuditQualification`: 29 "Declaration of unmodified opinion", 23 "Not applicable",
2 "Statement on impact of audit qualification" (that one is the qualified opinion).

**Being saved for the next session:** `analysis_data/pr023/fetch.py` (started about 13:53) writes the March 2026 and March 2025 yearly filings and 12 months of
NSE announcements of the same companies to `analysis_data/pr023/docs`. It writes `fetch.done` with its counts when it ends; if that is missing, run it again (it
skips what it has).

## Build sheet

**Decisions taken**
1. **The deep dive's prompt does not change**, though the card's text of 15 Nov says the flags are shown in its context. The promotion note says no flag lowers
   a conviction, and a flag in the prompt could. The flags go beside the idea, in the written case and in the brief; the model reads none of them.
2. **Rule 4 as the sum over two years:** cash from operations negative in each of the last two years, and debt at the end above debt two years before.
3. **A rule answers one of four:** raised, clear, not checked (and why), exempt (and why). "Not checked" never reads as "clear".
4. **Dated by construction:** the figures come from `as_known_on(rows, moment)` only; each answer names its periods and the latest filing time it used.

**Step 1, the data (`services/data/financials`)**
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
- Pure `check(answer, auditor, moment)`; thresholds are constants with a rules version, not settings. Banks, lenders and insurers are exempt from 1 to 4 by
  name of rule.
- A last stage of `run_discovery_cycle`, as `challenge_buys` is: for each dive bring the company's file up to date (`fill` asks nothing when it is), check,
  append one row to `{DISCOVERY_DATA_DIR}/red_flags.jsonl` (`dive_ref`, rules version, moment, the five answers), and put the raised ones on the shelf idea
  (`ShelfIdea.red_flags`, a new field, default empty). It needs a time limit, and a failure costs only the row.
- Switch: `discovery.red_flags` (off is the rollback).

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
