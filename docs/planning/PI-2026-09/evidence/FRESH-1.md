# FRESH-1 receipt — a second paper book on today's rules

Lane: decision path. Status: **in progress: analysis done, no code written** (autopilot `1214-1822-p9`, Opus 5.5, 14 Dec 2026, base `0cd27c34`).
No branch exists yet, no file outside the records changed, nothing in production was read or written.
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

## The design chosen

**The main list and every shared reader see the main book only; a guest-only stock is reviewed on the side.** Main's inputs are then what they
would be with no second book, by construction rather than by a check at each reader.

1. `autopilot_sales`, `no_longer_held`, `_portfolios_now`, `release_unheld` and the autopilot's promotions: the main book only. A guest's
   run never writes `managed_tickers.json`. First read FIX-032's two-user tests, which assert the opposite for members' hand edits through
   `portfolio_api.py` (lines 309, 433, 469) and `ui_data.py` (1264): decide and record what a member's own add or watch does.
2. Guest reviews are computed, not stored: guest holdings, less enabled managed entries, less what main holds, less main's own watchlist
   (source not `autopilot`). No file to keep in step. A guest stock left out because main watches it is named in the guest digest's `not_reviewed`.
3. Those reviews and the monthly forecast run **after** main's, with their own store root (a third mode beside `paper`: no shared ledgers, no weights,
   no regime writes, but re-forecasts on, which needs a root argument in `regenerate_envelope`). `VerdictStore` takes that root for a guest
   stock only. Their score rows must not reach main's readers (point 4 above): a lane mark on the row, or no row and a guest reader.
   Other callers of `get_active_tickers_with_sector` to place: `run_schedule.py` (4), `scheduler_api.py`, `server.py:149`, `feed.py:193`.
   SA-004's cohort record must count guest reviews apart, so a guest failure never reads as a main shortfall.
4. `tracked_symbols`: main held, main watched, shelf, then guest stocks. The pipeline runs main first.
5. **The switch without an account id in the repository:** a field in the book's own `portfolio.json` that says it follows the main book's
   `portfolio.overrides` entry. `parking.switched_on` and `deployment.breadth` take a user id today and need the portfolio.
6. **Script** `scripts/ops/` (dry run by default; account by email from the environment or a prompt, never printed): refuses a book with any holding,
   transaction, value point or cash; one DEPOSIT row of 1,00,00,000, `capital_in`, `cash_deployable`, `autopilot`, the rules field, under the
   store's lock. Reuse the deposit route's own steps (`portfolio_api.py`, about line 763). `seed_autopilot.py` is not the tool.

Set aside: one managed list for both books (leaks 2 to 4 stay), and no reviews for guest stocks (free, but then it is not today's rules: the envelope-based
exits, TRIM and every ADD would never fire).

## Owed, in this order

1. Branch `story/FRESH-1`. The two-book test first: main's trades, shelf re-dives, managed list, reviews' inputs and event plan are identical
   with and without a funded guest, for each of leaks 1 to 6; see each fail, then build the design.
2. **Cost, before switching on.** The card counts cases and narrations only. The larger part is the guest-only daily reviews (the full analysis on days it is
   not skipped, plus the feedback calls) for up to 25 stocks less the overlap with main. Read calls per review and the job's length from production.
3. To check: which emails and pushes a funded member book starts (`deliver` and `emit_alerts` in the pipeline go to that account).
4. Docs, the architecture map, the guarded suite, `autopilot.sh proof`, self-review, then `review_required` for a fresh session.
5. After acceptance and a push: dry run, funding, the baseline (day, Nifty 50 and Sensex closes), the watch `FRESH-1-W1` (30 and 60 sessions). The dry run and
   the funding need `railway ssh` (the CLI answered "Unauthorized" on 14 Dec); the connector reads logs but has not been tried for a script.
