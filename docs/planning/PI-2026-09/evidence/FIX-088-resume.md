# FIX-088 resume (autopilot 1227-1019-p8, 27 Dec 2026; built by 1226-2000-p19)

**State:** built, its checks passed on `3d0a7db2` (`story/FIX-088`), which holds the older `story/FIX-087` (`580d7737`). FIX-087 is now accepted at `89086266` (with the newest FIX-083 to 086), so the branch has to take it in. Not pushed,
nothing uncommitted. The [receipt](FIX-088.md) says what was built, decided and run.

**Next, in order:**
1. Any time a check can have the box: merge `story/FIX-087` (`89086266`) into `story/FIX-088` (the map's generated files conflict: take either side, they are made again). `touch paper/experiment/planting.pause`, then
   `analysis_data/checks/check_story.sh 088 story/FIX-087 tests/unit/test_brief_gain_fix088.py` (it waits for the box and commits the map); remove the pause. Read the story's own diff again.
2. From 20:30: one full suite on that commit, for FIX-083 to 088 together ([steps](FIX-087-resume.md)).
3. On a pass: accept (light: "accepted without a fresh-session review"), merge, records, a watch for the receipt's production check (`check_watches.py`), delete this file.

**Failing tests:** none known. The map's browser check can time out under load (BACKLOG B-83).
