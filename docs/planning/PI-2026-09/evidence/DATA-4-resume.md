# DATA-4 resume (decision path, Opus; autopilot 1231-1221-p18, 31 Dec)

**Built, replayed, proven; the fresh review accepts it on two conditions** ([review](DATA-4-review.md)). All on `story/DATA-4`, `68f11900` (pushed).
Nothing uncommitted. Design and results: [the build sheet](DATA-4-implementation.md).

**Decisions**
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` are unchanged.
- The watch judges a trade by its verdict, not by `basis`, and reads a stock's archived analyses too.
- `versions` stays out of the four member routes; the ids and `basis` may show.
- The review's one finding (run_cost counts measurements, B-418) does not hold the merge.

**Failing tests:** none known. The full suite was queued at 12:22 IST behind main's push.

**Next, in this order**
1. `autopilot.sh suite result 68f11900`. Not a pass: read its output. A test that compares two runs' files byte for byte may need the id and
   time held still; never loosen the comparison. A new commit needs a new suite run.
2. On a pass, with the box free: the two runs under "Owed" in the review. Write their results there.
3. If main's code has not moved since `8b0a1357` (documents only on 31 Dec), merge into main; else merge main in and run the suite again.
4. With the merge's records: the registry and STATE rows of `DATA-4-W1` (check `trade_leads_to_analysis`, 10 trading days), and the sentence at
   `docs/TECHNICAL_DESIGN.md:6286` ("so a run's own cost leaves them out"), which is not true until B-418 is done.
