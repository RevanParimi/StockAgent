# PR-026: resume (2 Jan 2027, autopilot 0102-1224-p10)

**State:** designed, live code read, older prices being fetched, no code. No branch, nothing uncommitted.

**Read:** [the build sheet](PR-026-implementation.md), whole: pass rule, eight parts, tests, then "Session 2", which corrects five parts and says what the live code does.
Not the card first.

**Decided**
- The weeks before 10 Jul 2026 decide. The pass rule and weights B are fixed: never change them after seeing a figure.
- `scripts/rule_replay.py`, calling the live rules; no live module is edited.
- Trades fill at the next session's open; NIFTYBEES from the same files is the index.

**Ruled out**
- `run_screen`, `apply_guards` called directly: they write a screen and ask the network.
- Prices adjusted to today's basis for the whole run: a later split would leak into an earlier day.

**Do not read whole again** (about 100K tokens; session 2 did). Open only the function being called:
- `core/discovery/` `screen.py` 61-160, `price_view.py` 264-364, `signals.py` 122-139, `deep_dive.py` 73-101
- `core/portfolio/` `advisor.py` 913-1130, `sizing.py` 141-260, `deployment.py` 187-240, `parking.py` `target`
- `scripts/missed_risers.py` `floors_out`; `scripts/screen_cut.py` 1-100 for the script's manner

**Next step, in order**
1. Look at the fetch: `/tmp/claude-1000/s/702831449996/scratchpad/older/fetch.done` and `../fetch_older.log` (started 12:26, about 40 min). Not finished and not running: run it again (sheet, "Data").
2. Branch `story/PR-026` from main. Tests first, then the script. Building does not need the fetch to be over.
3. The run on the clean weeks, then the live comparison.
4. Documents, map, proof, suite in the clean copy, self-review, `review_required`.
