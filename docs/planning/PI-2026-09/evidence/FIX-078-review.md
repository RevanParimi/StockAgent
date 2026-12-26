# FIX-078: fresh-session review, notes of a review cut off before its verdict

**No verdict.** Autopilot `1227-0016-p23` (Opus 5.6 at xhigh, 27 Dec 2026, 00:16 to 00:20 IST), a fresh session that built none of it, read the
code and reached its context budget. **Nothing was run:** the runner's push test held the box. The next reviewer, also a session that did not
build it, reads the whole diff again, runs the checks and gives the verdict; what follows is only leads.

## Input

- `story/FIX-078` at `72c783b7`, then `main` merged in here without a conflict: **`0adb5c06`**, local, not pushed. Outside the planning records the
  merge changes only `config/milestones.yaml`.
- `git diff main...story/FIX-078 | sha256sum` = `f6b491d1…`, the same before and after the merge: 23 files, +1,025 −43.
- **Owed on `0adb5c06`:** `generate.py` (FIX-077's merge moved only its "code inspected" stamp), the story's tests, proof, the eight guards, the full
  suite, the reviewer's own examples and planted faults.

## Read

In full: `forecast_basis.py`, the story's tests, `build_signals` and `decide`, the monthly forecast's and the re-forecast's drawing of a path, the
action record, the stored list. In part: `run_daily_review` up to its news step, the corporate-action sync, the pipeline's hand-over. As a diff: the
documents and the curated map. Not read: the generated pages, `model.json`.

**No fault found by reading.** What the reading supports:

- The daily review's converted row is a copy and is never saved: the later revision loads the stored envelope again.
- `_drew` keeps a row by the same rule as `regenerate_envelope` (open at the time of the run), also when a pre-open run and an evening run overlap.
- Every reader of a stored path's prices found by search is converted, or is one of B-367's three. The monitor's chart reads the review's own
  entries, so it follows.
- With NSE unread for a holding, FIX-075 holds every verdict before the path is asked.

## Leads, none confirmed

1. The tests draw a path again with a helper that imitates `regenerate_envelope`. Run the real one (analysis stubbed): an evening review of the
   session before, the 08:45 check, one after the close of its own day, one several sessions late; then `rows_on` on what it stored.
2. Run the whole evening pipeline: a bonus inside the forecast, a crisis label, the sale and its share count.
3. `listed_actions` guards only the request to NSE. Can `nse_symbol`, `load_listing` or `_always_listed` raise, and so fail a stock's review?
4. If the 19:00 list was not stored, each stock is asked for by itself (the receipt says up to about 185). Does that fit the review's time budget,
   and what does a silent NSE cost: no grade that day for any stock?
5. A bonus whose ex-date NSE moved after the holding applied it has two dates, and `_changes` would count it twice. The sync's own key is also the
   ex-date and the kind, so this may be `main`'s limit already.
