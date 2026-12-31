# HARNESS-38 resume (31 Dec, autopilot 1231-1228-p19)

**Done:** built on branch `harness-38` of agent-harness (`3884345`, 4 commits; not merged, not pushed). **No test has run**:
the box was busy. An Opus checker (xhigh, read only) read the first version; its findings 1-8 are fixed after it, so
**the Opus check is owed again** on the final diff.

**Card's cause, confirmed in `autopilot.log`:** 09:05-11:20, 9 looks refused for a held box (5 guarded run, 4 story suite);
only the story case set the mark. Checker's find: the UI track's sessions run in another tmux server.

**Next, when no suite runs** (`autopilot.sh pushing`, `suite status`); pause PAPER-3 for the tests, remove it after:
1. `git -C ~/project/autopilot worktree add <scratch>/h38 harness-38`.
2. In it, `HARNESS_BOX_SH=~/project/harness-ui/run/box.sh.harness38`: run `test_harness38.py` (a few times),
   `test_harness34.py`, `test_decide.py`, then the whole suite (about 30 min). Time `push_window.py --for 45`.
3. See them fail without the fix: old `autopilot.sh` (main) with the live `box.sh` (`proof` skips root files).
4. Packet (`bench_packet.py main <card> <out>`), Opus checker.
5. Merge to agent-harness main **first**, then `mv box.sh.harness38 box.sh` (never edit it in place: it may be running).
   Live `box.sh` was sha256 `6464d866c75d…`; if it changed, redo the edit on the new one. Push agent-harness.
6. The runner reads the new code at its next start. Say so in the summary.

**Limits to tell the owner:** the push still looks only between phases (the box can stand free until a phase ends);
PAPER-3's driver and a phase's own guarded run do not read the mark.
