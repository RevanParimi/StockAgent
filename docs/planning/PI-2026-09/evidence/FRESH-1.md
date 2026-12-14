# FRESH-1 receipt — a second paper book on today's rules

Lane: decision path. Status: **in progress: parts A, B (B1 the lane, B2 the pipeline's reads) and C (the job) built and committed on `story/FRESH-1`; D owed** (design: autopilots `1214-1822-p9` and
`1214-1827-p10`; part A: `1214-2302-p1`; part B's code read: `1214-2315-p2`; B1: `1214-2319-p3`; B2: `1215-0003-p4`; C's code read: `1215-0101-p5`; C: `1215-0137-p6`; D's code read: `1215-0226-p7`; all Opus 5.5, 14 and 15 Dec 2026). **Build the rest from the sheet, do not read it all again.**
Nothing is merged, pushed or switched on, and nothing in production was read or written for this story.

## Next, part D: the script and the two-book day (read and designed by `1215-0226-p7`, not written)

On `story/FRESH-1` (main merged in again, `dc7e857a`; nothing uncommitted; merge main in first). Two steps, each tested and committed. Everything below was read in the code unless it says "to check".

**D1. `scripts/ops/open_guest_book.py`**, tests first in `tests/unit/test_open_guest_book_fresh1.py`. Dry run by default, `--apply` writes. `scripts/` is in the image (Dockerfile). Path set-up as `scripts/clean_ledger_errors.py`;
tests load it by `importlib` (no package there: `tests/unit/ops/test_fetch_status_sa041.py`, line 122) and make accounts with `user_store.create_user` on a `_conn_holder` of their own (`test_shelf_promote_owner_only_fix053.py`, line 59).
1. **The account:** the email from `GUEST_BOOK_EMAIL` or a prompt. No lookup by email exists, and `user_store._get_conn` creates the file when it is missing, so read `user_store.db_path()` with a read-only SQLite address. Neither the email nor the user id is printed: say "the named account", its role and the day it was made.
2. **A dry run must write nothing, and the store does:** `PortfolioStore(...)` makes the folder and `load()` renames a corrupt file. The checks read the folder's files directly; the store is opened only with `--apply`, or not at all in a refusal.
3. **It refuses** (exit 2, every reason named, nothing written): no such account; the main book; with Atlas on, an account not in `active_user_ids()` (the scheduler would never run it); the marker; a `portfolio.json.corrupt-*` or an unreadable `portfolio.json`; any holding, parked units, cash that is not None (0 counts),
   `capital_in`, `autopilot` on; any line in `transactions.jsonl`, `value_history.jsonl` or `advice_ledger.jsonl`. Also **a watchlist**: once marked, a guest's stocks stop counting for the managed list, so a stock only this account watched would leave main's reviews.
   Not a reason: briefs and weekly reviews. Those jobs save one in every active account's folder, so refusing on any file would refuse the real account.
4. **The baseline**, read before anything is written. The session the first evening will value: the first run day is today if it is Monday to Friday before 20:00 IST, else the next weekday; the session is `trading_days_ago(run day, 1)`. Closes of `^NSEI` and `^BSESN` for **that** session: `BenchmarkSeries.close_on` falls back to an older bar without saying so, so take
   a week of bars (`benchmark._fetch_index_bars`) and require the session's own; none means refused. If that evening's job fails, the first value point is a session later: the watch reads the first value point, the marker is the note.
5. **Writing**, under `store.locked()`, the checks run again inside: the marker `{"opened", "capital", "baseline": {"session", "nifty50", "sensex"}}`, then the DEPOSIT row (as `portfolio_api.py` 776 to 798: `make_txn_id`, symbol CASH, `cash_before` 0, `source="manual"`, dated today IST), then `save`: cash and `capital_in` 1,00,00,000, `autopilot` on, `risk_profile` the main book's.
   In this order a failure half way leaves a book with no cash, which the pipeline passes over, and a second run refuses and names what is there.
6. **Tests:** the dry run and every refusal compare all files on the disk; after `--apply`: the fields, one row, `reconcile` clean, `deployment.active` and `parking.active` true with the override naming `primary` alone, the main book's folder unchanged, a second run refused, no email or id in the output; the baseline session from Tue 10:00 (Mon), Tue 20:00 (Tue),
   Sat (Fri), Fri 21:00 (Fri), the holiday Mon 14 Sep 10:00 (Fri 11); a provider whose newest bar is older than the session: refused.

**D2. The two-book day**, in `tests/unit/test_second_book_fresh1.py` or a file of its own. Run the same days twice, each in an empty folder of its own (`monkeypatch.chdir`, the settings' roots moved with it): without a guest, then with one opened by D1's script.
- **The days:** the real 16:30 pipeline for the main book (holdings, cash, shelf ideas it buys), its record (`_main_ran`), then the real registered `guest_book_daily`, and the next day again, when the guest holds stocks. Then Saturday's inputs (`shelf.autopilot_sales`, `no_longer_held`, `ShelfStore.redive_due`) and the event plan (`feed.tracked_symbols`).
- **Equal byte for byte:** main's whole folder (ledger, value points, digests), the managed file, the shelf's folder, `data/predictions`, `data/scores.db`, `data/events`. `store.save` stamps `updated_at` from the real clock: fix the clock or drop that one field by name; to check: other stamps. And the guest did trade, or the test proves nothing.
- **The control:** the same days with an ordinary member (no marker) holding what the guest holds must differ, or the comparison cannot see a leak.
- **Pieces:** `world`, `_book`, `_write_managed` and the pipeline's fixed outside in `evening` (`test_second_book_fresh1.py`); `_main_ran`, `_at` and the last test (`test_guest_book_job_fresh1.py`); `review` and `forecast` (`test_guest_lane_fresh1.py`; they review the day the test runs on); ideas that qualify, NSE's report, the regime and the sector toggles: `_idea`, `_report`,
  `_regime`, `_pipeline_world` (`test_deploy_idle_cash_sa049.py`, lines 103 to 157 and 1433). The job's own fixture `job` fakes the pipeline: do not use it here.

**Then** "Owed after the build" below, and: rebuild both map pages (`npm ci && npm run build` in `tools/architecture_map/viewer` and `atlas`; the job, module M5.6 and the technical design changed), a testing-guide case for the job, the guarded suite, `autopilot.sh proof main..HEAD`, self-review of the whole story diff, `review_required`.

## Part C, built: the guest books' evening job (autopilot `1215-0137-p6`, commit `18e3621b`)

`services/scheduler/python/guest_book.py` (`run_guest_book_day`, `main_book_finished`), registered as `guest_book_daily`, Mon-Fri 20:00 IST, as designed by `1215-0101-p5`: main's run of the day must have ended (a scheduled run due today in the history, or tonight's
run of the session with trades in the last-run view), else `failed` at ERROR; events; reviews of the stocks main does not cover daily, once a session; missing forecasts; the pipeline with `guests=True`, always. `portfolio.guest_review_budget_minutes: 120`. Dormant: no marker, so it is a gate.

- **Tests:** `tests/unit/test_guest_book_job_fresh1.py`, 37 cases, written before the code; each runs the registered job through its recorder and reads its record. The last runs the real review and the real forecast and compares every file on the disk.
  On the old code the first failed because the job did not exist (the run stopped there; the rest need it too), so each guard was also **taken out alone: 23 guards, 22 failed 1 to 11 tests**; the 23rd (a backfill tonight of an older session passing for tonight's run) failed none, so a case was added, and it fails without the guard.
- **Neighbours:** 5,370 pass and 1 failed (148 files): the map guard's hand count of section 9's jobs, 27, now 28. That file, the job's and the job inventory's pass after it (276). Not run: the full suite, the map's browser suites, `autopilot.sh proof`.
- **Changed from the design:** the budget counts from the start of the job, the events included, so the end is bounded; `run_guest_book_day()` takes no arguments (the tests fix the module's clock and `now_ist`); a crashed run's view entry that carries an earlier run's detail (`detail_from`) never counts as tonight's.
- **Accepted:** a deploy during the evening loses that day's run, as it does the main book's: the job's record is then missing, which the status report shows as "missed". A start at the edge of the 1 h grace can run into the 23:00 jobs. A guest's gate skips add lines to the shared
  `data/logs/decision_gate.jsonl` under their own consumer name; nothing reads that file back.
- **Docs done on the branch:** technical design section 9, product map section 15, ARCHITECTURE, M1-platform, CODEBASE, the curated map and its model.

## Part B2, built: what the pipeline reads for a guest (autopilot `1215-0003-p4`, commit `6b2e9f07`)

Item 9 of the sheet. `core/portfolio/guest_reads.py` (`GuestReads`: `verdicts`, `latest_before`, `records`, `load`), `books.main_reviews_daily()` as {symbol: sector}, and the five reads of `pipeline.py`, taken only with
`guests=True`. `guest_lane.events_root()` now names the guest's events folder once, for the feed and the reader. Dormant: no marker exists and no job passes `guests=True` yet.

- **Tests:** 12 new cases in `tests/unit/test_second_book_fresh1.py` (28 in all), written first. Each runs the real pipeline, the real exit rule and the real trades on files the app's own stores wrote. On the old code 10 failed on what the
  advice was given; 2 passed, as they should (main's analysis is the newer one; a guest's evening changes no file the main book reads). One of the 12 is the trade itself: a bad filing only the guest's feed read sells the guest's stock, and neither the main book's nor a member's.
- **Each guard taken out alone, the tests run:** 13 guards, each fails 1 to 5 tests. **Neighbours:** 5,049 pass, 1 expected failure, on the committed code (128 files and the map's generators and guard). The map browser suites were not run (pages owed at the end).
- **Found by the self-review and fixed:** the first build passed the main book's top-up check a third argument. The main book's calls are now word for word what they were.
- **Changed from the sheet:** the managed list is read with `read_managed_tickers`, not `get_active_tickers_with_sector`: that one writes a new list when the file is missing. With no readable list a guest reads its own reviews.
- **Accepted:** a stock the main book buys at 16:30 counts as reviewed daily from that evening, though its first review is the next session's. That one evening the guest reads no forecast for it: no top-up, and its price and filing rules still sell.

## Part B1, built: the guest lane (autopilot `1214-2319-p3`, commit `12ecca4b`)

Items 1 to 8 of part B's sheet: `services/data/stores/guest_lane.py`, the two stores' default folder, the review, the forecast and the re-forecast with `guest=True`,
`regime/state.py label_read_on`, the month-end check (leak 8), no search comparison in the lane, `VerdictStore(guest=)`. Dormant: no product code passes `guest=True` yet.

- **Tests:** `tests/unit/test_guest_lane_fresh1.py`, 20, the first 19 written before the code. Each runs in its own folder laid out as production is. The main one runs the main book's review, then the guest's of the
  same stock and day with lessons, thesis, dossier, month-end check and score row on, and compares **every file on the disk**, path and bytes: only `data/guest/` and the shared `data/telemetry.db` change.
  All 19 failed on the old code, most because the argument or module did not exist yet, so each guard was also taken out alone (see next). Neighbours: 2,752 pass on the first build; 4 failed there (they replace `prediction_store.settings`), fixed in the code, then those files and the map's pass (349). Not run again after that one-line fix: the other neighbours. The two map browser suites fail until the pages are rebuilt (owed at the end).
- **Each guard taken out alone, the tests run:** the regime write, the thesis root, the market label, the month-end root, the search comparison, the score history and the nested call each fail 1 to 6 tests. The news record
  failed none: the test setup sends that file outside the compared folder. Test 20 was added for it, and fails without the guard. `autopilot.sh proof` is still owed for the story.
- **Changed from the sheet:** (1) `label_read_on` gives the stored reason ("India VIX did not answer"), not `unrecorded_reason`'s sentence, because main's entries hold the former and the advisor adds the rest; it gives None
  with the sticky layer off, when main's reviews use the raw label too. (2) `VerdictStore(guest=True)` opens `PredictionStore` inside the lane instead of passing `base_dir`; fakes with two arguments keep working.
- **Known limit:** a plain thread or a ThreadPoolExecutor does not carry the lane. None is on the analysis path today (grep of 14 Dec: only the search comparison and the log sweep use them).

## Part A, built (autopilot `1214-2302-p1`)

`core/portfolio/books.py` (the marker, `is_guest`, `rules_id`, `without_guests` with the main book first, `guests_of`, `guest_holdings`) and its readers: the switches,
Saturday's re-dives, the managed list, the member routes, the event plan, the pipeline (`guests=False`). Dormant: no marker exists.

- **Tests:** `tests/unit/test_second_book_fresh1.py`, 16. On the old code 13 failed, 3 passed (two controls on an ordinary member, one on a stray
  marker in the main book's folder, which never makes it a guest); two of the 13 failed because the guest run did not exist yet, and the shelf-promotion test
  first failed on its fixture, so it was run again on the old `shelf.py` and fails on the leak. Now 16 pass; neighbours 2,885 pass; map guard and generators pass. **Not run: the full suite, `autopilot.sh proof`.**
- **A seventh leak, found while building and closed:** `ShelfStore.promote` takes an idea off the active shelf for everyone. A guest's promotion now fills its own watchlist only.
- **Changed from the sheet:** (1) the guest's event pass is `feed.run_guest_event_feed()`, to be called by part C's job before its reviews, once a day, not after each main
  feed: the 08:15 and 18:30 jobs keep their end time. (2) It reads a guest's holdings less the stocks in the main plan's first `events.max_symbols`.
- **Checked:** the nightly universe recompute counts every account, but nothing in the code reads its tiers back, so it is no leak.
- **Accepted:** a guest's own watched stocks get no review (only its holdings will), so a guest buys from the shelf, and from its watchlist only what the main list reviews.

How to read it: "read" = read in the code at the base; "to check" = not yet read.

## Where a second book would change the main book's buys or sells (read)

"Main" is `settings.PORTFOLIO_DEFAULT_USER_ID`; "guest" is any other book the scheduler runs (`store.active_user_ids()`).

1. **Saturday's re-dives.** `shelf.autopilot_sales()` takes every book's exits, and `shelf.no_longer_held()` every book's holdings
   (`core/discovery/__init__.py`, the only caller). A guest's sale puts its idea first in the shared dive budget; a guest still holding a
   stock main sold keeps it out of `sold_out`, so it is not dived as new. Both change which ideas reach the shelf.
2. **The managed list** (`promotion.py`). `_portfolios_now()` reads every book on disk, and `_follow_holdings` promotes for any book.
   - Cap (60, `config.yaml`): guest entries fill it, so `_evict_for_capacity` can drop main's watchlist entry or refuse main's new holding.
   - `deep_dive.run_deep_dives` skips an enabled managed symbol not flagged `sold`: a stock only the guest holds is never dived again for the shelf.
   - A stock on main's own watchlist goes from weekly to daily reviews when the guest buys it, so `candidates.watchlist_idea` reads other analyses.
   - A stock main sold stays managed while the guest holds it. A quarantined guest file stops main's releases (FIX-032's rule).
   - `candidates._managed_sectors` (the sector an idea is bought under) and `context/peers.py` read the list too.
3. **The daily review of a guest-only stock** (`run_daily_review`, not paper). It propagates lessons to the shared sector and market ledgers, which
   later reviews load, and writes `PredictionStore(ticker, sector)`. If main buys that stock later, `build_signals` finds forecasts and
   feedback main alone would not have: the exit, TRIM and ADD rules read them. `paper=True` turns all of this off, but shares the paper
   lane's store with the shelf ideas and also turns off re-forecasts, so `shock_reforecast` could never sell a guest stock.
4. **The score history** is keyed by symbol only (`ScoreStore`, saved at `base_orchestrator.py:344`). `top_up_wait` and `watchlist_idea` read its
   newest row, so a guest-only review counts for main if main watches or holds the stock. To check: what else reads it per symbol.
5. **The events feed** (`core/events/feed.py tracked_symbols`) orders held, watched, shelf over all books, under one symbol cap and one news
   budget: guest holdings go ahead of main's watchlist and the shelf.
6. **Order.** With Atlas on, books run by account creation date (main's account should be the older: to check in production); without it, in directory
   order. Main must be run first explicitly, since model and search limits are shared.

Read and safe: the forward calendar (`refresh_events_calendar` merges), surveillance and market-cap reads (market facts, once a run), cases, digests,
ledger, value history, shadow rows and `ledger_sales` (per book), the pipeline's candidate list (built per book).

## The design (final, second session)

**Every shared reader and the managed list see the main book only; a stock only a guest holds is reviewed in stores of its own.** Main's inputs are
then what they would be with no second book, by construction. Everything is dormant until the marker below exists, so no other account changes.

Changed from the first session's draft, and why:
- **The marker is a file beside the book, `data/portfolio/<user>/guest_book.json`, not a field in `portfolio.json`.** A quarantined `portfolio.json` can
  then still be told as a guest's (it must not stop main's releases), and an older build cannot drop the field when it saves. Its existence
  alone makes a book a guest; its content (opened, baseline) is for people. A member without it behaves as today, hand edits included, so FIX-032's
  two-user tests stay right.
- **The guest lane is the main path with other roots, not a copy of the paper lane.** Weights, lessons, sector and market ledgers, dossier and
  re-forecasts all run and land under the guest root. Only what is global is held back: the sticky regime is read, never written; news availability is not recorded.
- **A job of its own (`guest_book_daily`), not a tail on the 16:30 job:** main's run, record, alerts and end time stay untouched, and a guest failure
  never reads as a main shortfall.
- **Events too:** the evidence exit rule is the acting one (`config.yaml` `advisor.exit_rule: evidence`) and it reads company events, so a guest's stock needs them;
  the feed's news budget is one daily count, so a guest must not draw on it.

## Build sheet (four parts, each tested and committed on `story/FRESH-1`)

Tests go in `tests/unit/test_second_book_fresh1.py`. They write the marker file by hand, so on today's code they fail on behaviour, not on an import.
Harness to copy: `world`, `_portfolio`, `_run`, `_write_managed` of `test_sold_stock_leaves_review_fix028.py`; `_patch_common` of
`intelligence/rl/test_paper_lane_isolation.py`; the two-user pipeline run of `test_deploy_idle_cash_sa049.py` (about line 1074).

**A. The marker, the switches, leaks 1, 2, 5, 6** (BUILT, see above)
1. New `core/portfolio/books.py` (user plane; may not import the intelligence plane, `test_atlas_import_boundary.py`): `is_guest(user_id)`, `rules_id(user_id)` (main's id
   for a guest, else the id itself), `main_first(user_ids)`, `without_guests(user_ids)`, `guest_holdings()`.
2. `parking.switched_on` (line 93) and `deployment.breadth` (line 108): look up `PORTFOLIO_OVERRIDES` by `books.rules_id(user_id)`. No signature changes.
3. `shelf.autopilot_sales` (455) and `no_longer_held` (469): skip guests.
4. `promotion._portfolios_now` (210) and `_quarantined_users`: skip guests, `current` included. `autopilot._follow_holdings` (703): a guest returns at once with nothing
   released, promoted or `not_reviewed`. The member routes, `portfolio_api.py` 309, 413, 433, 451, 469 and `ui_data.py` 1281: a guest's edit neither promotes nor demotes.
5. `feed.tracked_symbols` (92): skip guests. A second pass after main's, `_run(..., tracked=<guest-only stocks>)` with `EventStore(<guest root>/events)`: its own state
   file, so its own news count. Not in the dossier ingest.
6. `pipeline.run_post_review_pipeline(review_date, guests=False)`: False runs every book but the guests, True the guests only. The default must leave them out,
   since tests and three callers pass one argument.

**B. The guest lane (leaks 3, 4 and 8)** (BUILT, see B1 and B2 above; every file below was read on 14 Dec by `1214-2315-p2`, so open only the lines named. `DR` is `core/intelligence/rl/workflows/daily_review.py`,
`GF` is `generate_forecast.py` beside it; line numbers are those before B1.)
0. **Tests first**, in `tests/unit/test_second_book_fresh1.py`. Seams: `_patch_common`, `_make_envelope` of `tests/unit/intelligence/rl/test_paper_lane_isolation.py` (it needs `PREDICTION_DATA_DIR`,
   `GUEST_DATA_DIR`, `SCORE_DB_PATH` set to three temporary folders). The main test: one real `run_daily_review(guest=True)` with lessons, thesis review, dossier and month-end validation left on, then **no file under main's
   predictions root or score database changed, byte for byte**, and the feedback log, weights, sector and market ledgers are under the guest root. The same for `generate_forecast` and a re-forecast. A control: the same review without the flag writes main's.
1. New `services/data/stores/guest_lane.py`: a `ContextVar` (default off); `active()`; `guest_lane()` (context manager); `predictions_root()` and `scores_path()` (the guest's inside the lane, else `settings.PREDICTION_DATA_DIR`
   and `settings.SCORE_DB_PATH`, read when called); a decorator `enters_lane` for functions with a keyword `guest=False`: it runs them inside the lane when the flag is set **or the lane is already on**, so a nested call can never
   write to main's. A decorator (with `functools.wraps`) saves re-indenting a 1,300-line function. `settings.GUEST_DATA_DIR` exists (part A).
2. Defaults: `PredictionStore.__init__` (`prediction_store.py:170`) `base_dir or guest_lane.predictions_root()`; `ScoreStore.__init__` (`score_store.py:69`) `db_path: str | None = None`, then `guest_lane.scores_path()`. This reaches the
   nested readers: the dossier (`bundle_builder.py:573`), the learned weights (`base_orchestrator.py:370`), the score row (`:344`). **Threads are no gap:** `analyse()` and the bundle run in the calling thread, and the async path uses `asyncio.to_thread`,
   which copies the variable.
3. **Leak 8, found in this reading:** `month_end_validation.py:55` gives `SeasonalValidator` main's root, one file per sector (`_seasonal_validation.json`), so a guest's month-end review would count in main's. Use `guest_lane.predictions_root()`. (The paper lane
   leaks there today: B-288, not this story.)
4. `DR`: `@enters_lane` and `guest` on `run_daily_review` (621). Refuse `paper` with `guest`. `store_root` (645) is `guest_lane.predictions_root()` for a guest (the thesis log, 1583, falls back to main's folder on None). `_review_gate` (351) takes the consumer name:
   `guest_review`. News availability (1836) `if not paper and not guest`. Weights, ledgers, dossier stay on the main path: their store is the guest's. The re-forecast call (1658) needs no new argument: it is inside the lane.
5. **The market label for a guest** (`DR` 710 to 758), changed from the first sheet: `label_recorded_for(day)` alone is not what main's reviews used on a day recorded unavailable, when they take the **kept** sticky label. Add a read-only
   `label_read_on(day) -> (label, why)` to `core/intelligence/regime/state.py`: when the state's last update is `day`, its label, with `why` = `unrecorded_reason(day)` if that day is not established, else "". A guest takes that label and puts `why` in `regime_kept_why`;
   with no state for the day it takes the raw label, as main does on a held day (`regime_kept_why` = the detector's `unavailable`). It never calls `update_sticky_regime` or `record_unavailable_day`, and its `prior_sticky_label` stays None, so `regime_flip` never fires for it (main fires it for one stock a
   day at most, B-283). Tests: an established day, an unavailable day (the kept label), an older day (raw), and the state file unchanged in all three.
6. `GF`: `@enters_lane` and `guest` on `generate_forecast` (467) and `regenerate_envelope` (653); `store_root` (488) as in 4 (the hints, 574); gate consumers `guest_forecast` and `guest_reforecast` (534, 755). Nothing reads consumer names back.
7. `base_orchestrator.py:725`: no `submit_shadow` inside the lane. The search comparison has one weekly budget an engine (PR-043, read to 18 Dec) and a guest's re-analyses would use main's.
8. `VerdictStore(ticker, sector, guest=False)`: pass `base_dir` to `PredictionStore` only when `guest` (tests replace that name with fakes that take two arguments).
9. `core/portfolio/books.py`: `main_reviews_daily() -> set[str]`, the enabled managed symbols whose cadence is not `weekly` (`log_buffer.get_active_tickers_with_sector`, as `promotion.due_for_review`); part C uses it too. In `pipeline.py`, for a guest only: `VerdictStore` (394) with `guest=symbol not in
   main_reviews_daily()`; `top_up_wait(..., analysis_before=)` (413); `EvidenceReader(score_records=, event_store=)` (350); the events of `review_pillars` (545). Small readers in a new `core/portfolio/guest_reads.py`: `get_latest_before` the newer of main's and the guest's row, `get_records` both, newest first, at most 90, and
   `load(symbol)` both event stores, each id once. For the main book and a member these arguments stay as they are today. A case written at the buy and `explain._company_inputs` stay on main's history (the shelf's dive is there).
10. Accepted: shared telemetry counts a guest's calls (model cost, data health, failed analyses on `GET /scheduler/status`); nothing there decides a trade. When main sells a stock a guest holds, the guest's own record of it starts that day.

**C. The job** (**"Next, part C" above replaces this** where they differ). New `services/scheduler/python/guest_book.py`, 20:00 IST Monday to Friday (after the 18:30 events and the 19:00 bhavcopy, before the 23:00 jobs): no guest, or no record of
main's review for the session, means `skipped`. For each guest holding the managed list does not review daily: the current cycle's forecast if missing (as `paper_lane.ensure_paper_envelope`; so no
monthly job), then the review; `no_forecast_row` is "not due". First of all, `feed.run_guest_event_feed()` (built in part A). One at a time, with a time budget after which the rest are "not started"; then the pipeline with `guests=True`. Add it to
`job_runs.JOB_IDS`, the architecture map, KT section 9.

**D. The operator script** `scripts/ops/open_guest_book.py`, dry run by default; the account by email from the environment or a prompt, never printed. Refuses the main book and
one with any holding, transaction, value point, cash or marker. Under the store's lock: one DEPOSIT of 1,00,00,000 (the deposit route's steps, `portfolio_api.py` 755 to 800),
`capital_in`, `cash_deployable`, `autopilot`, the marker. **Last, the two-book test of the whole day:** main's ledger, value points, digest, managed file, shelf re-dives and event plan are equal byte for byte
with and without a funded guest.

## Checked in this session

- **Cost (estimate, not measured):** a review costs a median $0.0189 (`config.yaml`, PR-035's read). Up to 25 guest-only stocks on 21 days is about **$10 a month**, at most $12 at 30 stocks, plus
  one full analysis per stock bought and per month. Still owed: the searches per review, and the length of one review from production's job record.
- **Messages:** every run sends the book's own account its alerts and the evening digest (`pipeline.py`, step 5); the morning brief, the weekly review and the index watch loop over every active
  account. To check before funding: that account's delivery settings.
- **No guest work needed:** the pre-open shock check reads the four native sectors' lists, not the managed list; the start-up self-heal and the monthly job follow the managed list, which stays main's.
- **Accepted differences:** market caches are shared (same facts, the first reader sets the time); a guest's lessons come from its own stocks only (learning is observe-only).
- **Found on the way, not this story:** B-283 (a regime flip re-forecasts one stock only).

Set aside: one managed list for both books (leaks 2 to 4 stay), and no reviews for guest stocks (free, but then it is not today's rules: the envelope-based
exits, TRIM and every ADD would never fire).

## Owed after the build

1. To check while building: what the nightly backup covers (does it take `data/guest`?), `record_archive` for a second scores file, the retention job.
2. Docs (KT, technical design, testing guide, module page), the map, the guarded suite, `autopilot.sh proof`, self-review, then `review_required` for a fresh session.
3. After acceptance and a push: dry run, funding, the baseline (day, Nifty 50 and Sensex closes), the watch `FRESH-1-W1` (30 and 60 sessions). The dry run and
   the funding need `railway ssh` (the CLI answered "Unauthorized" on 14 Dec); the connector reads logs but has not been tried for a script.
4. **Rollback:** switch the guest's autopilot off first, then roll the code back: an older build does not know the marker and would put the guest's
   holdings on the managed list at its next autopilot run.
