# PR-021 resume (decision path; store, dated reader and shadow block only)

**Built, review required:** `story/PR-021`, `95edfead`. Code, tests, documents, map, Atlas and the watch `PR-021-W1` are in; proof and guards pass.
Nothing uncommitted. Facts and choices: [receipt](PR-021-implementation.md), last section first.

**Waiting:** the full suite on `95edfead`, started 30 Dec 00:52 IST in the clean copy.

**Next step** (a fresh session on Opus, not one that built it):

1. Remove `waits_for_run` from the story's STATE row.
2. `autopilot.sh suite result 95edfead`: exit 0 is a pass. 3: still running. Anything else: read the output it names, fix on the branch with a
   test, build the map again if code moved, and start a new suite (`status` changes_requested).
3. On a pass, the fresh review by `REVIEW.md`, from the diff and the code (`git diff 0a7ddc1f 95edfead`), into `evidence/PR-021-review.md`.
4. Accepted: if main's code moved since, merge it, make the map again and run the suite on that commit; then merge to main, archive the task, delete
   this file. The watch's `since` in `config/milestones.yaml` is 30 Dec: set it to the day of the deploy.

Rows are recorded from the first deploy on; the first full look is the Saturday discovery run (2 Jan if it is live by then).

**Opus check:** none owed (Opus wrote it); the fresh review is.
