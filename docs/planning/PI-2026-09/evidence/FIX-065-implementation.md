# FIX-065 — implementation receipt

Lane: **decision path** (which close a paper review grades on; the change also reaches the daily
review and the portfolio's pricing through `daily_review._fetch_session_close`). Profit-path step:
**measure** (the paper lane grades the shelf's forecasts).

## Phase 1 — autopilot 1212-1836-p2 (Opus 5.5, 12 Dec 2026, evening): cause measured, design chosen, 11 Dec recovered

Handed over at the context budget (TOKEN-2) before any code: **no product file is changed**, no test
written. The story stays `in_progress`.

### What production showed (read-only, the owner's standing word, CLAUDE.md section 9)

Probe `analysis_data/fix065/probe1.py` (git-ignored, counts only), against the 12 Dec run:

| Finding | Count |
|---|---:|
| Friday's bhavcopy file `2026-12-11.parquet`, written Fri 11 Dec 19:00 IST, on disk at the review | 1 |
| Gated ideas with a row in that file | 24 of 24 |
| Ideas whose envelope failed (no close) with a row in that file | 4 of 4 |
| "NSE disagrees, using NSE" lines whose NSE close equals Friday's bhavcopy close (and Yahoo's equals Thursday's) | 14 of 14 |
| Gated with source `yfinance` (NSE's answer not JSON), Yahoo's close = Thursday's bhavcopy | 13 |
| Gated with source `agree`, Yahoo's close = Thursday's, Friday's bhavcopy within 1 % of it | 11 |
| Gate skips on earlier Saturdays (21 Nov, 28 Nov, 5 Dec) | 6, 6, 8, **all `agree`** |

Two causes, then, not one:

1. **NSE unreadable** (13): the card's cause. Friday's official close was on disk all the time.
2. **"agree" keeps Yahoo's date** (11, and every earlier Saturday's 6 to 8): Yahoo's last bar was
   Thursday, NSE had already answered with Friday's close, and the two were within the 1 % tolerance.
   `close_verifier._compare` returns Yahoo's close as "agree", `_fetch_session_close` dates it with
   Yahoo's bar (Thursday), and the gate stops the review, although NSE's Friday row was in hand.
   The 14 reviewed ideas are the 14 where NSE's Friday close differed from Yahoo's Thursday close
   by more than 1 % (source "nse", dated Friday).

The 2 "no forecast row" ideas and the 4 failed envelopes are the 6 ideas added on 12 Dec: their
envelope starts at the next session, so none of the 6 was due for 11 Dec.

### Recovery of 11 Dec (production write, paper only, the owner's beta grant of 9 Dec)

Checked first: no route or script re-runs the paper review (`grep run_paper_reviews`: only the
Saturday discovery cycle), no idea had a session after 11 Dec reviewed (`later` 0), no job writes
the shelf on Saturday evening. Ran `run_paper_reviews(date(2026, 12, 11))` once, detached in the
production container (`analysis_data/fix065/recover.py`, counts only; `PYTHONPATH=/app`).

- Before: 44 active, 14 reviewed for 11 Dec, 0 later, 4 without an envelope.
- Run: 18:44 to about 19:21 IST (2,216 s), exit 0. Result: 24 reviewed, 6 "failed", 14 skipped
  (already reviewed). The 6 are the ideas added on 12 Dec (`No forecast row` 6 times): not due for
  11 Dec. 4 envelopes generated (the 4 that failed on Saturday).
- After: 44 active, **38 reviewed for 11 Dec** (all 24 gated ones), 0 later, 0 without an envelope.
  Nothing for the 11 Dec session is left to recover. The scratch folder `/tmp/fix065` was removed.
- Why it worked on the old code: by Saturday evening Yahoo had Friday's bar, so the close was dated
  the session. The defect stands for the next Saturday Yahoo lags.

### Design chosen (for the next phase to build, tests first)

Acceptance 3's choice: **the bhavcopy, not a second pass.** It is NSE's official close, already on
disk by Friday 19:00 IST and synced again at the start of the Saturday run (`run_discovery_cycle`
calls `sync_recent(days_back=7)`), local (no network, no ask counted against FIX-037's budget), and
it held every one of the 28 ideas on 12 Dec. A second pass needs a new schedule and still depends on
Yahoo or NSE answering later. What the bhavcopy cannot cover (its sync failed too) shows in the
job's row and alerts the owner (point 4).

1. `services/data/fetchers/close_verifier.py`: `bhavcopy_session_close(ticker, session)`: the close
   from **that session's own file only** (`EodStore.load_day`; do not construct `EodStore` when the
   folder is missing, its constructor creates it), for `nse_symbol(ticker, session)` (SA-008: another
   instrument's row never stands in), equity series in the order EQ, BE, BZ, SM, ST, the row dated
   the session, volume above 0 (a row with no trade carries an older close), `_sanitize`d. None
   otherwise. Never raises.
2. `core/intelligence/rl/workflows/daily_review.py` `_fetch_session_close`: when the close chosen is
   not dated the session, (a) if NSE answered (source `agree` or `nse`), its cached row through
   `nse_session_close` when that row is the session's (no new ask); (b) else the session's bhavcopy
   close. Label it `nse` (it is NSE's official close, the same figure: 14 of 14 above), so
   `exit_shadow.RAW_CLOSE_SOURCES` and `results.stock_quote_fn` keep their meaning; log at INFO
   which of the two it came from. Otherwise unchanged: a stale close goes to the caller's gate.
3. `core/discovery/paper_lane.py` `run_paper_reviews`: add `active` (count) and `not_due` (status
   `no_forecast_row`, taken out of `failed`); due = reviewed + failed.
4. `services/scheduler/python/scheduler.py` `_discovery_weekly_job`: `expected={"paper_reviewed":
   due}` (the witness then pings `partial:paper_reviewed R/D` to Discord); the note names "paper
   review <date>: R of D due reviewed (A active, N not due)" when any was missed; `partial` and
   `alert_job_partial_output` (or `alert_job_zero_output` at 0) when missed >= 3 and missed x 10 > due.
   `test_job_runs_sa036.test_discovery_counts_what_the_funnel_returns` asserts `produced` exactly:
   keep `produced` as it is.

Effects to list in the receipt: through `_fetch_session_close` the change reaches the weekday daily
review and `pricing.close_on` / `session_close` (the portfolio run), only when the close found is not
dated the session. At 16:30 IST the session's bhavcopy is not yet on disk (19:00), so there the
change is (a) alone: NSE's dated row wins over Yahoo's older bar. Weekday gate skips were 25, 16 and
44 on 1, 2 and 8 Dec; how many were `agree` is not yet read (fold it into the next probe).

Not in this change (recommend a BACKLOG entry): the 4 new ideas' envelopes failed in
`get_verified_close` (most recent close, no date) with Yahoo and NSE both failing; a dated bhavcopy
fallback there reaches every envelope. Trigger: an idea whose envelope fails two Saturdays running.

### Tests to write first (`tests/unit/test_paper_review_close_fix065.py`)

Hand-worked figures: Thursday 1,000.00, Friday 1,004.00 (0.4 %, inside the tolerance), Friday's
bhavcopy 1,004.00. Fixtures as `tests/unit/test_nse_close_reasked_fix037.py` (fake `nse` module,
`yfinance.download` frame) plus `settings.DISCOVERY_BHAVCOPY_DIR` in `tmp_path`.

1. NSE unreadable, Yahoo's last bar Thursday, Friday's file on disk: `SessionClose(1004.0, FRI,
   "nse")`, fresh, NSE asked once.
2. NSE answered Thursday and Friday, Yahoo Thursday, no file: NSE's Friday 1,004.00, fresh, one ask.
3. No file for the session (a holiday NSE kept, a sync not run): stays Thursday's, not fresh.
4. Suspended: Friday's file without the symbol; with it at volume 0; with it only in a debt series:
   stays not fresh.
5. SA-008: `TVSMOTORS` takes `TVSMOTOR`'s row, never a row named `TVSMOTORS` (check the alias holds
   in the registry first).
6. A fresh Yahoo close that agrees: unchanged, and no bhavcopy file is read.
7. End to end, `run_paper_reviews(FRI, now=Sat 13:00 IST)` in `enforce`, a real shelf in `tmp_path`,
   `run_daily_review` real with `test_paper_lane_isolation._patch_common`'s seams except the close:
   reviewed with Friday's file, gated (in `failed`) without it.
8. The job row: 14 of 42 due gives `partial`, `expected` 42, the alert called; all due reviewed gives
   `ok` and no alert; 2 not due are not a shortfall.

Then: `autopilot.sh proof main..HEAD`, the architecture map (`tools/architecture_map/model/generate.py`),
the guards, the full suite through `scripts/ci/guarded_suite.py`, self-review, `review_required`.

## Phase 2 — autopilot 1212-1921-p3 (Opus 5.5, 12 Dec 2026, evening): built, tests first

Handed over at the context budget (TOKEN-2) right after the commit. **Code and tests are committed
on `story/FIX-065`, `dd3fd7a2`** (base `main` at `e456a1ad`); nothing is uncommitted. Not yet run:
`autopilot.sh proof main..story/FIX-065`, the full suite through `scripts/ci/guarded_suite.py`, and
the fresh-session review. The story stays `in_progress`.

### What was built (the design above, points 1 to 4)

1. `close_verifier.bhavcopy_session_close(ticker, session)`: that session's file only; the folder is
   not created when missing; `nse_symbol` (SA-008); series EQ, BE, BZ, SM, ST in order (the
   bhavcopy module's `_SERIES_PREFERENCE`); the row dated the session; volume above 0; `_sanitize`d.
   Never raises (a WARNING when the file cannot be read).
2. `daily_review._fetch_session_close`: when the close is not dated the session, **or there is no
   close at all** (a small widening of the design: the same rule, and the bhavcopy is NSE's official
   close), `_official_session_close` takes NSE's cached row of the session when NSE answered
   (`agree`/`nse`, no new ask), else the session's bhavcopy, labelled `nse`, with an INFO line naming
   which. Otherwise unchanged: no close gives `(None, None, source)`; an older close goes to the gate.
3. `paper_lane.run_paper_reviews`: `active` (count) and `not_due` (status `no_forecast_row`, out of
   `failed`).
4. `scheduler._discovery_weekly_job`: `expected={"paper_reviewed": due}` (due = reviewed + failed);
   the note "paper review <date>: R of D due reviewed (A active, N not due)" when any was missed;
   `partial` and an alert (`alert_job_partial_output`, or `alert_job_zero_output` at 0, job
   `discovery_paper_reviews`) when missed >= 3 and missed x 10 > due. `produced` is unchanged.

### Effects beyond the paper review (to check in the review)

Through `_fetch_session_close`, only when the close found is not dated the session: the weekday
daily review (16:30 the session's file is not on disk yet, so there only NSE's dated row applies);
`pricing.close_on` and `pricing.session_close` (the portfolio run); and
`generate_forecast._review_session_close` (FIX-027: a re-forecast of an earlier session now anchors
on its official close where it used to be skipped). `get_verified_close` is not changed (B-274).

### Tests

`tests/unit/test_paper_review_close_fix065.py`, 24 tests, the receipt's list of 8: before the fix 14
failed (Thursday's 1,000.00 kept; no `not_due`; no shortfall in the row) and 10 passed (the
stays-gated and fresh-close guards); after it, 24 pass. 35 related test files (every one naming the
session close, the close verifier, the paper lane or `discovery_weekly`): **1,061 passed**. Guards:
`check_lock`, `check_broad_except`, `check_kt_docs`, the map's `check.py` (map regenerated),
`check_watches`, `check_deletions`, `check_handoff_size`: all exit 0.

### Documents

RL_DESIGN step 2; M2 section 1.1 (the session-only fallback, trap 1); M1's alert row; M6's job
record. BACKLOG: B-112 done for the session reads; **B-274** (new): a new idea's envelope fails when
Yahoo and NSE both fail (`get_verified_close` has no dated fallback).

### Decisions taken

- The no-close case also tries the official close (above): one rule, and it can only replace a
  missing close with NSE's own close of the session.
- Shortfall alert under its own job name, `discovery_paper_reviews`, so its daily dedupe key does
  not collide with the deep-dive zero-output alert.
