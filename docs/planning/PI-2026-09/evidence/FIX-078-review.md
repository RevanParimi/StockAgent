# FIX-078: fresh-session review

**Verdict: accepted at `0adb5c06`, on one condition: the full suite passes on that commit** (started in its clean copy at the end of this phase; 01:05 IST).
Until then the story stays `in_progress` and `main` does not hold it. One low finding, added to B-366. Reviewed by autopilot `1227-0021-p24` (Opus 5.6
at xhigh, 27 Dec 2026, from 00:21 IST), a **fresh session** that built none of it. An earlier fresh review (`1227-0016-p23`) was cut off before its
verdict; its five leads are answered below, and the diff was read again from the start. Lane: decision path (what is sold and topped up).

**To close it:** `autopilot.sh suite result 0adb5c06`. On exit 0: merge `story/FIX-078` into `main`, take the watch below into STATE and `milestones.yaml`, set the
story done. On anything else: read why; a change to the story is a new commit, a new suite and a look at that change by a session that did not make it.

## Input verified

- `story/FIX-078` at `0adb5c06`: the builder's `72c783b7` with `main` merged in (FIX-075, 076, 077 accepted; records).
  `git diff main...story/FIX-078 | sha256sum` = `f6b491d1…`, as in the receipt: 23 files, +1,025 −43.
- The map generator changes only its "code inspected" stamp there; it was put back, so the pages were not built again.

## Contract checked

A stored forecast is compared with a close only in that close's own shares; where no ratio does it, nothing is bought, sold, graded or learned on it, and
the record says why. Read in full: the code diff, `forecast_basis.py`, the daily review from its start to its end of step 7, `regenerate_envelope`, the month's
forecast from its close to its save, the pre-open check's call, `build_signals`, `envelope_at_close`, the corporate-action sync, the pipeline from the sync to the
decision, the stored list, the story's tests. Read as a diff: the documents and the curated map. Not read: the generated pages, `model.json`.

- **The rows a run drew:** `_drew` and `regenerate_envelope` use the same test (open at the time of the run).
- **The close a run was drawn from:** `_runs` follows `_review_session_close` for every way a run is started, a Sunday's hand run included.
- **Nothing stored changes:** the converted rows are copies; the later revision loads the forecast again and touches only confidences.
- **Every reader of a forecast's prices** found by search is converted or one of B-367's three, none of which decides a trade.

## The earlier review's leads

| # | Lead | Answer |
|---|---|---|
| 1 | The tests imitate the re-forecast | The real `regenerate_envelope` drew the paths of 120 random histories, one or two runs each: an evening review, the 08:45 check, after the close of its own day, three sessions late, a Sunday. What each run drew was read from the changed file. 17,802 rows agree with a count of shares kept apart; 883 were left out, each with a change next to its run; none was guessed. |
| 2 | The whole evening | Run with the real sync, signals and sale, under both exit rules: 100 shares at ₹1,000, a 1:1 bonus, a close of ₹500, a path to ₹980, a crisis: EXIT, 200 shares sold at ₹500. A path to ₹1,040 (₹520): kept. No bonus: as before. |
| 3 | Can the reader fail a review? | No: five broken listings and six odd names give an answer or cost one request. `nse_symbol` has already been asked by the identity check. |
| 4 | The 19:00 list missing | Each stock is then asked for by itself. If NSE is silent too, that day is graded for no stock, and the next day is graded as usual (tested). Accepted: a day not graded costs less than a day graded wrong. |
| 5 | An ex-date NSE moves after it was applied | Counted twice, and the sync applies it twice too. An action is applied only from its ex-date on, so NSE would have to move a date already past. Not a finding. |

## More examples (`analysis_data/fix078/rev/test_rr_fix078.py`, git-ignored; 20 pass)

- A rights issue: HOLD with `FORECAST_BASIS`; at ₹700 the stop still sells. An advice row from before the new field still loads.
- A session early next month, graded from last month's forecast: ₹1,000 reads ₹500, the stored rows keep ₹1,000.
- A row whose ex-date cannot be read is skipped, so its bonus would be missed. None of the 4,301 rows of NSE's list as pulled on 25 Dec has one.

## Findings

| # | Severity | Where | What |
|---|---|---|---|
| 1 | low: added to [B-366](../BACKLOG.md) | `corp_actions.action_record`, read by `rows_on` | A REIT's or InvIT's quarterly payout ("Distribution - Rs 5.25 Per Unit …") counts as a change with no ratio, so its review and its path stop until the next forecast, four times a year. |

**Why not held:** no stock with a stored forecast is one (checked against the forecasts and the list of 25 Dec), the screens buy only companies, and it stops a trade; it makes none.

## Tests run here

- The story's file with FIX-075's, FIX-027's, FIX-031's, the re-forecast's and the shock path's: 257 pass.
- **37 faults planted** one at a time over the whole story (the reader, the advisor, the review): the story's file catches all 37. Four of them were also
  planted against the reviewer's own cases, which fail on each.
- `autopilot.sh proof main..story/FIX-078`: "proven FIX-078: fails without the fix (1 error), passes with it (56 passed)", 0 not proven.
- The eight guards pass on `0adb5c06`.
- **Not run:** `ui:screens` (one new sentence, no layout). **Not repeated:** the builder's production replay of 25 Dec, which I read.

## Production verification

Watch `FIX-078-W1`, to be added with the merge. Read-only, counts only, after the deploy that carries it: the decision gate's rows at stage `price_basis`, the
advice rows with `FORECAST_BASIS`, and the feedback entries of stocks with a bonus or split since their forecast. Pass: every such entry's predicted close is
the stored one divided by the ratio; each gated day names a change in NSE's list or an NSE that did not answer; under 5% of review-days are gated for an unread list.
First look Fri 15 Jan 2027, deadline Wed 31 Mar 2027; no bonus or split by then: close on the tests.
