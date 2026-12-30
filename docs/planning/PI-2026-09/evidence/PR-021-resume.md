# PR-021 resume (decision path; accepted by its fresh review, waits for one suite)

**Done:** built, reviewed and accepted ([review](PR-021-review.md)). The suite passed on `35491096` (with [FIX-102](FIX-102.md), tests only), but `main`'s code
had moved, so `main` was merged in again: `975f4b17` on `story/PR-021` (PR-021's own diff did not change). Map, guards and proof pass. OPS-008 is closed.
Nothing uncommitted. No Opus check owed (built on Opus).

**Waiting:** the full suite on `975f4b17`, in the clean copy since 30 Dec 20:15 IST (about 32 minutes).

**Next step** (on Opus):

1. Remove `waits_for_run` from the STATE rows of PR-021 and FIX-102.
2. `autopilot.sh suite result 975f4b17`. Exit 0: a pass. 3: still running. Else read the output it names: a browser failure names its case, and
   `ANSWER_DELAY_MS=1500` (FIX-102's receipt) shows a case that reads too early.
3. On a pass, the review receipt's "At the merge", steps 1 to 4, with `975f4b17` for `0088df03`. If its step 1 lists a file on `main`, merge again and run once more.
4. In the same records commit set FIX-102 `done` ("accepted without a fresh-session review", production `not_applicable`: tests only), put the suite's counts in
   its receipt, delete its resume file, and say in BACKLOG B-39 that only its two negative checks are left.
5. Leave the push to the runner: the window after this evening's (to 22:20) is Thu 31 Dec, 00:10 to 05:45. `PR-021-W1`'s `since` says 31 Dec: change it only if the
   deploy is another day.
