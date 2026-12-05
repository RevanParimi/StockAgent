# FIX-044 — implementation receipt

**Status: `review_required`.** Built across two sessions on the code-server, both Opus 5.5 at
xhigh on 5 Dec: autopilot **`1205-1916-p4`** (from 19:16 IST) wrote the change, its tests and the
living docs and regenerated the map, then handed over at the context budget (TOKEN-2); autopilot
**`1205-1939-p5`** (from 19:39 IST) self-reviewed the whole story diff, re-ran the old-code
check, rebuilt the map pages, ran the guards and the full suite itself, and committed.

No Opus check is owed (built on Opus). **Lane: decision path**: the market regime sets
idle-cash deployment's target (80%, 50% or 0% invested), holds ADD and feeds the crisis exit.
Profit-path step: invest and sell.

## The change (`story/FIX-044` = `100f444` on `1bc2ace`, one commit)

| File | What |
|---|---|
| `core/intelligence/regime/state.py` | `why_not_moved(day)` and `_why_held`: a day after today (IST, `_today_ist`, a seam) or older than the stored last update moves nothing; `update_sticky_regime` and `record_unavailable_day` then write nothing and return the stored state (with none stored, `update_sticky_regime` answers the detected label, not written). A stored last update after today holds nothing back: the next real day moves the state and replaces it. A date that does not parse holds nothing back. Module docstring |
| `core/intelligence/rl/workflows/daily_review.py` | Step 0: a held day takes the day's own raw reading for its label and multipliers, as the paper lane does, reads no prior label (so no `regime_flip`), and logs why; `regime_kept_why` also on a held day; `regime_flip` also needs the state to have entered MACRO_CRISIS on the reviewed day (`since == date`) |
| `tests/unit/intelligence/regime/test_older_day_fix044.py` | new, 14 tests (below) |
| `tests/unit/test_analysis_time_fix024.py` | `_next_day_signals` pins the state's clock to the next day it marks (it marked a day after today; FIX-029's RV3 test uses the same helper) |
| Docs | `docs/modules/M4-learning.md` 1.1 (tree, the rule; failure table row), `docs/RL_DESIGN.md` 27.1 (the rule, an older day's label, the `regime_flip` row), `docs/TECHNICAL_DESIGN.md` (the one write: a day neither older than the last update nor after today), `CODEBASE.md` (state.py row), `docs/TEAM_TESTING_GUIDE.md` case 04-J |
| Map | `docs/architecture-map/model.json`, `TREES.md` regenerated; `atlas.html` and `index.html` rebuilt; `check.py`: match |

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

## Tests and checks (on `100f444`)

- **Story tests:** 14. On the old code (`1bc2ace`, a detached worktree, re-run by `1205-1939-p5`)
  **11 of 14 fail**; the three that pass are the "as before" checks (the same day idempotent,
  the sticky layer off, the newer-day `regime_flip` control). They cover the card's three
  reproduced cases byte-for-byte (the state file and its dropped-record archive), an
  unavailable older day with a crisis floor, older days between real sessions, a fresh state,
  future days, a stored future last update, and two runs through `run_daily_review` (an older
  day leaves the state as it is; a crisis read on an older day fires no `regime_flip` and
  records its own reading).
- **Near the change:** the regime folder and FIX-024's file, **55 passed** (`1205-1939-p5`,
  final tree). Earlier, `1205-1916-p4`: 67 files naming the regime state or the daily review,
  2,113 passed, the 5 failures fixed (map regenerated; FIX-024/FIX-029's next-day helper).
- **Guards:** broad-except OK (129 grandfathered), deletions OK (44 listed), watches OK (65
  open), the handoff size OK, docs check no errors; the map matches the code.
- **Full suite** (`scripts/ci/guarded_suite.py`, final tree): **PASS**, ended 20:07 IST (main 9,372 passed, 5 skipped,
  1 xfailed, 456 s, peak anon 1,568 MB; browser 62 passed, 1,101 s, peak anon 2,104 MB;
  nothing left running; anon back to 1,130 MB from 1,153).

## Self-review of the whole diff [code inspection; not the fresh review]

- **Who reads an older day's label.** The advisor takes a stock's last feedback entry only
  when it is for the advisor's own day; otherwise the market record for that day
  (`core/portfolio/advisor.py:515-545`) **[C]**. An older day's raw label therefore reaches
  neither ADD nor the crisis exit while the advisor runs for the newest day. It does count, by
  its raw label, in the per-regime learning statistics and the scorecard's regime split.
- **O1, a catch-up after a gap:** the self-heal walks stock by stock. The first stock reads the
  missing days in order and moves the state through them, so its entries carry the sticky
  label; every later stock reads the same days as older (all but the last, which is
  idempotent) and records the raw reading **[C]**. In a severe spell two stocks' entries for
  one day can then differ (RISK_OFF against NORMAL). Before FIX-044 those later stocks moved the
  market state instead. Left as decided in step 3; for the reviewer.
- **The check and the update read the file twice:** a review racing another between them
  records the stored (newer) label; `update_sticky_regime` checks again and writes nothing for
  an older day, and `regime_flip` needs `since ==` the reviewed day.
- **The clock:** `_today_ist` is `now_ist()` (`datetime.now(IST)`). If it raised, the writers'
  existing catch-all would pass the raw label through unwritten, as for any other error; it
  cannot fail in practice.
- **A last update stored after today** (pre-FIX-044 only): until the next real day replaces it,
  an older day is not held (the old behaviour, once). None is known in production (not probed).
- **Fixed in this session:** `TECHNICAL_DESIGN.md` names both held cases (older, after today).

## Review input

- Baseline `1bc2ace`, revision `100f444` (`story/FIX-044`, local only, one commit).
- `git diff 1bc2ace 100f444 | sha256sum` = `6fc29a97d1ac87f2c02335d377498dcf1a98448f55a0e9b3f7e78da501c25ed1` (13 files, +472 −22).
- Manifest [FIX-044-manifest.json](FIX-044-manifest.json): review-input SHA-256 `5ed13cdec5afdd9774ffc12027d8d2523a69f61f022901bad8f80febe40c900b`;
  `kt_manifest.py verify … --rev 100f444`: mismatches [].

## Production watch (proposed, added with acceptance)

`FIX-044-W1`, read-only, after the deploy: at the next month's first start (1 Jan 2027), the
logs show "older than the market regime's last update" for the re-reviewed days, and the
state's last update stays the newest session. **Pass:** no regime state written for a day
older than the stored last update; the label `label_recorded_for` gives the newest session is
the one its own review recorded.
