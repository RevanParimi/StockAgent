# FIX-038 — implementation receipt: the price-history readers work on what Yahoo returns

**Story:** [FIX-038](../stories/FIX-038.md), P0, found by [MOD-2](MOD-2.md). Profit-path
step: **sell** (the stop, the trailing stop and a case's price level decide when a holding is
sold).

**Lane: decision path** (the card's: when a holding is sold). The change moves every stop, arms
the trailing stop, gives investment cases a price that the evidence exit rule sells on, and
changes the forecast's confidence and the thesis-review trigger the advisor reads. **Status
after this phase: `review_required`.** The next fresh conversation performs the hard review
from `REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1201-0620-p2`, code-server, Opus 5.5 at xhigh, Tue 1 Dec 2026
  from about 06:20 IST). Baseline **`0eac9b9`** (`main` with the in-progress record, on
  `aea3953`). **Revision for review: `aae4a93`** on `story/FIX-038` (local only, one commit).
  Only a fresh review's acceptance merges it.
- **Production:** read only, at the owner's standing word for read-only reads (CLAUDE.md
  section 9): three probes through `railway ssh`, 06:33 to 06:40 IST, between the 06:30 watchdog
  and the 07:30 macro feed. Nothing written, pushed, deployed, run or sent. About 40 Yahoo
  downloads (free); no paid call.
- Box check "nothing new" at the start; the daily health line for 30 Nov was already written.
  GitHub CI for `a1fab4c` (origin/main): green, recorded (run 46397978645).

## What was found

1. **The card's fault, reproduced** [local reproduction]. A frame built as yfinance 1.3.0's
   `download` builds it (`yfinance/multi.py`: concatenated under (Ticker, Price), levels swapped
   to (Price, Ticker), sorted): `advisor.atr_pct` 0.0 where the answer is 4.18,
   `peak_close_since` None where it is 140, `compute_atr_pct` 0.0 where it is 5.25, and a
   one-row frame breaks `get_seasonal_pattern` with or without the second level. Same on pandas
   3.0.6 and 3.1.1.
2. **A second cause, found by the replay** [measured]. With the columns fixed, the first replay
   still read **ATR 0 for 28 of 28 holdings**. Yahoo sends the newest session as a row **without
   prices** (volume only): at 06:33 IST on 1 Dec, 30 Nov's row had no open, high, low or close
   for all 12 held symbols asked, and for 28 of 28 in the replay; each frame had exactly one such
   row. A NaN last close makes `atr_pct` return 0, so fixing the columns alone would have left
   every stop at the floor. When the row fills in was not read (BACKLOG B-120).
3. **`get_price_history` ends the day before** [code]: Yahoo's `end` is exclusive and the
   fetcher passes today. The daily review's volume ratio fell back to the last row, so it would
   have read the previous session's volume as the session's.

## What was built

| Where | Change |
|---|---|
| `fetcher.get_price_history` | Returns **one level of columns** (`one_ticker_columns`): with one ticker the ticker level goes; with several, only the asked symbol's columns, else an empty frame and a WARNING (another instrument's prices are never read as this one's). New keyword `through` (the last day; default unchanged) |
| `advisor.atr_pct`, `price_interpolator.compute_atr_pct` | **Complete sessions only** (`dropna` on High, Low, Close); a short history and any failure log a **WARNING** (was DEBUG or silent) |
| `advisor.peak_close_since` | NaN closes skipped; failure at WARNING |
| `advisor.trail_window_start` (new), `build_signals(corp_record=)`, the pipeline | The trailing stop's peak is read **from the buy day, or from the latest bonus, split or other change of price basis after it**: the holding's applied actions (bonus, split, demerger, relisting) and NSE's list from the day's sync (its ratios, unread share-count rows, changes with no ratio) |
| `daily_review.session_history`, `session_volume_ratio` (new, from the inline block) | One download **through the review day**; the ratio only from the **session's own complete bar**, else none (an INFO line). The same history gives the thesis review its ATR |
| `ThesisReviewer` | The import of the removed `core.data.fetchers.price` is fixed; `should_review(atr_pct=)` takes the daily review's ATR, so no second download; an unread ATR is a WARNING |
| `generate_forecast._compute_forecast_profile` | An unread ATR is a WARNING (was `pass`) |
| `get_seasonal_pattern` | No `squeeze()`: one day of history gives `{}` instead of raising (B-18's `AttributeError`: technicals and valuation of a stock listed that day) |
| `compute_technicals`, `get_valuation_result`, `_last_bar_date` | Complete closes only; the as-of is the newest bar **with a close** (a newest row without prices made the current price NaN in the analysis's technicals) |
| `requirements.txt` | **`pandas==3.1.1`**, what production installs (was `>=2.2.0`; the build box had 3.0.6, now 3.1.1). A test fails when the installed pandas differs from the pin |

Not changed: the close checks (`close_verifier`, `_fetch_session_close`) and the results line,
which already took the first column; `get_verified_close` still reads a price-less newest row as
"no Yahoo close", so the forecast's base close falls back to NSE's, as before (B-120).

## Acceptance and where each is met

| Card acceptance | Where |
|---|---|
| ATR 5% gives a 15% stop (mid, balanced), on the two-level shape | `test_atr_of_5_percent_gives_a_15_percent_stop` (each range 5.00 on a close of 100, worked by hand) |
| A peak of 140 after the buy fires the trailing stop at 119 or below | `test_a_peak_of_140_fires_the_trailing_stop_at_119` (through `build_signals` and `decide`; 120 does not fire) |
| A buy gets a stop price and, inside the window, an invalidation price | `test_a_buy_gets_a_stop_price_and_an_invalidation_price` (stop 85.00, noise line 92.50, level 90 kept); `purchase_stop` reads only to the buy day |
| A test fails if any reader in the table returns nothing for a healthy two-level frame | one test per reader: ATR, stop, peak, purchase stop, volume ratio, forecast ATR, the profile told the real ATR, the thesis reviewer's ATR and trigger, the one-day seasonal pattern and technicals |
| A bonus or split inside the window does not fire the trailing stop | `test_a_bonus_inside_the_holding_window_does_not_fire_the_trailing_stop` (Yahoo not yet restated, and restated); `test_the_window_restarts_at_a_change_only_nse_lists`. With the restart switched off, the unrestated case fires (checked) |
| Forecast confidence at ATR 0 and at its real value; what the advisor would do differently | below, "Forecast confidence" |
| The market-cap bucket decided and recorded | below: **carded apart as [FIX-041](../stories/FIX-041.md)** |
| The replay in the receipt; no first-run sale without the owner's word | below, "The replay": **no holding would be sold or trimmed** by the changed rules |

## The replay (step 4) [measured, read-only, 1 Dec 06:33–06:40 IST]

`analysis_data/fix038/replay_probe.py` (output `out/replay2.txt`; the first run `out/replay.txt`
found cause 2): no product module imported (B-41); yfinance's own caches in a temporary folder,
removed; the fixed readers' steps on Yahoo's 1-year history for each holding, NSE's 30 Nov close
from production's daily file, production's `config.yaml` (mid bucket 12–18%, ×3, ATR 20, arm
10%, noise ×1.5, minimum hold 10, `exit_rule: evidence`; no `ADVISOR*` variable set).

- **28 holdings**, all resolved as `SYMBOL.NS`, all measured. **Stops:** 20 stay at 12.00%;
  **8 widen**, to 12.07%, 12.22%, 12.87%, 13.14%, 14.08%, 14.81%, 15.26% and 15.84% (ATRs from
  2.26% to 5.28%). No stop is tighter: the floor is the bucket's.
- **Stop breach:** none under either rule (the worst holding is 5.0% under its cost). None is
  sold by the old 12% and held by the fixed stop.
- **Trailing stop:** **1 armed** (peak 17.0% over cost, now 2.3% under the peak, **9.7 points**
  from its 12% trailing level); **none fires**. No holding has a bonus or split after its buy,
  and no day's move over 30% inside a window.
- **The 17 cases** marked for a retry, all of current holdings: **12 get a price** (inside the
  window); 4 stay without one because the level is at or below the stop price, and 1 because
  it is above the noise line. **None at or above the 30 Nov close**; the nearest is 4.8% under
  it. A retried price is
  written after the review's close and read from the next review day, so `case_broken`'s price
  test can first fire on the second review after the deploy.
- **Would newly sell on the first run: none.** So, by the card, the push need not wait for the
  owner's word. Prices move before the deploy: the first review after it is 2 Dec 16:30 at the
  earliest (push window 2 Dec 00:10–06:20 IST, after acceptance).
- Against MOD-2's figures from NSE's unadjusted files (9 wider, 3 armed): Yahoo's closes are
  dividend-adjusted, which lowers older peaks, and its ATR differs slightly. The code reads
  Yahoo, so these are the first run's figures.

## Forecast confidence (acceptance) [local computation]

`analysis_data/fix038/confidence.py`: `build_monte_carlo_paths` for 21 sessions, base
confidence 0.70, regime NORMAL; the band is `0.5 × ATR` (the static fallback's rule and the
default the model is told). The holdings' ATRs read 2.3% to 5.3%.

| ATR | Band | Day 1 | Day 21 | Mean | Trend (last − first) |
|---|---|---|---|---|---|
| 0% (today) | 0.10% | 0.700 | 0.644 | 0.672 | −0.056 |
| 2.3% | 1.15% | 0.692 | 0.557 | 0.618 | −0.136 |
| 3.4% | 1.70% | 0.682 | 0.508 | 0.584 | −0.174 |
| 4.0% | 2.00% | 0.676 | 0.481 | 0.566 | −0.195 |
| 5.3% | 2.65% | 0.663 | 0.422 | 0.527 | −0.241 |

What the advisor would do differently (code reading; it reads the mean and the trend of the
remaining rows): **TRIM** (a holding up 25% or more whose trend is −0.05 or lower) fires on more
days, mostly late in a month, when few rows remain (no holding is up 25% today: the best is
+14.4%). A **SWITCH** needs an EXIT first; then a lower mean confidence lets more shelf ideas
clear the 0.15 conviction gap, so more exits rotate into an idea instead of cash. ADD orders by
confidence. None of this reaches the first run: it starts with the envelopes issued after the
deploy (the 1st of the month's 09:00 forecast, or a re-forecast). With the static fallback the
monthly move also scales with the ATR (+4% at ATR 0, +6.1% at 2.3%, +10% at 4% or more, the cap).

## What else changes once the readers work (step 5), and how old rows are told apart

- **The forecast's path shape** is told the real ATR(14) instead of 0.00%, so bands widen and
  confidence falls as above.
- **Thesis reviews:** the trigger becomes `max(1.5%, 1.5 × ATR%)`. MOD-2 counted **149 of 648**
  reviews since 1 Oct that would not have fired: about a quarter fewer reasoning-tier calls and
  fewer confidence cuts (125 of those 149 cut confidence).
- **The feedback model's volume input** appears where the session's bar is complete at 16:30;
  with B-120's price-less rows it may often stay none. The first graded days after the deploy
  will show which.
- **Told apart by date:** every advice row, thesis review and feedback entry dated before the
  deploy day was computed with an ATR of 0 (every stop the bucket floor, the 1.5% trigger, no
  volume ratio). The deploy day goes in the watch row (below). No grading compares a stop or a
  trigger across that line.

## The market-cap bucket (decided)

**Carded apart as [FIX-041](../stories/FIX-041.md)** (P2, decision path, after FIX-040). Reason:
passing a market cap moves large caps' stops from 12% to 8% and small caps' cap from 18% to 22%:
a second, separate change to what is sold, with its own source to choose (`float_mcap_cr`) and
its own replay. Kept out so this fix's replay and review stay about the readers.

## Tests [local reproduction]

- **New:** `tests/unit/test_price_history_shape_fix038.py`, **27 tests**, every frame in
  yfinance 1.3.0's shape served through a stand-in for `yf.download` that keeps Yahoo's
  exclusive `end`; expected figures worked by hand. **26 fail on the baseline `0eac9b9`**; the
  one that passes checks the stand-in's own shape.
- **Existing tests near the change** (161 files that name the advisor, the fetcher, the daily
  review, the forecast, the reviewer, the interpolator, the cases or the pipeline): 5,384
  passed, 1 failed (the map guard, before the map was regenerated; 123 of 123 pass since). A
  first run found 36 failures: the thesis reviewer's import now works, so it
  downloaded prices in tests that never stubbed it; fixed in the code by passing the daily
  review's ATR (no second download in production either).
- **Guards:** broad-except OK (two baseline entries removed: handlers that are no longer
  silent), docs check no errors, architecture map regenerated and matching, watches OK,
  deletions OK.
- **Full suite** (`scripts/ci/guarded_suite.py`) on `aae4a93`: **PASS** (below).

## Documents

`docs/TECHNICAL_DESIGN.md` (the production row: fixed in the code, production keeps the floor
until the deploy; the trailing stop's window), `docs/AUTOPILOT_GUIDE.md` (the stop and peak
rows; every holding reads mid, FIX-041), `docs/RL_DESIGN.md` (the volume ratio and the thesis
ATR), `docs/modules/M2-data.md` (FIX-038's row and the shape paragraph). The PDF is not
rebuilt (AGENTS.md). Architecture map regenerated (`model.json`, `TREES.md`).

## Self-review [code inspection; not the fresh review]

- **Reader by reader** the frame each one gets is now one level, and every one that takes a
  last value uses complete rows. The close checks and the results line take a first column
  that is now the only one; `_extract` already dropped NaN.
- **The trailing stop** compares a Yahoo peak (dividend-adjusted, so a little lower: it fires
  later, never earlier) with the session's NSE close and the holding's adjusted cost. A basis
  change restarts the window, so a peak in old rupees cannot be read against new-rupee prices.
  On an ex-date that is the review day itself the window has no row yet: the trailing stop is
  off that day.
- **No new sale path:** the stop and trailing rules are unchanged; only their inputs work.

## Limits and what the reviewer should look at

- **A bad Yahoo print** (a one-day spike) would now become a peak and could fire the trailing
  stop. Not seen in the replay (no day's move over 30%); no guard added.
- **B-119:** a split Yahoo has not restated widens the ATR to the cap for up to 20 sessions
  (errs toward holding).
- **B-120:** when Yahoo's newest row fills in is unmeasured; the volume ratio may stay none.
- The replay's case prices follow `level_at_buy` approximately (dives on or before the buy day;
  no NSE list read), and its symbol resolution is the registry, the learned cache, then `.NS`
  (all 28 read `.NS`).
- **The pandas pin** makes the laptop's suite fail one test until `bash scripts/setup_dev.sh`
  installs 3.1.1.

## Full suite

`scripts/ci/guarded_suite.py` on `aae4a93`, 06:40–07:02 IST: **PASS**. Main step 8,994 passed,
5 skipped, 1 xfailed (406 s, peak anon 1,374 MB); browser step 62 passed (896 s, peak anon
1,936 MB, the map's galaxy suite); no process left behind. Start anon 914 MB, back to 910 MB
between the steps.

## Review input

- Baseline `0eac9b9`, revision `aae4a93` (`story/FIX-038`, local only, one commit).
- `git diff 0eac9b9 aae4a93 | sha256sum` =
  `7b1ee0a6395203dae020b0304cff1cf046fb271d75fc758fb7a9e1f79e8c9830` (16 files, +627 −70).
- Manifest [FIX-038-manifest.json](FIX-038-manifest.json) (16 files, git blob and SHA-256 per
  file): review-input SHA-256
  `cb7d8fa483d70e13e5f8a9b94710fd27470caf0e3ffdaa10ddabcb9bb319917f`;
  `kt_manifest.py verify … --rev aae4a93`: mismatches [].
- The probes and their outputs: `analysis_data/fix038/` (this box only; ignored):
  `replay_probe.py`, `shape_probe.py`, `confidence.py`, `out/`.

## Production watch (proposed, added with acceptance)

`FIX-038-W1`, read-only, from the first weekday 16:30 IST review after the deploy, deadline 10
sessions later: from the advice rows, counts only, the share of stops above the bucket floor
(pass: at least one, and every row's stop between 12% and 18%), any `trailing_stop_breach`
row (each one checked against NSE's closes: the peak is a real close after the buy or the last
basis change), the cases with a price after their retry (pass: 10 or more of the 17), the
graded days with a volume ratio (counted, not a pass rule: B-120), and no new WARNING line of
the readers in `app_logs` beyond short histories.
