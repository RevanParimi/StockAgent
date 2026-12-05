# FIX-044 — implementation receipt

**Status: `in_progress`, handed over at the context budget (TOKEN-2).**

- **Autopilot `1205-1916-p4`** (Opus 5.5 at xhigh, 5 Dec from 19:16 IST) built the change,
  its tests and the living docs, regenerated the map, and handed over before the guards, the
  full suite and the commit. The code is **uncommitted on `story/FIX-044`** (the branch points
  at the records commit that carries this receipt).

No Opus check is owed (built on Opus). **Lane: decision path**: the market regime sets
idle-cash deployment's target (80%, 50% or 0% invested), holds ADD and feeds the crisis exit.
Profit-path step: invest and sell.

## The change (uncommitted, on `story/FIX-044`)

| File | What |
|---|---|
| `core/intelligence/regime/state.py` | `why_not_moved(day)` and `_why_held`: a day after today (IST, `_today_ist`, a seam) or older than the stored last update moves nothing; `update_sticky_regime` and `record_unavailable_day` then write nothing and return the stored state (with none stored, `update_sticky_regime` answers the detected label, not written). A stored last update after today holds nothing back: the next real day moves the state and replaces it. A date that does not parse holds nothing back. Module docstring |
| `core/intelligence/rl/workflows/daily_review.py` | Step 0: a held day takes the day's own raw reading for its label and multipliers, as the paper lane does, reads no prior label (so no `regime_flip`), and logs why; `regime_kept_why` also on a held day; `regime_flip` also needs the state to have entered MACRO_CRISIS on the reviewed day (`since == date`) |
| `tests/unit/intelligence/regime/test_older_day_fix044.py` | new, 14 tests (below) |
| `tests/unit/test_analysis_time_fix024.py` | `_next_day_signals` pins the state's clock to the next day it marks (it marked a day after today; FIX-029's RV3 test uses the same helper) |
| Docs | `docs/modules/M4-learning.md` 1.1 (tree, the rule; failure table row), `docs/RL_DESIGN.md` 27.1 (the rule, an older day's label, the `regime_flip` row), `docs/TECHNICAL_DESIGN.md` (the one write), `CODEBASE.md` (state.py row), `docs/TEAM_TESTING_GUIDE.md` case 04-J |
| Map | `docs/architecture-map/model.json`, `TREES.md` regenerated; `check.py`: match |

## Decisions (steps 2 to 4)

- **Step 3, an older day's own label:** the day's raw reading, for the feedback entry and the
  multipliers, as the paper lane does. The stored state holds a newer day's label and cannot
  say what the sticky label was on the older day; the raw reading does not depend on the order
  the days are read in. Deployment and the advisor never read it as the market's label
  (`label_recorded_for` has none for that day). Rejected: the stored label when the day lies
  inside the current spell (wrong for a day the walk never read, such as a severer reading).
- **Step 2:** a day after today is never stored; one already stored is cleared by the next real
  day's review on its own (no operator step).
- **Step 4:** a held day reads no prior label, so it fires no `regime_flip`; the added
  `since == date` condition also covers two reviews racing between the check and the update.

## Tests so far (on the uncommitted tree)

- **Story tests:** 14. On the old code (`485c81a`, a detached worktree) **11 of 14 fail**; the
  three that pass are the "as before" checks (the same day idempotent, the sticky layer off,
  the newer-day `regime_flip` control). They cover the card's three reproduced cases
  byte-for-byte (the state file and its dropped-record archive), an unavailable older day with
  a crisis floor, older days between real sessions, a fresh state, future days, a stored future
  last update, and two runs through `run_daily_review` (an older day leaves the state as it
  is; a crisis read on an older day fires no `regime_flip` and records its own reading).
- **Near the change** (67 test files naming the regime state or the daily review): 2,113
  passed, 1 xfailed, 5 failed before the last fixes: the map guard (map not yet regenerated,
  now regenerated) and FIX-024/FIX-029's next-day tests (fixed as above; those two files 49
  passed). Regime folder: 33 passed. The map folder's tests were run under a 600 s cap that
  cut them (its browser tests run longer): no result; nothing was left running.

## Next step (the next session, which self-reviews the whole story diff)

1. Read the whole uncommitted diff (`git diff` plus the new test file) and self-review it.
   Leads: the check and the update are two reads (a review racing another records the stored
   label; `regime_flip` is guarded); `why_not_moved` is called once per review (two small file
   reads).
2. Run the map and Atlas tests (rebuild the Atlas if its test asks after the
   TECHNICAL_DESIGN edit), the guards (`check_broad_except`, `check_deletions`, `check_watches`,
   `check_handoff_size`, `scripts/docs/check_kt_docs.py`), then the full suite through
   `scripts/ci/guarded_suite.py` in the background.
3. Commit on `story/FIX-044`, write the manifest and digest, finish this receipt, set
   `review_required`, records commit on `main`. Propose watch `FIX-044-W1` (read-only, after the
   deploy: the next month's first start logs "older than the market regime's last update" for
   the re-reviewed days, and the state's last update stays the newest day).
