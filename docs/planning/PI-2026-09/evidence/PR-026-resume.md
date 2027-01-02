# PR-026: resume (2 Jan 2027, autopilot 0102-1247-p12)

**State:** in progress. Scripts and 53 passing tests on `story/PR-026` (the branch's last commit; main is merged in). Nothing uncommitted. The weights question has not been run; no figure of it seen.

**Read:** `git diff main...story/PR-026`, then [the build sheet](PR-026-implementation.md): "The pass rule", "Session 4". The rest only when needed.

**Decided**
- The pass rule and weights B are fixed (constants, with a test).
- The live modules are called, none is edited. A price that doubles in a test reads as a basis break: keep moves under 1.4x.

**Ruled out**
- `run_screen`, `apply_guards`: they write a screen and ask the network.
- A wrong account in the replay as the cause of the gap to live: the live book's own trades replay to -0.43 points, the start to 0.000%.

**Next step, in order**
1. Explain why the rules alone open only 13 of live's 29 stocks, 4 on the same day. For each replay buy live did not make, read that day's `deployment.ideas` (`outcome`, `why`) and `not_offered` in `digests/<day>.json`. Counts only. First suspects: the 76 ideas whose band is worked out, the shelf's 6 a sector, surveillance.
2. The fetch: `/tmp/claude-1000/s/702831449996/scratchpad/older/fetch.done` (13:00: 909 of about 1,180 days). Stopped without it: run it again (sheet, "Data").
3. The question, once, in the background (about 12 s a month, so 15 to 25 minutes): `python -B scripts/rule_replay.py --root ../prod --older ../older --json`; its output goes in the receipt.
4. Two slow tests (48 s, 40 s: `report_runs`, `after_a_day`): fewer days or a shared store.
5. KT section 13, testing guide, PRODUCT_MAP, M11, map and Atlas, proof `main..story/PR-026`, self-review of the whole diff, suite in the clean copy, `review_required`.
