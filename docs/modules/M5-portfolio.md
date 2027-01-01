# M5 Portfolio: deep dive

Card [MOD-5](../planning/PI-2026-09/stories/MOD-5.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on the morning of 2 Dec 2026, 07:50 to 08:20 IST: production (commit `040f217`, live since 04:12 IST, Railway deploy `b8643fd5`), Railway's saved logs of 30 Oct to 30 Nov (git-ignored, on the build box) and the console archive on the volume (30 Nov to 2 Dec). Counts, dates, status words and setting values only: no ticker, price, money figure, user id or message text was printed |
| **[C]** | Read from the code at `a43f77f`. Production runs `040f217`; in M5's files the two differ only by SHADOW-1's scorecard lines (`results.py`) and one setting (`discovery.shadow_shelves`); no finding below depends on either |
| **[L]** | Reproduced on the build box with the real classes in a temporary folder; no model or network call |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

**Every [M] below was read before today's 16:30 run.** The deploy of 04:12 IST on 2 Dec put FIX-038's
stops, FLOOR-1's index parking, FLOOR-2's shadow rows, LOG-2 step C2's archives and FIX-046 live
together, and the first run on that code is tonight's. So "every stop 12%", "no archive folder",
"no parked units" and "no active-share row" are the state before it, and the watches
(`FIX-038-W1`, `FLOOR-1-W1`, `FLOOR-2-S1`) read what changes.

## Read this first

M5 is the paper book: it turns each review's verdicts into trades on paper money at real NSE
closes, with no broker anywhere (`autopilot.py` docstring, "Virtual money only"). Three things hold
the rest together.

1. **The book's clock is one session behind.** The 16:30 run on day T reviews the previous trading
   session D (`scheduler.py:987`, `trading_days_ago(today, 1)`), and every close, trade, value point
   and digest of that run is D's. Tue 1 Dec's run finished at 17:48 IST and booked Mon 30 Nov's
   close **[M]**. A person could not have had that price; PR-016 measures the gap to the next real
   open (`executable.py`, written each Sunday).
2. **The ledger is the authority; `portfolio.json` is derived from it** (`autopilot.py` docstring).
   For the autopilot's trades and for dividends, a trade is appended to `transactions.jsonl` first and
   the portfolio saved second (`autopilot.py::execute_advice`); a manual add, the CSV import and the seeding
   script save `portfolio.json` first (`portfolio_api.py:192`, `:210-211`; `store.py:688-717`;
   `seed_autopilot.py:92-94`). A crash between the two leaves the ledger ahead; the `txn_id`
   (`autopilot.py::make_txn_id`) stops a re-run trading twice, and `reconcile` finds the gap and never
   repairs it (`reconcile.py:1-17`). **[M]** `[reconcile] clean` on all 21 weekday runs of 2 to 30
   Nov and on 1 Dec. A replay of all 88 ledger rows against `portfolio.json` on 2 Dec: 0 gaps in the
   cash chain, ₹0.00 cash difference, 0 quantity mismatches.
3. **Most steps are non-fatal, not all.** One holding failing, or the autopilot, the value point,
   the digest, the delivery, the reconcile or the case upkeep failing for one user, is caught and the
   run still returns `completed` (`pipeline.py` docstring). Only two kinds reach the review's record,
   and so its `partial` status: holdings not advised (their symbols and reasons) and users whose
   autopilot or value point raised (`review_outcomes.py::pipeline_shortfall`, SA-036 step D). A failure
   of the digest, the delivery, the reconcile, the switch-evaluation or exit-shadow write, the case
   upkeep or the active-share row leaves a WARNING and nothing else. Some per-user steps sit outside
   any `try` (`pipeline.py:202-203`, `:215`, `:231-232`, `:290`, `:300-301`, `:328-332`): a raise there
   ends the run for every later user, and the scheduler logs `Post-review portfolio pipeline FAILED
   (non-fatal)` (`scheduler.py:1195-1199`) **[C]**. **[M]** On 30 Nov and 1 Dec: every holding advised
   (26 of 26, 28 of 28), autopilot failed for 0 users, value point for 0.

**What this deep dive found, each a BACKLOG entry:**

| Entry | In one line | Reaches money? |
|---|---|---|
| **B-152** | Each weekday NSE holiday makes the next day's run review the same session again, and the advice rows and switch evaluations of that session are written **twice**: 20 and 98 rows on 5 dates **[M]**. A second end-of-day digest probably goes out **[I]**, and the narration model calls repeat | no (a repeat in lists and counts) |
| **B-153** | The auditor reads the newest 5,000 switch-evaluation rows only (`store.py:282`). At the book's pace (140 rows a day) **[M]** the 60-session grade of a row cannot be read once the file passes 5,000 rows: the first rows to lose it were issued about mid-October, due about 7 to 11 January **[I]** | no (grading only) |
| **B-154** | A dividend NSE quotes as a percent of face value is skipped, the warning names no stock or date, and it fires on every pass that parses an old row (the 16:30 run twice over, the 23:45 audit, the Sunday review): 91 lines in 17 days **[M]**. None is ex-dated after a purchase today **[M]**, so nothing was missed | latent (cash and P&L) |
| **B-155** | Six places read only the newest 2,000 ledger rows, among them the purchase-symbol check (FIX-033); the ledger has 88 | latent |
| **B-156** | **No email has been delivered since 26 Nov 11:52 UTC**: all 31 emails since then are dead (`SMTPServerDisconnected: Connection unexpectedly closed`). Push is delivered. Routed to MOD-9 | no |

## 1. In one tree

```
M5 Portfolio: advise, trade on paper, keep the books, show the result
├── 5.1 Post-review pipeline ... the second half of the 16:30 run, one pass per account
├── 5.2 Advisor ................ decide(): one verdict for one holding, a pure function
├── 5.3 Autopilot .............. books the verdicts at the session's close, in a fixed order
├── 5.4 Money rules ............ sizing, deployment, index parking (FLOOR-1), active share (FLOOR-2), holdings together (PR-027), the loss limit (PR-028, off), costs
├── 5.5 Cases and exit rules ... why we own it; the evidence rule and its shadow
├── 5.6 Integrity guards ....... corporate actions, reconcile, identity, the managed list
├── 5.7 Results ................ value history, weekly scorecard, executable prices
└── 5.8 Plain words ............ the same facts in four plain parts; display only
```

TREES.md and the curated map (`M05-portfolio.yaml`) have each flow. What follows is what they do
not show.

### 1.1 One review day, in time

```
Tue 1 Dec, 16:30 IST   rl_daily_review starts: reviews Mon 30 Nov (D)         scheduler.py:987
├── the daily reviews run first (M4), then the pipeline, in the same process   scheduler.py:1179-1180
├── 17:47-17:48 IST    advice_ledger, transactions, exit_shadow, portfolio.json written   [M]
├── 17:48              "[portfolio_pipeline] complete" line; value point and digest of D   [M]
├── after the pipeline the run's record is written (job_runs, status word)
└── 23:20              atlas_retention trims value history (once it passes 400 points)
Wed 2 Dec, 16:30       the next run reviews Tue 1 Dec (D); if Wed were a holiday, Thu's run
                       would review Tue 1 Dec again (B-152)
```

The pipeline finished between 17:01 and 17:28 IST on each of the 21 weekdays of November **[M]**, and at 17:48 on 1 Dec. The review harvest
before it has a time budget (`scheduler.py` "harvest budget", AUD-084), so the pipeline's start moves
with the reviews, not with the clock.

### 1.2 Where to read why nothing happened

A recommended trade can end as no trade. The reason is written in one of four places **[C]**:

| Refusal | Where it is recorded |
|---|---|
| A SWITCH's buy leg is refused (a crisis or no market regime for the day, price outside the idea's band in the rupees of that close (`entry_basis.py`), NSE surveillance, no fresh close, resale wait, analysis of another symbol, cap) | the SELL's `note` in `transactions.jsonl` ("buy leg skipped: …; ₹… stays in cash", `autopilot.py::_note_skipped_buy`), and a `switch_buy_skipped` alert |
| A TRIM's reason lasts after its sale | the advice row: HOLD, the note `ALREADY_TRIMMED`, `trimmed_on` with the sale's day; no ledger row, no alert |
| An ADD is refused (cooldown) | an INFO line `[autopilot] ADD <sym> skipped: cooldown` (`autopilot.py::_execute_buys`): 16 lines on 12 days in November **[M]**; no ledger row |
| No ADD is advised (HOLD): the latest analysis is not a BUY by band and model (FIX-055) | the advice row's note `ADD_NEEDS_BUY` and its `top_up_wait`; no ledger row |
| No verdict but HOLD: nobody could say whether a bonus or a split went ex since the buy (FIX-075) | the advice row's note `ACTIONS_UNREAD` and its `actions_unread`; the run's `actions_unread`, so the review job reads `partial` |
| An ADD is refused by NSE's surveillance report | the digest's holding row, `top_up_skipped` (`digest.py:66`, `:88`); no ledger row, so the cooldown does not start |
| A sold holding's money moved into no idea (a plain EXIT) | each idea's `reason` in `switch_evaluations.jsonl`: `conviction_gap_too_small` against the holding's own analysis score (`origin_score`), `holding_score_unknown` with no usable analysis of it, a sector not underweight, already held, the data gate |
| Idle cash was not deployed, or an idea not bought | the digest's `deployment.reasons` (`deployment.py:236`) |
| A holding has no daily review (the managed list's cap) | the digest row's `not_reviewed` (`autopilot.py::_follow_holdings`) |

### 1.3 What the advisor did in production, before tonight's run

From the 564 advice rows of 10 Jul to 30 Nov **[M]**: HOLD 506, ADD 37, EXIT 10, SWITCH 11, no TRIM.
**Every one of the 564 rows carries a 12.0% stop**: 150 in July, 120 in August, 76 in September, 42 in
October, 176 in November. The volatility-scaled stop of `advisor.stop_*` never worked in production
until FIX-038's deploy (the price reader's column shape; KT section 1, "Price-history readers"), so
`stop_breach` meant "down 12%" for all of them. Tonight's rows are the first with a 3 × ATR(20) stop
inside 8 to 22% by size. The exit rule has been `evidence` since the 23 Nov deploy: of 167
exit-shadow rows (21 review days from 29 Oct), 49 were written in `shadow` mode and 118 in
`evidence` mode; the two rules disagreed on 8 **[M]**.

## 2. Data it keeps

All account files sit in `data/portfolio/<user>/` (`portfolio.data_dir`; the store's own docstring
calls the layout "volume-persisted", `store.py:4`), so they **survive a redeploy**. Deleting the
account removes the folder and its `archive/` with it (`store.py:11-15`). Sizes are for the owner's
account on 2 Dec **[M]**; growth is an estimate from rows a day times bytes a row **[I]**.

| File | One row is | Read by | Now | Growth a year |
|---|---|---|---|---|
| `portfolio.json` | the account: holdings (raw and adjusted quantity and price, buy date, `applied_actions`, dividends, and `lots`: the shares bought on another day than the buy date, FIX-077), watchlist, `cash_deployable`, `capital_in`, `autopilot`, `last_autopilot_run`, `risk_profile`, and `parked` (FLOOR-1) | everything in M5, the API, chat, promotion (`promotion.py:220`) | 15 KB, 30 holdings, 21 watched | flat |
| `transactions.jsonl` | one booked trade, `side` BUY, SELL, DIV or DEPOSIT (an index parking trade is a BUY or SELL row with verdict PARK or UNPARK, FLOOR-1); cash before and after, costs, what it rests on (`basis`) and the id of the advice it came from (DATA-4) | pipeline, results, reconcile, API | 88 rows, 82 KB (BUY 63, SELL 22, DIV 2, DEPOSIT 1; source autopilot 70, seed 16, manual 2) | about 1 MB at 1,000 rows |
| `advice_ledger.jsonl` | the advisor's record for one holding on one review day, with an id of its own, the runs of the analyses it read and what was running (DATA-4) | API (`GET /advice`), weekly review, the auditor | 564 rows, 0.43 MB, 26 to 28 a day | 5 MB |
| `switch_evaluations.jsonl` | one (holding, shelf idea) pair the rule weighed, taken or not | the auditor's switch lane only | 1,635 rows, 0.62 MB, 66 dates, **140 rows on the latest date** | 14 MB |
| `exit_shadow.jsonl` | both exit rules' verdicts for a holding on a day | scorecard, results | 167 rows, 21 dates | 5 MB |
| `value_history.jsonl` | one equity point a review day (value, cash, `capital_in`, optional `parked`, `at_cost`, `arrived`) | performance page, Nifty comparison | 95 points | trimmed at 400 |
| `executable_prices.jsonl` | a trade's booked close against the next real open (PR-016) | scorecard | 59 rows to 25 Nov; **written only by the Sunday review** | small |
| `holdings_together.jsonl` (+ `.lock`) | how the holdings move together, one row a review day; recorded only (PR-027) | weekly scorecard | new with PR-027 | about one row a day |
| `explanations.jsonl` | the plain words of one trade (`txn:<id>`) or one review (`review:<date>`) | screens, alerts | 70 rows | small |
| `cases/<SYMBOL>.jsonl` (+ `.lock`) | one version of an investment case; never edited | exit evidence, explanations | 30 files, 48 versions (1 version in 19 files, 2 in 6, 3 in 3, 4 in 2) | small |
| `digests/<date>.json` | the day's digest: holdings with plain words, trades, deployment record | morning brief, screens | 95 files, 0.46 MB | 1 to 3 MB |
| `briefs/`, `weekly/` | written by M9 into the account's folder through `PortfolioStore` | M9, screens | 98 and 21 files | 1 to 2 MB |
| `weekly_scorecard.jsonl` | one row per ISO week, "stored row wins" (`store.py:621`) | scorecard page | 7 rows (W42 to W48), 14 lines in two accounts | small |
| `advice_outcomes.jsonl` (the auditor's, M11) | one grade of one advice, switch pair, alert, idea or dive | scorecard, FLOOR-2 | 4,457 rows, 2.3 MB (switch 1,669; screen 1,416; advice 1,040) | grows with the switch lane |
| not yet present **[M]** | `active_share_shadow.jsonl` (FLOOR-2), `size_grades.jsonl` (YARD-1), `archive/` (C2), `identity_reconciliations.jsonl`, `portfolio.json.pre-identity-*`, `portfolio.json.corrupt-*` | | none exists | |

**Shared files outside an account's folder:**

- `data/managed_tickers.json`: 50 entries, 44 enabled (33 with `origin` `held`, 17 original). The
  cap of 60 counts **enabled** entries only (`promotion.py:80`); M5's code disables an entry and never
  removes it, so the file grows. The owner's `DELETE /ui/tickers/managed/{sym}` does remove one
  (`ui_data.py:3975-3982`; DELETIONS.md:170, :76). Every held stock has an enabled entry **[M]**.
- `data/narrative_cache.json`: 20 KB, the advice narrations of the last 2 IST days, shared by every
  account (`narrative_cache.py:25`).
- `atlas.db` `user_instruments`: the index of what each account holds or watches (M2).
- `telemetry.db`: `llm_calls`, `job_runs` (M1).
- NSE's corporate actions are **read live, per held stock, every run** (`corporate_events.read_corp_actions`).
  The list for the whole market, live and then the cache the 19:00 job writes, is read for a stock NSE
  did not answer for (`corporate_action_list.actions_between`), and answers only for a stock it names: it holds
  no fund (so not the index units) and no SME stock. Once a run it is read for the ideas a SWITCH or idle cash may buy
  (`entry_basis.EntryBands`; an SME idea is asked for by itself). Between two runs a screen, a hand sale and the Sunday review
  read the stored list, or ask NSE once for the whole market (`corporate_action_list.known_actions`), so that a
  bonus counts from its ex-date's close (`corp_actions.counted_at`); a fund or an SME stock is asked for by
  itself (`known_rows_of`), and so is the stock of a hand sale when the market's list does not answer
  (`corp_actions.rows_to_sell`). NSE cuts that list at its 20 newest rows, so when they begin after the purchase it is
  asked for again with dates. No list is asked for days before 1 Jan 1995, where NSE's begins. Each run also rewrites `data/market_cache/corporate_events.json`
  (`services/data/fetchers/corporate_events.py:25`; `pipeline.py:317`), a cache of what was read.

**A guest book (added 15 Dec 2026; no account is one until the opening script is run) [C].** Its folder is like any other, with one file more, `guest_book.json`: its existence makes the book a guest (`core/portfolio/books.py`), and inside are the day it was opened, its capital and the two index closes it is measured from. What the product learns about a stock only a guest holds lies in `data/guest/` (`predictions/`, `scores.db`, `events/`, `verdict_shadow.jsonl`), not in the folders above: [technical design, "A guest book"](../TECHNICAL_DESIGN.md#a-guest-book).

**A second account folder, with no `portfolio.json`.** The pipeline logs `users=2` on every run
**[M]**, because `active_user_ids` takes the users table when Atlas is on (`store.py:728`;
`atlas.enabled` is true in `config.yaml`) **[C]**. The second is a member account with no holdings: its
folder holds 34 briefs, 8 weekly reviews and 7 scorecard rows (44 files), and the pipeline skips it
(`pipeline.py:232`). The Sunday review still writes it a scorecard row of 17 lines.

## 3. Logs it writes

| Where | What | Survives a redeploy | How to read it |
|---|---|---|---|
| Console archive `data/logs/console/<IST day>.log` (`.gz` once finished, never pruned) | every INFO and above line of M5's loggers: `[portfolio_pipeline]`, `[autopilot]`, `[reconcile]`, `[corp_actions]`, `[promotion]`, `[cases]`, `[PortfolioStore]`, `[narrator]`, `[retention]` | **yes** since LOG-1 (the earliest file is 30 Nov) | section 8 |
| Railway's saved logs, 30 Oct to 30 Nov | the same lines before LOG-1 | on the build box only, git-ignored | `analysis_data/railway-logs/` |
| `telemetry.db` `app_logs` | one row per WARNING or above, not masked | yes | `/ops/errors`, SQL |
| `telemetry.db` `llm_calls` | one row per model call, no text. M5's callers: `portfolio_narrator`, `investment_case`, `plain_reasons` | yes | SQL |
| `telemetry.db` `job_runs` | the review job's record, status `ok`, `partial`, `failed` or `skipped_by_gate` (`job_outcomes.py:46-50`; `completed` is the pipeline's own return word), `expected` and `produced` counts | yes | SQL |
| `atlas.db` `outbox` | one row per alert, digest and brief by channel, with its status (M9); a dead letter logs a WARNING (`outbox.py:283`) into `app_logs` | yes; a dead row's text is cleared after 30 days and the row deleted at 180 (`config.yaml:1059-1060`) | SQL |
| the account's own records | the ledgers of section 2 are the audit trail | yes | files |

**What a normal day looks like [M].** One `[portfolio_pipeline] complete` line, one `[reconcile] clean`
line, one `[autopilot] <date> executed N trade(s)` line on a day with trades, and
`[corp_actions]` WARNINGs. In the saved logs of 2 to 30 Nov, `core.portfolio.*` wrote no WARNING or
ERROR other than the percent-dividend line, which appeared 91 times on 17 days (B-154). In the
console archive it is the only one too: 10 lines on 30 Nov, 2 on 1 Dec, 1 so far on 2 Dec.

**The model calls [M]** since 1 Nov: `portfolio_narrator` 178 calls, 178 ok, on 22 days, mean 1.2 s;
`investment_case` 30 calls, all ok, on 6 days (24 Nov to 2 Dec), mean 13 s, 38k tokens in and 20k out;
`plain_reasons` 33 calls, all ok, on 3 days, mean 5.7 s. No failure of any class.

**What is lost [C]:**

- **DEBUG lines are never stored** (M2 deep dive, section 7). M5's: the shelf could not be read
  (`pipeline.py:254`), a candidate had no close (`:311`), a stock has no registry sector
  (`autopilot.py::_sector_of`), a day has no Nifty close for a deposit (`results.py:737`, `:749`), and a
  grade that could not be read for a temporary reason (`exit_shadow.py:829`; the row itself says
  `ungraded`).
- **The percent-dividend warning names neither the stock nor the ex-date** (`corp_actions.py:218-221`),
  so it cannot be tied to a holding (B-154).
- **`print()`**: only the operator command line of `identity_reconcile` (`:283-293`).
- A model call's prompt and answer are not logged. The advice narrative and the plain words are
  stored in the ledger and `explanations.jsonl`, which is the only record of what the model said.

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md): **every delete, trim, rename and overwrite found is
already listed there; none was added.** The table rows below are M5's own; the last two lines name what
is shared with other modules.

| What | When | Where it goes | In DELETIONS.md |
|---|---|---|---|
| `portfolio.json`, a digest, a brief or a weekly review is **written over** | every save | from the 04:12 deploy, what the old version held that the new one lacks goes to `archive/<same path>.dropped.jsonl` first; if that fails the file is not written (`store.py:130-152`). `updated_at` and `last_autopilot_run` are left out. **[M] no `archive/` folder exists yet**: the first overwrite on this code is tonight's | `:158` |
| A holding or watch **removed** (`remove_holding`, `reduce_holding`, `remove_watchlist`, `DELETE /portfolio/holdings`) | on a sale, a removal or a switch | the same overwrite, so it is archived whole. A manual delete also books a SELL row (`portfolio_api.py:258-318`). The account's row in the membership index (`atlas.db` `user_instruments`) is deleted with the last holding of a stock (`store.py:93`, `:246`, `:268`, `:503`; `identity_reconcile.py:217`); `atlas_etl.py` rebuilds it | `:158`, `:93` |
| **Value history** beyond 400 points | 23:20 daily, `atlas_retention` | the older lines go to `archive/value_history.jsonl` first; points where `capital_in` changed are kept (`retention.py:149-215`). **[M]** 95 points, nothing trimmed yet; the first trim comes with the 401st point, about Feb 2028 **[I]** | `:120` |
| Narrations older than 2 IST days | every `put` | gone; made again when needed (`narrative_cache.py:25`, `:63-66`) | `:97` |
| Managed entries | a sale, a removal, the cap | M5 **disables, never removes**: `enabled = False` (`promotion.py:87`, `:274`). The owner's `DELETE /ui/tickers/managed/{sym}` removes one and moves its prediction folder aside (`ui_data.py:3975-3982`) | `:170`, `:76` |
| A corrupt `portfolio.json` | on load | **renamed** `portfolio.json.corrupt-<time>`, never removed, and a critical owner alert (`store.py:157-176`) | `:200` |
| A digest, brief or weekly file that cannot be read when it is about to be written over | every save | **moved** into `archive/` as `<name>.unreadable-<time>`, with an ERROR line (`record_archive.py:304-310`) | `:134`, `:153` |
| Holdings replaced by successors | operator `identity_reconcile apply` | a copy `portfolio.json.pre-identity-<stamp>` first, then the save, then a before-and-after line (`identity_reconcile.py:211-222`) | `:200` |
| Temporary files | every write | `.tmp` renamed or unlinked (`store.py:146-153`) | `:99` |

**Nothing else in M5 removes a line.** `advice_ledger`, `transactions`, `switch_evaluations`,
`exit_shadow`, `executable_prices`, `explanations`, the case files, digests, briefs, weekly reviews and
scorecards are append-only or written once; a search of `core/portfolio/` for `unlink`, `rmtree`, `os.remove`, `truncate`, `replace` and `rename`
finds only the rows above, and `retention.py` **[C]**. `retention.py` also holds M1's
SQL deletes, which that search cannot show: the outbox's delivered and dead rows, `ticker_verdicts`
older than 400 days (to `ticker_verdicts_archive`) and expired sessions (DELETIONS.md:74 and the outbox
rows; see M1 and M9). The 0-byte `.lock` files (one per case file, and one each beside the
portfolio, exit-shadow, executable-prices, explanations and scorecard files; none beside the
transactions, advice, switch or value-history files) are never removed and hold nothing.

## 5. When it runs

| Job or trigger | Time (IST) | What M5 does |
|---|---|---|
| `rl_daily_review` | Mon to Fri 16:30 | After the reviews, `run_post_review_pipeline(D)` (`scheduler.py:1179`) for each account: section 1.1 |
| `guest_book_daily` (15 Dec 2026) | Mon to Fri 20:00 | The same pipeline for guest books alone (`guests=True`), once the 16:30 run of the day has ended, after their own events, reviews and missing forecasts (`services/scheduler/python/guest_book.py`). With no guest book: skipped |
| `POST /portfolio/run-advisor` | on demand | The same pipeline for a date; refuses a future date and one whose close (15:30) has not come (`portfolio_api.py:579-615`) |
| `POST /scheduler/daily-review` and the backfill | on demand | The reviews, then the pipeline for the last date (`scheduler_api.py:261`) |
| Startup self-heal | at a start | Reviews only; the pipeline reads `not_run` (`workflows/review_outcomes.py:65-67`) |
| `weekly_review` | Sunday 18:00 | A scorecard row per account (`results.py:1677`), and the real-open prices of PR-016 (`executable.refresh`) |
| `atlas_retention` | daily 23:20 | Trims value history |
| `audit_nightly` | daily 23:45 | The auditor grades advice, switch pairs and alerts from these files (M11) |
| `morning_brief` | Mon to Fri 08:50 | M9 reads the latest digest and the cases |
| A manual add or the CSV import | on demand | `POST /portfolio/holdings`, `/import-csv`, `/deposit`: a ledger row each; a manual add with an analysis also writes a case |
| Operator scripts | on demand | `scripts/backfill_cases.py` (PR-005), `scripts/explain_trades.py` (PR-007), `scripts/reword_reasons.py` (FIX-097: counts, and with `--apply` corrects, older false sentences), `scripts/seed_autopilot.py`, `identity_reconcile plan` and `apply`, `scripts/ops/open_guest_book.py` (opens a guest book; a dry run without `--apply`) |

**There is no separate clock for the money**: a weekday holiday still fires the job, with D the last
trading day (B-152).

## 6. Settings

Production reads the repository's `config.yaml`. Only five M5 settings can be overridden by an
environment variable (`cfg(..., env=)`: `ADVISOR_ENABLED`, `AUTOPILOT_ENABLED`, `PORTFOLIO_DATA_DIR`,
`PORTFOLIO_DEFAULT_USER_ID`, `PORTFOLIO_MAX_MANAGED_TICKERS`), and none is set **[M]**. What is set and touches M5:
`DECISION_GATE_MODE=enforce`, `AUTH_REQUIRED=true`, `RL_LEARNING_MODE=observe`, `TZ=Asia/Kolkata`.

| Setting | Code default | Production | What it changes |
|---|---|---|---|
| `advisor.enabled` | true | true | off: the pipeline returns `disabled`, no advice, no trade (`pipeline.py:187`) |
| `autopilot.enabled` | true | true | off: advice is written, nothing is executed (`autopilot.py::execute_advice`) |
| `advisor.exit_rule` | `shadow` | **`evidence`** | which exit rule sells; an unknown word reads as `shadow` (`exit_shadow.py:146-155`) |
| `advisor.min_hold_sessions` | 10 | 10 | `case_broken` waits this long after a buy, and bad news filed meanwhile is kept for it; stops never wait. Which NSE announcements may sell: `sale_kinds.py` (M7) |
| `advisor.stop_atr_mult`, `stop_buckets` | 3.0; large 8 to 12, mid 12 to 18, small 15 to 22 | the same | the stop; **12.0% on every row until tonight** (section 1.3) |
| `advisor.trim_profit_pct` | 25 | 25 | a TRIM needs this much profit, then a confidence fall of 0.05 against the same rows as issued, or a reversion prior of 0.20 (`advisor.py::decide`); it sells once until that reason has been away at a review (`Holding.trimmed_on`, FIX-073) |
| `advisor.add_min_direction_accuracy` | 0.60 | 0.60 | an ADD needs 60% right directions in the last 7 reviews |
| `advisor.max_position_pct`, `max_sector_pct` | 10, 30 | 10, 30 | the caps on total equity after a buy |
| `advisor.switch_conviction_gap` | 0.15 | 0.15 | how much stronger a shelf idea must be to replace an EXIT |
| `advisor.case_write`, `case_model` | true, true | true, true | a case at each purchase, one model call; false is the rollback |
| `advisor.plain_reasons`, `narrate` | true, true | the same | the plain words, the bulk-tier narration |
| `advisor.narrate_model` | `deepseek/deepseek-v4.1-flash-1214` (MODEL-1's bench) | on 2 Dec "": the reasoning tier, also the rollback | the model of the one purchase sentence and of the morning brief's words (M9) |
| `advisor.switch_eval_enabled`, `_max_candidates` | true, 5 | the same | the sample the auditor grades; 5 pairs a holding a day |
| `autopilot.add_tranche_pct`, `trim_pct`, `min_cash_floor`, `add_cooldown_td` | 25, 25, ₹10,000, 5 | the same | a top-up and a trim's size; cash every buy leaves; sessions between two buys |
| `autopilot.deploy_idle_cash` | false | false; **true for `primary`** (`portfolio.overrides`) | idle-cash deployment, per account |
| `autopilot.deploy_max_new_per_day` | 2 | **5** | new positions a day |
| `portfolio.min_holdings`, `target_holdings`, `max_holdings` | 10, 12, 15 | **20, 25, 30** | a soft minimum, the size divisor (80% ÷ 25 = 3.2%), a hard limit |
| `autopilot.deploy_target_invested_pct` | 80 calm, 50 RISK_OFF, 0 MACRO_CRISIS | the same | the regime's share in stocks |
| `portfolio.park_idle_cash_in_index` | false | false; **true for `primary`** | FLOOR-1: cash above the floor held in NIFTYBEES |
| `portfolio.park_min_trade_inr` | 25,000 | 25,000 | a smaller index trade waits |
| `portfolio.active_share_shadow` | true | true | FLOOR-2 rows, for an account that parks cash; off stops the rows |
| `autopilot.loss_limit_pct` | 0 | 0 | PR-028: the fall from the book's highest value at which no new position opens; 0 records what 10 would have done |
| `portfolio.max_managed_tickers` | 40 | **60** | the cap on enabled entries; a holding the cap keeps out gets no daily review or forecast (`TECHNICAL_DESIGN.md:2283-2287`). The pipeline still advises every holding with a close (`pipeline.py:360-423`), and the stop, the trailing stop and `case_broken` read the price (`advisor.py::decide`), so a held stock can still be sold; its ADDs stay blocked without a forecast (M4 deep dive) |
| `portfolio.guest_data_dir` | `data/guest` | the same | where the stocks only a guest book holds are read and reviewed |
| `portfolio.guest_review_budget_minutes` | 120 | 120 | minutes into the 20:00 job after which no review or forecast of a guest's stock starts; its trades still run |
| `portfolio.costs`, `portfolio.tax` | `{}` | dated `as_of: 2026-10-31` | the charges taken from cash with each trade; the tax estimate shown, never taken |
| `atlas.retention.value_history_cap` | 400 | 400 | the trim point |
| `audit.horizons_td`, `switch_lane_enabled` | 10, 30, 60; true | the same | the auditor's grading of these files (`config.yaml:1150`, `:1162`) |

## 7. How it fails

| What goes wrong | What happens | What tells you | Seen [M] |
|---|---|---|---|
| A holding has no close for D | it is not advised and cannot be sold that day (`pipeline.py:283-290`) | `[portfolio_pipeline] … not advised N`; the review job reads `partial` | 0 in 21 runs |
| The advisor raises for one holding | the same (`pipeline.py:446`) | the same | 0 |
| The corporate-action sync fails | every position is left alone for the day: HOLD, note `ACTIONS_UNREAD` (KT section 6) | `[portfolio_pipeline] corp-action sync failed`; the review job reads `partial` | 0 |
| NSE's corporate-action read fails for one stock | NSE's list for the whole market answers in its place, live and then as stored, if it names the stock; with neither, and for a fund or an SME stock, which it never names, that stock is left alone for the day (HOLD, note `ACTIONS_UNREAD`) | `[corp_actions] NSE's list for <SYM> could not be read`; when left alone, `<SYM> is left alone today`, and the review job reads `partial` | 0 `actions() failed` lines in the saved logs |
| A screen or a hand sale needs NSE's list for the whole market between two runs and it does not answer (FIX-079, FIX-094) | the screen and the Sunday review show the stored share count; a hand sale asks for NSE's own list for the stock, and is refused (503) and writes nothing when that fails, is empty or begins after the purchase | `[corp_actions] shares are shown as stored`; `[portfolio_api] hand sale of <SYM> refused` | not looked for yet |
| A stock's shares change after its forecast in a way no ratio converts (a demerger, a rights issue) | the path's direction is FLAT until a new forecast: no ADD, no crisis or shock exit; the stops still sell. The daily review does not grade the stock either (stage `price_basis`) | note `FORECAST_BASIS`; `[advisor] … the forecast's direction is not read` | none yet; read back over all 175 stored forecasts of managed stocks, one stock: OLAELEC's rights issue, ex 13 Oct 2026 |
| A hand sale, or an add or CSV row without a price, comes before NSE has the close it books (FIX-086) | it is refused (409, 422, a row error) and writes nothing; the answer names the day and the hour | the screen's message | not looked for yet |
| A per-user step outside any `try` raises (section 1, "Read this first") | the run ends for that user and every later one; no digest, no value point, no delivery for them that day | `[Scheduler] Post-review portfolio pipeline FAILED (non-fatal)`; the error text goes into the review job's outcome (`scheduler.py:1196`, `:1209`) | 0 |
| The digest, the delivery, the reconcile or the case upkeep fails for a user | WARNING, the rest goes on; the review job still reads on its cohort alone | the WARNING in `app_logs` | 0 |
| NSE's surveillance report cannot be read | no new position opens that day; sells go on (`autopilot.py::surveillance_report`) | WARNING | 0 |
| NSE's list for the whole market cannot be read, live or stored, or the idea is an SME stock and NSE's own list for it is empty | no new position opens that day, since a bonus or split after an idea's dive cannot be ruled out (`entry_basis.py`); sells and top-ups go on | `[entry_basis] no list of corporate actions` | 0 |
| A crash after the ledger append, before the save | the ledger is ahead; a re-run books nothing twice | `reconcile` drift alert to the owner | 0 |
| Idle-cash deployment or index parking raises | the day's sells and switches stand; nothing bought or parked; ERROR and an `error` in the digest (`autopilot.py::execute_advice`) | ERROR line | 0 |
| A case cannot be written | the trade stands; ERROR (`autopilot.py::execute_advice`) | ERROR line | 0 |
| `portfolio.json` is corrupt | renamed aside (`store.py:157-176`), changes return HTTP 409 (`store.py:200-207`, `server.py:501-505`), a critical owner alert | the alert; `portfolio.json.corrupt-*` | 0 |
| Cash or quantity drift | detected, never repaired; a critical owner alert (`reconcile.py:101-105`) | the alert; `[reconcile] DRIFT` | 0 of 22 |
| A model call fails | the narration falls back to template text; a case to the deterministic case; plain words to the template (narration: `narrator.py:134-144`; the case and the plain words have their own fallbacks) | `llm_calls.success = 0` | 0 of 241 |
| A JSONL line is half-written | the loader skips it with a WARNING (`store.py:430-466`, and the other loaders) | `[PortfolioStore] skipping bad …` | 0 |
| An identity is unresolved | every verdict for the holding, EXIT included, is HOLD with note IDENTITY (`advisor.py::decide`) | the advice row's notes | not read |
| **The run is repeated for a session** | the advice and switch rows are written again (B-152) | rows twice | **5 dates** |
| **Email delivery** | every email is dead since 26 Nov (B-156) | `outbox.status = dead`; each dead letter logs a WARNING (`outbox.py:283`); **no push or other notice reaches the owner** | **31 rows** |

**Where the alerts of this module go.** Escalations (TRIM, EXIT, SWITCH), each trade, a skipped
switch buy and the end-of-day digest are queued in the outbox, one row per channel
(`pipeline.py:620-690`). **[M]** Since 20 Nov: push 41 alerts, all delivered; email 41, 21 delivered
and 20 dead. Digests: each of the last 3 weekday runs (27 and 30 Nov, 1 Dec) has email dead and push
delivered. The last email delivered was on 26 Nov at 11:52 UTC; the first dead one was created at
18:16 UTC that day, and the error on all 31 is `retries exhausted (3/3): transient:
SMTPServerDisconnected: Connection unexpectedly closed`. `SMTP_HOST`, `SMTP_USER`, `SMTP_PORT`,
`SMTP_PASSWORD`, `DELIVERY_EMAIL_ENABLED` and `DELIVERY_EMAIL_TO` are set (names only read). KT
section 1 says SMTP has worked since a plan upgrade on 21 Sep; whether something changed on 26 Nov
(plan, provider, credential) was not read **[I]**. Only the owner can see that. The outbox holds
61 older dead email rows with an empty error text (why not read) and 42 dead push rows for briefs and
weekly reviews with "no push subscriptions registered" (probably the second account; not read) **[M]**.

## 8. Check it in production

Read-only, from StockAgent, with `railway ssh "echo $(base64 -w0 <script>) | base64 -d | (cd /app &&
bash -s)"` (BACKLOG B-41: no product import). All seven ran on 2 Dec 2026 at about 08:05 IST; their output is in
`analysis_data/mod5-reads-1202/out/checks.txt`. Command 6 first printed nothing, because the console lines
carry `[pid N]` before the logger name; it was corrected and run again (`out/check6.txt`). A user id, a ticker and a
price are never printed.

```bash
# 1. did the pipeline finish for the last sessions (numbers only)
for f in $(ls data/logs/console/*.log* | tail -3); do
  zgrep -h "\[portfolio_pipeline\] complete" "$f" | sed -E 's/^([0-9-]+ [0-9:]+)[.0-9]* IST .*complete — /\1 /; s/; escalations=.*//'
done
# 2. is the ledger still the book (reconcile's line, user masked)
for f in $(ls data/logs/console/*.log* | tail -3); do
  zgrep -h "\[reconcile\]" "$f" | sed -E 's/^([0-9-]+ [0-9:]+)[.0-9]* IST .*\[reconcile\]/\1/; s/for [A-Za-z0-9_-]+/for <user>/'
done
# 3. the review job's recorded runs (python -B - <<'EOF' ... EOF)
#    sqlite3.connect("file:data/telemetry.db?mode=ro", uri=True), then
#    SELECT substr(started_at,1,16), status, expected, produced FROM job_runs
#      WHERE job_id='rl_daily_review' ORDER BY id DESC LIMIT 5
# 4. the ledger replay against portfolio.json (a simpler form of reconcile.py's sums): chain gaps, cash difference, quantity mismatches
# 5. the stops on the advice rows, by month (FIX-038): distinct values and the most common
# 6. WARNING and above from M5's loggers, last two console days
for f in $(ls data/logs/console/*.log* | tail -2); do
  zgrep -h -E " (WARNING|ERROR|CRITICAL) .*\[core\.portfolio\.[a-z_]+\]" "$f" | sed -E 's/^.*\[core\.portfolio\.([a-z_]+)\].*$/\1/' | sort | uniq -c
done
# 7. the review job's notes, masked (the two oldest; use DESC LIMIT 1 for the latest)
```

Commands 3, 4, 5 and 7 are 6 to 10 lines of Python over the JSONL files and `job_runs` (all saved as
`analysis_data/mod5-reads-1202/m5_checks.sh`). Command 4 skips any holding with an applied action
(dividends too) and ignores parked units, so after tonight it will not check the index units;
`reconcile` itself skips only a ratio other than 1 or an identity change, and counts parked units
(`reconcile.py:90-94`). In the saved run, commands 1 and 2 printed whole lines because the first
`sed` did not allow for the `.355` of the timestamp; the commands above allow for it and were tested on
one line each. **What healthy looks like:** command 1 prints one line a
weekday with `not advised 0, autopilot failed for 0 user(s), value point for 0`; command 2 prints
`clean`; command 4 prints `chain gaps 0`, `cash difference (rupees) 0.0`, `quantity mismatches 0`;
command 5, from tonight, shows more than one distinct stop in December. **[M] on 2 Dec:** all as
described, except command 3's three runs read `partial` (the cohort of reviews, M4: 26 of 41, 41 of 42,
17 of 44) and command 5's every month shows the single value 12.0.

**After tonight's run**, also: `wc -l data/portfolio/<user>/active_share_shadow.jsonl` is 1 (FLOOR-2);
`parked` appears in the last `value_history` point and `PARK` in `transactions.jsonl` (FLOOR-1); an
`archive/` folder appears beside `portfolio.json` and holds `portfolio.dropped.jsonl` (cash and holdings
change on every parking trade) and `digests/<date>.dropped.jsonl` when a digest is rewritten with
less in it (C2, written only when something differs; `record_archive.py:227-245`).

## 9. Open questions

Each is a BACKLOG entry.

1. **B-152: the holiday re-run writes the day twice.** [M] 20 advice rows and 98 switch-evaluation
   rows are in the files twice, on 11 Sep, 1 Oct, 19 Oct, 9 Nov and 23 Nov; every repeat carries the
   same `rationale_hash` (20 of 20). **[L]** `trading_days_ago` gives each of those five sessions to
   two weekday runs, because the next weekday was an NSE holiday (14 Sep, 2 Oct, 20 Oct, 10 Nov, 24
   Nov). The second run books no trade (the monotonic marker, `autopilot.py::execute_advice`) and no second value
   point or exit-shadow row (`record_value_point`'s date test; the `*_once` writers), and it rewrites the
   day's digest file with the first run's record kept (`keep_day_record`), but
   `store.append_advice` (`pipeline.py:423`) and `append_switch_evaluations` (`:449`) have no such guard,
   and the end-of-day digest is sent again: the outbox holds one digest a day per channel, 24 and 25
   Nov included, which both reviewed 23 Nov **[M]**, so the owner got a second digest for that
   session **[I]**. The auditor skips a repeat by its `(ref, horizon)` key (`outcomes.py:366-372`);
   the weekly review's SWITCH list (`weekly.py:274`) and the advice tail do not. **Promote when:** the
   next holiday session, **Thu 24 Dec** (Fri 25 Dec is closed **[L]**), or a repeated SWITCH in a
   weekly review. Fix: key the advice append on (date, symbol) and the switch append on (date, origin,
   candidate), the auditor's key (`outcomes.py:369`); a switch row is one pair, up to five a holding a day, so a
   (date, symbol) key would keep one in five. A re-run also repeats the bulk-tier narration model calls,
   because the narration cache is keyed on the IST run day (`narrator.py:92`) **[C]**; a few cents,
   not measured.
2. **B-153: the auditor reads 5,000 switch rows.** `load_switch_evaluations(limit=5000)`
   (`store.py:282`), called without a limit at `outcomes.py:357`. **[L]** 70 sessions of 150 rows
   (30 holdings × 5): the read covers the newest 34 sessions. **[I]** A simulation from the 66 dates and
   the last eight daily counts puts the first row to lose its 60-session grade at one issued about
   9 to 13 October, due about 7 to 11 January, and every row issued after it loses it too. The rate at which 60 sessions of later rows reach 5,000 is **83 a
   day**; the book writes **140** **[M]**. Nothing is lost yet: 1,635 rows. At 140 to 150 a day the file
   passes 5,000 in about 23 sessions, early January **[I]**. The 30-session grade is safe below 167
   rows a day (at most about 4,350 newer rows when it falls due in the same simulation). Grading only: the switch lane's grades feed the audit report and the watchdog's
   `switch_lane_has_sample` (`report.py:54`, `checks.py:686`), which counts pairs at one horizon; nothing in M5
   reads them **[C]**, and nothing would flag a lost 60-session sample. **Promote when:** the file passes 4,000 rows, or the first read that needs those grades.
3. **B-154: a percent-of-face-value dividend is skipped, and the warning is noise.** NSE's per-stock
   rows carry `faceVal` in all 454 rows of the 30 held stocks **[M]**, so a percent could be
   converted; `parse_action` returns nothing for it (`corp_actions.py:214-224`) **[L]**: "Dividend - Rs 4
   Per Share" credits ₹400 on 100 shares, "Dividend - 40%" credits nothing. Every pass that parses
   NSE's rows warns for a percent row, old or not: `action_record` (`:273`) and `sync_reading` (`:371`)
   each parse every row, so the 16:30 run warns **twice** for one row; the nightly auditor's idea lanes
   (`idea_lanes.py:131`), the weekly review (`results.py:1559`), `cases.py:1015` and
   `price_view.py:198` call the same parser. **[M]** By hour in the saved logs: 59 of the 91 lines of
   November are at 23:xx (the audit), 32 at 17 to 18:xx. So skipping rows before the purchase would
   not stop them; converting the percent, and making the line name the stock and the ex-date, would.
   **[M]** The 30 held stocks have 1 percent-form row in all, ex-dated before any purchase, and 1
   rupee-form row after a purchase (credited); so no dividend was missed. The July audit (AUD-046,
   `LEDGER.md:325`) found "zero percent rows" and closed it; by 10 Nov the feed had them. **Promote
   when:** a held stock has a percent-form row ex-dated after its purchase (then cash and P&L are
   short by `quantity × faceVal × percent ÷ 100`); make the warning name the stock and the ex-date first.
4. **B-155: reads of the newest 2,000 ledger rows.** `analysed_elsewhere` (`pipeline.py:259`) finds
   a holding bought on another company's analysis from those rows. Others read the same window: the
   resale wait (`pipeline.py:269`), the ADD cooldown (`autopilot.py::_last_add_date`), the `txn_id` dedupe
   (`autopilot.py::execute_advice`; `corp_actions.py:454`; `portfolio_api.py:186`, `:308`) and the plain-words step
   (`pipeline.py:593`); these need only recent rows. `reconcile`, the results and the API's trade list
   read all of them. With 88 rows in five months
   it is far off. **Promote when:** the ledger passes 1,500 rows; then read every row for the
   purchase-symbol check.
5. **B-156: email is dead since 26 Nov.** Section 7. The code cannot repair it; M9's deep dive
   (MOD-9) reads the channel. **Promote when:** now, at the owner's word on their SMTP account; it is
   a "Needs you" in this phase's summary.

**Not verified:** why the startup self-heal's job record starts at 03:35 IST on 2 Dec (the deploy of
03:33 IST, not the 04:12 one) **[I]**; what tonight's first run on the new stops, parking and active-share code does; whether
a SWITCH ever sat among the repeated advice rows; how a holiday re-run's digest reads (the rows exist, the
text was not read); the content of the percent-form row's `faceVal`; what changed on 26 Nov for
the mail; and why 15 stocks had no forecast row on 27 Nov (M4, inferred there). No test was written:
nothing here runs.
