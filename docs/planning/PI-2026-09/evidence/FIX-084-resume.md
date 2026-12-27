# FIX-084 resume (autopilot 1227-0745-p3, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `d47f3c5b` if a full suite passes on a commit that holds it ([review](FIX-084-review.md)). `story/FIX-084` holds `story/FIX-083` (`bca263f0`), `main` as of
`25d155f3`, FIX-082 and FIX-092. Local, not pushed, nothing uncommitted. **No suite was started:** the paper's planting has the box from 06:20 to 20:30.

**Next, in order:**
1. From 20:30 IST: `autopilot.sh suite start <commit>`: the newest accepted commit of the chain (FIX-085's, if its review accepted it by then; it holds this one), else `d47f3c5b`. Put the printed `waits_for_run` in the
   row of the story whose commit it is, and take it out of FIX-083's and this one.
2. A pass: `git merge --no-ff` that story's branch into `main`. If main's code moved since (`git diff --name-only <commit>...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file), merge main into the
   branch, make the map and both pages again, and run a new suite instead.
3. Records, for each accepted story the commit holds: `.stockai/bin/python analysis_data/fix083/rev/acc083.py <merge hash> "<commit>, <counts> passed"`, then the same with `analysis_data/fix084/rev/acc084.py` (done,
   watch, receipts, this file deleted). HANDOFF and STATE's `next_phase` by hand; `archive_done_tasks.py`, the records guards, commit.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**For FIX-085's review:** take in `story/FIX-084` (`d47f3c5b`); `analysis_data/fix084/rev/go084.sh` is a working pattern (10 minutes once the box is free; pause the planting and remove the pause after).
**Failing tests:** none known.
