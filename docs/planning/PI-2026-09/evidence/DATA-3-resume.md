# DATA-3 resume (1 Jan 2027, autopilot 0101-1219-p13; step 1 built and tested, records and replay left)

**State:** code and tests are written; 198 tests in the touched files pass. **Uncommitted in the checkout, on main** (no commit on
`story/DATA-3` yet; it equals main of 12:20). First: `git checkout story/DATA-3 && git merge --ff-only main`, the files come along.

**Uncommitted:** `git status` shows 18 files, all of this story: `history.py`, `store_classes.py`, `readable_analysis.py` and
`test_history_data3.py` are new (untracked); the rest are edits (job, check, settings, `config.yaml`, `milestones.yaml`, cards, logger,
metrics store and bridge, allowlist, `DELETIONS.md`, three tests).

**Read:** [the build sheet](DATA-3-implementation.md): "Phase 2", "Design" (settled) and "Left to do in step 1" (7 to 9).

**Next step, exactly:**
1. Item 7, the replay on a copy of production's data (how DATA-1 restored it: [DATA-1](DATA-1.md), "Part 2"). One difference stops the story.
2. Item 8, the documents, the map (`python tools/architecture_map/model/generate.py`) and the Atlas build.
3. Self-review of the whole diff (two sessions built it), commit on `story/DATA-3`, `autopilot.sh proof main..story/DATA-3`, the suite in the
   clean copy, then `review_required`. Item 9 is for the merge's records.

**Box:** the paper's run goes on. Before tests, a suite or a browser, make `/home/coder/project/paper/experiment/reviews.pause`; remove it after.

**Failing tests:** none known. The full suite has not run on this code.
