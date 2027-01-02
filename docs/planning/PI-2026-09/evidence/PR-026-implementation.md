# PR-026: replay the fixed rules on past years (receipt and build sheet, 2 Jan 2027)

Lane: **decision path** (its answers will change rules; fresh-session review). Status: **accepted by a [fresh review](PR-026-review.md) on 2 Jan 2027 at `022b34cf` and merged; the weights question answered: no gain shown, the weights stay**.
Sessions: autopilot 0102-1218-p9 (the design, base `34e3676c`) 0102-1224-p10 (the fetch started, the live code read) 0102-1229-p11 (the script and its tests) 0102-1247-p12 (real screens, the live comparison) 0102-1303-p13 (the gap explained) and 0102-1315-p14 (holidays, the run, documents), all Opus 5.6.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| PR-026 (done) | replays the fixed rules over past years, without the AI's verdicts | a rule change waits months for live trades; the live weights were never tested on the whole market | the live rules' replay since 16 Nov lands near the live book, and the weights question gets one of its written answers | 0.68 points from the live book over 32 sessions with its top-ups and switches given (1.96 without); the question's answer over 282 weeks: no gain shown, the weights stay |

## What was measured before designing

| Fact | Figure |
|---|---|
| Price files in production (`data/market_cache/bhavcopy`) | 550 sessions, 11 Oct 2024 to 1 Jan 2027, 110 MB; NIFTYBEES is in them |
| First session with a momentum signal (needs 252) | 14 Oct 2025, so 64 weekly screens, 57 with a 30-session result |
| Those 57 weeks cut at two thirds | 17 Oct 2025 to 3 Jul 2026, then **10 Jul** to 13 Nov 2026 |
| NSE's archive from this box | answers for 16 Mar 2020, 15 Mar 2021, 15 May 2023 (`bhavcopy.fetch_day`) |
| Past bulk and block deals | answer (`bulk_block._fetch_window`, March 2025: 1,400 rows, both kinds whole) |
| Industry of each company | NSE's `ind_niftytotalmarket_list.csv` (Industry, Symbol, ISIN) answers |
| Regime in the book's digests, which start 16 Nov | RISK_ON 21, NORMAL 7, RISK_OFF 4 |
| Recorded dives (`dives.jsonl`, rows `dive`) | 294 from 18 Jul to 26 Dec, each with verdict, conviction, sector; the band and invalidation only on the 142 from 28 Nov (101 BUY). The 152 before have none (78 BUY) |

**The card's "last third decides" cannot decide this question.** The idea (more momentum) came from the screens of 10 Jul to Nov 2026
([why](LEARNING-2026-12-29.md)), and the last third is those same weeks. It would confirm itself. So the weeks the idea has
never seen decide, and older history is fetched, since the 38 earlier weeks are only about 6 windows that do not overlap.

## The pass rule, written before any run

Two fixed versions, nothing tuned:

| Signal | A, live | B, candidate |
|---|---|---|
| momentum | 0.30 | 0.60 |
| delivery_surge, volume_breakout, bulk_block | 0.15 each | 0.05 each |
| high_52wk_rs, insider_buying | 0.10 each | 0.10 each |

A signal with no history (insider buying; bulk deals unless fetched) is dark in both and the rest renormalise, as live does.

- **Clean weeks:** every weekly screen whose 30-session result ends before 10 Jul 2026. Weeks from 10 Jul on are shown, never counted.
- **Measure:** each week, the mean return of the version's best 45 stocks (`deep_dive_count`) that pass the price-file gates, from the
  open of the first session after the screen. The lead is B less A, in points. Ties count at their average rank.
- **B passes** only if all hold on the clean weeks: mean lead at 30 sessions at least +0.5 points with t 2 or more (Newey-West, 6 lags);
  mean lead at 10 sessions above 0; the 30-session lead above 0 in at least two thirds of the calendar years; and in the book
  replay B ends above A after costs with a worst fall at most 5 points deeper.
- **B is worse** if the mean lead at 30 sessions is below 0 with t -2 or less. Anything else: **no gain shown, the weights stay**.
- Fewer than 150 clean weeks (the older history could not be fetched): **too few to decide**, whatever the figures.
- A pass changes no weight. It goes to PR-014-R2 (11 Jan 2027) as a proposal for a reviewed commit.

## Build sheet

One read-only script, `scripts/rule_replay.py`, in the manner of `scripts/screen_cut.py` (no bytecode, `--root`, `--json`, prints only),
with `tests/unit/test_rule_replay.py`. It calls the live rules; it copies none it can call.

1. **`History`** holds the day files and a clock. Any read of a session, a corporate action or a deal dated after the clock raises
   `LookAhead`. The clock only moves forward; a fill moves it to the next session first, then reads that open.
   Ratios: cumulative factor per stock, so prices as of day S use only actions ex on or before S.
2. **Weekly screen** on the last session of each ISO week: `price_view.read_view(window, actions, as_of)`, `universe.build_universe`,
   `signals.compute_signals`, then the blend of `screen.run_screen` (rank pct, 0.5 for a missing rank, renormalised). 260 sessions are
   enough (momentum reads 252 and the change before); check one week against 550. Raw ranks are computed once a week and reused by every version.
   `guards.apply_guards` asks the network, so use its price-file gates only (as `missed_risers.floors_out`; `guards._upper_circuit_streak`).
   Dark and said so: surveillance, free float, pledges.
   A stock today's listing does not know is **kept** (a delisted company) and counted; one listed as a fund, trust or other is left out.
3. **Ideas:** the best `ideas_per_week` (7, PR-035's read) candidates neither held nor made an idea in the last 30 days. Bands from
   `deep_dive.entry_levels` at the screen's close, rescaled for the version's width. An idea is not bought after 30 days
   (`redive_after_days`) unless screened again. `--ideas recorded` uses `dives.jsonl` BUY rows with their own conviction and band.
4. **Each session S:** exits by `advisor.decide` with `exit_rule="evidence"`, forecast fields neutral, `ExitEvidence` holding the
   invalidation price (after 10 sessions), stop from `advisor.atr_pct` and `compute_stop_pct`, bucket "mid" (live's own fallback when
   the market cap is unread). Buys: `sizing.entry_check`, `deployment.target`, `stop_reason`, `sizing.size_buy`. All decided on S's close and
   filled at the next session's open with `costs.trade_costs`; a buy the cash no longer covers is cut. Idle cash in NIFTYBEES (`parking.units_to_raise`, `units_to_buy`).
5. **Holdings through actions:** a bonus or split by `Holding.multiply` on its ex-date, the peak and band with it. A break no ratio converts
   (`price_view` mark with `breaks`) keeps the holding's value that day, counted. A stock with no row for 20 sessions is sold at its last close, counted.
6. **Rule set** from a small JSON file: weights, band below and above, stop multiple, new positions a day, sector cap, ideas a week. An
   unknown key is refused. `core.config.settings` is a module, so a context manager sets the live names and always restores them.
7. **Regime:** the recorded label where there is one, else NORMAL, with the count of assumed days.
8. **Output** per version: return against NIFTYBEES bought once, worst fall, turnover, costs, trades, n, first and last day, the
   darks, and "rules only; the analysis is not replayed".

**Tests first:** a read one day ahead raises; changing every price after day S changes no decision up to S; the blend equals
`run_screen`'s on one fixture with its network seams stubbed (this catches a later change of the live blend); a hand-worked buy, stop and trailing stop
with costs to the paisa; a split on a held stock changes no value and fires no stop; a delisted stock stays in the history; settings are restored after an exception;
an unknown rule key is refused; nothing is written under the root; the rule's verdicts at their edges.

**Not replayable, so the live comparison must explain it:** TRIM, ADD and SWITCH (they read forecasts), news and filing exits, the analysis itself.
Live comparison: 16 Nov 2026 to 1 Jan 2027, recorded dives and regimes, starting from the book on 16 Nov; dives before 28 Nov are in `dives.jsonl`
without a band: give them `entry_levels` at their screen's close, and count them.

## Data, all read only

- Production's copy, in `/tmp/claude-1000/s/702831449996/scratchpad/prod/data` (price files, NSE's action list, listing, screens, dives,
  deals, and the owner's paper book: never print or commit its rows). If the box restarted, copy it again (`railway ssh`, read only).
- Older history, started 2 Jan 12:26 by session 2, detached: `/tmp/claude-1000/s/702831449996/scratchpad/older/` (`bhavcopy/<day>.parquet` from 1 Jan 2020
  to 10 Oct 2024, `corporate_actions.json` 2020 to 2 Jan 2027 with 16,324 rows, `listings.json`, `deals.json`, `missing.json`; `fetch.done` at the end;
  log `../fetch_older.log`). The script is in the git-ignored `analysis_data/pr-026/fetch_older.py`: run from an empty folder named `older` in a scratchpad,
  it skips what is there. `missing.json` should hold only NSE's holidays, about 15 a year.

## Session 2, 2 Jan (autopilot 0102-1224-p10): the live code read, no code written

Read whole: screen, price view, signals, universe, guards, sizing, parking, `Holding`; in part: `entry_levels`, costs, `decide`, `_deploy_idle_cash`, deployment, the fetchers. What the builder needs of it:

**Changes to the parts above**
- **Kinds of old symbols (part 2).** Today's listing first, then the newest month in `listings.json` that has the symbol, else kept and counted as unknown. Why: a
  liquid fund that has left the listing has almost no volatility, so it would top the momentum rank and decide for B.
- **A stock that stops trading inside the 10 or 30 sessions** ends at its last close, counted. Left out, the delisted would vanish and only survivors count.
  A change no ratio converts (`basis` differs) has no return: left out, counted.
- **The peak (part 5)** is not converted at a split: live gives it up and starts again on the ex-date (`advisor.trail_window_start`, FIX-038). Do as live does.
- **Dividends** are counted for no stock, while NIFTYBEES keeps its own inside its price. It hurts A and B alike against the index: say so in the output.
- **The returns are a second pass** with a `History` of their own: they read later days on purpose, and the clock of the decisions never moves back.

**Live code, as it is**
- `from core.config import settings` gives the module `core/config/settings/__init__.py`, a star import of `backend/shared/config/settings/base.py`. The rules read the first,
  so the context manager sets the names there: `DISCOVERY_SIGNAL_WEIGHTS`, `ADVISOR_STOP_ATR_MULT`, `ADVISOR_MAX_SECTOR_PCT`, `AUTOPILOT_DEPLOY_MAX_NEW_PER_DAY`.
  The band's 0.97 and 1.02 are written in `entry_levels`, so a width is rescaled from the close.
- `decide(signals, holding, "balanced", exit_rule="evidence", evidence=ExitEvidence(sessions_held=n, invalidation_level=x))` with `AdvisorSignals` defaults sells only on
  `stop_breach`, `trailing_stop_breach` and `case_broken`; TRIM and ADD cannot fire. Loss: `Holding.unrealised_pnl_pct(close)`.
- `advisor.atr_pct` wants columns `High`, `Low`, `Close`; `deep_dive._atr_pct` wants the store's own names.
- The live day: sells by symbol; then new positions, conviction down and symbol up, asking `stop_reason` before each; each buy sized by `size_buy(..., spare=<parked units' net>)`,
  index units sold first; last, units toward `parking.target(...)`, pure. `deployment.breadth("primary")` holds the owner's book's settings.
- `floors_out` refuses a symbol the listing does not know: pass `listing=None` and check the kind apart.
- `sort_values` in the live blend is not stable on ties: the test against `run_screen` compares composites, and order only where they differ.
- `deals.json`: `"<first>:<last day>"` to `{"deals": [...], "kinds": {...}}`. Block deals of a month with a single day's rows are "not whole"; take the 29 days to the run day, put
  them in the view's basis (`deals_in_basis`), and light the signal for A and B alike where the bulk rows are whole.
- `read_view` reads the whole action list each time: time one week before running 300, and pass it only the rows inside the window.
- Regime: 31 of the 32 digests from 16 Nov have `deployment.regime`; 23 Nov has none, though positions opened that day.
- Not replayed either: the shelf's 6 ideas a sector and 45 in all. Of the ledger since 16 Nov, ADD is 28 rows: the largest known gap to explain.

## Session 3, 2 Jan (autopilot 0102-1229-p11): the script and its tests

Branch `story/PR-026`, commit `25982475`: `scripts/rule_replay.py` and `tests/unit/test_rule_replay.py`, 44 passed (run alone, 2 minutes; the full suite has
not run). Parts 1 to 8 of the build sheet are built but for `--ideas recorded`. No figure of the question has been seen: the script has only run on made-up prices.

**Choices made while building**
- The clock has two steps a day: at the open only that session's opens are readable, so a fill cannot see its own day's close.
- Orders are planned on a copy of the book at the close, as live's `_deploy_idle_cash` does, so each buy sees the caps the one before it left. An order for a stock
  with no trade next session is dropped and counted; the rules decide again that day.
- A bonus or split between the order and its fill changes the number of shares ordered, not the money.
- The 30-session result is the close of the 30th session after the screen, bought at the first one's open. A stock with no open that day is left out, counted.
- Tied scores share their average rank, so a tie across rank 45 leaves those stocks out of both versions alike.
- A company outside NSE's industry list is a sector of its own. NIFTYBEES is never an idea.
- Versions given by file get figures and no verdict: the pass rule was written for the weights question alone.

**Owed by the builder, in order**
1. `industries.csv` (columns Symbol, Industry) in the `older` folder: NSE's `ind_niftytotalmarket_list.csv`, from niftyindices.com's IndexConstituent folder. Without it the sector cap never binds.
2. Speed: `walk` filters 45 day files twice a session. Two tests take 47 s and 34 s; time a real month before the whole run.
3. The live comparison, tests first. The start book is built from `transactions.jsonl` rows before 16 Nov (`Holding.add_lot`, `sell`, NSE's ratios between rows,
   checked against `holding_qty_after` and `cash_after`); `Book` already takes `portfolio`, `levels_held`, `peaks` and `flows` (the deposit). Ideas are the BUY rows of
   `dives.jsonl`, each readable from the first close after its `logged_at`; a later dive that is no BUY removes the idea; the dive's own sector and conviction; dives
   from 30 days before the start too. Peaks by `advisor.peak_close_since`. Set against `value_history.jsonl` by chained daily return, the deposit taken out.
   Print percentages and counts only. Live since 16 Nov: 29 DEPLOY, 28 ADD, 2 SWITCH buys, 9 exits, one sale by hand: ADD and the hand sale are not replayed.
4. The run, the documents (KT section 13, testing guide, PRODUCT_MAP), map and Atlas, proof, self-review of the whole diff, the suite in the clean copy.

Not checked yet: the script's figures against a real week's stored screen (`data/discovery/screens`), a good first look at real data before the whole run.

## Session 4, 2 Jan (autopilot 0102-1247-p12): real screens and the live book

**Against the 26 stored weekly screens** (production's copy, `older/deals.json`): on the five screens since 1 Dec the ranks of momentum, delivery, volume and the
52-week high are the live ones to four decimals, for all 60 candidates, and the universe has the same size. Before December they differ by up to 0.12, probably because the live screen's own
code and listing have changed since. Bulk deals match on 4 and 24 Dec; on 11 and 18 Dec 3 and 4 stocks differ by more than 0.1 (1 Dec not traced), probably deals NSE added after the live read.
Of the best 60, 43 to 49 are live's. Of the 47 others on 11, 18 and 24 Dec, 42 were turned down by the checks that are dark here (surveillance, pledges, float).

**Two rules were not as live has them, now they are** (tests failed first): a holding keeps its idea's invalidation price only inside `cases.purchase_window` (above the
stop, at or under 1.5 ATR below the buy); an idea made before a sale does not buy the stock back (`shelf.resale_wait`). Also: ideas over 30 days old are dropped, so a long
run does not follow every stock it ever liked, and a day's filtered rows are kept between reads. About 12 s a month on a quiet box, 35 s on a busy one.

**`scripts/rule_replay_live.py`** (7 tests), first run, 13 Nov to 31 Dec 2026, 32 sessions. Idle cash in the index from 1 Dec, as live; NIFTYBEES +0.5%.

| Book | Return | From live | In stocks | New positions | Of live's 29 | Same day |
|---|---|---|---|---|---|---|
| live | -2.95% | | 72.7% | 29, and 2 by switch | | |
| its own trades, at the next open | -3.38% | -0.43 | 69.8% | 31 | 29 | 29 |
| the rules, its top-ups and switches given | -0.21% | +2.74 | 64.7% | 35 | 13 | 4 |
| the rules alone | +0.13% | +3.07 | 59.6% | 35 | 13 | 4 |

- The starting book is worth what the record says (0.000% apart) and every ledger row's share count was met, so the accounts are right.
- Row 2 is the fill a session later; two top-ups and one exit of 31 Dec fill after the last day.
- Rows 3 and 4 buy other stocks than live did, from the same dives: explained and corrected in session 5.
- 76 ideas had no recorded band and got the live one from their day's close. 32 sessions say nothing about which book is better.

`industries.csv` is in the `older` folder (751 companies).

## Session 5, 2 Jan (autopilot 0102-1303-p13): why the rules bought other stocks, and holidays in the price files

Commit `3b0d34d8`, 58 tests pass (48 and 10; the full suite has not run). **Cause:** the replay offered every dive rated BUY. Live buys only from its
shelf, which turns away a full sector and a weaker idea (3 a sector and 20 in all until 18 Nov, then 6 and 45). All 29 of live's new positions were on it.
Three inputs are now read from the record, each with a test that failed first; none was chosen by its result:

- the ideas come from the shelf's own log (`shelf_events.jsonl`), each with its dive of that day;
- 16 and 17 Nov run under the settings of those days (2 new a day, a twelfth each, at most 15: PR-036 came on the morning of 18 Nov);
- a stock live turned down for what no price file holds (surveillance, no named sector) is turned down here, from the day's digest.

| Book | Return | From live | Widest on a day | In stocks | New positions | Of live's 29 | Same day |
|---|---|---|---|---|---|---|---|
| live | -2.95% | | | 72.7% | 29, and 2 by switch | | |
| its own trades, at the next open | -3.38% | -0.43 | 0.46 | 69.8% | 31 | 29 | 29 |
| the rules, its top-ups and switches given | -2.27% | +0.68 | 0.72 | 68.4% | 30 | 26 | 24 |
| the rules alone | -0.99% | +1.96 | 1.96 | 65.4% | 34 | 27 | 23 |

**Each position that still differs** (row 3): one bought on 16 Nov has a dive on record without its verdict (its row was rebuilt from the shelf's log), so it is
no idea here, and two others come a day early in its place. Two bought on 27 Nov were not on live's list that day; why was not kept before 14 Dec (PR-019), and
PR-047's rule began about then. They fill the 30 places, so live's two of 30 Nov find none. Row 4 is without live's 28 top-ups, which read forecasts.
"Lands near the live book" is **met for row 3**; row 4's 1.96 points were not split further. A shelf drop on a weekday counts from the next close.

**Holidays in the price files, found before the run.** NSE's archive answers a holiday with the session before it, and `bhavcopy.fetch_day` writes the day asked
for on it. 63 of the 1,250 older files are such copies (symbol, close and volume all equal), and 2 of production's 550 (20 Nov and 25 Dec 2024, [B-446](../BACKLOG.md)).
Each would be a session that never was. 1,250 less 63 is 1,187, about what was expected. **They must be left out before the question is run.** Done in session 6.

## Session 6, 2 Jan (autopilot 0102-1315-p14): holidays left out, and the question's answer

**Holidays.** `holiday_files` leaves out a day whose stocks, closes and volumes are all the session's before it, and the report counts them: 65 of 1,800
files, 1,735 sessions left, 245 to 252 a year (8 Aug 2022 is the one real session NSE's archive would not give). The test failed first. The live comparison's
figures are the same to the last digit, as they should be: both of production's copies are from 2024.

**The run** (once, 26 minutes, on `a8895ef8`; 31 Dec 2020 to 1 Jan 2027, 314 weekly screens of 1,215 to 2,190 companies). Output kept in the git-ignored
`analysis_data/pr-026/question-2027-01-02.json`.

**Verdict by the rule written before the run: no gain shown, the weights stay.**

| The rule asked of B (more on momentum), on 282 clean weeks | Needed | Found | |
|---|---|---|---|
| mean lead over A at 30 sessions | +0.5 points or more | +0.32 | not met |
| its t value (Newey-West, 6 lags) | 2 or more | 1.47 | not met |
| mean lead at 10 sessions | above 0 | +0.02 | met |
| years ahead | two thirds | 4 of 6 (2021 +0.80, 2022 -0.07, 2023 +0.59, 2024 +0.52, 2025 -0.55, 2026 +1.04) | met |
| B's book less A's at the end | above 0 | -6.2 points | not met |
| B's worst fall deeper than A's by | 5 points at most | 7.0 | not met |

| Book, 31 Dec 2020 to 9 Jul 2026 | Return | A year | Worst fall | Buys | Turnover a year | Costs |
|---|---|---|---|---|---|---|
| A, the live weights | +231.4% | +24.2% | -25.4% | 533 | 3.0 | 4.3% |
| B, more on momentum | +225.1% | +23.8% | -32.4% | 577 | 3.3 | 4.6% |
| NIFTYBEES, bought once | +70.6% | +10.2% | -16.1% | | | |

- **The weeks the idea came from would have said yes.** The 29 later weeks, shown and never counted, have B ahead by +1.29 points at 30 sessions, t 2.41.
  The card's first plan, "the last third decides", would have confirmed the idea with the weeks it was born in.
- **The distance to NIFTYBEES is not a finding.** The rules buy smaller companies, equally weighted, filled at the open whatever the size, and no
  size-matched index stands beside them. Only A against B was asked. Nor does it say what the live book, with its analysis, would have made.
- Insider buying was dark in every week and bulk deals in one. 1,452 days had no recorded regime and ran as NORMAL. Of some 14,000 picks a version at 30
  sessions, 36 (A) and 42 (B) stopped trading on the way and count at their last close; 26 and 35 were left out.
- Nothing goes to PR-014-R2 (11 Jan): B did not pass. No weight, setting or live module was changed.

**Checked by another road:** for the screens of 11 Mar 2022 and 4 Aug 2023, a separate script blended the ranks, cut at 45 and worked the returns out from the
raw files. Same 45 stocks in all four cases; 180 returns at each horizon agree but for two stocks with a split, whose raw prices fall 80.7% and 67.4% and
which the replay converts.

**After the run** only the holiday check changed (`50be2525`: each file is opened once; 4.2 s became 1.0 s, the same 65 files and 1,735 sessions), and two slow tests
took 30 fewer sessions each (65 and 53 s became 17 and 15 s, with four screens still, and the look-ahead test still has a screen on each side of its cut).

**Tests and guards on `022b34cf`:** 59 of the story's own pass (in two parts, 84 and 103 s). `proof main..HEAD`: proven, they fail without the change. All nine
of CI's document and code guards pass. Full suite: started 13:48 in the clean copy; its result is read by the next session (`autopilot.sh suite result`).

**Self-review of the whole diff (2,498 lines):** no finding left open. It changes no live module: two scripts, two test files, the living documents and the map.

**Changed files:** `scripts/rule_replay.py`, `scripts/rule_replay_live.py`, `tests/unit/test_rule_replay.py`, `tests/unit/test_rule_replay_live.py`; KT section 13,
PRODUCT_MAP, CODEBASE, testing guide 06-AE, M11 (page, map module, Atlas), `model.json`, `TREES.md`, `atlas.html`. Base `da3ebc2d`, diff digest
`fffe21be73877b30` (`git diff main...story/PR-026 | sha256sum`).

## Owed

Nothing. The suite passed on `022b34cf` and the fresh review accepted it; what it found is [FIX-107](../stories/FIX-107.md).
