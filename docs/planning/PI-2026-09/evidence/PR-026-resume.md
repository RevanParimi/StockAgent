# PR-026: resume (2 Jan 2027, autopilot 0102-1315-p14)

**State:** review required. Built on `story/PR-026` (`022b34cf`, base `da3ebc2d`); nothing uncommitted. The question is answered: no gain shown, the weights
stay. A fresh review reads the diff and the code itself; this file only says where things stand.

**Next step, in order**
1. Remove `waits_for_run` from the STATE row. `autopilot.sh suite result 022b34cfea1a0e0f86170d397c42345ae513b957`: exit 0 is a pass on that commit. Anything
   else: read its output first.
2. The fresh review (decision path, `REVIEW.md`), by a session that did not build it: `git diff main...story/PR-026`, then [the receipt](PR-026-implementation.md).
3. Accepted: merge with `--no-ff`, `reviewed_revision` and `merged_revision` in the row, delete this file, archive the task.

**To run it again** (the data is a copy of production and of NSE's archive, read only; if it is gone, the receipt's "Data" says how to fetch it).
With `B=/tmp/claude-1000/s/702831449996/scratchpad`, on the branch:
- live comparison, 30 s: `python -B scripts/rule_replay_live.py --root $B/prod --older $B/older`
- the question, 15 to 26 minutes, in the background: `python -B scripts/rule_replay.py --root $B/prod --older $B/older --json`
- one month: add `--from 2022-03-02 --to 2022-03-31`. The first output: `analysis_data/pr-026/question-2027-01-02.json`.

**Decided, not to be tuned:** the pass rule and weights B (constants, with a test); the live gap is explained.
