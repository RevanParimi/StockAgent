# FIX-077: fresh-session review

**Verdict: accepted** at `e2d261bd`, merged as `39d82a4d`. One low finding, to the backlog (B-384); one limit of `main` added to B-364. Reviewed by
autopilot `1226-2326-p22` (Opus 5.6 at xhigh, 26 Dec 2026 23:26 to 27 Dec 00:18 IST), a **fresh session** that built none of it. Lane: decision
path (the ledger's share counts).

## Input verified

- `story/FIX-077` at `cefa18f5`, then `main` merged in here (`e2d261bd`: FIX-075 and FIX-076 accepted, records; no code the branch did not hold).
  The map generator changed only its "code inspected" stamp, which was put back, so the pages were not built again.
  `git diff main...story/FIX-077 | sha256sum` = `649109ee…` before and after the merge, as in the builder's receipt: 19 files, +649 −74.
- **Full suite** on `e2d261bd` in its clean copy, 23:27 to 00:08: 11,763 passed, 5 skipped, 1 expected failure; 62 browser tests passed. The
  merge into `main` has the same tree.

## Contract checked

A bonus, split or dividend reaches the shares bought before its ex-date, and no others, in whatever order purchases and readings come. Read in full: the
code diff, the holding's model, `corp_actions.py` from the apply step to the end of the sync, the manual add, the CSV import, the three autopilot
buys, the index's buy and sale, the identity reconciliation, `reconcile`, the tax estimate's lots, the story's tests. Read as a diff: the documents and
the curated map. Not read: the generated pages.

- **Every merge goes through `Holding.add_lot`**, and nothing else writes `adj_qty` but `multiply`, `sell` and the identity move (searched).
- **An action older than the holding's own buy day can now be on its record.** Every reader of `applied_actions` (the trailing stop's window, the
  case's price level, the invalidation level, the buy day's cost, the identity basis) takes only actions after `buy_date`, so none of them moves.
- **Copies of a book are deep** (`model_copy(deep=True)`), so a trial buy cannot change the real lots.
- **Old files** have no lots and read as before. An older release would drop them on its next save: a rollback loses the days, not the shares.
- **The ledger row** of a multiplied lot keeps its rupees; money-in then counts 20 shares at the day's close, not the 10 typed.

## Examples worked out here (`analysis_data/fix077/rev/test_rr_fix077.py`, git-ignored; the 12 that judge the fix pass)

- The whole evening review: 50 shares of 22 Oct at ₹520, 50 of 23 Sep at ₹1,000 merged in, a 1:1 bonus ex 21 Oct, the close ₹520: 150 shares, no sale.
  With a real fall to ₹400, all 200 shares of a doubled holding are sold, with the right loss. With NSE silent, nothing moves and the lots stay.
- A bonus and a split in one row (×10), read before or after an older lot comes in: 57 shares both ways.
- 250 random books with a bonus, a split and two dividends, saved and read back at every step, against a count that keeps each purchase apart.
- Tax on three late lots: the 2025 shares alone are long-term, each sale priced at its own lot's cost.
- A CSV row with an unreadable day is one error and brings no money in. An old file's top-up is kept apart from its older shares.

## Findings

| # | Severity | Where | What |
|---|---|---|---|
| 1 | low: [B-384](../BACKLOG.md) | `Holding._take_from_lots`, `apply_actions_to_holding` | Shares sold after an ex-date, before the bonus is read, count as shares from before it, so a late bonus reaches too few of the rest. |
| 2 | limit of `main`, added to [B-364](../BACKLOG.md) | `results.in_kind_arrivals` | A backdated purchase whose bonus is read after it counts as the typed shares in the comparison with the Nifty. |

**Finding 1, run on both versions:** 10 shares of 1 Jun, a 1:1 bonus ex 1 Aug not read, 10 bought on 3 Aug at ₹500, 10 sold, the bonus then read. In truth 20 are
left. `main` gives 20 at ₹375 (by luck: the shares bought equal the shares sold), this fix 10 at ₹750. With one lot, 5 of 10 sold: 15 in truth, 10 in both. **Why not held:** the card's cases are met; it
needs NSE to answer without a bonus that has already gone ex, and a part sale in between. The builder's production read of 25 Dec found no bonus or split of any held stock since its purchase.

## Tests run here

- The story's file with FIX-075's, the sync's and the routes': 117 pass. **32 faults planted** one at a time over the whole story: 31 caught by the story's file. The other
  (shares of the holding's own day kept as a lot of that day) changes no count.
- `autopilot.sh proof main..story/FIX-077`: "proven FIX-077: fails without the fix (1 error), passes with it (27 passed)", 0 not proven. The eight guards pass on `e2d261bd`.
- **Not run:** `ui:screens` (no screen changed). **Not repeated:** the builder's production count of 25 Dec, which I read.
- The testing guide's row 07-AI still says "implemented; not deployed": the branches that wait add rows beside it, so its status is set after them.

## Production verification

Watch `FIX-077-W1`, after the deploy that carries `39d82a4d`.
