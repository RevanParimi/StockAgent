# FIX-093 resume (autopilot 1227-0337-p33, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `6e33c7f4` if the full suite passes on it ([review](FIX-093-review.md)). `story/FIX-093` is at
`6e33c7f4` (main with FIX-080 in it, and nine tests of the review), local, not pushed, nothing uncommitted. The suite runs in its clean copy since 04:22 IST.

**Next, in order:**
1. Remove `waits_for_run` from this story's STATE row, then `autopilot.sh suite result 6e33c7f4` (3: still running).
2. Exit 0: `git merge --no-ff story/FIX-093` into `main`. If main's code moved since (`git diff --name-only 6e33c7f4...main -- ':(exclude,glob)docs/**'
   ':(exclude,glob)*.md'` lists a file), merge main into the branch, make the map and both pages again, and run a new suite instead.
3. Records: story `done` with the revision; the watch `FIX-093-W1` (the review's last section) into STATE and `config/milestones.yaml`; `archive_done_tasks.py`; this
   file deleted, and links to it made plain text. `analysis_data/fix080/rev/acc080.py` did the same for FIX-080.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**Live by Sat 2 Jan 2027, 12:30 IST** (the weekly screen). **Left out:** B-386. **Failing tests:** none known.
