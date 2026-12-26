# FIX-088 resume (autopilot 1226-2000-p19, 26 Dec 2026)

**State:** built, its checks passed; `3d0a7db2` on `story/FIX-088`, which holds `story/FIX-087` (`580d7737`) and so FIX-075 to
087 and 092. Not pushed, nothing uncommitted. The [receipt](FIX-088.md) says what was built, decided and run.

**Next, in order:**
1. After FIX-087's suite, on `main`: `autopilot.sh suite start 3d0a7db2`; the `waits_for_run` goes in the STATE row. If an
   earlier fix changed first, merge the new `story/FIX-087`, pause the planting (HANDOFF) and run
   `analysis_data/checks/check_story.sh 088 <the new 087 commit> tests/unit/test_brief_gain_fix088.py`.
2. On a pass, once FIX-087 is on `main`: accept (light: "accepted without a fresh-session review"), merge, records, a watch for
   the receipt's production check (`check_watches.py`), delete this file.

**Failing tests:** none known. The map's browser check can time out under load (BACKLOG B-83).
