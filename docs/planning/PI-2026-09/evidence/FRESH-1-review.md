# FRESH-1 fresh-session review: a second paper book (guest book)

**Verdict: accepted.** Reviewed by autopilot `1215-0703-p3` (Opus 5.5 at xhigh, 15 Dec 2026, from 07:03 IST),
a **fresh session** that built none of FRESH-1, by [REVIEW.md](../REVIEW.md).

## What was reviewed

- Story [FRESH-1](../stories/FRESH-1.md), receipt [FRESH-1.md](FRESH-1.md) ("Review input"), the whole diff.
- Baseline `309245e8` (main), revision `54fe00f6` (`story/FRESH-1`). `git diff 309245e8 54fe00f6 | sha256sum` =
  `115eab6c228d3cc04022f3d212d701a8d6db10e2e2e88a76b74e0721b541b113`, the receipt's value; 53 files, +4109 −326.
- Drift: main moved from `309245e8` to `9723d3f4` by records only (the manifest, the receipt, STATE, HANDOFF). Merged as
  `8380acaa`; `git diff 54fe00f6 8380acaa` is those 4 records files alone, so main's code is the reviewed code.

## The contract checked

A guest book (marker `data/portfolio/<user>/guest_book.json`) trades by the main book's switches and must not change
what the main book buys, sells or sizes. With no marker, every main-book path is as before.

## Independent adversarial traces

1. **Every reader of "all accounts"** (`active_user_ids`, `list_user_ids`, `_account_dirs`, folder scans): the shelf's
   re-dive inputs, the event plan, the managed list, its quarantine rule and the sold-out watch skip guests. The
   morning brief, the weekly review and the index watch serve each account its own messages, as designed.
   `checks._held_positions` (sector-key notice) and the Atlas cut-over check only report.
2. **A guest-only stock's review and forecast, every write:** prediction and score stores open the guest's root
   inside the lane (the analysis's score row and learned weights, the dossier, the sector and market ledgers, the
   prompt hints via `store_root`, the month-end file). Direct uses of `PREDICTION_DATA_DIR` and `SCORE_DB_PATH`
   elsewhere are reports, scripts or the regime state; the guest branch reads that state and never writes it
   (`label_read_on`; `update_sticky_regime` and `record_unavailable_day` only on the main branch). The verdict
   log, the search comparison and the news-availability index are kept out. The decision-gate log, data health and
   analysis failures are telemetry nothing trades on.
3. **Threads:** the lane is a context variable. The analysis fans out only through `asyncio.to_thread`, which carries
   it; no thread pool sits on the review, forecast or analysis path (the search comparison's is skipped in the lane).
4. **The guest's pipeline, outside the lane:** it forecasts nothing and writes no shared store. `explain`, `cases` and
   the evidence reader only read the main book's history; the shelf is written only by owner routes
   (`discovery_api.py` `require_owner`), and the autopilot writes nothing to it.
5. **Late-evening jobs that read every account:** the Atlas universe job (23:00) counts the guest's holdings into
   `instruments`, which no decision reads (only `recompute_universe` itself; `publish_projection` has no caller), so
   its budget alert alone may change: B-289. The 23:45 audit grades the main book's advice only, and a breach is an
   alert. The new job pings no Healthchecks check (`ops.witness.checks` does not name it).
6. **The session and the money dating:** the guest job takes `trading_days_ago(today, 1)`, as the 16:30 job does.
   The opening deposit is dated today, as `POST /portfolio/deposit` dates one; capital counts from the first value
   point, the session the baseline records. `store.locked()` is a FileLock, re-entrant for `save` and
   `append_transaction`, as the deposit route uses it.
7. **The opening script:** under the lock it asks again and refuses the main book, an owner, a marker, a corrupt
   file, any holding, parked money, a watchlist, cash, capital or autopilot, and any row in transactions, value
   history or the advice ledger. The dry run reads only (users database read-only), and the email and id are never
   printed.
8. **Authorization:** no route was added. A member's own edits no longer move the managed list when the member is a
   guest; the deposit and the shelf stay owner-only.
9. **Rollback** (move the folder to `data/archive/`, then the code): with Atlas on, an older build still lists the
   account (atlas.db) but reads an empty book, so nothing of it reaches the main book's inputs.

## Tests

The five `*_fresh1.py` files run the real stores, review, pipeline, feed and job, with the model, prices and NSE
fixed. Each group has a control that does change the files, e.g. `test_an_ordinary_member_with_the_same_stocks_does_change_them`
beside the four-evening byte-for-byte comparison of the main book's files. Expected results are fixed trades and
files, not the code's own output. No real API, SMTP or push call: the feed's search, the model and the deliveries
are replaced.

## Findings

| # | Severity | Where | What | Disposition |
|---|---|---|---|---|
| 1 | low (ops noise, inference) | `core/portfolio/universe.py` `recompute_universe` | The 23:00 universe job counts every account's holdings, the guest's too, so its "Universe budget governor" owner alert (at 80% of `universe.max_daily_analyses`, 25) may fire sooner. No trade, review or managed entry reads `instruments`. | [BACKLOG](../BACKLOG.md) B-289 |

No critical, high or medium finding.

## Commands and results (on `54fe00f6`, in a detached worktree)

- The five FRESH-1 test files, `tests/unit/ops/test_production_watches_pr034.py`, `tests/unit/test_job_runs_sa036.py`:
  **327 passed** (21 s).
- `tests/unit/architecture_map/test_guard.py`, `tests/unit/test_atlas_import_boundary.py`: **130 passed**.
- `scripts/ci/check_broad_except.py`: exit 0. `scripts/docs/check_kt_docs.py`: exit 0.
- Not rerun: the full guarded suite. It passed on this exact revision (receipt, "Review input": 10,561 passed, browser
  62 passed); the review changed nothing. The autopilot's push runs it on the merge commit in the window.
- Not exercised: production. Nothing was read or written there.

## Acceptance checklist

- The script's tests pass on two books: yes. The two-book test shows the main book's buys and sells unchanged: yes,
  with a control. The fresh review accepts: yes (this receipt).
- Still owed, production (receipt "Owed after the build", step 3): after the push, the dry run, the funding, the
  baseline (day, Nifty 50 and Sensex closes), a day's buys seen in production, and the watch `FRESH-1-W1` (30 and 60
  sessions). `production_verification`: `pending_deployment`.
