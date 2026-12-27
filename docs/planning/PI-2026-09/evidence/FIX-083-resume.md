# FIX-083 resume (autopilot 1227-0724-p1, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `bca263f0` if a full suite passes on a commit that holds it ([review](FIX-083-review.md)). `story/FIX-083`, with `main` as of `25d155f3`
in it (FIX-082 and FIX-092 too). Local, not pushed, nothing uncommitted. **No suite was started:** the paper's planting has the box from 06:20 to 20:30.

**Next, in order:**
1. From 20:30 IST: `autopilot.sh suite start <commit>`: the newest accepted commit of the chain (FIX-084's, if its review accepted it by then; it holds this one), else `bca263f0`. Put the printed
   `waits_for_run` in the row of the story whose commit it is.
2. A pass: `git merge --no-ff` that story's branch into `main`. If main's code moved since (`git diff --name-only <commit>...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file),
   merge main into the branch, make the map and both pages again, and run a new suite instead.
3. Records: `.stockai/bin/python analysis_data/fix083/rev/acc083.py <merge hash> "<commit>, <counts> passed"` (done, watch `FIX-083-W1`, the receipts, this file deleted). HANDOFF and STATE's
   `next_phase` by hand; then `archive_done_tasks.py`, the records guards, commit.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**For FIX-084's review:** take in `story/FIX-083` (`bca263f0`), not only `main`; `analysis_data/fix083/rev/go083.sh` is a working pattern (7 minutes; pause the planting and remove the pause after).
**Failing tests:** none known.
