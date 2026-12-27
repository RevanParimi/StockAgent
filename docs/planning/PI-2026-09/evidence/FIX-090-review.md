# FIX-090: fresh-session review (notes; **no verdict yet**)

Lane: decision path. Autopilot `1227-1332-p13` (Opus 5.6 at xhigh, 27 Dec 2026, not a builder) read the change and its callers and stopped at its
context budget. **Nothing was run.** The next reviewer reads the whole diff and runs the checks itself; what follows is only leads.

## Input

`git diff fe9d75c9..853d4d63`, 14 files (sha256 `d34ae53c3b0002e4`, first 16; `core src tests` alone `c80711a2b3d07474`). Five product files: `results.py`, `autopilot.py`, `loss_limit.py`,
`corp_actions.py`, `schemas/portfolio.py`. No commit was added to the story by this session.

## Read, and what it showed (by reading only)

- **Times:** the ledger row's `ts` (Add holding, CSV import) and `applied_at` (daily sync, hand sale) are all taken inside the user's lock, in microseconds. A purchase merged with a bonus already in has the later time, so it is not multiplied again.
- **Same rule as the sync:** `x.ex_date > bought` is `Holding.multiply`'s rule for a lot (FIX-077).
- **The run's order:** sync, trades, closes of late arrivals, then the value point from a fresh load under the lock. `for_run` also reads a fresh book and ledger under the lock.
- **Readers of `capital_flows`** (`/performance`, the period view, the record page, the scorecard, the loss limit) all pass the stored points whole, so `arrived` reaches them. Retention keeps every point where `capital_in` changed.
- **`day_change_pct`** has one reader, the Portfolio screen, and it shows no badge for null. Value points are built in two places, and both say `arrived`.
- **A stock renamed between its add and its first valuation:** the names differ, no close is found, so no figure is shown. Not a wrong one.
- **B-376 (1) is as described:** a stock added while the run is under way is valued before the sync has read its bonus.

No fault was found in the code so far.

## Leads not settled

| Kind | Lead |
|---|---|
| Test | No case has a bonus applied **before** `applied_at` existed (`""`), then a purchase merged in. It is the state of every bonus already applied when this deploys. The code reads right (not multiplied again); a fault that treats `""` as "after" would probably pass the story's file |
| Test | No ratio that leaves a fraction (1:3 on 100 is 133.33). A fault that rounds `arrived` to whole shares would probably pass |
| Test | `total - came > 0` against `>= 0`: a book that is worth exactly what arrived would read -100% |
| Low | `record_value_point` read one line of the history; it now reads all of it and the whole ledger. Anything that raises there costs the day's valuation (the pipeline catches it and counts `value_point`). The only input found that would: a history line that is JSON but not an object |
| Check | With real charges an added holding shows its purchase charges as a small fall that day (SA-048 puts them in `capital_in`). The story's tests set no charges: work one by hand |

## Still to do

1. Hold the planting (`echo x > /home/coder/project/paper/experiment/planting.pause`, taken out at the end) and wait for the lock.
2. The reviewer's own cases, in `analysis_data/fix090/rev/` (not made yet; FIX-087's `rev/` is a pattern): one old purchase with a bonus through the real `run_post_review_pipeline` to `/portfolio/performance`, `/portfolio/record` and
   the scorecard; the hand sale of an arrival the same day; a CSV with two purchases of one stock, before and after its bonus; the leads above; the copied production books replayed (only a deposit's day may differ from the old figure).
3. The planted faults above, beside the builder's 19 (`analysis_data/fix090/mut.py`). Any the story's file misses gets a case.
4. The project's checks once: `bash analysis_data/checks/check_story.sh 090 fe9d75c9 tests/unit/test_money_in_is_not_a_gain_fix090.py` in the background, own session in `msg_c.txt`.
5. The verdict here, then the records.
