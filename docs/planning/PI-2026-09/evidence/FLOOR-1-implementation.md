# FLOOR-1 — implementation receipt: idle cash parked in a NIFTY 50 ETF

**Story:** [FLOOR-1](../stories/FLOOR-1.md), P0, the owner's decision of 1 Dec 2026 ("approve
the benchmark floor") on [the decision-path audit](../../../audit/2026-12-01-decision-path-audit.md),
gap 2. Profit-path step: **hold** (how the book's money is held between ideas) and **buy** (every
buy now sells index units first).

**Lane: decision path** (the card's: it changes how the book's money is held, and what is bought
and sold each day). **Status after this phase: `review_required`.** The next fresh conversation
performs the hard review from `REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1201-2044-p3`, code-server, Opus 5.5 at xhigh, Tue 1 Dec 2026
  from about 20:44 IST). Baseline **`5f465f3`** (`main`). **Revision for review: `05d8ebb`** on
  `story/FLOOR-1` (local only, one commit). Only a fresh review's acceptance merges it.
- **Production:** read only, at the owner's standing word for read-only reads (CLAUDE.md
  section 9): one probe through `railway ssh` at 21:09 IST (the primary book's cash, equity,
  holdings count and regime; amounts and counts only). Nothing written, pushed, deployed, run or
  sent. One public NSE archive file read (the 30 Nov surveillance report). No paid call.
- Box check "nothing new" at the start; the daily health line for 30 Nov was already written.
  GitHub CI for `a1fab4c` (origin/main) was already recorded green in HANDOFF.

## Decisions taken in this phase (routine, listed for the reviewer)

- **D1. Where the units live: `Portfolio.parked`, one Holding beside the holdings, never in
  them.** The alternative, a holding flagged as the index, needed an exclusion in every reader of
  `holdings` (advisor, stops, exit shadow, cases, promotion, deployment's count, sector weights,
  digest rows, brief, weekly laggards, identity checks); missing one would have the advisor
  review the ETF or the stop sell it. Outside the list, the risk moves to the places that add up
  equity; those are few (`sizing.total_equity`, the value point, `/performance`) and are tested.
- **D2. The value point's `market_value` includes the units, with `parked` beside it.** So every
  reader of `total_equity = market_value + cash` (the Nifty comparison, the API, attribution,
  the audit's metrics) stays right without change; readers that want stocks alone subtract
  `parked` (breadth, `/performance`'s `in_stocks_pct`).
- **D3. The regime rule (card item 3).** Calm regimes park every rupee above the floor (the
  card's item 1). RISK_OFF and MACRO_CRISIS: stocks and the index together hold at most the
  regime's own target share (50%, none), the rest in cash; units above it are sold; stocks are
  never sold for it (as deployment never sells to reach its target). Read as "the share above the
  regime's target stays in cash". A day with no regime recorded (or none configured for its
  label) keeps the units as they are, as deployment opens nothing on such a day.
- **D4. The switch off with units held sells them** at the next review, so switching off is a
  full rollback to cash. Default off; on for `primary` in `config.yaml` (the card: "on for the
  owner's book at deploy").
- **D5. A least trade of ₹25,000** (`portfolio.park_min_trade_inr`) for a purchase or a partial
  sale, so a day's change (a few hundred rupees after a funded buy, a dividend) is not traded
  daily; a sale to nothing (crisis, switch off, stocks above a defensive target) is always made.
  On ₹1 crore, ₹25,000 idle is 0.25%.
- **D6. Each buy sells units at the moment it needs them,** after all its own checks have
  passed (so a candidate that waits behind the daily limit never sells units), one sale row per
  buy, each with its own charges (a DP charge per sale row: conservative; real brokers charge it
  once a scrip a day).
- **D7. The ETF's trades pay the stock trade's costs** (STT 0.1% both sides etc.), as the card
  says; real ETF STT is lower, so this overstates the cost.
- **D8. The quote's data gate** follows a buy's: a stale bar or an unresolved identity withholds
  every index trade under `enforce` (then the day's buys are paid from cash alone), and is
  noted under `record`. No close at all: no index trade.
- **D9. The tests run with parking off** unless a test switches it on (`tests/conftest.py`
  `_no_index_parking`), like the suite-wide surveillance stub: the shipped config switches it on
  for `primary`, and older tests that use that user would otherwise read the ETF's price over
  the network (the hermetic guard failed 5 of them). The shipped values are pinned from the
  config file itself in `test_deploy_idle_cash_sa049.py`.
- **D10. The owner's new cards YARD-1 and SHADOW-1** (written in a manual session at 21:08 IST,
  untracked) are committed with this phase's records, their STATE rows after FLOOR-2, as
  CLAUDE.md section 9 ("act on ATTR-1") asks of the first phase that reads it.

## What was built

| Where | Change |
|---|---|
| `core/portfolio/parking.py` (new) | The switch (`switched_on`, `active`, `involved`), the units' value and positions, `is_parking` / `stock_trades`, the quote with the data gate (`read_quote`), `sellable`, `units_to_raise`, `units_to_buy`, `fund` (a sale before a buy), `exposure_cap` / `target` / `rebalance` (the day's last step and its record), the plain words (`plain_record`, `plain_trade`) |
| `schemas/portfolio.py` | `Portfolio.parked: Holding | None` |
| `sizing.py` | `parked_value`; `total_equity` includes the units; `Weights.parked_pct`; `size_buy(spare=)` counts sellable units as cash for a plan |
| `autopilot.py` | `_Index` (the quote, read once, only when parking is on or units are held; its close put in `closes` before any sizing); `_plan` / `_funded` in the SWITCH leg, ADD and deployment buy (sale row written before its buy); deployment's daily limit counts `DEPLOY` rows only; `parking.rebalance` last, on a copy; the value point's `market_value` includes the units, `parked` beside it, units without a close in `at_cost` |
| `pipeline.py` | A portfolio with units or parking on is run with no holdings too; NSE's report read before the lock; the parked symbol's close fetched for the value point; the digest gets `parked`; index trades alert as "Parked in the index: …" at `info` |
| `digest.py` | `parked` kept (and kept on a same-day re-run) |
| `corp_actions.py`, `reconcile.py` | Corporate actions apply to the units; reconciliation nets them |
| `results.py` | The scorecard's closed trades, sales and buy-backs leave index rows out; breadth gives `invested_pct` (stocks) and `parked_pct`; the line says "… invested in stocks, N% parked in the index (a NIFTY 50 fund, while it waits for ideas)" |
| `explain.py` | An index trade's plain words by code (`explain_parking`), no model call, no case |
| `candidates.py` | NIFTYBEES is never a buy candidate (shelf or watchlist): `parking.NOT_AN_IDEA` |
| `portfolio_api.py` | `GET /portfolio` returns `parked`; `/performance` returns `parked`, `parked_pct`, `in_stocks_pct` of stocks alone, and the closed-trade record without index trades; a manual add of the index symbol is refused (422) while parking is on or units are held |
| `weekly.py` | The ETF's close read; `parked_pct` in the review, its text and the narration's facts |
| `portfolio.jsx`, `weekly-view.jsx` | "In stocks" is the stocks alone; "Parked in the index" beside it; the last-buys card shows the digest's sentence; the weekly allocation shows the parked share |
| `config.yaml`, `settings/base.py` | `portfolio.park_idle_cash_in_index: false`, `portfolio.park_min_trade_inr: 25000`, `portfolio.overrides.primary.park_idle_cash_in_index: true` |

## Acceptance and where each is met

| Card acceptance | Where (`tests/unit/test_park_idle_cash_floor1.py`; figures worked by hand in each docstring) |
|---|---|
| Cash above the floor is parked | `test_cash_above_the_floor_is_parked_in_a_calm_market` (1,160 units at ₹250, cash ₹10,000, 29.0% of equity) |
| A buy sells ETF units first | `test_a_buy_sells_units_first_at_the_same_close` (258 units sold for ₹67,080, 257 would bring ₹66,820; 134 shares bought; the share in stocks 69.2% → 75.8%), `test_a_top_up_sells_units_first` (50 units for a 125-share ADD), `test_a_switch_paid_by_its_sale_parks_what_is_left` |
| RISK_OFF keeps cash | `test_risk_off_parks_only_up_to_its_own_target` (800 units, ₹5,00,000 stays cash), `test_a_defensive_regime_sells_the_units_above_its_target` (RISK_OFF and MACRO_CRISIS), `test_risk_off_sells_only_down_to_its_target` |
| Costs are paid | `test_parking_pays_its_costs` (759 units, not 760, with STT; cash ₹10,060), `test_a_sale_raises_enough_after_its_charges` (201 units, not 200, after STT and the DP charge) |
| A re-run never trades twice | `test_a_re_run_never_trades_twice` (the run marker; and a crash after the ledger write finds its row: "ledger") |
| The ETF never counts toward limits or the advisor | `test_the_etf_counts_in_equity_and_toward_no_limit`, `test_the_etf_is_never_a_stock_idea`, `test_the_pipeline_never_advises_the_etf_and_digests_it` (the real advisor reviews AAA and BBB only), `test_a_holding_of_the_etf_cannot_be_added_while_parking` |
| The executable-price check covers the ETF trades | `test_the_executable_price_check_covers_index_trades`; NSE's EOD panel carries ETFs as series EQ (bhavcopy.py's note), so `executable.panel_fn` prices them |
| Scorecard and digest show "parked in the index"; plain words say why | `test_the_scorecard_leaves_index_trades_out_of_the_picks_record`, `test_an_index_trade_is_worded_by_code_with_no_model_call`, the pipeline test (`digest["parked"]["plain"]` passes `plain_words.check_parts`) |
| Corporate actions and NSE surveillance still apply | `test_corporate_actions_apply_to_the_units` (a 1:1 bonus), `test_nse_surveillance_still_applies_to_a_purchase` |
| Others | the switch off sells (`…_sells_the_units_back_to_cash`) and, with no units, never reads the index; no regime keeps the units; a stale close trades in record mode with a note and withholds in enforce (`…_sized_on_cash_alone`); the least trade |
| Property | `test_random_books_keep_every_parking_invariant`: 120 random books on the configured costs; cash never below the floor (nor below where it began); a defensive ceiling within one least trade and one unit, nothing left when stocks alone exceed it; a calm day never sells and leaves under a least trade and one unit idle; no regime: units unchanged; never a holding; the cash chain unbroken and reconcile clean; asserts every branch was reached |

## The first run after the deploy [measured, read-only, 1 Dec 21:09 IST]

`analysis_data/floor1/book_probe.py` (output `book-out.txt`): the primary book holds **30
holdings** (the maximum, so deployment opens nothing), **cash ₹18,93,534** of **equity
₹1,00,51,191** (30 Nov's point; market value ₹81,57,656), regime **RISK_ON** (calm) since
28 Oct, invested 81.2% against 80%. No `parked` key yet.

So, at today's figures, the first review after the deploy parks about **₹18.8 L**: (₹18,93,534 −
₹10,000) at NIFTYBEES's close (about a hundredth of the NIFTY 50 a unit; the price not
read), costing about ₹2,200 at the configured rates (STT ₹1,880, stamp ₹280). After that the
book holds about 99.9% of its equity in the market (81% stocks, 19% index). Prices and the
regime move before the deploy.

**NSE's surveillance report lists NIFTYBEES** [measured, public archive]: `REG1_IND301126.csv`
has `NIFTYBEES`, status `A`, series `EQ`, every measure `100` (not under any), so a purchase
passes `sizing.surveillance_issue`.

## Tests [local reproduction]

- **New:** `tests/unit/test_park_idle_cash_floor1.py`, **28 tests**, expected figures worked by
  hand from the fixtures (SA-049's harness, `_pinned`). On the baseline the file does not import
  (`core.portfolio.parking` is new).
- **Existing tests near the change** (32 files: the autopilot, deployment, sizing, costs,
  digest, reconcile, corporate actions, explain, scorecard, weekly, API, the one-crore book,
  FIX-024/025/028/029/033, SA-051, executable prices): 1,554 passed after two fixes: the shipped-
  config pin (`test_deploy_idle_cash_sa049.py`, now also pins the new key) and the conftest
  default (D9). A second set with the candidates, the brief and the delivery tests: 1,567 passed.
- **Guards:** broad-except OK (132 grandfathered, none added), docs check no errors (the new
  module named as a path, not a link, as section 6's header note says), architecture map
  regenerated and matching (M5.4 lists `parking.py`, its settings and logic), map and Atlas pages
  rebuilt, watches OK, deletions OK.
- **Full suite** (`scripts/ci/guarded_suite.py`) on `05d8ebb`: **PASS**, 21:09–21:30 IST. Main step 9,037 passed, 5 skipped, 1 xfailed (409 s, peak anon 1,432 MB); browser step 62 passed (852 s, peak anon 1,860 MB, the map's browser suite); no process left behind. Start anon 1,018 MB, 948 MB between the steps.

## Documents

`docs/AUTOPILOT_GUIDE.md` (the pipeline, section 7's new part, the configuration table),
`docs/TECHNICAL_DESIGN.md` (section 6's new part and the header's note), `docs/PRODUCT_MAP.md`
(a row), `docs/TEAM_TESTING_GUIDE.md` (case 07-Y). The PDF is not rebuilt (AGENTS.md).
Architecture map model, `TREES.md`, `index.html` and `atlas.html` regenerated.

## Self-review [code inspection; not the fresh review]

- **Order and cash chain.** Every index sale is appended just before the buy it pays for, and
  each row's `cash_before` is the previous row's `cash_after` (reconcile's chain; tested).
  Deployment's trial copy carries its own sales, so a failed deployment discards them with its
  buys.
- **Sizing twice.** The plan counts sellable units as cash; once every other check has passed,
  units are sold and the buy is sized again on real cash, which can only be smaller (equity fell
  by the sale's charges). If it falls under one share, the buy is skipped with its reason and
  the cash is parked again at the end (a round trip's charges, rare: a one-share buy at a cap).
- **Equity everywhere.** `sizing.total_equity` (weights, caps, deployment's target and a new
  position's size), the value point and `/performance` include the units; deployment's
  "invested" is stocks alone, so parking never stops new positions.
- **What no longer counts.** The advisor, stops, exit shadow, cases, promotion, events and
  identity checks loop over `holdings`, which never holds the ETF; the candidate list refuses it.
- **Idempotency.** Each index row's `advice_ref` is unique to the day and purpose
  (`park`, `unpark|excess`, `unpark|<kind>|<symbol>`), so a re-run's dedupe holds.

## Limits and what the reviewer should look at

- **A day without the ETF's close blocks the day's buys** when cash sits at the floor (the
  buys are paid from cash alone). Chosen over selling at a guessed price.
- **Rollback order matters:** switch off and let one review sell the units, then roll the code
  back. An older release ignores `parked` (Pydantic drops the unknown key on load and the next
  save writes it away): the book would lose the units from view and, on its next save, from
  `portfolio.json` (the ledger keeps them).
- **The executable-price check's round trips** now include the ETF's (rarely fully closed);
  its mean loss mixes them in. Left as is (the card asks that it covers them).
- **Index trades' alerts** go out like any trade's (at `info`): one per funded buy plus one a
  day at most. Not throttled.
- **`/performance` without a value point** marks the units live only when the book also holds
  stocks; a book of units alone with no point yet reads market value 0 until its first point.
- **The tax estimate** treats the ETF as listed equity (STCG 20%, LTCG 12.5%), which is how an
  equity ETF is taxed.

## Review input

- Baseline `5f465f3`, revision `05d8ebb` (`story/FLOOR-1`, local only, one commit).
- `git diff 5f465f3 05d8ebb | sha256sum` = ``997e8581a30898a571a27d1263b265dc5afc90a58afc7d123d5b23103bae83e7`` (29 files, +1,651 −88).
- Manifest [FLOOR-1-manifest.json](FLOOR-1-manifest.json) (git blob and SHA-256 per file):
  review-input SHA-256 `1a046697a32ed6c5cde3c11588ec2cec334121e0aca54f34afd4205407a126f6`; `kt_manifest.py verify … --rev 05d8ebb`: mismatches [].
- The probe and its output: `analysis_data/floor1/` (this box only; ignored).

## Production watch (proposed, added with acceptance)

`FLOOR-1-W1`, read-only, from the first weekday 16:30 IST review after the deploy, read after
five review days: from the primary book's `portfolio.json`, ledger and value points, counts and
amounts only. Pass: the first run parks the cash above the floor (one `PARK` row, cash then
under ₹10,000 + ₹25,000 + one unit's price); each later `DEPLOY` or `ADD` that needed cash has
its `UNPARK` row just before it; no ETF row among the holdings, no advice row for NIFTYBEES;
every value point's `market_value` includes `parked`; reconcile clean; in a RISK_OFF day, stocks
plus index within 50% + one least trade (or no units when stocks alone exceed it).
