# FRESH-1 receipt — a second paper book on today's rules

Lane: decision path. Status: **accepted by the fresh review ([FRESH-1-review.md](FRESH-1-review.md), autopilot `1215-0703-p3`, 15 Dec) and merged to `main` as `8380acaa`; production (step 3 below) after the push** (was: review_required on `story/FRESH-1` at `54fe00f6`) (design: autopilots `1214-1822-p9` and
`1214-1827-p10`; part A: `1214-2302-p1`; part B's code read: `1214-2315-p2`; B1: `1214-2319-p3`; B2: `1215-0003-p4`; C's code read: `1215-0101-p5`; C: `1215-0137-p6`; D's code read: `1215-0226-p7`; D: `1215-0302-p8`; closing checks: `1215-0401-p9`, `1215-0435-p10`, `1215-0521-p1` and `1215-0555-p2`; all Opus 5.5, 14 and 15 Dec 2026).
Nothing is merged, pushed or switched on, and nothing in production was read or written for this story.

## Next: the fresh review

A session that built none of FRESH-1 (Opus at xhigh), by [REVIEW.md](../REVIEW.md), on `story/FRESH-1` at `54fe00f6`, against main's `309245e8` (the review input below; diff against that commit, not against `main`, which moves with records). Not merged. On acceptance: merge to main, push in a window, then "Owed after the build", step 3. A finding: fix it on the branch with a failing test first, then the suite, the proof and a fresh review again.

## Review input (autopilot `1215-0555-p2`, Opus 5.5 at xhigh)

- Baseline `309245e8` (main), revision `54fe00f6` (`story/FRESH-1`, local only; main merged in as `dcb67bb7`, records only). `git diff 309245e8 54fe00f6 | sha256sum` = `115eab6c228d3cc04022f3d212d701a8d6db10e2e2e88a76b74e0721b541b113` (53 files, +4109 −326).
- Manifest [FRESH-1-manifest.json](FRESH-1-manifest.json): 53 files, git blob and SHA-256 per file; review-input SHA-256 `0b162dc208966bbef58c598a53e54331ac09e4af9c5569b34e247bb92cea5aa0`; `kt_manifest.py verify … --rev 54fe00f6`: mismatches [].
- **The full suite through the guard on `dcb67bb7` found one failure, fixed here.** Main step: 10,561 passed, 5 skipped, 1 xfailed (664 s, peak anon 933 MB). Browser step: 61 passed, 1 failed, the map's logic check "balls touch nothing, every dot stays in its own ball…": the new `core/portfolio/books.py` (M5) was drawn nearer M8's centre than its own (by 0.13; on main the closest file had 1.10 to spare). The galaxy pulls a file towards the modules that use it, and nothing held it on its own side of the plane halfway to a smaller neighbour. Not B-83's unnamed flake: it fails alone, every time.
- **The fix, `54fe00f6`** (`tools/architecture_map/viewer/src/lib/galaxy.js`, `keepIn`; the page rebuilt): a dot also stays wholly on its own side of every halfway plane. Test first: "a file its users pull hard still stays nearer its own ball than any other" (each ball gets new files used by every file of its nearest neighbour, one of 3,000 lines, then ten of 200) failed, then passed; the closest file now has 0.78 to spare. The developer map only, no product code. `autopilot.sh proof main..HEAD`: `proven 54fe00f66: fails without the fix, passes with it`; 1 fix, 0 not proven.
- **The full suite through the guard on `54fe00f6`:** **passed.** Main step 10,561 passed, 5 skipped, 1 xfailed (619 s, peak anon 924 MB); browser step 62 passed, the map's browser tests among them (1,192 s, peak anon 1,477 MB); verdict PASS.
- **Read first:** `core/portfolio/books.py` (the marker and what it answers), `services/data/stores/guest_lane.py`, `core/portfolio/guest_reads.py`, `services/scheduler/python/guest_book.py`, `scripts/ops/open_guest_book.py`; then the readers of every book in `core/discovery/shelf.py`, `core/portfolio/promotion.py`, `core/events/feed.py`, `core/intelligence/rl/workflows/daily_review.py` and `generate_forecast.py`, `core/portfolio/pipeline.py`, `services/api/routes/portfolio_api.py`; then the five `tests/unit/*_fresh1.py`.
- **Hard questions:** (1) with no marker on any account, is every main-book path as before (the two-book tests' controls)? (2) with a guest book, can anything it does write to or change a store, cap or list that decides the main book's buys, sells or sizes: predictions, scores, the verdict log, the managed list, the event plan, re-dives, the event feed's daily news count? (3) does the opening script refuse a book with any row, and does its dry run write nothing? (4) the API changes: who can read or change the guest book's data? (5) the rollback order (the folder first, then the code): does an older build really leave an archived folder alone?

## Closing checks, last reading (autopilot `1215-0521-p1`, commit `54eb398f`)

**Both map pages rebuilt.** The Atlas first refused to build: each new line of a rules tree must be a rule or set aside with a reason. "Is it a guest book?" (M5.6) is now a rule of the books; "guest=True" (M4.2) is aside, the same steps on files of its own. The map's guard and generators pass (200); `check_kt_docs.py`: no errors.

**Self-review of the whole diff, the product code, the five test files, the script and the documents: no finding.** What was asked again, and the answer:
- **Every reader of "all accounts", and every place that names the main predictions, scores or verdict-log path:** each skips guests, follows the lane, or is the main book's on purpose. The morning brief, weekly review and index watch serve each account, as designed.
- **A cap that could cut the main book's searches later in a month** (running main first would not help there): none. The monthly figures are only reported; the one count that stops searches is the event feed's daily one, and a guest's is its own.
- **The status page:** the job is not among the critical ones (`ops.witness.checks`), so a failed evening reads AMBER, never RED.
- **The tests** run the real stores, pipeline and job and compare files; each group has a control (a member without the marker, or the main book itself) that does change them.

**For the funding step, not in the cost estimate below:** the guest's event pass has a news count of its own, so up to 30 more Serper searches a trading day (half of `events.news_queries_per_day`, 60, as for any one run), one a guest-only stock at most.

**Not run:** the full suite, the map's browser tests, `autopilot.sh proof`.

## Closing checks, second half (autopilot `1215-0435-p10`, commits `1661c036` and `3071b6be`)

**Docs written:** technical design (section 6, "A guest book": what is shared, what is apart, how one is opened and ended; two rows in section 3's records table; section 9's row; the inspected revision moved to `1661c036`), product map sections 9 and 15, M5's page (sections 2, 5, 6), testing guide case 07-AC. `check_kt_docs.py`: no errors.

**The product code's diff read again whole. One leak found and fixed, test first (an eighth shared file, missed by all earlier byte comparisons because they stub the analysis itself):**
- Every analysis appends its model's verdict to `data/rl/verdict_shadow.jsonl`, and `shelf.with_model_verdicts` reads it back, by stock, day and score, for a shelf idea that kept no verdict of its own: it decides whether the main book may buy it. A guest's analysis with the same three could have refused such an idea
  or supplied a verdict it never had. The monthly learning evidence counts the file's rows too. In the lane it now goes to `data/guest/verdict_shadow.jsonl`, which nothing reads. The test in `test_guest_lane_fresh1.py` failed on the old code (the idea's BUY became unknown) and passes now; its control shows the main book's own second analysis still counts.
- **Every other file a real analysis writes, looked up (grep of `data/` paths in the analysis code), none a decision of the main book's:** `data/rl/analysis_failures.jsonl` (a count on the status page); `peer_profiles.json`, the OEM profiles and the symbol caches (market facts, shared on purpose); `data/logs` and `telemetry.db`.
  One caution: `scripts/backfill_score_history.py` (one-time, applied 16 Oct) copies `telemetry.db`'s runs into the main score history and cannot tell a guest's; do not apply it again while a guest book exists.
- The narration cache is shared, keyed by the stock, the verdict, its reasons, the regime and the day: the same words for the same case, as for any two accounts.

**Rollback corrected** ("Owed after the build", 4): switching the guest's autopilot off is not enough before an older build, whose event feed, re-dives and managed list read whatever its folder holds. Move the account's folder out of `data/portfolio/` first. Never delete the marker alone.

**Run:** the 18 test files that name the guest book, the lane or the verdict log, the import boundary, and the map's generators and guard: 1,006 pass; the broad-except guard passes. Not run: the full suite, the map's browser suites (one combined try stopped at 10 minutes, no result), `autopilot.sh proof`.

## Closing checks, first half (autopilot `1215-0401-p9`, commit `398ca3a9`)

**The three checks of "Owed after the build", 1: nothing to change.** Read in the code, and run once in a scratch folder with the app's own stores:
- **Nightly backup:** takes every file under `data/` but six named cache folders, so `data/guest/` and the marker go in. In the run the archive listed `guest/scores.db` as a database (copied and integrity-checked), `guest/events/runs.jsonl` and `portfolio/u/guest_book.json`, and left nothing out.
- **`record_archive` with a second scores file:** the guest's rows over the cap moved to `score_history_archive` inside `data/guest/scores.db`; the main book's file was untouched. What a guest forecast or ledger trim drops goes to `data/guest/archive/predictions/`, outside
  the folder its readers walk; its cold lessons go to `data/archive/guest/predictions/`, as the paper lane's do.
- **The retention job:** trims each account's own `value_history.jsonl`, the guest's too, at 400 points and keeps each point where the capital changed: the reads at 30 and 60 sessions and the deposit stay. It reads nothing in `data/guest/`.

**Self-review of the product code (the whole diff of `core`, `services`, `src`, `scripts`, `config.yaml` read), with every reader of "all accounts" looked up again. One finding, fixed:**
- The Sunday report's watch `FIX-028-W1` (`sold_out_leaves_managed`) read every account. A guest holding a stock the main book sold would have hidden an entry wrongly left on the managed list, a guest's own sale would have counted as a chance or been blamed, and a guest's broken file
  would have made the watch unreadable. It now skips guest books. Two tests in `test_production_watches_pr034.py`, both failed first; that file, the story's `test_second_book_fresh1.py` and the import boundary pass (118), and the map's model was regenerated and checks clean.
- **Read and left as it is:** the `sector_keys` check counts a guest's holdings (a nameless sector matters there too); index notices, the morning brief and the weekly review go to each account by design (its delivery settings are still to be read before funding); `identity_reconcile plan` lists a guest's positions too,
  as it should; the status page's "newest brief" takes any account's, as it already did.
- **Not read again in this session:** the test files, except the two-book days.

## Part D, built: the script and the two-book days (autopilot `1215-0302-p8`, commits `d77d5380` and `27ecf02f`)

**D1, `scripts/ops/open_guest_book.py`**, as designed by `1215-0226-p7`: the account by `GUEST_BOOK_EMAIL` or a prompt that does not echo; a dry run unless `--apply`; every reason against it named, exit 2 and nothing written; the baseline is each index's own close of the session the first 20:00 run values;
then, under the book's lock and after the checks run again, the marker, one DEPOSIT row, and the cash with the autopilot on and the main book's risk profile. Exit 1 if a write fails: no cash, and what is left is named.

- **Tests:** `tests/unit/test_open_guest_book_fresh1.py`, 40, written first (the first failed for want of the script, the rest need it too). Every refusal runs both ways and compares every file on the disk. **Guards taken out alone, 29: 26 caught.** Of the other three: the main book's account under a member role had no case
  (added, caught now); the step over a weekend changed no answer (removed; a Sunday case added); the third only saved twice, which breaks nothing.
- **Changed from the design:** it also refuses while the main book's buying rules are off or its file is unreadable (the book would be funded and never buy), and an `owner` under any id. It does not call `reconcile`, whose log line would print the account's id; a test does. An account Atlas does not list is checked by a read-only read of `atlas.db`.
- **A dry run writes nothing about any account**, but like any process of the app it keeps a console log (`data/logs/console`) and counts its two index reads (`data/telemetry.db`).

**D2, `tests/unit/test_two_book_days_fresh1.py`**, 2 tests, 4 s: Tue 14 to Fri 17 July 2026 lived in two copies of one folder at one frozen clock: the real 16:30 pipeline, the real 18:30 feed, the registered `guest_book_daily` with the real review and forecast, then Saturday's inputs. The guest is opened by D1's script.
**Every file outside the guest's own is the same, byte for byte**, and so are the sales, the stocks no longer held, the re-dives and the event plan. The guest bought 6 ideas (3 that main never held), sold one main never held, and had 3 stocks forecast on Wednesday and OLD reviewed on Friday.

- **The control:** an ordinary member with three of those stocks changes the managed list, the event record and all four of Saturday's inputs.
- **Guards of parts A to C taken out alone, 12: 11 caught.** The 12th (the managed list reading every book) needs a guest that already holds what main sells; part A's `test_the_main_books_sale_is_released_while_a_guest_still_holds_it` covers it.
- **Not in these days:** the main book's own reviews (a leak would show in the files they read, which are compared), opening cases and narration (off: they call the model), Atlas.
- **Left out of the comparison:** the logs and counts (`data/logs`, `data/telemetry.db`) and the write log of the accounts database, which differs between two runs with no second book too.
- **Run:** the story's five test files, the map's generators and guard: 327 pass; the broad-except guard passes. Not run: the full suite, the map's browser suite (it fails: pages owed), `autopilot.sh proof`.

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

1. Checked on 15 Dec ("Closing checks, first half"): the nightly backup, `record_archive` with a second scores file, the retention job.
2. Docs (KT, technical design, testing guide, module page), the map, the guarded suite, `autopilot.sh proof`, self-review, then `review_required` for a fresh session.
3. After acceptance and a push: dry run, funding, the baseline (day, Nifty 50 and Sensex closes), the watch `FRESH-1-W1` (30 and 60 sessions). The dry run and
   the funding need `railway ssh` (the CLI answered "Unauthorized" on 14 Dec); the connector reads logs but has not been tried for a script.
4. **Rollback** (corrected 15 Dec): move the account's folder from `data/portfolio/` to `data/archive/`, then roll the code back (technical design, "A guest book", "Ending one"). An older build does not know the marker and would count the guest's
   holdings in its event feed, re-dives and managed list, the autopilot off or not.

## Production (19 Dec 2026, autopilot `1219-1057-p1`)

- **Delivery settings first:** one member account (made 11 Oct); it has an email on file and no push subscription. The
  morning brief and weekly review already went to it, so funding adds no recipient; they now carry this book.
- **Dry run** (in the container, the email looked up there and never printed): the book empty; one deposit of
  Rs 1,00,00,000 dated 19 Dec, autopilot on, risk profile balanced (the main book's).
- **Funded** with `--apply` about 11:02 IST at the owner's beta grant (CLAUDE.md section 9): "Opened".
- **Baseline:** session 18 Dec 2026, Nifty 50 25,728.55, Sensex 83,654.40.
- **Left (`FRESH-1-R1`):** a day's buys seen, from Mon 21 Dec after the 20:00 IST run, and the main book's as before.
  `FRESH-1-W1` reads at 30 and 60 sessions from 18 Dec (about early February and mid March).

## Production read, 22 Dec 2026: FRESH-1-R1 (passed)

Pass. Funded once, baseline recorded; the first run (21 Dec 20:00, job ok) bought 5 stocks and the index fund, 50% invested as RISK_OFF asks. The main book made no trade that day, so trading beside a live guest book is seen for one run without a trade only. FRESH-1-W1 goes on.

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.
