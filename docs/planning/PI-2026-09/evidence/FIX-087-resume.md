# FIX-087 resume (autopilot 1227-1019-p8, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `89086266` if a full suite passes on a commit that holds it ([review](FIX-087-review.md)). `story/FIX-087` holds `story/FIX-086` (`5981af56`), so FIX-083 to 085, 082, 092 and
`main` as of `25d155f3`. Local, not pushed, nothing uncommitted. **No suite was started:** the paper's planting has the box from 06:20 to 20:30.

**Next, in order (these steps are for FIX-083 to 091, 094 and 095 together):**
1. The suite runs on `bcfb59ce107ad342bbbdf02c5c5036319f91f611` (`story/FIX-095`, which holds all eleven) since 28 Dec, morning: `autopilot.sh suite result bcfb59ce`. The rows of all eleven wait for that run.
2. A pass: `git merge --no-ff story/FIX-095` into `main`. If main's code moved since (`git diff --name-only <commit>...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file), merge main into the branch, make the map
   and both pages again, and run a new suite instead.
3. Records, for each story the commit holds, in this order: `.stockai/bin/python analysis_data/fix083/rev/acc083.py <merge hash> "<commit>, <counts> passed"`, then `fix084/rev/acc084.py`, `fix085/rev/acc085.py`, `fix086/rev/acc086.py`
   `fix087/rev/acc087.py`, `fix090/rev/acc090.py`, `fix094/rev2/acc094.py`, `fix091/rev/acc091.py`, `fix095/rev/acc095.py` the same way (done, watches, receipts, resume files deleted); FIX-088 and FIX-089 as their resume files say. HANDOFF, `next_phase` by hand; `archive_done_tasks.py`, the guards, commit.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**Failing tests:** none known.
