# FIX-080 resume (autopilot 1227-0254-p31, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `deed1bcd` if the full suite passes on it ([review](FIX-080-review.md)). `story/FIX-080` is at
`deed1bcd` (main with FIX-079 in it), local, not pushed, nothing uncommitted. The suite runs in its clean copy since 03:31 IST.

**Next, in order:**
1. Remove `waits_for_run` from this story's STATE row, then `autopilot.sh suite result deed1bcd` (3: still running).
2. Exit 0: `git merge --no-ff story/FIX-080` into `main`. If main's code moved since (`git diff --name-only deed1bcd...main -- ':(exclude,glob)docs/**'
   ':(exclude,glob)*.md'` lists a file), merge main into the branch, make the map and both pages again, and run a new suite instead.
3. Records: story `done` with the revision; the watch `FIX-080-W1` (the review's last section) into STATE and `config/milestones.yaml`; `archive_done_tasks.py`; this
   file deleted, and links to it made plain text. `analysis_data/fix079/rev/acc079.py` did the same for FIX-079.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.
5. Then main into `story/FIX-081`, and its fresh review. `analysis_data/fix080/rev/go.sh` does the merge, pages, tests, faults, guards and proof in one run.

**Decided:** as in the receipt. Left out: B-368, B-385. **Failing tests:** none known.
