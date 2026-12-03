# FIX-037 — implementation receipt: a failed NSE close is asked again, not kept for the day

**Story:** [FIX-037](../stories/FIX-037.md), P1, found by ATLAS-1's Opus check (B-102).
Profit-path step: **sell** (and invest: the ADD booking).

**Lane: decision path** (the card's: the close a sale or an ADD is judged on and booked at).
**Status after this phase: `review_required`.** The next fresh conversation performs the hard
review from `REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1203-1150-p2`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026
  from about 11:50 IST). Baseline **`722a8cf`** (`main`). **Revision for review: `495c522`** on
  `story/FIX-037` (local only, one commit). Only a fresh review's acceptance merges it.
- **Production:** not read, nothing written, pushed, deployed, run or sent. No paid call.
- Box check "nothing new" at the start; the daily health line for 2 Dec was already written.
  `origin/main` is `125b673`, CI green (run 47000559473, recorded in HANDOFF by MOD-12's deploy).

## Step 1: the fault, reproduced [local reproduction]

`test_nse_fails_the_reviews_ask_then_answers_the_portfolio_run` runs the card's example through
the **real** review fetch and the **real** portfolio run (`run_post_review_pipeline`, the
advisor, the autopilot; only Yahoo's download and the `nse` package are faked): MARUTI, 5 shares
at ₹13,084 (₹65,420); Yahoo answers ₹131, NSE ₹13,000; NSE's first call (the review's) raises.

- **On the baseline `722a8cf`:** the review gets ₹131 (`yfinance`), and the portfolio run gets
  the same from the day-cache: advice `(131.0, EXIT)` with `stop_breach`, SELL 5 at ₹131 =
  ₹655 back (a ₹64,765 loss that never happened), as the card says.
- **No other check on the sale path stops it**, in either gate mode (the test runs `record` and
  `enforce`): the data gate checks the close's date (fresh: the bar is the session) and the
  instrument's identity (resolved); nothing compares a close with the price paid or with the
  day before, and EXIT and TRIM are never held by the gate (`advisor.decide`). Code reading of
  `autopilot._execute_sells` agrees: it refuses only a missing or non-positive price.

## Step 2: what was built

| Where | Change |
|---|---|
| `close_verifier._fetch_nse_session` | The day-cache keeps **only an answer with a close**. A failed ask (an error, no row, no valid price) leaves a **count of asks** under the same key; the next caller asks again until **2 asks** for that ticker and date that day, then gets `(None, None)` without a call, as before. The count is taken **under a lock before the ask** (the bound holds when threads ask at once); the NSE call itself is outside the lock |
| same | Each failed ask is logged at **WARNING** (B-116's trigger: app_logs keeps WARNING and above; at most 2 lines a day for each ticker and date) |
| `AdviceRecord.close_source` (new), `pipeline.py` | Every advice row records where its close came from: `agree`, `nse`, or `yfinance` (NSE gave none; nothing checked it). Set after the narration, so no prompt, hash or decision changes |
| `pricing.py` docstring | The review and the portfolio can now differ on one day: only when NSE failed the review's ask and answered the portfolio's |

**The bound and its worst case.** 2 asks a day for each ticker and date, in each process (the
app runs 2 workers, each with its own cache). An ask is one or two NSE requests (cookies, then
the history) with the client's 15 s timeout. Against today's 1 ask, an outage adds at most one
ask for each ticker and date a process prices: **15 to 30 s each if NSE hangs, about a second if
it refuses at once.** The 16:30 job reviews the previous session, and the portfolio run prices
that same session: each holding is asked by the review and then by the run (28 today), and a
shelf idea may be asked twice by the run itself (its candidate price, then a SWITCH's buy leg;
45 today). So up to about 73 extra asks: **up to about 37 minutes in an all-day hang, about a
minute when NSE refuses**. A successful answer is still asked once a day.

Not changed: `_compare` (so B-112 is not decided here: its trigger is an edit of `_compare`); an
answer with an earlier session's row is still kept for the day (new **B-202**, below); an NSE
client that fails to start still leaves its empty temporary folder (now at most two a day for
each ticker and date; gone at a restart; a removal was tried and dropped because the deletions
guard, rightly, asks for an allowlist entry for any new delete).

## Step 3: should a sale or an ADD priced from Yahoo alone be marked? **Yes, and it is.**

Every advice row now says `close_source`; `yfinance` means NSE gave no close and nothing checked
Yahoo's. A SELL or ADD links to its advice row by `advice_ref`. **Refusing such a trade is not
done**: it is a rule change and waits for the owner. Recommended answer: **keep trading,
marked**. On a day NSE is down for everyone (the common case) a refusal would freeze every stop
and every sale; Yahoo is right on most such days. Silence keeps it as today.

## Acceptance and where each is met

| Card acceptance | Where |
|---|---|
| NSE raises once, then answers; Yahoo 131, NSE 13,000: the pipeline's later price is 13,000 | `test_nse_fails_the_reviews_ask_then_answers_the_portfolio_run[record, enforce]`: advice `(13000.0, "nse", HOLD)`, −0.64%, no SELL, MARUTI still 5 shares, 2 asks |
| A long outage makes no more than the bounded number of calls per ticker and date | `test_a_long_outage_asks_at_most_twice_for_each_ticker_and_date` (6 asks → 2 calls; another session and "the latest" each their own 2); `test_the_bound_holds_when_threads_ask_at_once` (8 threads, 2 calls) |
| A success is still fetched once a day (the existing day-cache test stays) | `test_close_verifier.py::test_nse_in_process_day_cache` unchanged and passing; `test_a_success_is_still_asked_once_a_day` (dated key); `test_the_reviews_nse_close_and_its_date_cost_one_ask` |
| With NSE down all day, prices, grades and trades are what they are today | `test_with_nse_down_all_day_the_sale_is_what_it_is_today[record, enforce]`: Yahoo's 131, EXIT, SELL 5 at ₹131 = ₹655, as on the baseline; the review's close is the same `SessionClose(131.0, D, "yfinance")` |
| Fresh-session review | pending: the next phase |

Also: `test_an_answer_after_a_failure_is_kept_for_the_rest_of_the_day`,
`test_the_next_day_asks_again`, `test_the_forecasts_retry_of_the_base_close_reaches_nse_again`
(generate_forecast's 15 s retry, the card's last bullet), `test_a_failed_ask_is_logged_where_it_is_kept`.

## Tests [local reproduction]

- **New:** `tests/unit/test_nse_close_reasked_fix037.py`, **12 tests** (10 functions, 2 of them
  in both gate modes); expected figures worked by hand from the card's numbers. **10 fail on the baseline `722a8cf`**
  (run in a detached worktree of it); the 2 that pass guard what must not change (a success asked
  once a day; NSE's close and its date from one ask).
- **Existing tests near the change** (`test_close_verifier`, `test_one_bar_close_fix001`,
  `test_session_close_sa003`, `test_exit_fix016`, `test_instrument_identity_sa008`,
  `test_misfiled_analysis_fix033`, `test_portfolio_pipeline`, `test_decision_gate_portfolio_sa003`
  and the new file): 296 passed. The map's guard and generators: 200 passed; the Atlas's logic
  tests (node): 65 passed.
- **Guards:** broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (54 open),
  docs check no errors, architecture map regenerated (`model.json`, `TREES.md`).
- **Full suite** (`scripts/ci/guarded_suite.py`) on `495c522`: **PASS**. Main step 9,167 passed,
  5 skipped, 1 xfailed (423 s, peak anon 1,351 MB); browser step 62 passed (907 s, peak anon
  1,914 MB, the map's galaxy suite); no process left behind. Start anon 886 MB, 866 MB between
  the steps.

## Documents

`docs/TECHNICAL_DESIGN.md` (a paragraph after the stale-close limit: NSE's answer is kept for
the day, a failure is not; the example; `close_source`), `docs/RL_DESIGN.md` (step 2 of the
review), `docs/modules/M2-data.md` (what is kept in memory; the DEBUG row; the open-questions
line), BACKLOG B-116 (the close's part done; trigger narrowed to the other reads). The PDF is not
rebuilt (AGENTS.md).

## Self-review [code inspection; not the fresh review]

- **The bar date after an NSE close:** `_fetch_session_close` asks `nse_session_close` only when
  the source is `nse`, that is when NSE answered, so the answer is cached and the date costs no
  second ask (tested). After a failure the source is `yfinance` and the date is Yahoo's.
- **A failure never overwrites a success:** the failure path writes nothing; the success path
  writes under the lock. Two callers in flight for one key: each may ask (both counted), the
  first close wins and stays.
- **The day key** is the machine's date (`date.today()`, UTC on the box and in production): a
  new day starts at 05:30 IST and clears the counts, as it cleared the cached failures before.
  Old days' dicts are never pruned (as before; a few hundred small entries a day, gone at a
  restart).
- **The retries that now reach NSE:** the portfolio run's own ask, `pricing.session_close`'s
  AUD-091 retry (only when both sources failed) and `generate_forecast`'s 15 s retry, each within
  the same bound. The portfolio screen (`GET /portfolio`) asks for today's session on each
  view, the 16:30 run for the previous one: other keys, so the screen never spends the run's
  asks; its own are capped the same way.
- **No decision rule changes:** the advisor, the gate and the autopilot are untouched; the only
  difference is which close they get after a transient NSE failure.

## Found, not done here

- **B-202 (new, low):** an NSE answer given before the day's close is kept until the cache's
  day changes. The 16:30 run is not reached (it prices the previous session, a key the day's
  earlier asks never use), but the portfolio screen keeps showing the previous close after the
  close, and a "latest" ask after the close (a forecast's base close) reads the morning's answer,
  which takes away NSE's correction of Yahoo's missing bar (B-113). Details and trigger in
  BACKLOG.

## Limits and what the reviewer should look at

- The bound is per process and per day; an outage at 16:30 costs at most one extra ask for each
  ticker and date (the worst case above). No process-wide breaker was added.
- How often NSE fails in production is unknown: failures were logged at DEBUG (B-116). The watch
  below counts them from the first day.
- The tests fake the `nse` package at its interface (`NSE(download_folder)`,
  `fetch_equity_historical_data`, `exit`), as `test_close_verifier.py` does, so `close_nse` and
  the real temp folder handling run.

## Review input

- Baseline `722a8cf`, revision `495c522` (`story/FIX-037`, local only, one commit).
- `git diff 722a8cf 495c522 | sha256sum` =
  `03023e87ffda14daafa970b3c2d733f30f85eb7da15c9280be46c502ba849823` (11 files, +336 −29).
- Manifest [FIX-037-manifest.json](FIX-037-manifest.json) (11 files, git blob and SHA-256 per
  file): review-input SHA-256
  `288be7219a61971631f6f095b8ae669f498735e6f3d6b8ed766039cad10d1f41`;
  `kt_manifest.py verify … --rev 495c522`: mismatches [].

## Production watch (proposed, added with acceptance)

`FIX-037-W1`, read-only, from the first weekday 16:30 IST run after the deploy, for 10
sessions: counts only. From the advice rows, `close_source` by value (pass: every new row has
one). From `app_logs`, the `[close_verifier] … NSE gave no close` lines by day, by ticker and
date, and by ask (pass: never more than 2 for one ticker and date in a day from one process).
For a ticker whose ask 1 failed, the advice row's source (`nse` or `agree` means the second ask
answered: counted, not a pass rule). The 16:30 job's run time on any day with such lines,
against the day before (counted).
