# PR-019 — implementation receipt

**Story:** [PR-019](../stories/PR-019.md), what each refusal rule cost. Lane: light, **accepted without a fresh-session review**
(AGENTS.md step 4: the full suite, the guards and two Opus checks of Sonnet's code stand in its place). **Status: done, not
deployed** (push pending 15 Dec 00:10). Built in autopilot `1214-1607-p5` (Sonnet 5.5), finished in `1214-1624-p6` (Sonnet 5.5):
two sessions, so the finishing session read the whole diff and ran the suite and guards itself.

## What it is

A monthly scorecard line, "What the refusals cost" (first Sunday of the month): for each rule that kept a deep-dived idea out of
the book, the ideas it refused and what they did against the Nifty at 10 and 30 sessions **from the day of the refusal**, beside the
ideas bought. A report: it changes no buy, sell, size, grade or alert.

- `core/portfolio/refusal_cost.py` (new): joins each digest's `deployment.ideas` and the new `deployment.not_offered` (and the
  digest's SWITCH/DEPLOY buys) to `dives.jsonl`; one event per deep dive (its first refusal day and reason; bought wins); grades each
  event from its own day with `idea_lanes.grade_calls` into a throwaway sink (the audit store is not touched); block with n, "too few
  to judge" under 30; flag "costing money" (refused beat bought by 2 points or more at 30 sessions, 30 each).
- `core/discovery/candidates.py`: `buy_candidates(..., kinds=)` writes the kind of rule beside each excluded shelf idea (none for a
  stock already held); returns unchanged. `core/portfolio/deployment.py` `with_not_offered`; `pipeline.py` puts it in the digest's
  record; `store.py` `load_digests`; `results.py` `build_row(refusal_cost=)`, monthly, non-fatal.
- Docs: KT scorecard table, AUTOPILOT_GUIDE section 7, TEAM_TESTING_GUIDE 09-P, PRODUCT_MAP, M11, the map's M11 yaml, regenerated map
  and both pages.

## Decisions

- Grades run from the refusal day (or the buy day), not the dive: grading from the dive would credit a refused idea with the rise that
  made the band refuse it. Worked out each month, stored nowhere. `LANE = "dive"` because the audit schema's lane is a closed list.
- The flag is a scorecard line, not a red flag; "N ideas refused" in it is the graded count, as the card's own example words it.
- Purchases are read from the digests' trades only for days that carry an idle-cash record, so the bought group covers the same
  weeks as the refusals. A stock sold in the run, or already held, is no refusal. A watchlist idea's refusal is `no_dive`.
- `not_offered` is written whenever a day has a record, empty too: its presence marks the day complete.

## Opus checks (fresh subagent, xhigh) and what became of each finding

1. First check, on the first diff (`1214-1607-p5`): 4 findings + 6 smaller. Fixed, each with a test that failed first: held-and-sold
   read as a refusal; a SWITCH buy not counted as bought; the card's reconciliation test; digests after the scorecard's week read;
   the flag missing an exact 2.0 gap by float error (`round(diff, 6)`); a watchlist refusal borrowing an old dive; `not_offered`
   absent on an empty day; the unused `NOT_REFUSALS` removed. Routed to **B-278**: the 200-stock read cap and the unused 60/180
   horizons; `_asof` using the digest's write time.
2. Second check, on the fixed diff (`1214-1624-p6`): verdict "fix first" on one medium and one low-medium, plus test gaps. Fixed with
   tests that failed first: purchases read only from digests with an idle-cash record (an old switch buy of October sat beside
   refusals of December); a SELL in the same digest means the stock was held (the deployment check runs after the sell and recorded
   it as "sold since"); `ideas: null` no longer raises in `with_not_offered`; "five rules" is six; tests added for every refusal kind
   and that `REASONS` covers every outcome word. Routed to B-278: a bought watchlist idea still borrows an old dive; `no_dive` counts
   a buy with no dive twice; a failed block logs at WARNING only.
3. Third check, on the small changes of step 2 only: **accept**, no code finding. Added from it: two tests (the held set is one
   digest's own; the `sold` and `other_company` kinds), and four wordings corrected. Routed to B-278: a switch buy on a day with no
   record, and the bought group starting about six weeks before the candidate list's own refusals are recorded (ignore days before
   `complete_from`, or decide a buy-back refusal always counts). Each is a measurement choice in a monthly report.
   Nothing it examined changes a buy, sell, size, grade or alert.

## Tests

- `tests/unit/test_refusal_cost_pr019.py`: 44 pass. Each fix above was proved by reverting it (the tests then fail), and the second
  round's three behaviour fixes by running the tests against the earlier code: 3 failed, 39 passed; with the fix 42 passed; the third check's two tests (mutations in a copy fail them) bring it to 44.
- Full suite through the guard on the diff of the second check: main step 10,429 passed, 5 skipped, 1 xfailed (peak anon 977 MB);
  browser step 62 passed (peak 1,461 MB); verdict PASS.
- `autopilot.sh proof`: see the line below.

Proof: `autopilot.sh proof`: "1 fix(es) in origin/main..HEAD, 0 not proven" (the only fix id in range is FIX-065's; PR-019 is a
feature, so its tests are proved by the reverts above). Commit `4f7538e4`.

## Production

Not deployed. Watch **PR-019-W1**: the scorecard of Sun 3 Jan 2027 carries the block and its line, no "refusal cost not worked out"
warning, and the block's counts reconcile with the digests (pass rule in STATE `pending_production_checks`).
