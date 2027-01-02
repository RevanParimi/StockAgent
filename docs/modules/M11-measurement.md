# M11 Measurement: deep dive

Card [MOD-11](../planning/PI-2026-09/stories/MOD-11.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on 3 Dec 2026, about 00:59 to 01:28 IST, through `railway ssh`: counts, dates and pooled rates (`analysis_data/mod11-reads-1203/`, git-ignored). Production ran `040f217` until the 00:56 IST push finished deploying `92037b7`; in M11's files the two differ only by SHADOW-1 and FIX-047. For the ungraded dives, one read listed 21 dive symbols into the same folder, and NSE's public corporate-action list was then read from the build box for them and three large companies |
| **[C]** | Read from the code at `92037b7` |
| **[L]** | Reproduced on the build box with the real report code on made-up rows, from a scratch folder with the network off (`m11_repro.py`) |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

## Read this first

M11 grades what the product said and did. **It places no order and sizes nothing** **[C]**. Its figures
are what the owner reads, and what later switches wait for (conviction sizing, the shadow shelves, the
active share, learning mode). Two records beside it do reach a buy: the verdict shadow (1.6) and the
direction label the scorecard rests on (1.4). Six things hold the rest together.

1. **The nightly auditor runs and keeps up.** 4 runs from 29 Nov to 2 Dec, all `ok`, adding 0, 108,
   61 and 101 grades; 4,558 grades on file, no duplicate key, and 2,689 of them also graded against
   companies of their size (first sized 2 Dec) **[M]**.
2. **Its headline hit rate is not the advisor's.** `build_report` mixes the advisor's calls with the
   switch lane's pairs (every holding against shelf ideas, taken or not). At 60 sessions it says
   **39.0% on 505**; the advice calls alone are **31.8% on 280**, the pairs 48.0% on 225. Mean excess
   against the Nifty reads −6.80 points; advice alone −4.01 **[M]**. And the rows overlap day after
   day: kept one per stock per 60 weekdays, the advice record is 8 right of 20, which no test can
   tell from a coin **[M]**. The breach alert quotes the blended figure. **B-188.**
3. **The monthly scorecard never sees the whole month** (not built while the learning diagnostics are off). It is built at 02:00 on the 1st; the last
   session is reviewed at 16:30 on the next weekday, after that, and when the 1st is itself a session
   its review is filed in the previous month's log. From August to November **165 of 1,551 reviews are in no scorecard**
   (82 of 477 in November) **[M][C]**. **B-189.**
4. **The scorecard's "direction" is the forecast's error, not the market's move.** That is a known
   defect (F02 of the 10 Sep review; its cards SA-012 to SA-016 are removed from scope). Measured:
   in November it matched the market's direction on 54% of rows, the "persistence" baseline scored
   84% on it against 42% on the market's own moves, and the forecast's price band held the close
   **17%** of the time (31% in September, 28% in October) against a nominal 80% **[M]**. The same label
   still gates every ADD: a live buy rests on it until PR-048, which waits for the owner **[C]**.
   **B-190.**
5. **About a quarter of the matured idea grades are never made.** 22 deep dives (21 stocks) have no
   grade at any horizon: of dives that reached 10, 30 and 60 sessions, 20%, 29% and 24%. For 20 of
   the 21 stocks NSE lists no corporate action at all **[M]**, and the grading's fail-closed rule then
   never grades a stock (`horizon_in_basis`, LASTING) **[C]**. This was B-34; its trigger is met, so it is now card
   [FIX-049](../planning/PI-2026-09/stories/FIX-049.md). FIX-049 reads such a stretch from the stock's own closes
   (no move over 21%, a close every session; trigger `basis:closes`), for the idea lanes only: on 5 Dec it
   would grade all 38 such dive pairs and 323 screen pairs **[M, inferred for the rule]**.
6. **Parts of the auditor are written and never run:** two of its four breach rules and two of its
   five miss reasons can never fire **[C]**; a standing breach alerted every night (55 times for
   the hit-rate floor **[M]**) until ALERT-1, which tells it when it starts, changes or ends.
   **B-192, B-193.**

**What this deep dive found** (no code changed; of the findings, only B-190's label reaches a buy,
through a known path that PR-048 removes):

| Entry | In one line |
|---|---|
| **B-188** | The audit report's headline, per-trigger table and breach alert mix switch pairs into the advisor's record; its p-value treats overlapping daily rows as separate (**I would promote this one**) |
| **B-189** | The monthly scorecard and learning evidence miss the month's last session, and a 1st-of-month session reaches no scorecard (closed while both are off) |
| **B-190** | The forecast-direction label (F02) and the price band, measured; the label still gates ADD buys (PR-048); the owner removed the cards that fix it |
| **B-191** | The switch rule's non-overlapping sample counts calendar days against a horizon in sessions, so windows still overlap |
| **B-192** | Two breach rules and two miss reasons named in config and the report can never fire |
| **B-193** | Smaller: a standing breach alerted nightly (fixed, ALERT-1); the alert lane is never scored; two labels say more than they know; scorecards are not in the backup |
| **FIX-049** (was B-34) | Stocks NSE lists nothing for get no idea grade |
| B-20 (updated) | The search shadow's log grew about 9 MB in each of the last two weeks, half again the estimate |

## 1. In one tree

```
M11 Measurement: grades what was said; changes nothing bought, sold or sized
├── 11.1 Nightly auditor ...... core/audit/, 23:45 daily
│   ├── grades ................ advice, alert, shelf, switch, IPO; then dive, bare, screen; then size
│   ├── report ................ build_report: monthly email section, GET /audit/summary
│   └── breaches .............. four rules to the owner (two can fire)
├── 11.2 Monthly audit ........ 1st, 02:00: the audit, mailed (scorecard + learning evidence: off)
│   └── by hand ............... scripts/missed_risers.py, screen_cut.py, attribution.py,
│                               rule_replay.py (the fixed rules over past years)
├── 11.3 Weekly results ....... built by M5.7, sent by M9.2; reads 11.1's grades
└── 11.4 Shadows .............. a second answer recorded beside the live one; only the verdict shadow
                                is read by a decision (the shelf's buy door, PR-047)
```

TREES.md has the flow of 11.1 and the shadows; KT section 7 the rules and the idea lanes. What
follows is what they do not show.

### 1.1 The eight grading lanes **[C]**, with production figures **[M]**

| Lane | One grade per (call, horizon) | Entry price | Right or wrong? | Rows now |
|---|---|---|---|---|
| `advice` | each advice-ledger row, 10/30/60 sessions | the ledger row's close | HOLD/ADD: excess ≥ 0; TRIM/EXIT/SWITCH: excess < 0 (`rules.py:32`) | 1,052 |
| `alert` | each sent alert that carries an `advice_ref` | close of the alert's day | **never** (`verdict=""`, `outcomes.py:250`) | 25 |
| `shelf` | each shelf addition | the add price | never (`verdict=""`) | 105 |
| `switch` | each switch evaluation (holding against candidate) | both closes | did the candidate beat the holding (`rules.py:47`) | 1,729 |
| `ipo` | each IPO verdict, 1/5/21/63/126/252 from listing; default user | the issue price | listing day only, when evidenced | 81 |
| `dive` | each deep dive, 10/30/60/90/180 | next session's open | never | 124 |
| `screen` | each screen candidate | next session's open | never | 1,442 |
| `bare` | each plain-model answer | next session's open | never | 0 yet (first answers 28 Nov) |

Excess is always against `^NSEI` (`audit.benchmark_ticker`). The size grade is a second figure beside the
row, against NIFTY 100, MIDCAP 150, SMALLCAP 250 or MICROCAP 250 (`size_yard.py`); of 2,689, 243 are
large, 667 mid, 987 small, 792 micro **[M]**.

Advice at 10, 30 and 60 sessions **[M]**: hit rate 44.5% (407), 41.4% (365), 31.8% (280); mean excess
−0.79, −0.74, −4.01 points. At 60, HOLD is 77 right of 256, and the other verdicts 12 of 24.
These are overlapping rows on about 20 stocks over 38 issue dates, not 280 separate calls.

### 1.2 What the report blends **[C][M]**

```
store.load_all()
└── rows = everything but the IPO and idea lanes        report.py:140-141
    ├── headline, hit rates, coin-flip p ... advice + switch (alert and shelf are never right or wrong)
    ├── mean excess ........................ advice + switch + shelf + alert
    ├── per-trigger table .................. advice + switch: switch reason codes beside advisor triggers
    └── switch_rule, switch_taken .......... the switch rows alone (correct)
```

| Horizon | Headline (blend) | Advice alone | Switch pairs | Mean excess: blend / advice |
|---|---|---|---|---|
| 10 | 48.5% | 44.5% | 50.4% | −1.37 / −0.79 |
| 30 | 45.1% | 41.4% | 47.2% | −3.76 / −0.74 |
| 60 | 39.0% (n 505) | 31.8% (n 280) | 48.0% (n 225) | −6.80 / −4.01 |

- A switch row's excess is the **holding's**, and one holding has up to five pairs a day, so it counts
  up to five times (−11.29 at 60) **[C][M]**.
- The switch design said the per-trigger grouping must get switch rows only, or it would "quietly
  report a meaningless mixture" ([design](../superpowers/specs/2026-08-20-switch-validation-design.md),
  4.3). It gets both. At 10 sessions the largest "triggers" are switch codes: `rejected` 745,
  `sector_not_underweight` 386, `already_held` 251; the largest advisor trigger has 15. The monthly
  email heads this block "(60td)", but it is computed at 10 (`report.py:218`, `config.yaml:1159`).
- Reproduced: 40 advice rows all right and 60 switch rows all wrong give `BELOW_COIN_FLIP`, 40% on
  100, and the floor breach **[L]**.
- **Overlap:** `coin_flip_p` treats each row as a separate trial (`metrics.py:76`). Blend at 60:
  197 of 505, p about 9e-7. Advice, one row per stock per horizon in weekdays: 23 of 59 at 10
  (p 0.12), 9 of 26 at 30 (p 0.17), 8 of 20 at 60 (p 0.50) **[M]**. The rate stays below half; the
  certainty does not.

### 1.3 The monthly scorecard's timing **[C][M]**

```
1st, 02:00 IST ── build the scorecard of month M from <TICKER>_<M>_daily_feedback_log.json
1st, 09:00 ───── month M+1's forecast: its first row is the session AFTER the 1st
1st, 16:30 ───── reviews the last session of M ............ appended to M's log, too late
2nd, 16:30 ───── reviews the 1st (if a session): no row in M+1's forecast, so the
                 previous month's is used and the entry goes into M's log ... in no scorecard
```

`scheduler.py:312` (02:00), `:999` (a run reviews the session before),
`generate_forecast.py:80-88`, `daily_review.py:122-138`, `scorecard.py:209-212`. The job's docstring
says the last daily review "already ran" (`scheduler.py:1709-1710`).

| Month | Counted | In the month's logs now | Last session | The next 1st |
|---|---|---|---|---|
| Aug | 259 | 285 | 13 | 13 (1 Sep) |
| Sep | 361 | 397 | 18 | 18 (1 Oct) |
| Oct | 371 | 392 | 21 | 0 (1 Nov was a Sunday) |
| Nov | 395 | 477 | 41 | 41 (1 Dec) |

The learning evidence reads the same logs in the same job (`learning_evidence.py:507-513`) **[C]**.

### 1.4 What the scorecard's lines rest on **[C][M]**

The direction label compares the close with the **forecast** (`feedback_agent.py:77`, called at
`daily_review.py:799`): UP means "above what was predicted". The market's own move below is the close
against the previous review's close in the same log.

| Month | Label = market move | Persistence: label / market | Agent: label / market | Band held the close |
|---|---|---|---|---|
| Sep | 58% | .741 / .337 | .288 / .344 | 31% (median width 2.6% of price) |
| Oct | 61% | .800 / .474 | .305 / .296 | 28% (2.9%) |
| Nov | 54% | .838 / .418 | .472 / .335 | 17% (1.8%, median miss 4.3%) |

These are over the logs as they stand now, so they differ a little from the stored scorecards.
Stored, November: agent .458, control .595 (n 242), persistence .812, always-up .694, band .167.
Persistence looks unbeatable because a forecast that is under the price today is usually under it
tomorrow **[I]**. The band is read by nothing but the scorecard **[C]**. The pooled
persistence figure also compares one stock's last row with the next stock's first
(`scorecard.py:238-255`, `baselines.py:28-44`) **[C]**.

**The label is not only measurement** **[C]**. An ADD needs `direction_accuracy_7d`, the share of the
month log's last 7 entries the label calls right, at 0.60 or more (`advisor.py::build_signals`, `::decide`,
`config.yaml:626`), and a wrong one with a `direction_flip` or `model_bias` miss starts a thesis
review (`thesis_reviewer.py:63`, `:169`). In November the agent read .47 on the label against .34 on
the market **[M]**. PR-048 removes the ADD read; its choices wait for the owner. Because only the
current month's log is read (`advisor.py::build_signals`), the first days of a month rest on one or two entries,
and after a 1st that was a session on none (section 1.3) **[I]**.

Learning evidence verdicts **[M]**: Jul UNPROVEN, Aug UNPROVEN, Sep BENEFICIAL, Oct HARMFUL, Nov
BENEFICIAL (395 reviews replayed, 38 divergent). Production runs `observe`, so no verdict moves a
weight (M4).

### 1.5 The weekly results (11.3) **[C]**

M5.7 builds it and M9.2 sends it ([M5](M5-portfolio.md), [M9](M9-delivery.md)). From the auditor it
reads: sales graded at 10 and 30 sessions, "idea quality", "every deep dive" and "against their
size" (`results.py:1057-1123`); on a month's first Sunday, for the default user, the **conviction
check** and the **shadow shelves** (`:1127-1137`). The check's rule was written before any look:
BUY dives at 0.75 and above must beat those at 0.55 to under 0.65 by 2 points, 30 or more in each,
at two monthly looks in a row; it reports and sizes nothing (`ideas.py:34-48`, `:56`, `:75-76`).
It inherits finding 5: a dive with no grade is in neither group.

### 1.6 The shadows (11.4)

| Shadow | Written by | Rows now **[M]** | Read by | Deep dive |
|---|---|---|---|---|
| Verdict shadow (model's verdict against the composite band) | every analysis (`signal_aggregator.py:212`) | 2,956 from 18 Jul; 946 diverged | learning evidence; the shelf's buy door for old ideas | M3 |
| Exit shadow (both exit rules) | every review day | in M5's table | weekly scorecard, the acting rule | [M5](M5-portfolio.md) |
| Switch evaluations | every review day | 1,785 | auditor's switch lane (newest 5,000 only, B-153) | M5 |
| Search shadow (other engines beside Serper) | after each analysis's company search | 578 rows, 20 Nov to 2 Dec | nothing in the product | below |
| Reported financials (years of filed figures beside the text read; PR-021) | after each analysis | not deployed yet | nothing in the product | [M2](M2-data.md) |
| Bare judge (plain model, BUY or SKIP) | the Saturday discovery run | 20 on 28 Nov: 5 BUY, 15 SKIP | auditor's `bare` lane | [M6](M6-discovery.md) |
| Challenge (a second call argues against each BUY dive; PR-024) | the Saturday discovery run | not deployed yet | the audit report's idea section | [M6](M6-discovery.md) |
| Shadow shelves (the dive as veto; size-balanced) | each discovery run | no file yet (SHADOW-1 went live 3 Dec) | scorecard, first Sunday | M6 |
| News availability (did the review see news) | each review (`daily_review.py:1770`) | 1,664; 37 without news | the report's miss reasons | here |
| Weight observations, `decision_gate.jsonl` | `observe`; the gate | M4's and M3's | [M4](M4-learning.md), [M3](M3-research.md) | there |

**Search shadow** **[M]**: Parallel 426 ok ($0.84), Exa 425 ok and 1 empty ($3.18). In the week from
28 Nov each engine used all 200 calls and refused 127 more. The file is 18.5 MB. One row is one
analysis with both engines' answers, about 41 KB, or 2.5 KB when the budget refused it. The week
from 21 Nov wrote **8.6 million bytes** and the week from 28 Nov 8.8 million to 2 Dec, against
B-20's estimate of about 6 MB.

## 2. Data it keeps

All of these are under `data/` on the volume and survive a redeploy. The nightly backup leaves out
`market_cache/` and `eval/` (`backup.py::EXCLUDE_DIRS`).

| Path | One record | Now **[M]** | Written by / read by | Backed up |
|---|---|---|---|---|
| `data/portfolio/<user>/advice_outcomes.jsonl` | one grade of one call at one horizon | A: 4,558 rows, 2.5 MB; B: none | auditor / report, weekly scorecard, active share, watchdog | yes |
| `.../size_grades.jsonl` | the same grade against companies its size | 2,689 | auditor / joined onto the row (`store.py:57`) | yes |
| `.../reason_judgements.jsonl` | one sale's or BUY dive's written reasons judged: held, failed or cannot tell, with the facts read | not deployed yet | auditor (`reasons.py`) / monthly mail, `scripts/reasons_check.py` | yes |
| `.../reason_judge_tries.jsonl` | one line a failed try, so a subject that always fails goes last | not deployed yet | auditor (`reasons.py`) / auditor | yes |
| `data/audit_last_run.json` | last night's run: date, graded, present, skipped, `pending_rows` | 101, 4,537, 0, **4,558** | auditor / watchdog `audit_graded_when_due` | yes |
| `data/market_cache/size_yard/members.json`, `closes.json` | NSE's size lists; index closes | 100/150/251 names; about 99 sessions from 10 Jul | auditor / auditor | no (fetched again) |
| `data/eval/scorecards/<month>_scorecard.json` | one month | 6, Jun to Nov | job / next month's deltas, watchdog | **no** |
| `data/eval/learning_evidence/<month>_evidence.json`, `.txt` | one month | Jul to Nov | job / nothing | **no** |
| `data/archive/eval/` | what a re-run replaced | empty | `keep_previous` | yes |
| `data/rl/verdict_shadow.jsonl` | one analysis | 2,956, 0.7 MB (relative path, `verdict_shadow.py:27`) | see 1.6 | yes |
| `data/rl/news_availability.jsonl` | one review | 1,664 (1,376 distinct stock-days) | review / report | yes |
| `data/logs/search_shadow.jsonl`, `search_shadow_budget.json` | one analysis's searches; the week's counts | 578, 18.5 MB; 200 and 200 | search shadow | yes |
| `data/logs/reported_financials.jsonl` | one analysis's block, and the fundamentals text it read | not yet | the financials shadow / nothing | yes |
| `data/discovery/bare_judgements.jsonl` | one answer | 20 | bare judge / auditor | yes |
| `data/discovery/challenges.jsonl` | one challenge of a BUY dive | not yet | the challenge / the audit report | yes |
| `data/discovery/shadow_shelves.jsonl` | one run's two shadow shelves | not yet | discovery / scorecard | yes |

No screen reads `/audit/summary`, and no screen or route reads a scorecard or evidence file **[C]**
(the `/analytics` routes read the prediction logs, so they carry the same label as 1.4). The owner
sees M11 through the weekly scorecard, the breach alerts and the monthly email, which has not left
since 26 Nov (B-156).

`pending_rows` is the count of **all** grades on file (`scheduler.py:1583`), and the watchdog's
message calls them advice rows.

## 3. Logs it writes

| Log | What | Survives a redeploy |
|---|---|---|
| Console (kept in `data/logs/console/` from 30 Nov) | `[Scheduler] audit graded N row(s): {per lane counts}; size-matched: {...}`; `[Scheduler] audit breaches: [...]`; scorecard saved; evidence verdict; `[verdict_shadow] ...` per analysis | yes |
| `telemetry.db.job_runs` | one row per run of `audit_nightly`, `scorecard_monthly` | yes |
| `telemetry.db.app_logs` | warnings and above; 57 audit breach warnings, 26 Aug to 2 Dec **[M]** | yes |
| `telemetry.db.llm_calls` | the bare judge (`bare_judge`, 20 `ok`) **[M]**. The search shadow's model cost is only in its own rows (B-20) | yes |
| `data/delivery/alerts_sent.jsonl` | breach alerts: 55 `audit_min_hit_rate_60d`, 14 `audit_conviction_flat_spread`, 21 Aug to 2 Dec, 62 dates, the owner only; "delivered" meant queued until FIX-058 (B-173) **[M]** | yes |

**What is not logged:** why an idea horizon was not priced (a debug line; only the count is kept), and
which rows a report blended. The learning evidence email is sent directly, with no outbox row: its
1 Dec failure is a `partial` job row and a warning **[M]**.

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md); nothing M11 does is missing there **[C]**.

| What | How | Kept? |
|---|---|---|
| Grades, size grades, shadows, judgements | append-only | all kept |
| A month's scorecard or evidence run again | overwritten | what only the old one held goes to `data/archive/eval/` (`keep_previous`) |
| `audit_last_run.json`, `search_shadow_budget.json` | overwritten | disposable, listed |
| Size lists and index closes | refreshed | caches, listed |

The reports' inputs are trimmed by their owners (M4's logs and weight observations, M9's alert log);
what the trims drop is archived.

## 5. When it runs

| What | When (IST) | Switch |
|---|---|---|
| `audit_nightly`: grade, size, report, breaches, then the reasons of sales and BUY dives | daily 23:45 (`scheduler.py:544`, `:1547`) | `audit.enabled`; `audit.reasons_enabled` |
| `scorecard_monthly`: the audit email; scorecard and evidence only with `rl.learning_diagnostics_enabled` | the 1st, 02:00 | `rl.scorecard_enabled` |
| Weekly results; conviction check, shadow shelves and what the refusals cost on the first Sunday | Sunday 18:00 (M9) | the weekly review's |
| Shadows | with each analysis, review and Saturday discovery run | section 6 |
| `POST /audit/backfill` (owner, one at a time); `python -m core.audit.cli` | by hand | none |
| `scripts/missed_risers.py`, `screen_cut.py`, `attribution.py`, `reasons_check.py`, `rule_replay.py`, `rule_replay_live.py` | by hand, read only | none |

Late grades are made whenever the auditor next runs: 1,270 rows were written more than 7 days after
their horizon (up to 122 days). The largest night was 23 Nov, 1,219 rows, the idea lanes' first
run **[M]**. A row holding one reference twice (B-152's doubled holiday rows) is graded once in the
advice and switch lanes **[C][M]**.

## 6. Settings

`config.yaml`'s `audit:` block, mostly without an environment override. None of M11's environment
names is set in production except `RL_LEARNING_MODE=observe` **[M]**.

| Setting | Value | What it changes |
|---|---|---|
| `audit.enabled`, `alerts_enabled` | true | the job; the breach alerts |
| `horizons_td` / `idea_horizons_td` / `ipo_horizons` | 10,30,60 / 10,30,60,90,180 / 1,5,21,63,126,252 | what is graded |
| `min_n`, `switch_min_n` | 30, 30 | below it the verdict is INSUFFICIENT_DATA |
| `min_hit_rate_60d`, `conviction_flat_spread` | 0.45, 1.0 | the two rules that can fire |
| `max_bench_lag_pct`, `max_news_blind_rate`, `shock_atr_mult` | 10, 0.20, 3.0 | **nothing** (B-192) |
| `idea_max_symbol_reads` | 200 | NSE corporate-action reads a night |
| `size_yard_enabled`, `size_yard_dir` | true | the size grade |
| `reasons_enabled`, `reasons_max_per_night` | true, 20 | the judging of written reasons; one reasoning-tier call each |
| `reasons_mail` | false | its counts in the monthly mail, once a blind reading agrees on every reason of 16 of 20 rows |
| `rl.scorecard_enabled` | true | the monthly job |
| `rl.learning_diagnostics_enabled` | false | the scorecard, the learning evidence, observe-mode weight proposals |
| `search_shadow.enabled`, `engines`, `weekly_budget` | true; exa (Parallel left on 23 Dec, after PR-043-W2); 200 | the search shadow |
| `reported_financials.enabled`, `max_documents_per_run` | true, 40 | the reported-financials shadow |
| `discovery.bare_judge_enabled`, `bare_judge_max_per_week`, `shadow_shelves` | true, 20, true | the two discovery shadows |
| `discovery.challenge_enabled`, `challenge_max_per_week`, `challenge_max_minutes` | true, 20, 10 | the challenge to each BUY dive |

## 7. How it fails

| Failure | What happens | Who is told |
|---|---|---|
| A price cannot be read for a matured call (advice, alert, shelf, switch, IPO) | `skipped_unpriceable`, retried nightly. The same when NSE's list does not reach the night, when NSE's listing cannot be read and the list does not name the stock, or when Yahoo's close stands alone and a bonus or split went ex after it (FIX-076; not IPO) | partial-output ops alert; job `partial` |
| An advice, alert, shelf or switch call and its horizon have no common price basis (a demerger or rights issue between; a row of NSE's that cannot be read; a bonus or split ex on the call's day or the next session, where the call stored its close; or a fund, a small-company (SME) stock or one in no listing, which NSE's list never names; FIX-076) | `no_basis` in the lane's counts; no row, no price read, asked again every night | only the nightly log line's counts per lane |
| An idea horizon has no basis (a demerger; NSE lists nothing or starts late and the stock's closes do not settle the stretch: a move over 21%, a session with no close, a late list of 20 rows; FIX-049) | `no_exit_price`, never written, counted again every night (B-30). 2 Dec, before FIX-049: dive 37, screen 318, against 124 and 1,442 graded **[M]** | only the audit report's coverage per idea lane (`report.py::_ideas`: `coverage` for dives, `lane_coverage` for screen and bare): the monthly email (not sent since 26 Nov, B-156) and `GET /audit/summary` (no screen reads it). The weekly line has none (`results.py:1117`) |
| The Nifty has no close for a grade's day | the latest close of the 7 days before stands in, silently (`benchmark.py::_pick`; B-19) | no one |
| The size list or an index close cannot be read | the size grade waits; Nifty grades unaffected | log |
| A reason judgement fails (the model, a bad answer, an unread store) | nothing written; tried again every night; the night stops after as many failures as its cap, three failed calls in a row, or 10 minutes | log only; the job stays `ok` |
| A sale's closes or NSE's size lists cannot be read | the sale waits, with no row | log only |
| A breach stands | the same alert every night: the dedupe key holds the date (`AlertEvent.key`) | the owner, nightly |
| Bench lag over 10 points, or more than 20% of reviews without news | **no alert**: the report never sets `portfolio_excess_pct` and the job passes no blind rate (`thresholds.py:47-69`, `scheduler.py:1596`) | no one |
| A miss that was a shock, or a rule below chance | filed as `knowledge` or `technical`: `shocked_refs` and `below_chance_reasons` are never passed (`report.py:183`) | no one |
| The switch sample | `stride_subsample` compares calendar days with a horizon in sessions (`metrics.py:212`); its docstring says it discards too much. Production at 10: 852 rows, 178 kept; a 10-weekday stride keeps 146; 80 of 84 consecutive kept pairs are closer than 10 weekdays **[M]**. Reproduced: every kept window overlaps the next **[L]** | no one |
| The monthly job fails or does not run | job `failed` or no row; watchdog `monthly_scorecard_written` catches it only with the diagnostics on (off: no message, B-353) | the job row and `GET /ops/status` |
| The monthly email is not accepted | job `partial`; no retry (SA-006) | the log and the job row |
| A search engine, a page or the shadow thread fails | a row with the reason, or a log line; the analysis is untouched | nothing needed |

`learned_weights_used` is true on all 2,956 verdict-shadow rows, because the orchestrator passes the
sector's default table when nothing is learned (`base_orchestrator.py:137-139`), so the evidence
report's "rows used learned weights" counts every row **[C][M]**.

## 8. Check it in production (read-only)

`railway ssh` from StockAgent with a piped script; SQLite `mode=ro`; counts only.

| # | Check | Healthy |
|---|---|---|
| 1 | `data/audit_last_run.json` | yesterday's or today's date; `skipped_unpriceable` 0 |
| 2 | `job_runs` for `audit_nightly`, last 7 | one a night, `ok` |
| 3 | The console archive's `audit graded` line | each lane present; idea lanes' `pending` 0; `no_exit_price` not growing faster than the calls |
| 4 | `advice_outcomes.jsonl`: duplicate (`ref`, `horizon_td`) keys | 0 |
| 5 | Hit rate and mean excess **by lane** at 60 | read these, not the report's headline, until B-188 |
| 6 | With `rl.learning_diagnostics_enabled` on, `data/eval/scorecards/`: last month's file after the 1st; its `n` against the month's log entries | present; short by the last session and any 1st. Off: no new file |
| 7 | `alerts_sent.jsonl`, kinds starting `audit_` | a new kind means a new breach; the standing one repeats |
| 8 | `search_shadow.jsonl` size and the budget file | about 9 MB a week at full budget; counts at most 200 |
| 9 | `df -h /app/data` | well above 1 GB free (B-20) |

## 9. Open questions

- **How good is the advisor, then?** Over about 20 stocks and four months the advice record is below
  half at every horizon, but too few separate windows exist to say by how much. YARD-1's size figures
  and ATTR-1's attribution are the better reads; neither is a verdict yet **[I]**.
- **Which figure should a switch wait on?** The conviction check, the shadow shelves and the active
  share each fixed their rule before any row existed (`ideas.py:34-48`, `shadow_shelves.py:9-12`,
  `active_share.py:8-12`); none of them is the report's headline, which B-188 asks to correct.
- **Does the next month's first session belong in the scorecard of the month it was filed under?**
  B-189's fix has to choose.

Each open point above is carried by B-188 to B-193, B-20, B-30, B-33, B-35, B-150 to B-153, B-156 and
FIX-049.
