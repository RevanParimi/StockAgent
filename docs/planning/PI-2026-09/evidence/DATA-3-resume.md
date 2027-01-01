# DATA-3 resume (2 Jan 2027, autopilot 0102-0247-p10: step 2 is built; its suite runs, then a fresh review)

Lane: decision path. Branch **`story/DATA-3-step2`**, tip `7f3988ce`. Nothing uncommitted. Detail: [build sheet](DATA-3-implementation.md),
"Step 2, phase 3". Built by sessions p8, p9 and p10 of autopilot `0102`: the reviewer must be another session.

**Done:** code, replay (no difference), timing, documents, map, Atlas, guards, `proof` (proven), watch `DATA-3-W2` and its STATE row (on the branch).

## Next, in order

1. `/home/coder/project/autopilot/autopilot.sh suite result 7f3988ceb0438872d038cfb7ca133b0307c2ad2c`. Exit 0: a pass. 3: still running, take another
   story. Anything else: read its output, fix on the branch, commit, a new run.
2. On a pass: remove `waits_for_run` from the DATA-3 row, set `review_required`, and do the fresh review of `main...story/DATA-3-step2` in that same
   session (it did not implement). It reads the diff itself and uses the sheet only as leads.
3. If main's code moved since (`git diff --name-only 7f3988ce...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file), merge main and
   run the suite on that commit before acceptance.
4. On acceptance: merge; testing guide 12-AE is written; the copy `~/work/data3` may go (only the owner can delete it: tell them).
5. If it is 4 Jan or later, read `DATA-3-W1` first; a fault in step 1 goes before this.
