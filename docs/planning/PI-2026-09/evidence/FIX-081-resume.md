# FIX-081 resume (autopilot 1227-0429-p35, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `8895247e` if the full suite passes on it ([review](FIX-081-review.md)). `story/FIX-081` is at
`8895247e` (main with FIX-080 and FIX-093 in it, and six test cases of the review), local, not pushed, nothing uncommitted. The suite runs in its clean copy since 05:11 IST.

**Next, in order:**
1. `autopilot.sh suite result 8895247e` (3: still running).
2. Exit 0: `git merge --no-ff story/FIX-081` into `main`. If main's code moved since (`git diff --name-only 8895247e...main -- ':(exclude,glob)docs/**'
   ':(exclude,glob)*.md'` lists a file), merge main into the branch, make the map and both pages again, and run a new suite instead.
3. Records: `.stockai/bin/python analysis_data/fix081/rev/acc081.py <merge hash> "<counts> passed"` writes them all (story done, `waits_for_run` out, the watch `FIX-081-W1`,
   HANDOFF, the receipts, this file deleted); then `archive_done_tasks.py`, STATE's `next_phase`, the records guards, commit.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**For the stories built on it** (FIX-082, then 092, 083 to 087): merge `main` in only after step 2; `analysis_data/fix081/rev/go.sh` is a working pattern for a review's checks (about 3 minutes).
**Left out:** two low points, on FIX-091's card. **Failing tests:** none known.
