# PR-026: resume (2 Jan 2027, autopilot 0102-1229-p11)

**State:** in progress. Script and 44 passing tests on branch `story/PR-026` (`25982475`, from main `4601cd1c`). Never run on real prices. Nothing uncommitted.

**Read:** the diff `git diff main...story/PR-026`, then [the build sheet](PR-026-implementation.md): "The pass rule" and "Session 3" (what is built, what is owed, how). The rest only when needed.

**Decided**
- The pass rule and weights B are fixed: never change them after seeing a figure. They are constants in the script, with a test.
- The live modules are called, none is edited. `tests/conftest.py` turns index parking off in tests: switch it on where a test needs it.
- Later weeks are in the same run, shown apart and never counted.

**Ruled out**
- `run_screen`, `apply_guards`: they write a screen and ask the network.
- Prices in today's basis for the whole run: a later split would leak backwards.

**Next step, in order**
1. The fetch: `/tmp/claude-1000/s/702831449996/scratchpad/older/fetch.done` and `../fetch_older.log` (12:45: 300 of about 1,180 days). Stopped without it: run it again (sheet, "Data").
2. Fetch NSE's industry list into `older/industries.csv` (sheet, "Session 3").
3. Time one month of the real run (`--from`, `--to`), then speed up `walk`'s `near` if needed: two tests take 47 s and 34 s.
4. The live comparison, tests first (sheet, "Session 3").
5. The run of the weights question, once, with its output in the receipt.
6. KT section 13, testing guide, PRODUCT_MAP, the map and Atlas, proof `main..story/PR-026`, self-review of the whole diff, suite in the clean copy, `review_required`.
