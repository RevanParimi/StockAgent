# PR-026: resume (2 Jan 2027, autopilot 0102-1303-p13)

**State:** in progress. Scripts and 58 passing tests on `story/PR-026` (`3b0d34d8`). Nothing uncommitted. The weights question has not been run; no figure of it seen.

**Read:** `git diff main...story/PR-026`, then [the build sheet](PR-026-implementation.md): "The pass rule", "Session 5". The rest only when needed.

**Decided**
- The pass rule and weights B are fixed (constants, with a test).
- The live gap is explained: the ideas are the shelf's, not every dive's. Do not tune it further.
- The live modules are called, none is edited. A price that doubles in a test reads as a basis break: keep moves under 1.4x.

**Ruled out**
- `run_screen`, `apply_guards`: they write a screen and ask the network.
- A wrong account as the cause of the gap: the live book's own trades replay to -0.43 points.

**Next step, in order**
1. Holidays, test first: `History` must leave out a day whose symbols, closes and volumes are all the day before's (63 in `older`, 2 in `prod`), and count them. Then the live comparison again (30 s): its figures must not move.
2. The question, once, in the background (about 12 s a month, so 15 to 25 minutes). The fetch is done. With `B=/tmp/claude-1000/s/702831449996/scratchpad`, on the branch: `python -B scripts/rule_replay.py --root $B/prod --older $B/older --json`; its output goes in the receipt.
3. Two slow tests (`report_runs`, `after_a_day`, 65 to 75 s on a busy box): fewer days or a shared store.
4. KT section 13, testing guide, PRODUCT_MAP, M11, map and Atlas, proof `main..story/PR-026`, self-review of the whole diff, suite in the clean copy, `review_required`.
