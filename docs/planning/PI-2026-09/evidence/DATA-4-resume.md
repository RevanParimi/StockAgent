# DATA-4 resume (decision path, Opus; autopilot 0101-0704-p1, 1 Jan)

**Accepted by its fresh review; both owed runs passed; only the full suite is left** ([review](DATA-4-review.md), "The owed runs").
All on `story/DATA-4`, `0a9dd0a5` (main `17180d90` merged in). Nothing uncommitted.

**Decisions**
- `rationale_hash`, `advice_ref`, `txn_id` and `score_history.run_at` are unchanged.
- The watch judges a trade by its verdict, not by `basis`, and reads a stock's archived analyses too.
- `versions` stays out of the four member routes; the ids and `basis` may show.
- B-418 (run_cost counts measurements) does not hold the merge; the design's sentence is already put right on the branch.

**Failing tests:** none known.

**Next, in this order**
1. `autopilot.sh suite result 0a9dd0a5`. Not a pass: read its output. "It did not run" (exit 6) is B-419: start it again when the box is free.
   A test that compares two runs' files byte for byte may need the id and time held still; never loosen the comparison.
2. Main's code moved since (`git diff --name-only 0a9dd0a5...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file)? Merge main
   in, make the map and the Atlas again, and run the suite on that commit first.
3. Else merge into main. In the records commit: the two rows of `DATA-4-W1` as the review's "Production" gives them, status `done`, the archive
   script, this file deleted, the link to it in HANDOFF gone.
