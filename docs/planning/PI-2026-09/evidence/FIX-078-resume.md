# FIX-078 resume (autopilot 1227-0021-p24, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `0adb5c06` if the full suite passes on it ([review](FIX-078-review.md)). `story/FIX-078` is at `0adb5c06`
(FIX-075 to 077 and main in it), local, not pushed, nothing uncommitted. The suite runs in its clean copy since 01:05 IST.

**Next, in order:**
1. `autopilot.sh suite result 0adb5c06` (3: still running). Remove `waits_for_run` from this story's STATE row first.
2. Exit 0: `git merge --no-ff story/FIX-078` into `main`. If main's code moved since (`git diff --name-only 0adb5c06...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'`
   lists a file), merge main into the branch and run a new suite instead.
3. Records: story `done` with the revision; the watch `FIX-078-W1` (the review's last section) into STATE and `config/milestones.yaml`; the testing guide's row 07-AJ stays as it is
   until the branches that wait are in; `archive_done_tasks.py`; this file deleted.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**Decided:** a stored forecast is converted when read, never rewritten; no ratio: no direction, no grade. Left out: B-366, B-367, B-380.

**Failing tests:** none known.
