# DATA-3 resume (1 Jan 2027, autopilot 0101-1255-p15; step 1 self-reviewed and proven, suite left)

**State:** all of step 1 is committed on **`story/DATA-3`, `9b3f371e`** (base `0930e316`). Nothing is uncommitted. The whole diff was read
once more, one gap fixed with its test; `proof`: proven. Tests near the change pass; the full suite has not run.

**Read:** [the build sheet](DATA-3-implementation.md): "Phase 4" and "Left to do in step 1".

**Next step, exactly:**
1. `git diff --name-only 9b3f371e...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'`: if it lists a file, merge main into the branch and
   take that commit instead.
2. `autopilot.sh suite start 9b3f371e` (it waits for a push under way; it refuses while a push is next in line). Write the `waits_for_run` it
   prints into STATE and go on with the next ready story; do not watch it.
3. `autopilot.sh suite result 9b3f371e` exits 0: set `review_required`. The fresh review is another session's.
4. In the merge's records: the watch `DATA-3-W1`, and the checks of three open watches (build sheet, item 2; `FIX-044-W1` is due 5 Jan).

**Box:** `/home/coder/project/paper/experiment/reviews.pause` is there for the push and runs out by itself at 14:50 IST on 1 Jan. Still
needed then (the suite has not started): `touch` it again, and remove it when the suite has ended. Every hour of it costs the paper reviews.

**Failing tests:** none known.

**Kept for the reviewer:** the copy of production's data in `~/work/data3`. The safety rail lets no session delete it: after the review the owner
runs one command (HANDOFF, "Waits for you").
