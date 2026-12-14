# PR-019 — implementation receipt (in progress)

**Story:** [PR-019](../stories/PR-019.md), what each refusal rule cost. Lane: light. **Status: in_progress.**
Built in autopilot `1214-1607-p5` (Sonnet 5.5, 14 Dec 2026), **uncommitted on `main`** (new files staged). Handed over at the
context budget before the fixes below, the full suite and the commit.

## What is built (in the tree)

- `core/portfolio/refusal_cost.py` (new): joins the digests' `deployment.ideas` and the new `deployment.not_offered` to
  `dives.jsonl`; one event per deep dive (first refusal day and reason; bought wins); grades each event from its own day with
  `idea_lanes.grade_calls` into a throwaway sink (the audit store is not touched); block with n, "too few to judge" under 30,
  flag "costing money" (refused beat bought by 2 points or more at 30 sessions, 30 each); scorecard line.
- `core/discovery/candidates.py`: `buy_candidates(..., kinds=)` writes the kind of rule beside each excluded shelf idea
  (`REFUSAL_KINDS`); returns unchanged. `core/portfolio/deployment.py` `with_not_offered`; `core/portfolio/pipeline.py` puts it in
  the digest's record; `core/portfolio/store.py` `load_digests`; `core/portfolio/results.py` `build_row(refusal_cost=)`, monthly
  (first Sunday), non-fatal, line "What the refusals cost".
- Docs: KT (TECHNICAL_DESIGN) scorecard table, AUTOPILOT_GUIDE section 7, TEAM_TESTING_GUIDE 09-P, PRODUCT_MAP, M11, the map's
  M11 yaml, regenerated map and both pages.
- Tests: `tests/unit/test_refusal_cost_pr019.py`, 28 pass; two deliberate faults (grading from the dive; `>` for `>=`) caught.
  Full suite **not run**.

## Opus check (fresh subagent, xhigh, on the uncommitted diff): production code cannot change a buy, sell, size or alert

Fix before commit (each needs a test that fails first):
1. **A holding sold in today's run counts as a refusal.** Held is judged from the post-trade holdings; `buy_candidates` writes
   kinds for held stocks too (stale, other_company, before_dive, sector_unnamed). Fix: write no kind for a held stock, or pass the
   pre-trade held set to `with_not_offered`.
2. **A SWITCH buy never counts as bought** (a refusal then a SWITCH buy stays a refusal; the bought group omits SWITCH buys).
   Fix: also read the digest's `trades` BUY rows (verdict SWITCH or DEPLOY) as bought.
3. **The card's reconciliation test is missing:** the block's counts must reconcile with the digests' counts for the same days.
4. **Digests dated after the scorecard's week are read** (breaks "facts after the week are ignored"; the test at the weekly
   scorecard feeds a 4 Jan digest to the 3 Jan row). Fix: keep digests dated on or before `on` in `scorecard_block`.

Should fix, or a BACKLOG entry: 5. the 200-stock read cap (`idea_lanes._max_reads`) silently leaves refused ideas pending past
~150 stocks, and the 60 to 180 session horizons are graded then thrown away (grade only 10 and 30); 6. the flag misses an exact
2.0 gap by float error (3.3 against 1.3): round the difference; 7. skip `source == "watchlist"` rows (they match an old dive of the
same stock; the docstring says they count as `no_dive`); 8. `_asof` uses the digest's write time, but `keep_day_record` carries
the first run's record: a same-session rerun on a later day or `POST /run-advisor` for a past date matches old outcomes to a newer
dive (stamp the record's own write time); 9. `with_not_offered` writes no `not_offered` when nothing was left off, so
`complete_from` can read late: always write the key when a record exists; 10. nit: unused `NOT_REFUSALS`; the flag's "N ideas
refused" is the graded count.

Tests still needed: `buy_candidates(kinds=)` for sold, before_dive, other_company, sector_unnamed, not_an_idea; a parity test that
`out` and `excluded` are identical with and without `kinds`; `REASONS` covers every deployment outcome word and refusal kind;
regressions for 1, 2, 4, 6, 7. The reviewer's scratch probes: `/tmp/claude-1000/s/474609644053/scratchpad/probe_pr019.py`,
`probe2.py` (may be gone).

## Owed

Fixes and tests above (the Opus check is owed again on the changed diff); full suite through `guarded_suite.py` on the commit;
`autopilot.sh proof`; commit as PR-019; this receipt completed (decisions: grades from the refusal day, not the dive, so the rise
that made the band refuse an idea is not credited; the flag is a scorecard line, not a red flag; `LANE = "dive"` because the audit
schema's lane is a closed list and the rows are never stored); STATE to done.
