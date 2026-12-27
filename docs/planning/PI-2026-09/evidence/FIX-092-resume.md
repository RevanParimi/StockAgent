# FIX-092 resume (autopilot 1227-0606-p39, 27 Dec 2026)

**State:** built, and reviewed by a fresh session: accepted at `6307dda3` if the full suite passes on it ([review](FIX-092-review.md)). `story/FIX-092` is at `6307dda3`: `story/FIX-082` (`c07d12a1`,
accepted) and `main` are in it, and ten test cases of the review. Local, not pushed, nothing uncommitted. The suite runs in its clean copy since 06:16 IST and covers both stories.

**Next, in order:**
1. `autopilot.sh suite result 6307dda3` (3: still running).
2. Exit 0: `git merge --no-ff story/FIX-092` into `main`; it brings FIX-082 in (`git merge-base --is-ancestor c07d12a1 main`). If main's code moved since (`git diff --name-only 6307dda3...main --
   ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file), merge main into the branch, make the map and both pages again, and run a new suite instead.
3. Records: `.stockai/bin/python analysis_data/fix092/rev/acc092.py <merge hash> "<counts> passed"`, then `.stockai/bin/python analysis_data/fix082/rev/acc082.py <merge hash>` (both stories done, the watches
   `FIX-092-W1` and `FIX-082-W1`, the receipts, both resume files deleted). HANDOFF and STATE's `next_phase` by hand; then `archive_done_tasks.py`, the records guards, commit.
4. Anything but a pass: read the output it names. A change is a new commit, a new suite and a look by a session that did not make it.

**For the stories built on it** (FIX-083 to 087): merge `main` in only after step 2; `analysis_data/fix092/rev/go092.sh` is a working pattern for a review's merge and checks (3 minutes).
**Left out:** six misread wordings, card FIX-095; B-388. **Failing tests:** none known.
