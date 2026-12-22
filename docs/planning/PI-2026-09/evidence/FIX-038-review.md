# FIX-038 — fresh-session review receipt

**Story:** [FIX-038](../stories/FIX-038.md), P0, "The price-history readers work on what Yahoo
returns: stops, the trailing stop, a case's price level". Profit-path step: **sell**. Lane:
**decision path** (STATE `review_lane`: when a holding is sold).

**Verdict: ACCEPTED** for revision `aae4a93`, merged into `main` as `998f50c`. No critical, high
or medium finding. Two low findings, written to [BACKLOG](../BACKLOG.md) as **B-121** and
**B-122**; one documentation gap fixed at acceptance (the testing guide's case 07-X). The replay
shows no first-run sale or trim, so by the card the push does not wait for the owner's word.

## Review context

- **Fresh session:** autopilot `1201-0703-p3`, code-server, Opus 5.5 at xhigh, Tue 1 Dec 2026
  from about 07:05 IST. It did not write the code; it read the card, the receipt and the diff,
  not the implementing chat.
- **Production:** nothing read, written, run, pushed or sent. GitHub CI for `origin/main`
  (`a1fab4c`) was already recorded green (run 46397978645).

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/FIX-038` | `aae4a93`, one commit on `0eac9b9` | same |
| `git diff 0eac9b9 aae4a93 \| sha256sum` | `7b1ee0a6…9830` (16 files, +627 −70) | same |
| `kt_manifest.py verify FIX-038-manifest.json --rev aae4a93` | review input `cb7d8fa4…917f`, 0 mismatches | 16 files, mismatches [] |
| Drift | `main` = `8dfce7f` (records only) | `main` added only `5ed8774` (this review's start record); no file in common with the branch. The merge `998f50c` holds the 16 files byte-identical to `aae4a93` (`git diff aae4a93 998f50c` on them is empty; the manifest verifies against `998f50c`) |

## The contract checked [code inspection]

1. **One shape, one place.** `get_price_history` now returns one level of columns
   (`one_ticker_columns`): one ticker, the ticker level goes; several, only the asked symbol's,
   else an empty frame and a WARNING. Every caller was read (`fetcher` technicals, seasonal and
   valuation; the pipeline; `cases._price_history`; the daily review's history and its close
   fallback; the forecast profile; the thesis reviewer; `close_verifier`; `results.py`'s series):
   the three that took the first column of a table read the Series as before.
2. **Complete sessions.** `atr_pct`, `compute_atr_pct`, `compute_technicals`, the valuation and
   `_last_bar_date` drop rows without a close (and, for the ATR, without a high or low);
   `peak_close_since` skips NaN. The ATR's previous close is the previous complete session.
3. **What sells, step by step.**
   - *The stop* (`decide`, `unrealised_pnl_pct <= -atr_stop_pct`): 3 × ATR(20) held in the mid
     bucket's 12–18%. It can only widen from the 12% floor, so it never sells earlier than
     before. No size reads it: `stop_pct` is read by the weekly email, `explain`, the narrator
     and the plain words only (searched).
   - *The trailing stop*: armed when the peak is 10% over the adjusted cost, fires when the close
     is `atr_stop_pct` below the peak. The peak is Yahoo's adjusted close from
     `trail_window_start`: the buy day, or the latest ex-date after it of a bonus, split,
     demerger or relisting the holding applied, or of a bonus or split row, an unread share-count
     row or a basis change on NSE's list from the day's sync. Kinds and dates match the stores'
     (`exit_shadow.SHARE_COUNT_KINDS`, `BASIS_KINDS`; ISO ex-dates compared as strings, as
     `cases.level_at_buy` does). Yahoo's dividend adjustment only lowers older closes, so the
     peak can read lower than the printed close (fires later, never earlier).
   - *The case's price* (`purchase_stop` → `invalidation_from`): unchanged code; the ATR to the
     buy day now reads. A retried price is a new case version written after the review's close,
     so `case_broken`'s price test can first fire on the second review after the deploy.
   - *Forecast and thesis*: the profile is told the real ATR (wider bands, lower later-day
     confidence, a larger static-fallback move); the thesis trigger is max(1.5%, 1.5 × ATR%) with
     the daily review's ATR, no second download. These are the designed rules, broken until now;
     the receipt quantifies them.
4. **Issue time.** The pipeline's history ends the day before the review (Yahoo's `end` is
   exclusive): the peak and the ATR are read from earlier sessions and compared with the
   session's NSE close. `purchase_stop` cuts to the buy day. The daily review asks `through` its
   own session, so a review of an older day no longer reads later sessions. The forecast profile
   still reads to today (L1).
5. **Missing data.** A short or unreadable history gives the floor and a WARNING; an empty
   download gives no peak (trailing off) and no volume ratio. Nothing raises into the review.
6. **The pin.** `pandas==3.1.1` is what production installs (MOD-2's probe 11); it requires
   Python 3.11 or later, which CI (`3.11`) and the image (`python:3.11-slim`) use; yfinance asks
   only `pandas>=1.3.0`. The box runs 3.1.1.

## Adversarial cases [local reproduction]

`analysis_data/fix038-review/test_fix038_review_cases.py` (ignored; 6 tests, no network, no
thread started: one ticker, `threads=False`), run from `tests/unit/` of a detached worktree of
`aae4a93`: **6 passed**. On the baseline `0eac9b9`: **5 of 6 fail**; R6 documents L1 and passes
on both.

| # | Case | Result |
|---|---|---|
| R1 | The real `yfinance.download` (its own `multi.py` assembly; only `Ticker.history` replaced, tz-aware index as Yahoo gives it): two levels from yfinance, one from the fetcher; ATR 5.00% (range 6 on 120), peak 120, stop 15% | passes; on the baseline the fetcher's frame keeps two levels |
| R2 | A 1:1 bonus ex **on the review day**, applied by the sync (cost 50), Yahoo's history to yesterday at 140 in old rupees, NSE close 68 | no peak (window starts today), HOLD; from the buy day the peak would be 140 and the stop would fire (51% under it) |
| R3 | A bonus only NSE's list has (the holding did not apply it); a dividend-only list | the window starts at the bonus; a dividend-only list leaves the buy day |
| R4 | `group_by='ticker'` order, (Ticker, Price) | the field level is found; closes read |
| R5 | A demerger the holding applied | the window starts at its ex-date |
| R6 | `_compute_forecast_profile(as_of=1 Sep)` | asks the history with no `through`: to today (L1) |

The implementation's 27 new tests on the same baseline: **26 fail**, as its receipt says; the
one that passes checks the stand-in's shape.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low, latent | `core/intelligence/rl/workflows/generate_forecast.py:365` | **The forecast profile's ATR ignores `as_of`.** `get_price_history(ticker, years=1)` reads to today, so a forecast or re-forecast for an earlier session (a review day caught up later) reads sessions after it. Until FIX-038 the ATR was 0 there, so nothing leaked; now the ATR, the band and the static move can. Production forecasts are made on their day, so none is affected today | BACKLOG **B-121**: pass `through=as_of` (FIX-038 added it). Promote when a forecast is made for a past session, or with B-113 |
| L2 | low, latent | `core/portfolio/advisor.py:201` (`peak_close_since`), `core/portfolio/plain_words.py:213` | **The trailing stop's peak is Yahoo's close, unchecked.** One bad Yahoo print after the buy becomes the peak, and the next review can sell on it; the review's close is checked against NSE's, the peak is not. None seen: no day's move over 30% in the 28 holdings' windows (the replay). The sale's words also say "its highest price since we bought it", which after a restart is since the bonus or split, and the figure is Yahoo's dividend-adjusted close, which can differ from the close the owner saw | BACKLOG **B-122**: take the peak from NSE's closes (FIX-034's price view) or refuse a peak no NSE close confirms; say "since <day>" in the words. Promote on a `trailing_stop_breach` whose peak is not an NSE close (`FIX-038-W1` checks each) |
| D1 | documentation | `docs/TEAM_TESTING_GUIDE.md` | No human case covered the volatility stop above the floor or the trailing stop's restart after a bonus, and the receipt did not say none was affected (REVIEW.md) | **Fixed at acceptance:** case 07-X, and FIX-038 in section 07's related list |

**B-113** names FIX-038 as a place to decide it. Decided here: the default stays (end = today,
exclusive), since the post-review readers want earlier complete sessions and today's row comes
without prices for hours (B-120); the daily review asks `through` its session. B-113 stays open
for the after-close forecast anchor, with FIX-037.

Checked, not findings: an "action of no known kind" on NSE's list restarts the window too (the
stop fires later, never earlier; as `level_at_buy` refuses on it). A split Yahoo has not
restated widens the ATR to the cap for 20 sessions (B-119, toward holding). The plain stop can
only widen. The daily review's empty download gives ATR 0 and the 1.5% floor, as before.
`setup_dev.sh` upgrades a laptop's pandas to the pin on its next full run (the receipt).

## Commands and environment

- `.stockai` Python 3.13.5, pandas 3.1.1, yfinance 1.3.0, hermetic suite settings; detached
  worktrees of `aae4a93` and `0eac9b9` in the session's scratchpad.
- New test file and reviewer cases on `aae4a93`: **33 passed** (27 + 6).
- Focused tests on `aae4a93`: the 98 test files that name the advisor, the fetcher, the daily
  review, the thesis reviewer, the forecast, the interpolator, the cases, the pipeline or the
  trailing stop: **3,840 passed**, 1 xfailed, 0 failed (87 s).
- Guards on `aae4a93`: `check_broad_except.py` OK (132 grandfathered); `check_watches.py` 46
  open (47 with `FIX-038-W1` on `main`); `check_deletions.py` OK (44); the map's `check.py`
  match; `check_kt_docs.py` errors [].
- **Not re-run:** the full suite. The implementation's guarded run passed on `aae4a93` (06:40
  to 07:02 IST: 8,994 passed, 5 skipped, 1 xfailed; browser 62 passed); the merge's code is
  byte-identical to it; the autopilot runner runs the full guarded suite on `main` before it
  pushes.
- **Not exercised:** Yahoo itself (no network); production's files; the 16:30 run end to end.
  These are the watch's.

## Documents

KT (`TECHNICAL_DESIGN.md`: the production row, the trailing stop's window), `AUTOPILOT_GUIDE.md`
(the stop and peak rows), `RL_DESIGN.md` (the volume ratio, the thesis ATR) and the M2 deep dive
describe the reviewed behaviour (read against the code). At acceptance: the M2 deep dive's
FIX-038 row says accepted, not deployed; the testing guide gains case 07-X.

## Acceptance

| # | Card acceptance | Verdict |
|---|---|---|
| 1 | Independent tests on the two-level shape: ATR 5% → 15% stop; a peak of 140 fires at 119 or below; a buy gets a stop price and an invalidation price | met (the implementation's tests, figures worked by hand; R1 on yfinance's own assembly) |
| 2 | A test fails if any reader in the table returns nothing for a healthy two-level frame | met (one test per reader; 26 of 27 fail on the baseline) |
| 3 | A bonus or split inside the holding window does not fire the trailing stop | met (restated and unrestated tests; R2 on the ex-date itself; R3, R5) |
| 4 | Forecast confidence at ATR 0 and at its real value; what the advisor would do differently | met (the implementation receipt's table and its reading of TRIM, SWITCH and ADD) |
| 5 | The market-cap bucket decided and recorded | met ([FIX-041](../stories/FIX-041.md), carded apart) |
| 6 | The replay in the receipt; no first-run sale without the owner's word | met (no holding sold or trimmed on the first run; the push need not wait) |
| 7 | Fresh-session review | this receipt |

## Production

Deploys with the runner's next push in a job-free window (none on 1 Dec, the 1st of the month),
so Wed 2 Dec from 00:10 IST at the earliest; the first review it runs is 2 Dec 16:30. Rollback:
revert the merge `998f50c` (every stop returns to the floor and the trailing stop is off again;
case versions written meanwhile stay). Records dated before the deploy day were computed with
an ATR of 0 (every stop the floor, the 1.5% thesis trigger, no volume ratio).

**Watch `FIX-038-W1`** (STATE `pending_production_checks`, `config/milestones.yaml`), read-only,
from the first weekday 16:30 IST review after the deploy (from 17:15 IST), deadline 10 sessions
later (16 Dec if deployed 2 Dec): from StockAgent, `railway ssh`, in `/app`, run
`analysis_data/fix038-review/w1_probe.py` with the deploy day (IST) as its argument. It opens
nothing for writing and prints counts only: the advice rows since (the stop's spread; the
`stop_breach`, `trailing_stop_breach` and `case_broken` rows), the cases opened before the deploy
(with a price, a stop price, still marked for a retry), the graded days with a volume ratio, and
the readers' WARNING lines in `app_logs` (tried on a fixture here, 1 Dec). **Pass:** at least
one advice row's stop above 12% and none outside 12–18%; 10 or more cases opened before the
deploy carry a price and none still says the ATR is unknown; no "ATR computation failed",
"peak close unread", "unknown shape" or "download holds" line; each `trailing_stop_breach` row
checked against NSE's closes (its peak a real close after the buy or the last change of basis;
B-122). The volume ratio is counted, not a pass rule (B-120). **Fail:** any of these missed; a
miss becomes a BACKLOG entry or a card.

## Production read, 22 Dec 2026: FIX-038-W1 (passed)

Pass, with the stop range read against FIX-041 (live 5 Dec, large companies 8 to 12%): 0 of the rows outside their size's own range; all five failure lines 0; no trailing stop has fired.

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.
