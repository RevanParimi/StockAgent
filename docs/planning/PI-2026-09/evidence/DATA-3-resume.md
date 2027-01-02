# DATA-3 resume (2 Jan 2027, autopilot 0102-0545-p19: step 2 is built and proven; its suite runs, then a fresh review)

Lane: decision path, Opus. Branch **`story/DATA-3-step2`**, tip `996ea8c7`; nothing uncommitted. Main's code has not moved since.
What was done and checked: [the receipt](DATA-3-implementation.md), "Step 2", phases 5 to 8. The findings: [the review](DATA-3-review.md).

## Next
1. `autopilot.sh suite result 996ea8c7`: 0 is a pass. Anything else: read the log it names, fix on the branch, new commit, new suite.
   If main's code moved (`git diff --name-only 996ea8c7...main`, documents left out), merge main and run the suite on that commit.
2. A **fresh review** of `git diff main...story/DATA-3-step2` by a session that built none of step 2 and reviewed none of it: not p8, p9, p10,
   p12, p13, p15, p16, p17, p18 or p19 of 2 Jan. It reads the diff itself.
3. Accepted: merge with `git merge --no-ff`; the row's `reviewed_revision` and `merged_revision` take one hash each, nothing else
   (HARNESS-42's check). Records, `DATA-3-W3` (20 Mar) and `DATA-3-W2` (2 Apr) stay open. `~/work/data3` is needed until then.

## If changes are requested, leave alone (checked twice)
`_leave_table`, `_closed_months`, `_held`, `_table_history`, `with_rows_that_left`, `_searches`, B-429 (a), the watches W2 and W3.

## Ruled out
A symbol's form alone; the check in `run_context` (the shadows pass typed text through `calls_about`); leaving out runs the index names; blanking
text on its way to the bucket. Typed text in step 1's logs is FIX-106, not this story.

## Scripts (on the box)
`autopilot/runs/DATA-3-step2/`: `part2_p18.py`, `part2_once.py`, `replay_once.py`, `mut_p18.sh` with `mutate_plugin_p18.py`.
