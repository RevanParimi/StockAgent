# CI-1 resume (light; autopilot 1231-0857-p3, 31 Dec 09:35)

**Built, Opus-checked and fixed, proven. Not accepted: the full suite has not run.** Branch `story/CI-1`, `219646c4` (base
`8a2ec6f0`), nothing uncommitted. Receipt on the branch: `evidence/CI-1-implementation.md`. Harness half: agent-harness `f8c66ff`.
`pytest-xdist==3.8.0` is installed in `.stockai`.

**Next, in this order**
1. When the box lock is free (the paper's `run.py keep`, `~/work/q`, held it from 09:31): `autopilot.sh suite start 219646c4`,
   then `suite result 219646c4`.
2. `scripts/ci/check_github_ci.py --sha 219646c4 --branch ci-trial/first`: green, job times, the `CI counts` notice against the
   box's passed count. Red: fix on the branch.
3. Both pass: merge into main (the branch already holds the `CI-1-W1` watch in STATE and milestones.yaml); STATE `done`,
   `implementation_receipt`, `production_verification.status` pending; `archive_done_tasks.py`; receipt: the two results and
   "accepted without a fresh-session review"; HANDOFF; delete this file.
4. Delete the `ci-trial/first` branch on GitHub once read.
