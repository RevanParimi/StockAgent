# PR-021 resume (decision path; accepted by its fresh review, waits for one suite)

**Done:** built (`95edfead`), reviewed and accepted ([review](PR-021-review.md)), `main` merged in (`0088df03`). The suite there failed on one browser case that
read the screen too early; fixed on the same branch as [FIX-102](FIX-102.md), `35491096` (tests only; PR-021's own diff did not change). Map, guards and proof pass.
Nothing uncommitted. No Opus check owed (built on Opus).

**Waiting:** the full suite on `35491096`, in the clean copy since 30 Dec 04:00 IST; look at 05:45. OPS-008 and FIX-102 wait for the same run.

**Next step** (on Opus):

1. Remove `waits_for_run` from the STATE rows of PR-021, OPS-008 and FIX-102.
2. `autopilot.sh suite result 35491096`. Exit 0: a pass. 3: still running. Else read the output it names: a browser failure now names its case, and
   `ANSWER_DELAY_MS=1500` (FIX-102's receipt) shows a case that reads too early.
3. On a pass, the review receipt's "At the merge", steps 1 to 4, with `35491096` for `0088df03`. EXAM-1 changes no code here.
4. In the same records commit:
   - close OPS-008 ([its resume](OPS-008-resume.md));
   - set FIX-102 `done` ("accepted without a fresh-session review", production `not_applicable`: tests only), put the suite's counts in its receipt, delete
     its resume file, and say in BACKLOG B-39 that only its two negative checks are left.
5. Leave the push to the runner: the next window is Wed 30 Dec, 09:05 to 11:20 IST. After the deploy set the watch's `since` if the day is not 30 Dec.
