# FLOOR-1 fresh-session review — idle cash held in a NIFTY 50 ETF

**Verdict: accepted** at `05d8ebb`, merged to `main` as `c4e00ac`. One medium finding outside the
decision path (F1: the morning brief reads an index sale as the day's exit), routed to the light
card [FIX-046](../stories/FIX-046.md), queued first so it lands with or soon after the deploy.
Three low findings (F2 to F4) to BACKLOG B-145 to B-147. Production watch `FLOOR-1-W1` added.

Card [FLOOR-1](../stories/FLOOR-1.md); implementation receipt
[FLOOR-1-implementation.md](FLOOR-1-implementation.md). Lane: decision path (the card's: how the
book's money is held, and what is bought and sold each day).

## Context

- **A fresh session** (not the implementing one): autopilot `1201-2132-p4`, code-server, Opus 5.5
  at xhigh, Tue 1 Dec 2026 from about 21:32 IST. It read the card, the receipt, REVIEW.md and the
  diff, and the code around them. It did not see the implementing chat.
- **Revision:** `story/FLOOR-1` = `05d8ebb` on base `5f465f3`. `git diff 5f465f3 05d8ebb |
  sha256sum` = `997e8581…3bae83e7`, as recorded. `kt_manifest.py verify … --rev 05d8ebb`: 29
  files, mismatches [], `review_input_sha256` `1a046697…`, as recorded.
- **The merge** `c4e00ac` differs from `05d8ebb` only under `docs/planning/` (the records commit
  `442f7d9`): `git diff --stat 05d8ebb c4e00ac -- . ':!docs/planning'` is empty.
- Box check "nothing new" at the start; the daily health line for 30 Nov was already written.
  `origin/main` is still `a1fab4c` (CI green on record). Nothing read from production.

## The contract checked

The card's six items and its acceptance. Traced from the review's input to the saved book and
every reader: `execute_advice` (the index close read first and put in `closes`; sells; the
SWITCH and ADD legs; deployment on its trial copy; `parking.rebalance` last on its own copy),
`sizing` (`total_equity`, `size_buy(spare=)`), the ledger rows and their ids, `record_value_point`,
reconciliation, corporate actions, the pipeline (who runs, the surveillance read, the arrival
closes, the digest, the alerts, the switch-leg alert), the investment cases
(`write_for_trades`: SWITCH and DEPLOY only), the managed list (`_follow_holdings`: holdings
only), the advisor's loop (holdings only), the candidates, the scorecard, `/performance`,
`/portfolio`, the weekly review, the brief, the explanations, the watchdog's sale watch, the
attribution script and the screens.

Checked in particular:

- **Deployment still works toward stocks alone.** `invested` is `holdings_value`; equity, the
  position's size and the caps include the units. Without that, units would count as invested
  and deployment would stop at the first park. Correct.
- **A buy never sells units before its checks pass.** Every leg: band, surveillance, price,
  identity, the plan (`_plan`, units counted as cash), the daily limit and the ledger id first;
  then `_funded` sells and re-sizes. The re-size cannot exceed the plan: every limit after the
  sale is at most the plan's (cash rose by at most `sellable`, equity fell by the charges).
- **Deployment's daily limit** counts `DEPLOY` rows, not the sale rows between them.
- **The regime rule** matches the card's item 3 and decision D3: calm regimes park all above the
  floor; RISK_OFF and MACRO_CRISIS cap stocks plus index at the regime's share; stocks are never
  sold for it; no regime keeps the units.
- **The pricing path for NIFTYBEES**: `session_close` resolves `NIFTYBEES.NS` (the registry's
  default), cross-checked against NSE's close, with the same freshness and identity gate as a buy.
- **Who never sees the units**: the advisor, stops, exit shadow, cases, promotion and the managed
  list loop over `holdings` or filter by verdict; the candidates refuse the symbol.

## Independent adversarial examples [local reproduction]

Written for this review (kept on this box as `analysis_data/floor1-review/floor1_review_cases.py`,
sha256 `b5c98828…`; not committed). Their expected results do not come from the parking code:

1. **A week of regimes, configured costs, prices constant** (NORMAL park; NORMAL with an EXIT of
   ₹3.5 L and three qualifying ideas; RISK_OFF; MACRO_CRISIS; NORMAL again). After each day:
   total equity fell by exactly the sum of the day's recorded charges (money is neither made nor
   lost by the sleeve); each row's charges equal the cost model's for its own side and value;
   the cash chain is unbroken; no buy ends below the floor; every stock buy that cash alone could
   not pay has its index sale just before it; the ETF is never a holding; reconcile is clean.
   Two `DEPLOY` rows on the EXIT day (the limit of 2), the third idea "waiting". RISK_OFF ended
   within one least trade and one unit of 50%; MACRO_CRISIS ended with no unit. **Passed.**
2. **The receipt's first run at production scale**: 30 holdings (the maximum), stocks
   ₹81,57,656, cash ₹18,93,534, RISK_ON, NIFTYBEES at ₹290 (a plausible close; not read). One
   `PARK` row whose units equal a brute-force count (the most whole units whose cost and charges
   leave ₹10,000); deployment opened nothing. **Passed.**
3. **Two SWITCH legs into one stock**, cash at the floor, costs on: only the last leg needed a
   sale (one unit); no collision in this case (see F2). **Passed, observed.**
4. **The brief after a funded buy**: reproduced F1 below.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| F1 | **Medium**, not decision path (a report) | `core/delivery/brief.py:485-489`, shown at `:1706-1709` | The brief's "last exit" is the last `SELL` row with a `pnl_pct`, and an index sale (`UNPARK`) has one. Each funded buy's sale is written after the day's stock sales, so on a day with an exit and a replacement the brief names the index. Reproduced: after a day whose rows are `UNPARK`, `DEPLOY`, `_portfolio_extras` returns `{"last_exit": {"symbol": "NIFTYBEES", "pnl_pct": 4.0}}`, rendered "Yesterday: autopilot exited NIFTYBEES +4.0% on a thesis break." **What it costs:** a stop that sells a stock at −8% and a replacement bought from units: the next morning's email reports a +4% exit of the index fund and not the −8% loss. No money moves wrongly; the scorecard and `/performance` are right. Not met by the card's acceptance (which names the scorecard and digest, both right) but against item 4 ("the ETF is not a stock idea"). | Light card [FIX-046](../stories/FIX-046.md), queued first (before FLOOR-2): the first possible misreport is the brief of 4 Dec (the deploy day's run only parks: 30 holdings, nothing funded) |
| F2 | Low | `core/portfolio/parking.py` `fund` (the ref `day|NIFTYBEES|unpark|<kind>|<symbol>`) | Two buy legs of one kind into one stock on one day share the sale's id; when both need units, the second sale is refused with a warning that wrongly asks for manual reconciliation, and that leg is sized on cash alone (a share or so smaller, or skipped with its proceeds parked at the end). Only the last leg needs units unless an earlier leg's charges exceed a later leg's proceeds, so it needs three legs or a tiny one (case 3 showed no collision with two). | BACKLOG B-145 |
| F3 | Low | `services/api/routes/portfolio_api.py` add guard; `core/portfolio/store.py` CSV import | The API refuses a NIFTYBEES holding while parking is on or units are held, but the CSV import does not, and a NIFTYBEES holding added before parking was switched on stays. Then one symbol is both a holding and the sleeve: reconcile reports drift and the advisor reviews the holding. The owner makes no hand trades. | BACKLOG B-146 |
| F4 | Low | `scripts/attribution.py` `book_trades` | Re-run after the deploy, ATTR-1's report counts index sales among the autopilot's sales (its exit-timing stage), likely skipped there for want of a NIFTYBEES price in the companies' panel (inferred, not run). The book's split (`book_vs_nifty`) stays right: the units' return cancels against the NIFTY 50. | BACKLOG B-147 |

**Observations, no action:**

- **O1, costs overstated** (decision D7, as the card asks). The ETF's trades pay the stock rate
  (STT 0.1% each side); exchange-traded equity fund units pay STT only on a sale, at a small
  fraction of that (from general knowledge, not checked here). On the first ₹18.8 L purchase
  that is about ₹1,880 of STT that a real book would not pay. Conservative; it understates
  the book.
- **O2, a day without a usable NIFTYBEES close** (no close, or a stale bar under `enforce`)
  blocks every buy while cash sits at the floor, and the deployment record then says "with no
  room under a cap or the cash floor", not why. In the receipt's limits; the wording is in B-145.
- **O3, the index close is read under the portfolio's lock** (a network read), as a SWITCH
  leg's close already is. Not new in kind.

No finding changes a buy, sell, size or grade wrongly: F1 is a sentence in the morning email.

## Commands and results

- `pytest tests/unit/test_park_idle_cash_floor1.py` (the worktree at `05d8ebb`): **28 passed**.
- The focused set near the change, 31 files (the story's 28 tests, this review's 4 cases, the
  autopilot executor, pipeline, API, settings, store and wave tests, deployment (SA-049, FIX-025,
  PR-036), FIX-024/028/029/033, executable prices, sizing, costs, corporate actions,
  reconciliation, the digest text, the Nifty comparison, the scorecard, the weekly review and the
  brief): **1,225 passed** in 35 s.
- Guards on `05d8ebb`: broad-except OK (132 grandfathered), docs check no errors, the architecture
  map matches, watches consistent, deletions OK (44 listed).
- **Not run:** the full suite. It passed on `05d8ebb` in the implementing phase (main 9,037
  passed, browser 62 passed), and the merge changes no code. The runner runs it on the exact
  commit before the window's push.
- **Not exercised:** a real NIFTYBEES close (yfinance and NSE), the 16:30 run in production, and
  the screens in a browser (the JSX change is two labels and a sentence, read in the diff).

## Documents

KT section 6's new part, `AUTOPILOT_GUIDE.md`, `PRODUCT_MAP.md` and guide case 07-Y describe the
reviewed behaviour; 07-Y's figures match the tests. 07-Y gains its status line in this commit.

## Acceptance checklist

| Card acceptance | Verdict |
|---|---|
| Cash above the floor is parked | Met (tests; case 2 at production scale) |
| A buy sells ETF units first | Met (tests; case 1, rule 4 checked on every row) |
| RISK_OFF keeps cash | Met (tests; case 1) |
| Costs are paid | Met (tests; case 1: each row's charges are the cost model's) |
| A re-run never trades twice | Met (the run marker; the ledger-id check on a crash) |
| The ETF never counts toward limits or the advisor | Met (tests; the readers traced above) |
| The executable-price check covers the ETF trades | Met (`is_autopilot_trade`; NSE's panel lists ETFs in series EQ) |
| Fresh-session review | This review |
| Production check FLOOR-1-W1 after the first week | Added (below) |

## Production

**Not deployed.** It goes out with the next push of `main` (the runner, window from 2 Dec 00:10
IST, after the full suite on that commit). It is then on for the primary book: the first 16:30
review after the deploy parks about ₹18.8 L at 30 Nov's figures. Rollback: set
`portfolio.overrides.primary.park_idle_cash_in_index` false and let one review sell the units,
then roll the code back (an older release drops `parked`).

**Watch `FLOOR-1-W1`** (read-only, at the owner's standing word, CLAUDE.md section 9), after the
fifth weekday 16:30 review that follows the deploy, from 17:15 IST; deadline 15 sessions after
the deploy. From the primary book's `portfolio.json`, ledger and value points, counts and amounts
only. Pass: the first run has one `PARK` row and leaves cash under ₹10,000 + ₹25,000 + one unit's
price (or, on a defensive day, stocks plus index within the regime's share plus one least trade);
each `DEPLOY`, `ADD` or SWITCH buy that cash alone could not pay has its `UNPARK` row just before
it; no NIFTYBEES among the holdings and no advice row for it; every value point since carries
`parked` and its `market_value` includes it; reconcile clean; no "parking failed" line. Fail: any of these missed; a miss becomes a BACKLOG entry or a card.

## Decision

**Accepted** at `05d8ebb` (merged `c4e00ac`). FLOOR-1 is `done`; production verification
`pending_deployment`. Follow-ups: FIX-046 (F1, light, first in the queue), B-145 to B-147.
Next: FIX-046, then FLOOR-2.

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`FLOOR-1-W1` **passed**, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. 1 Dec: one buy of index units left Rs 10,241 cash. Later buys the cash could not pay have their unit sale just before. No NIFTYBEES holding and no advice row for it. Ledger units equal the parked units (6,379), holdings equal the ledger, the cash chain has no break since 1 Dec, no 'parking failed' or reconcile warning. Value points carry `parked`, except 16 to 21 Dec when nothing was parked (sold whole on 16 Dec, RISK_OFF).
