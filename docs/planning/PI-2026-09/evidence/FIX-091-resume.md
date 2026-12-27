# FIX-091 resume (autopilot 1227-1814-p22, 27 Dec 2026): built, checked, waits for its fresh review

**State:** `story/FIX-091` at `4cabd1be`, on `fe8ccd00` (FIX-083 to 090 and 094 in it). Local, not pushed, nothing uncommitted. Review required.

**Done:** all checks but the full suite, and the self-review ([receipt](FIX-091.md), "The checks").

**Next:** a fresh review by a session that did not build it: `git diff fe8ccd00..4cabd1be`, REVIEW.md; the receipt's numbers and decisions are leads only. Builders: `1227-1747-p21`, `1227-1814-p22`.
- **Accepted before 20:30 IST:** run tonight's one suite on `4cabd1be` instead of `fe8ccd00`. It holds that commit, so a pass accepts FIX-083 to 090 and 094 as well. Change the commit in [FIX-087-resume.md](FIX-087-resume.md) (suite, and the merge: `story/FIX-091`) and the `done_file` of their nine rows, and give this row the same.
- **Not by then:** the suite runs on `fe8ccd00` as planned, and this story has its own later.
- No test beside a suite or a push test. The planting pause is lifted; for tests of your own, `touch paper/experiment/planting.pause` first and remove it after.

**On the build box** (git-ignored, `analysis_data/fix091/`): `out/check_p22b.txt` (the checks), `mut.py` (40 faults), `replay.py` (NSE's year), `run_wait.sh NAME FILE...` (runs test files in its turn).

**Failing tests:** none known.
