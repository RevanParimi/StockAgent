# PR-026: replay the fixed rules on past years (build sheet, 2 Jan 2027)

Lane: **decision path** (its answers will change rules; fresh-session review). Status: **in progress, designed, no code written yet**.
Session: autopilot 0102-1218-p9 (Opus 5.6), base `34e3676c`. This sheet becomes the receipt when the code is built.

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
| Recorded dives (`dives.jsonl`, rows `dive`) | 294 since 28 Nov, each with verdict, conviction, band, invalidation, sector |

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
Live comparison: 16 Nov 2026 to 1 Jan 2027, recorded dives and regimes, starting from the book on 16 Nov; dives before 28 Nov are not in `dives.jsonl`
(`shelf_events.jsonl` and the ledger's buys name them).

## Data, all read only

- Production's copy, in `/tmp/claude-1000/s/935276225903/scratchpad/prod/data` (price files, NSE's action list, listing, screens, dives,
  deals, and the owner's paper book: never print or commit its rows). `fetch.sh` beside it makes it again if the box restarted.
- Older history goes in a scratch folder of its own, never in `data/`: `bhavcopy.fetch_day` for each trading day from 1 Jan 2020 to 10 Oct 2024
  (about 1,180 files, one a second, resumable), `refresh_action_list(first=date(2020, 1, 1), path=<scratch>)`, deals by month.
  Run it from a scratch working folder: the fetchers write a source-health file under `data/` of the current one.

## Owed

All of it: the fetch, the tests, the script, the run, the live comparison, KT section 13, the testing guide, the map, proof, suite, then a fresh review.
