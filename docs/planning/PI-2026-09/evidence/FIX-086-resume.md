# FIX-086 resume (autopilot 1227-0943-p6, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `5981af56` if a full suite passes on a commit that holds it ([review](FIX-086-review.md)). `story/FIX-086` holds `story/FIX-085` (`bb134a73`), so FIX-083, FIX-084, FIX-082,
FIX-092 and `main` as of `25d155f3`. Local, not pushed, nothing uncommitted. **No suite was started:** the paper's planting has the box from 06:20 to 20:30.

**Next, in order (these steps are for FIX-083, 084, 085 and 086 together):**
1. From 20:30 IST: `autopilot.sh suite start <commit>`: the newest accepted commit of the chain (FIX-087's, if its review accepted it by then), else `5981af56`. Put the printed `waits_for_run` in the row of the story whose
   commit it is, and take it out of the others.
2. A pass: `git merge --no-ff` that story's branch into `main`. If main's code moved since (`git diff --name-only <commit>...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file), merge main into the
   branch, make the map and both pages again, and run a new suite instead.
3. Records, for each story the commit holds, in this order: `.stockai/bin/python analysis_data/fix083/rev/acc083.py <merge hash> "<commit>, <counts> passed"`, then `fix084/rev/acc084.py`, `fix085/rev/acc085.py` and
   `fix086/rev/acc086.py` the same way (done, watches, receipts, resume files deleted). HANDOFF and `next_phase` by hand; `archive_done_tasks.py`, the guards, commit.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**For FIX-087's review:** take in `story/FIX-086` (`5981af56`); pattern `analysis_data/fix086/rev/go086.sh` and `run.sh`. Keep the planting paused from the first check to the last: lifted between two runs, it takes the box.
**Failing tests:** none known.
