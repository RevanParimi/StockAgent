# PR-026: fresh review, begun and not finished (2 Jan 2027, autopilot 0102-1404-p17)

**No verdict.** Fresh session (it did not build the story), cut off by the usage limit before any check was run. These are notes: the next reviewer reads the
whole diff, runs the checks, and uses them only as leads.

Read: `story/PR-026` at `022b34cf`, base `da3ebc2d`. Main's code had not moved since that commit (the `git diff --name-only 022b34cf...main` check listed nothing).

## Read so far, by reading alone

- Whole: `scripts/rule_replay.py`, `scripts/rule_replay_live.py`, both test files, the card, the receipt, the changed lines of the living documents.
- Live code they are set against, whole: `screen.py`, `signals.py`, `universe.py`, `price_view.py`, `sizing.py`. In part: `deployment.py`, `advisor.decide` and
  `compute_stop_pct`, `autopilot._deploy_idle_cash` and `_deploy_check`, `cases.purchase_window` and `invalidation_from`, `entry_levels`, `floors_out`, and
  `parking`'s `fund`, `rebalance`, `target`, `units_to_buy`.
- Seen to agree with live: the blend (missing rank 0.5, weights shared among lit signals), the order of ideas, the stop conditions before each buy, the sizing call,
  the band check, the invalidation window, the exits that can fire without a forecast.
- The clock: no path found by which a decision reads a later session. `forward_returns` reads ahead on purpose, with a `History` of its own.

## Leads, none confirmed

1. **A real one-day fall of half or more costs the book nothing.** `price_view` ends a stock's history at a close at most half the one before, also with nothing on
   NSE's list. `Book._carry` then keeps the holding's value, as for a demerger, and `forward_returns` leaves the stock out. A true crash is treated the same.
   To settle: `basis breaks held through` for A and B in `analysis_data/pr-026/question-2027-01-02.json`, and which of them had no listed change. The output's
   `LIMITS` do not name it.
2. **`industries.csv` is today's list**, used for every past year. Companies outside it are a sector of their own (said in `LIMITS`); that the list is today's is not said.
3. **`holiday_files` compares closes with pyarrow's `equals`**, where I expect a NaN to differ from a NaN, so a holiday file holding one would be missed. To settle:
   count the NaN closes, and look for stored sessions on NSE's holidays or weekends.

## Not done

- `autopilot.sh suite result 022b34cfea1a0e0f86170d397c42345ae513b957` (still running at 14:05; `waits_for_run` is left in the row for it).
- The story's own tests, the guards, the diff digest (`fffe21be73877b30` in the receipt), an adversarial example traced by hand, a re-run of the live comparison or of one month.
- `shelf.resale_wait`, `corp_actions.action_record` and the deal fetcher's date format were not read.
