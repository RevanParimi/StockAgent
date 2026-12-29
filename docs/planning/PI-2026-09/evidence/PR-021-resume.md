# PR-021 resume (decision path; accepted by its fresh review, waits for one suite)

**Done:** built (`95edfead`), reviewed and accepted ([review](PR-021-review.md)). `main` merged in on `story/PR-021`: `0088df03`; map, guards and proof pass there.
Nothing uncommitted. No Opus check owed.

**Waiting:** the full suite on `0088df03`, in the clean copy since 30 Dec 02:33 IST; look at 04:18. OPS-008 waits for the same run.

**Result, 30 Dec 03:09: failed** (12956 passed, then 1 failed: `test_ui_no_invented_figures_pr001.py::test_no_invented_figures_browser_suite`,
node subtest "PR-001 screens"). Not looked into (the phase that saw it ran on Sonnet).

**Next step** (on Opus):

1. Remove `waits_for_run` from PR-021's and OPS-008's STATE rows.
2. `autopilot.sh suite result 0088df03`. Exit 0: a pass. 3: still running. Anything else is not a pass: read the output it names; a fix goes on the branch
   with its test and gets a new run.
3. On a pass, the review receipt's "At the merge", steps 1 to 4. Main may have moved again: its step 1 says how to look. EXAM-1 changes no code here.
4. In the same records commit close OPS-008 ([its resume](OPS-008-resume.md)): `0088df03` holds its records.
5. Leave the push to the runner: the next window is Wed 30 Dec, 09:05 to 11:20 IST. After the deploy set the watch's `since` if the day is not 30 Dec.
