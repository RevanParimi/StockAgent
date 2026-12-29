# LEARN-1 — Judge the reasons after the result, not only the price

Priority: **P1** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **light** (a record and a report; no buy, sell, size or grade reads it).
Status lives in [STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026: "the biggest gap is the reasons and learnings". Facts: [are we learning?](../evidence/LEARNING-2026-12-29.md).

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| LEARN-1 (planned) | says which written reason held and which failed, for each sale and each BUY idea | 0 of 21 stock sales judged; "why wrong" empty in every graded row | in 3 months every sale and 9 of 10 BUY ideas are judged, and one proposal was tested, whichever way it went | not built yet |

**Cost.** One phase; one short model call for each sale and each BUY idea at 30 sessions (49 to 87 ideas a month so far).
**Worth it.** Yes: without it a loss teaches nothing but "it fell".

## What to build

1. **When:** at each sale of a stock, and for each BUY dive at 30 sessions. Sales alone are too few (21 in five months).
2. **Code first:** how much of the result was the market, how much the company's size group (`size_grades.jsonl`), how much the stock. No model for this.
3. **Then the reasons:** each pillar of the case (`core/portfolio/cases.py`), or each driver of the dive's analysis: **held**, **failed** or **cannot tell**, with the dated
   fact that shows it. The judge gets facts dated after the buy and is **not told the profit**, so a gain does not make a bad reason look right.
4. **One of four boxes:** reason right and gained; reason right and lost (price, timing, market); reason wrong and gained (luck); reason wrong and lost.
5. **Monthly, in the audit mail:** counts by kind of reason (results, order book, valuation, policy, chart), under 30 "too few to judge", and at most 3 proposals.
   A proposal is a test to run (PR-026 or a shadow), never a changed rule.
6. Append only, with the ids of DATA-4. Do not write into the old lesson ledger (CLEAN-003 removes it).

## Done when

- Tests: a sale with a case gives one row; the prompt holds no profit figure; a reason without a dated fact reads "cannot tell"; the same sale is judged once.
- 20 rows checked by a second, blind reading agree on 16 or more. Otherwise the judge is not trusted and the report is not mailed.
- No verdict, size or price of a full day changes.
