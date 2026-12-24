# HARNESS-35 resume (24 Dec, from `1224-1310-p8`)

**Done:** card parts A, B, C built; Opus check 1 and its fixes (receipt). Nothing of the story is committed.
**Uncommitted:** `git status` in StockAgent (main; new: `evidence/`'s records are committed, `NEW-DEVICE.md` and
`tests/unit/ops/test_harness_toml_harness35.py` are new) and in `/home/coder/project/autopilot` (new:
`triage-steps.md`; `analysis/`, `tools/` are not the story's).

**Next, in order:**
1. `python3 -B -m unittest discover -s /home/coder/project/autopilot/tests` (not beside a suite).
2. Self-review the whole diff, both repositories; a new Opus check of it (the fixes are unread).
3. `touch paper/experiment/planting.pause`, wait for `~/.cache/stockagent-guarded-suite.lock`, run the guarded
   suite in the checkout, remove the pause file.
4. Commit: the harness (add `triage-steps.md` by name; push it, it deploys nothing) and StockAgent, led by the id;
   `autopilot.sh proof`.
5. STATE `done`, `archive_done_tasks.py`, HANDOFF, receipt ("accepted without a fresh-session review", base and
   diff digest), delete this file. `autopilot.sh` changes are live from the autopilot's next start.
