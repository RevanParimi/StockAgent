# FIX-037 fresh-session review: a failed NSE close is asked again, not kept for the day

**Verdict: accepted** at `495c522`, merged to `main` as `6822e26`. No critical, high or medium
finding. Three nits in the implementation receipt and the code comment (N1 to N3), recorded here
with no change. Four observations (O1 to O4), one of which sharpens the proposed watch's pass rule.
Production check `FIX-037-W1` added.

Card [FIX-037](../stories/FIX-037.md); implementation receipt
[FIX-037-implementation.md](FIX-037-implementation.md). Lane: **decision path** (the card's: the
close a sale or an ADD is judged on and booked at). Profit-path step: **sell** (and invest: the
ADD booking).

## Context

- **A fresh session** (not the implementing one): autopilot `1203-1227-p3`, code-server, Opus 5.5
  at xhigh, Thu 3 Dec 2026 from about 12:27 IST. It read the card, the receipt, REVIEW.md, the
  diff and the code the change feeds: `close_verifier.py` whole; `pricing.py`;
  `daily_review._fetch_session_close` and its call in `run_daily_review`;
  `generate_forecast._fetch_actual_close` and `_review_session_close` (FIX-027's re-forecast);
  the portfolio run's holding, candidate and switch-destination pricing and its one advice write;
  `advisor.build_signals`; the autopilot's switch-buy and deployment-buy pricing; `GET /portfolio`;
  the scheduler's 16:30 job; `error_backlog.py`; the `nse` package's timeout. It did not see the
  implementing chat.
- **Revision:** `story/FIX-037` = `495c522` on base `722a8cf`. `git diff 722a8cf 495c522 |
  sha256sum` = `03023e87…ba849823`, as recorded. `kt_manifest.py verify …
  FIX-037-manifest.json --rev 495c522`: mismatches [], `review_input_sha256` `288be721…10d1f41`,
  as recorded.
- **The merge** `6822e26` differs from `495c522` only under `docs/planning/` (the implementing
  phase's records commit `6a0f055`): `git diff --stat 495c522 6822e26 -- . ':!docs/planning'` is
  empty. BACKLOG.md merged without a conflict (B-116 and B-202 are different lines).
- Box check "nothing new" at the start; the daily health line for 2 Dec was already written.
  `origin/main` = `125b673`, CI green (run 47000559473), as HANDOFF records.

## The contract checked

- **The cache** (`_fetch_nse_session`): an entry is either the day's answer, a `(close,
  bar_date)` tuple with a close, or a count of asks that brought none. One lock covers the read,
  the count and the success write; the count is taken before the ask, so callers past the second
  get `(None, None)` with no call, also when threads ask at once. A failure writes nothing more,
  so it never overwrites an answer. An integer never leaves the function (scratch case R5).
- **Every caller now asks again after a failure, within the bound:** the review's
  cross-check; the portfolio run's holdings, shelf candidates and switch destinations; the
  autopilot's own switch-buy and deployment-buy price; `session_close`'s AUD-091 retry (only when
  both sources failed); `generate_forecast`'s 15 s retry; FIX-027's re-forecast base close inside
  the review (O1); the portfolio screen (today's key); the audit's `close_on` (past keys); the CSV
  import. `nse_session_close` after a source of `nse` reads the cached answer (tested).
- **One price per trade within a run:** with NSE failing then answering, two callers on the same
  day can now see different closes for one ticker. The autopilot sizes and books each buy at one
  price (the pipeline's quote or its own `session_close`), and checks the entry band on that
  price; a sale and an ADD use the pipeline's quote of the holding. So a run cannot size on
  Yahoo's close and book at NSE's. The advisor's other inputs from the review are read as they
  stood at the close (FIX-027, FIX-031), so the review's own close does not reach the decision.
- **Nothing else changes a decision:** `close_source` is set after the narration and outside
  `rationale_hash`; `AdviceRecord` gains a field with default `""`, so old rows load and older
  code ignores it; `append_advice` is the only write. `_compare` is unchanged (B-112's trigger not
  met), as is `get_verified_close` (B-113's not met).

## Adversarial examples [local reproduction]

- **R1, the story's key test on the old code, without the new field:** in a worktree of
  `722a8cf` with `close_source` removed from the two pipeline tests' assertions, the run prices
  MARUTI at ₹131 and exits: `[(131.0, 'EXIT')] != [(13000.0, 'HOLD')]` in both gate modes. The
  all-day outage test gives the same advice and sale as at `495c522`; only the ask count differs
  (1 against 2). The story's tests catch the fault on the price, not only on the new field.
- **R2 to R5, scratch cases** (`test_fix037_review_scratch.py`, in the session's scratchpad,
  not committed: they reach the story's failure path through other doors), all at `495c522`,
  7 passed: an NSE client that fails to start (cookies refused) is counted, 2 starts and then
  none; a row whose close is 0, NaN or negative is not kept and is counted; an empty answer and
  then an answer gives the answer, kept; after two failed asks (the review's and a re-forecast's)
  the third caller gets Yahoo's close with no call, as on an all-day outage; `_fetch_nse_close`
  and `nse_session_close` never return the integer.
- **R6, a trace of the 16:30 job** (code reading): the reviews run in a thread pool, one ticker
  each; the portfolio run follows in the same process and prices sequentially. An ask the harvest
  left running past its budget is counted, so the run's ask for the same key is the second.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| N1 | Nit | implementation receipt, "Self-review" | "The first close wins and stays" for two asks in flight at once: the code writes each success, so the later one stays. Both are NSE's answers to one question asked seconds apart; no money effect | Recorded here; no change |
| N2 | Nit | implementation receipt, "Tests" | "296 passed" for the nine nearby files: they collect 295; re-run at `495c522` and on `main` after the merge, 295 passed | Recorded here |
| N3 | Nit | `close_verifier.py:58` | "Two asks: the review's, and the portfolio run's after it" holds when no re-forecast runs between them (O1) | Recorded here; no change |

Observed, not findings:

- **O1, a re-forecast can take the second ask.** In the card's example the review grades the day
  on ₹131 against a forecast near ₹13,000, which can trigger FIX-027's re-forecast. Its base
  close (`_review_session_close`) asks the same ticker and date, minutes after the review's ask
  (it follows the orchestrator's analysis). If NSE answers then, the answer is kept, the portfolio
  run reads it, and the new envelope anchors on ₹13,000, not ₹131 as it would have before. If NSE
  still fails, the portfolio run gets Yahoo's close, as on an all-day outage (R5). The bound
  protects "the review's ask and the next caller's", which is what the card asks for.
- **O2, the worst case the card asked to be named.** Re-derived: the `nse` client's timeout is 15 s
  a request and an ask is one or two requests; the run prices 28 holdings and up to 45 shelf
  ideas. In an all-day hang that adds up to about 37 minutes to the 16:30 run, and the portfolio
  screen's second view of the day is as slow as its first. The scheduler sets no run-time limit
  that this crosses (its misfire grace only governs the start). `FIX-037-W1` counts the run time
  on any day with such lines.
- **O3, the proposed pass rule cannot be read as written.** "Never more than 2 for one ticker and
  date in a day from one process": `app_logs` has no process column. Each line names its ask
  ("ask n of 2 today"), so the watch reads: no line names an ask above 2, and no ticker and date
  has more than 4 lines in a day (2 app processes). Set so in the watch.
- **O4, outside the card:** on a day NSE fails the review's ask, the review itself still grades
  on Yahoo's close; nothing knows better at that moment.

## Documentation

The KT paragraph after the stale-close limit (`TECHNICAL_DESIGN.md`), `RL_DESIGN.md` step 2,
`modules/M2-data.md` and BACKLOG B-116 describe the reviewed behaviour. **No human test case:** the
behaviour needs NSE to fail once, which a person cannot cause from the app; `FIX-037-W1` reads it
in production. The PDF is not rebuilt (AGENTS.md).

## Commands and results

```
# a detached worktree at 495c522
pytest -q <the nine files: test_nse_close_reasked_fix037, test_close_verifier,
          test_one_bar_close_fix001, test_session_close_sa003, test_exit_fix016,
          shared/test_instrument_identity_sa008, test_misfiled_analysis_fix033,
          test_portfolio_pipeline, test_decision_gate_portfolio_sa003>   -> 295 passed (17.3 s)
pytest -q scratchpad test_fix037_review_scratch.py                        -> 7 passed
check_broad_except OK (132 grandfathered); check_deletions OK (44); check_watches OK (54 open);
check_kt_docs errors []; architecture map check.py: matches
kt_manifest.py verify FIX-037-manifest.json --rev 495c522                 -> mismatches []
# a detached worktree at 722a8cf with the story's test file
pytest -q tests/unit/test_nse_close_reasked_fix037.py                     -> 10 failed, 2 passed
  (as the receipt says; R1 for the price assertion alone)
# main after the merge 6822e26
pytest -q <the same nine files>                                           -> 295 passed (19.2 s)
check_broad_except OK; check_deletions OK; architecture map check.py: matches
```

Not exercised here: the full suite (the implementer's on `495c522` through the memory guard: PASS,
main 9,167 and browser 62; the merge changes no code; the runner runs it on the exact commit
before its push); a live NSE call (the tests fake the `nse` package at its interface, as
`test_close_verifier.py` does); production (not read: nothing to read before the deploy).

## Acceptance

| Card acceptance | Verdict |
|---|---|
| NSE raises once, then answers; Yahoo 131, NSE 13,000: the pipeline's later price is 13,000 | Met: through the real review fetch and the real portfolio run, both gate modes: (13,000, `nse`, HOLD), −0.64%, no sale; fails on the old code (R1) |
| A long outage makes no more than the bounded number of NSE calls for each ticker and date | Met: 2 asks a day in each process (each ask 1 or 2 requests); also with 8 threads at once, and with a client that fails to start (R2) |
| A success is still fetched once a day (the existing day-cache test stays) | Met: `test_nse_in_process_day_cache` unchanged and passing; the dated-key test |
| With NSE down all day, prices, grades and trades are what they are today | Met: Yahoo's ₹131, EXIT, SELL 5 at ₹131 = ₹655, as on the old code (R1); the review's close unchanged |
| Step 3: a sale or an ADD priced from Yahoo alone is marked | Met: every advice row carries `close_source`; refusing such trades waits for the owner (recommended no) |
| Fresh-session review | This review |

## Production check

**`FIX-037-W1`**, read-only, at the owner's standing word (CLAUDE.md section 9): from Fri 18 Dec
2026, after the tenth weekday 16:30 IST run from the deploy carrying `6822e26` (4, 7 to 11 and
14 to 17 Dec, if the runner deploys it on 4 Dec before 16:00); deadline Thu 24 Dec. Counts only:
`close_source` on the new advice rows by value (pass: every row since the deploy has one of
`agree`, `nse`, `yfinance`); the `[close_verifier] … NSE gave no close` lines by day, ticker and
date and by ask number (pass: no line names an ask above 2, no ticker and date has more than 4 in
a day); counted, not pass rules: for a ticker and date whose ask 1 failed, the advice row's source
on that day, and the 16:30 job's run time on any day with such lines against the day before. A
fail becomes a FIX card; if the deploy is later, the ten runs count from it and the read moves
with a dated reason.

## Decision

**Accepted** at `495c522`; merged into `main` as `6822e26`. FIX-037 is `done`; production
verification `pending_deployment` (the runner's next push in a job-free window, the full suite
first). The owner's optional choice stays open: refusing a trade priced on Yahoo alone is a rule
only the owner can ask for (recommended no; silence keeps today's trading). Follow-up:
`FIX-037-W1`.

## Production: FIX-037-W1 passed (2026-12-25 06:17 IST)

Read by autopilot 1225-0611-p9 (read-only, CLAUDE.md section 9), at the owner's standing word.

Default ledger, 14 review days from 4 Dec, 386 advice rows: close_source agree 385, nse 1, none empty. 29 "NSE gave no close" lines: highest ask 2, at most 2 a ticker a day.
