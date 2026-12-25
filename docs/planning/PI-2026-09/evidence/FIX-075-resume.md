# FIX-075 resume (autopilot 1226-0225-p39, 26 Dec 2026)

**State:** `story/FIX-075` at `7b3b2e73`, nothing uncommitted, not merged, not pushed. `main` with FIX-073, FIX-074 and PR-025 is in; map
and both pages are made again. Tests, proof and the eight guards pass on that commit ([receipt](FIX-075.md), "Session 4").

**Its full suite runs** in the clean copy since 26 Dec 02:35 IST, done about 03:30.

**Next, in order:**
1. `autopilot.sh suite result 7b3b2e731cdabb272e49d45c589febcc23f25012` (exit 0 is a pass on that commit; 3 is still running).
   Remove `waits_for_run` from the STATE row.
2. On a pass: status `review_required`; a session that did not build it reviews from `REVIEW.md` (sessions 1 to 4 are in the receipt).
   Stopped by the memory guard with no test red: start it again when nothing else runs. A red test: fix on the branch, new commit, new suite.
3. Accepted: merge to `main`. If code on `main` moved past `3774837d`, merge it in and run the suite on that commit first.

**FIX-076 is to be built on this commit.** If the review asks for changes, FIX-076 takes the new commit in too.

**On acceptance:** a watch `FIX-075-W1`: no holding reads `ACTIONS_UNREAD` on a day a list answered; the first day one does, the job
reads `partial` and nothing of it was sold.
