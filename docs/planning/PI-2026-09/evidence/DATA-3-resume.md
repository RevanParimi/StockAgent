# DATA-3 resume (1 Jan 2027, autopilot 0101-1305-p16; step 1 proven, its full suite started)

**State:** all of step 1 is committed on **`story/DATA-3`, `9b3f371e`** (base `0930e316`). Nothing is uncommitted. Self-reviewed by
0101-1255-p15; `proof`: proven. Its full suite was started in the clean copy on 1 Jan at 13:06 IST, behind the push's own suite (a suite
takes about 27 minutes, so its end is expected near 14:05). p16 wrote no code.

**Read:** [the build sheet](DATA-3-implementation.md): "Phase 4" and "Left to do in step 1".

**Next step, exactly:**
1. Remove `waits_for_run` from DATA-3's row in STATE. `/home/coder/project/autopilot/autopilot.sh suite result 9b3f371e`: only exit 0 is a
   pass (3: still running). Not a pass: read the output it names, find the cause, and run again on a new commit.
2. `git diff --name-only 9b3f371e...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'`: if it lists a file, merge main into the branch
   and run the suite on that commit before the story is called done.
3. A pass: set `review_required`. A session that built none of it does the fresh review (REVIEW.md), from the diff and the code.
4. In the merge's records: the watch `DATA-3-W1`, and the checks of three open watches (build sheet, item 2; `FIX-044-W1` is due 5 Jan).

**Box:** `/home/coder/project/paper/experiment/reviews.pause` holds the paper's reviews for the push and runs out by itself at 14:50 IST on
1 Jan. Once the push and this suite have both ended, remove it: every hour of it costs the paper reviews.

**Failing tests:** none known.

**Kept for the reviewer:** the copy of production's data in `~/work/data3`. The safety rail lets no session delete it: after the review the
owner runs one command (HANDOFF, "Waits for you").
