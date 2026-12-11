# FIX-022: fresh-session review

Card: [FIX-022](../stories/FIX-022.md). Receipt: [FIX-022.md](FIX-022.md). Lane: decision path.

**Verdict: accepted**, revision `147347a8`, merged to `main` as `618a3420`. Not pushed.

- **Context:** a fresh session that wrote none of it: autopilot `1211-1502-p4`, 11 Dec 2026, Opus 5.5.
- **Input checked:** baseline `6ccab95c`, revision `147347a8`; the diff's digest `d6e29a62…` and the manifest's
  `0af11c4d…` are the receipt's. `main` has moved since by records only.

## What was checked

- **An oracle of my own**, written before running the story's tests: the account as parcels in exact fractions,
  event by event. Purchases (some backdated up to 900 days), partial and full sales, splits of 2:1, 3:2, 11:10,
  4:3 and 1:2, renames, and demergers where the old code goes on or ends. It reads nothing from `costs.py`.
  - **3,000 random ledgers, 22,585 sales, 3,273 changes of code:** every year's gains and losses by class and its
    tax agree within rounding, and no sale falls back. Realized costs and the charges still open match too, and no
    charge stays open on a stock that is not held. 2,082 ledger-years had a long-term loss beside a short-term gain.
- **Damaged ledgers:** from 1,500 ledgers one BUY row, one partial SELL row, one change of code or one recorded
  cost was taken away. The result changed in 4,456 cases, and **every one was counted**; none was wrong and silent.
- **By hand, with charges:** 100 at ₹900 (over a year old) and 60 at ₹500 (a day old), sold together at ₹700:
  long-term −₹20,065, short-term +₹11,957, tax ₹2,487.06. The code gives that; at the average it would read ₹0.
- **Two lots a day apart**, sold on the second one's anniversary: one is long-term, the other short-term.
- **16 deliberate faults** in the product code. The story's tests catch 14. The other two change no result: without
  the ratio of a changed code, or without the early exit for "no purchase on record", a later check does the same work.
- **Every writer of a ledger row** (manual add and delete, CSV import, executor, idle-cash deploy, index sleeve,
  dividend): each writes the shares held after it, in UTC, at the end of the file; each sale carries the holding's
  average to four decimals, which the 0.01% tolerance covers.

## The card's three questions

1. **The law.** Section 67(7)(c) of the 2025 Act: "the cost of acquisition and the period of holding of any
   securities … shall be determined on the basis of the first-in-first-out method" (aubsp.com's copy, in force from
   1 Apr 2026; read 11 Dec 2026). The Bombay Chartered Accountants' journal gives section 45(2A) of the 1961 Act as
   its footnote and calls it, at first glance, a restatement. The official sites refuse automated reads, so the Act's
   own print is **still not read here**.
   CBDT Circular 768 (taxguru.in's copy) orders shares by their **entry into the account**, not by purchase. The
   estimate orders by purchase date, which is the same unless shares were moved in later. A paper ledger has no such
   move: a manual add says "bought then".
2. **A long-term loss and a short-term gain in one sale:** right, by hand and in the 2,082 cases above.
3. **The fallback is never cheaper than the law without being counted:** held on every damaged ledger.

## Findings

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| R1 | low, older than this story | `core/portfolio/results.py` `_in_order`, read by `closed_trades`, `buy_backs` and `executable.round_trips` | These still read the ledger by date. A sale dated the day before the purchase it sold reads as a "buy-back" that never happened, and the closed trade loses its opening date. Reproduced with two rows. Production has four such sales (the receipt's count), so the weekly report may be off by up to four (inference). No buy, sell, size or grade | [B-264](../BACKLOG.md) |
| R2 | info | `costs.py`, the fallback | Shares with no purchase row take the dates of the rows that exist, so they can read long-term when nobody knows. As before this story, and counted. Enough: no sale in production has no purchase on record any more | none |
| R3 | info | `CODEBASE.md` | Its row for `identity_reconcile.py` did not name `applied_moves` | corrected with these records |
| R4 | info | `GET /portfolio/performance` | `sales_at_average_cost` is in the answer but not on the screen, like SA-048's two counts | none; the card asks for the same treatment |

## Commands and results

- `pytest tests/unit/test_rv_fix022.py` in a detached worktree at `147347a8`: 5 passed. The file is kept in
  `analysis_data/fix022_review/` (ignored, on the code-server).
- The two story test files against each of the 16 faults: above.
- Guards at `147347a8`: broad except, KT documents, architecture map, watches (56 open), handoff size: pass.
- Full suite and proof on the merged tree: see the last section.

**Not exercised:** production. The receipt's before-and-after read was not repeated; its scripts and output were read.
`FIX-022-W1` reads the deployed code.

## Acceptance

| Criterion | Result |
|---|---|
| Both rows of the card's table (₹4,160 and ₹0); ACMESOLAR ₹7,797.82 | met |
| Lot gains add up to the average method's total | met, on 3,000 ledgers |
| A sale the lots do not cover falls back and is counted; a split keeps dates and cost | met |
| A missing rate refuses the CSV import, nothing written | met |
| The renamed stock's sale carries OLDCO's ₹59.38 | met, through the real plan and apply |
| The set-off oracle at lot cost | met, with a new oracle: SA-048's reviewer file is not on this device |

## Merged tree

- **Full suite** (guarded), on `618a3420` with these records in the tree, 11 Dec 15:14 to 15:44 IST: **PASS**. Main 10,005
  passed, 5 skipped, 1 xfailed (505 s, peak anon 706 MB); browser 62 passed (1,241 s, peak 1,232 MB).
- **Proof** (`autopilot.sh proof`, `origin/main..HEAD`): 2 fixes, 0 not proven; FIX-022 fails without the fix,
  46 tests pass with it. Between the merge and the records commit it read "not proven": a false alarm of the
  script's grouping ([B-263](../BACKLOG.md)).
