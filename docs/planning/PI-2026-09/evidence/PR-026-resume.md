# PR-026: resume (2 Jan 2027, autopilot 0102-1218-p9)

**State:** designed, no code. No branch yet, nothing uncommitted.

**Read:** [the build sheet](PR-026-implementation.md), whole (pass rule, eight parts, tests). Not the card first: the sheet changes which weeks decide.

**Decided**
- The weeks before 10 Jul 2026 decide, not the last third: the idea came from the last third's own screens.
- The pass rule and weights B are fixed. Do not change them after seeing a figure.
- `scripts/rule_replay.py`, calling the live rules; no live module is edited.
- Trades fill at the next session's open; NIFTYBEES from the same files is the index.

**Ruled out**
- `run_screen` and `apply_guards` called directly: they write a screen and ask the network.
- Prices adjusted to today's basis for the whole run: a later split would leak into an earlier day.
- `core/intelligence/rl/eval/harness.py`: another question (the card).

**Live code to open** (line ranges at `34e3676c`)
- `core/discovery/screen.py` 61-160; `price_view.py` 264-364; `guards.py` 63-78; `deep_dive.py` 73-101
- `core/portfolio/advisor.py` 59-175, 180-290, 929-1130; `sizing.py` 141-260; `deployment.py` 187-240; `parking.py` 192-225
- `scripts/missed_risers.py` 382-450 (gates, chained return)

**Next step, in order**
1. Branch `story/PR-026`; status stays in_progress.
2. Start the older-history fetch in the background from a scratch folder (the sheet, "Data"). Look whether the production copy is still in `/tmp`; else run its `fetch.sh` again or write it anew.
3. Tests first, then the script; then the run on the clean weeks, then the live comparison.
4. Documents, map, proof, suite in the clean copy, self-review, `review_required`.
