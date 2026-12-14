# FRESH-1 receipt — a second paper book on today's rules

Lane: decision path. Status: **in progress: parts A and B (B1 the lane, B2 the pipeline's reads) built and committed on `story/FRESH-1`; C read and designed, not written; D owed** (design: autopilots `1214-1822-p9` and
`1214-1827-p10`; part A: `1214-2302-p1`; part B's code read: `1214-2315-p2`; B1: `1214-2319-p3`; B2: `1215-0003-p4`; C's code read: `1215-0101-p5`; all Opus 5.5, 14 and 15 Dec 2026). **Build the rest from the sheet, do not read it all again.**
Nothing is merged, pushed or switched on, and nothing in production was read or written for this story.

## Next, part C: the job, read and designed, not written (autopilot `1215-0101-p5`)

Every file it touches was read; **write the tests, then the code, from this, and read no file whole.** The branch has main merged in (`4ae13486`); no file changed.

**New `services/scheduler/python/guest_book.py`**, `run_guest_book_day(now=None, clock=time.monotonic) -> dict`, returning `job_runs.outcome(...)` or `skipped(...)`. In `scheduler.py`: a method `_guest_book_job` that calls it, and
`self._add_job(scheduler, func=..., trigger=CronTrigger(day_of_week="mon-fri", hour=20, minute=0, timezone="Asia/Kolkata"), id="guest_book_daily", name=..., misfire_grace_time=3600, coalesce=True, replace_existing=True)`, no switch (the marker is the switch). Its steps:

1. `books.guests_of(active_user_ids())` empty: `skipped("no guest book")`, nothing opened or written.
2. `session = trading_days_ago(now_ist().date(), 1)`, the session the 16:30 job reviews.
3. **Has the main book finished today?** Either (a) `log_store.job_run_rows("rl_daily_review")` has a row whose `scheduled_for` is today in IST, whatever its status (the row is written when the run ends, so a run in progress or killed by a deploy has none);
   or (b) the view's entry (`job_outcomes.load_job_outcomes()`) has `detail.review_date == session`, `detail.pipeline_status` other than None and `"not_run"`, and `finished_at` today in IST (a rerun by hand that ran the pipeline). Not enough alone: the start-up self-heal's
   record of the session (`not_run`), and yesterday's record of the same session (after a weekday holiday). **If not finished: `failed`, not `skipped` as the sheet said**, logged at ERROR, nothing run: a lost trading day of the book must not read as a healthy gate.
4. `feed.run_guest_event_feed()`, only when today is a trading day, as the main feed. Its `failed` or `partial` is a shortfall, never a stop.
5. **Reviews:** `books.guest_holdings()` less `books.main_reviews_daily()` (read once). Passed over when its own feedback log already has the session (`VerdictStore(sym, sector=, guest=True).load_feedback_log(cycle)`, own month and the month before; the main job does
   review again after a holiday). Else `run_daily_review(sym, session, sector=, guest=True)`, each in its own try, through `review_outcomes.classify`: `WROTE_FEEDBACK` is reviewed; reasons `no_envelope` and `no_forecast_row` are **not due**; the rest failed, with the reason. Nothing new
   starts after `portfolio.guest_review_budget_minutes` (new, 120; `settings.GUEST_REVIEW_BUDGET_MINUTES`): those are "not started".
6. **Then the missing forecasts of the current cycle** (`load_envelope(cycle_id_for(today))` is None): `generate_forecast(sym, sector=, guest=True)`, the same budget, each in its own try (`AnalysisUnavailable` and `InsufficientDataError` are "withheld", retried the next evening). After the reviews, not before as
   the sheet said: a forecast made tonight starts at the next session (`_trading_dates`), so tonight's review can never use it, and the reviews are what tonight's trades read. It still comes before the pipeline, which reads the new month's envelope.
7. `run_post_review_pipeline(session, guests=True)` always, also with nothing to review (a new book buys with no holdings); `ro.pipeline_status` and `ro.pipeline_shortfall`, as `_daily_review_job` does.
8. **Outcome:** `failed` when the pipeline raised or was malformed, or reviews were due and none was written; `partial` on any other shortfall; else `ok`. `expected` and `produced` are {"reviews", "forecasts"}; the note names what is missing; the detail holds the lists. Alerts under its own name
   `guest_book_daily`, never `daily_review`: `alert_job_zero_output`, and `alert_job_partial_output` only when at least 3 and over a tenth were missed (FIX-065's rule).

**Tests first**, `tests/unit/test_guest_book_job_fresh1.py`: run the registered job itself (`AutomobileScheduler()._scheduler.get_job("guest_book_daily").func()`) and read its record in the view. Reuse `world`, `_book`, `_mark`, `_h`, `_entry`, `_write_managed` of `test_second_book_fresh1.py`, `db` of
`test_job_runs_sa036.py`, and `review`, `forecast`, `_envelope`, `_files`, `_outside_the_lane` of `test_guest_lane_fresh1.py`. Main's record is written by the real `record_job_run` and `record_manual_reviews` (fix `job_outcomes._now`). Cases: no guest (nothing written); the five states of step 3 (no record, self-heal only, yesterday's after a
holiday: 14 Sep 2026 is one; a scheduled run today that failed; a hand rerun with the pipeline); the order of the calls; which stocks; a stock already reviewed; a first forecast (not due, then made); the budget (the rest not started, the pipeline still runs); one review raising;
the pipeline raising and short; none of the due written (the alert's name, main's record unchanged); the feed on a holiday; and one run with the real review and the real forecast, comparing every file outside `data/guest/`. Then take each guard out alone.

**Also:** `JOB_IDS` (28), `EVERY_JOB` and the count in `test_job_runs_sa036.py`; `curated/jobs.yaml` (module M5.6, as the files of `books.py`); `TECHNICAL_DESIGN.md` section 9 (the row and "27" twice), `PRODUCT_MAP.md` section 15, `modules/M1-platform.md` (the tree's 27 and the 1 h grace row; the measured "27 jobs registered" stays), `CODEBASE.md` line 68; the map's generator.

**Learned on the way:** a stock the main book buys gets its first forecast only on the 1st or at a deploy's self-heal, with its first row two sessions after the buy at the
earliest; the guest's, made the next evening, starts at that same session. A guest's job needs no self-heal of its own.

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
