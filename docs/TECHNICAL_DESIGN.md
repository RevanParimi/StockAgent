# StockAgent — Technical Design and Knowledge Transfer

**Edition:** 2026-12-31 · **Audience:** engineers and teammates learning the product

**Code inspected:** `df6b4d16d344c3c92fbcbf7ff35b197039eb43bf`

The revision moved on 31 Dec 2026 for DATA-4: section 10's walk back from a trade and
section 3's two data-table rows were checked against it.
Before that it moved on 15 Dec 2026 for FRESH-1, at
`bb6cb08462247b777c8bfe3399d0776672a294c6`: section 6's guest book, section 9's row of its
job and section 3's two data-table rows. Before that it moved on 14 Dec 2026 for SA-041, at
`f3b5105e6f3a6890f56e471db014f941adbab636`: section 10's production status,
its delivery contract (the witness messages the owner on Discord) and the
operations lists that still called finished parts planned were checked against
it. Before that it moved on 29 Nov 2026 for SA-035's step C: section 3's setting and
data table rows, section 4's company-event search rule, section 9's job table
and section 10's provider balance, search failures and planned list were
checked against it (earlier that day at
`26b155363d88c364dc154f7674da66139dd64cfe` for step B: section 10's model call
failures and operator notices, its planned operations list, and section 4's
note on model failures; and at
`eb980ed7ffcda44454d4257ef90b3dbb2c2730f8` for step A: section 9's job table
and job count, section 10's provider balance, section 3's setting and data
table rows and section 4's note on model failures; and at
`4c5cfcaca4fdcb71f4a91074ba5b6be491bf7232` for SA-036's
step C: section 10's nightly
backup (a file left out and named, the drill's verdict, rotation that keeps
the last archive that passed, the watchdog), section 9's backup outcome and
the data table's backup row were checked against it (earlier that day at
`1e232b81fe0913d83fb2d2d2bd46daaffbd2e15e` for step D: section 9's job
outcomes and daily-review outcomes and the data table's job rows; on 28 Nov at `55a634fd4991faa0e7a00200f9377d93bea617db` for
SA-036's job outcomes, and earlier that day at
`0e0cbc7c00155d23cdd6f1964ff108c14056035b` for PR-034's new scheduled job:
section 9's job table and section 10's watchdog and production-watch text)). The rest of the document was last checked as a whole at
`73e0c293d692b6ae5f3c420954e79ac75e4c4242`, and later stories updated the
sections they changed. LOG-1 (30 Nov 2026) then added section 10's console
archive, with section 3's setting and data-table rows, backup step 1 and
section 13's boundary row, written against the code committed with them (later
than the revision above). LOG-2's first step (30 Nov 2026) added section 10's
backlog archive with its data-table row, and the CI section's guards, written
against the code committed with them. LOG-2's second step (30 Nov 2026) added
section 10's record archives with section 3's setting and data-table rows,
written against the code committed with them. LOG-2's third step, C1 (30 Nov
2026), added section 10's trims that keep what they drop, with section 3's
data-table row, written against the code committed with it. Its fourth, C2 (30
Nov 2026), added section 10's records written over that keep their old
version, with section 3's data-table row, written against the code committed
with it. FLOOR-1 (1 Dec 2026) added section 6's idle cash parked in the index,
written against the code committed with it. FLOOR-2 (1 Dec 2026) added section
6's active share in shadow, written against the code committed with it.

**PDF:** [StockAgent-Three-Loops.pdf](StockAgent-Three-Loops.pdf), generated from this Markdown.

This document describes how StockAgent works at the revision above. It covers
the three product loops, the contracts between components, the records they
keep and the jobs that run them. Production state is dated and kept in one
place (section 1), apart from the description of the code. Work planned in
PI-2026-09 is collected in sections 11 and 12. Where another section mentions
it, the text is labelled **Planned**. `check_kt_docs.py` fails if a linked
source file or a documented job ID is absent at the inspected revision.

The separate [human testing guide](TEAM_TESTING_GUIDE.md) divides practical
testing duties among the team. It is not a human-approval workflow inside the
product.

## 1. Reading the evidence

| Label | Meaning in this document |
|---|---|
| Current code | Traced at the inspected revision. Flags, inputs and runtime data decide whether a path actually runs. |
| Locally checked | Tests run in the hermetic suite or an isolated copy (section 13). A passing test describes code behaviour; on its own it does not establish a financial contract. |
| Production observation | Dated, read-only evidence from the deployed service: logs, the RL monitor, the watchdog's mail, or the owner's checks. |
| Planned | Intended behaviour in PI-2026-09 (sections 11 and 12). Not implemented. |

The [September audit](audit/2026-09-10-repository-production-review.md) is the
baseline record of the label, timing, health, weight-bound and operational
defects that this design addresses. Adaptive state exists; improved
prediction performance has not been demonstrated. Writing this document
triggered no production job, backfill or notification.

### Production state at this edition

Production runs `4c7f611`. An autopilot session pushed it at about 04:07 IST on
23 November 2026, after the full suite passed on that commit (deployment
`5f33208f` SUCCESS; `/health` answered 200 at 04:07 IST). Against `b9578e5` it
switches the exit rule to `evidence` (PR-015; section 6). `b9578e5` was pushed
by an autopilot session at about 02:40 IST on 23 November 2026, after the full
suite passed on that commit (deployment `5f69280a` SUCCESS; `/health` answered
200 at 02:41 IST). Against `aeb38b9` it
adds PR-017's idea lanes (every deep dive, the screen's other candidates and a
bare model graded against the Nifty; the dive record and the bare judge from the
first Saturday run; sections 3, 7 and 8). `aeb38b9` was pushed by an autopilot
session at about 01:49 IST on
23 November 2026, after the full suite passed on that commit (deployment
`1b5e318b` SUCCESS; `/health` answered 200 at 01:50 IST). Against `19611f1` it
adds FIX-033's identity checks (a deep dive, the forecasts and the daily review
analyse the exact NSE symbol; no idea or holding stands on another company's
analysis; sections 4, 6, 7 and 8) and PR-046's "Ask why" (section 10), which the
runner's documentation pushes of 00:29 and 01:26 IST that day had already
deployed. `19611f1` was pushed by a manual session at about 06:05 IST on 21
November 2026, after the full suite passed on its code (deployment `0f16bb7f`
SUCCESS; `/health` answered 200 at 06:06 IST). Against `b0d6bca` it adds PR-045's
portfolio screen (sections 7 and 10). On 21 November at 07:48 IST, at the
owner's word, an operator script sold the owner's 308 DEEPA through the app's
own sale route at Friday's close (₹191.72, −9.5% before ₹76.55 of costs; ledger
row `9fbe13f34642b977`, source `manual`): the B-32 read found it bought on
Deepak Nitrite's analysis (FIX-033). `b0d6bca` was pushed by the runner at about
00:19 IST on 21 November 2026, after the full suite passed on that commit
(deployment `8b84845c` SUCCESS; `/health` answered 200 at 05:42 IST). Against
`03debc1` it adds CLEAN-005's removals (a failed analysis is no analysis, and
the per-analyst layer is gone; section 4), PR-013's scorecard lines and PR-016's
book at prices that could be had (section 7). `03debc1` was pushed by the
runner at about 00:17 IST on 20 November 2026, after the full suite passed on
that commit (deployment `0ac3c914` SUCCESS; `/health` answered 200 at 10:47 IST). Against
`2e995fe` it adds PR-037's idea supply (section 8), PR-005's investment case at
purchase (section 6), PR-043's search shadow (section 4), FIX-017's
corporate-action reading (section 6), CLEAN-004's removals and PR-040's member
screens (section 10). The variable `DECISION_GATE_MODE=enforce`, set on 19
November without a deploy, applies from this deploy; it has not yet been read
back in the container. `2e995fe` was pushed by the autopilot at about 05:25
IST on 19 November 2026, after the full suite passed on that commit (the
deployment list showed it SUCCESS; `/health` answered 200 at 06:30). Against
`8422a23` it adds PR-036's configuration, the ₹1 crore book of section 6, and
PR-039's read-only report `scripts/missed_risers.py`. The ₹90 L deposit was
recorded on 19 November at 06:34 IST: ₹1,00,00,000 put in. `8422a23` was pushed
at about 00:27 IST on 18 November 2026 (the deployment list showed it SUCCESS at
00:28; `/health` answered 200). Against the inspected code it adds FIX-015, the shock exit (section 6): a held
stock whose latest re-forecast is a market or company shock with a falling
path, made before one of the first two closes after it, is sold at that close
under either exit rule. The inspected code, `73e0c29`, was pushed at about 08:05
IST on 17 November 2026 (the deployment list showed it SUCCESS at 08:07;
`/health` answered 200) and adds CLEAN-007: the nightly backup sends no email.
Before it, `28ec4c9` was pushed at about 07:01
IST on 17 November 2026 (the deployment list showed it SUCCESS at 07:03;
`/health` answered 200). It adds FIX-032 to `1913017`, which was pushed on 15
November: the home page's watchlist save changes only the stock it names, and
a removal takes a stock out of the daily review only when no portfolio holds
it and no user watches it. Against what ran before it, `1913017` added FIX-030 (a
generic-graph analysis reads no other sector's funds; a key no analysis named
is re-examined; an unnamed idea stops taking a weekly re-dive; the peer cache
keeps only answers) and FIX-031 (a decision at a session's close reads the
thesis, the confidence, the events and the research verdicts as they stood at
that close). It dropped code that nothing ran: the RAG pipeline, the C#
scheduler and score proxy, and the early single-sector CLI. Its configuration
switches idle-cash deployment on for the owner's portfolio. The table gives
the configuration that differs from the repository and the state of each
operational control.

| Area | State in production | Evidence |
|---|---|---|
| Learning mode | `observe` since 2026-09-26, set by the Railway variable `RL_LEARNING_MODE`; the repository's `config.yaml` says `observe` as well. Weight versions stay unchanged across reviews. Every envelope since the 2026-10-01 monthly forecast was issued in `observe`. | Verified 2026-10-01 ([activation record](planning/PI-2026-09/evidence/SA-039-activation-2026-09-26.md)) |
| Idle cash | Idle-cash deployment is on for the primary portfolio since the 15 Nov 2026 deploy, as the repository configures it (`portfolio.overrides.primary.deploy_idle_cash: true`; the global switch off). It acts in the pipeline after each weekday 16:30 review, first on Monday 16 Nov. Before it: 2 holdings, 15.6% invested, equity ₹9,82,408 at the 12 Nov point against ₹10,00,000 put in. The first run, Monday's review of the 13 Nov session (regime RISK_ON, target 80%), bought one stock, COFORGE for ₹64,896 at that session's close: 3 holdings, 22.3% invested, cash ₹7,63,937, equity ₹9,82,897. It stopped because only 1 idea qualified: 2 were offered, and the other was already held. The repository now configures the ₹1 crore book (section 6): 25 holdings to size a position by, 20 aimed for, 30 at most, 5 new positions a day, 60 managed tickers and 90 event-feed stocks; production runs them since the deploy of 19 Nov (05:25 IST), and the ₹90 L deposit was recorded on 19 Nov at 06:34 IST: ₹1,00,00,000 put in, cash ₹95,04,483, 7 holdings. | Deploy 15 Nov; read-only probes 15 Nov 21:10 and 17 Nov 06:38 IST ([PR-014 receipt](planning/PI-2026-09/evidence/PR-014-rollout.md)); deploy and deposit 19 Nov ([PR-036 receipt](planning/PI-2026-09/evidence/PR-036.md)) |
| Exit rule | `evidence` from the deploy of 23 November 2026 at 04:07 IST, as the repository configures it (PR-015); the first review it decides is that day's 16:30 run: the evidence rule decides which holdings are sold because their case broke, and the price-path rule's verdict is still recorded beside it in `exit_shadow.jsonl`. Before it, `shadow` from PR-009's deploy on 30 Oct 2026: the price-path rule acted and both verdicts were recorded. The stops, the shock exit and the crisis exit are the same under both. | Deploy 23 Nov ([PR-015 rollout receipt](planning/PI-2026-09/evidence/PR-015-rollout.md)) |
| Decision gate | `enforce` in production from the first deploy after 19 Nov 2026 12:41 IST (Railway variable `DECISION_GATE_MODE`, PR-042): an analysis whose prices, financials or peers did not arrive reads INSUFFICIENT DATA, so it makes no BUY and no shelf idea; exits and trims are never blocked. `record` stays the repository default. The 2026-10-01 decision had kept `record`, because 25 of 78 analyses (32%) would have abstained, most for reasons since fixed; on 19 Nov it was 4 of 653. | [Enforce decision](planning/PI-2026-09/evidence/SA-003-enforce-decision-2026-10-01.md), [PR-042](planning/PI-2026-09/evidence/PR-042.md) |
| Instrument identity | Since 2026-10-01, TATAMOTORS is disabled in the managed list, with its history kept, and TMPV is managed as its own automobile ticker. The registry lists TATAMOTORS and HEXAWARE as unresolved. | Owner's dashboard change, 2026-10-01 |
| Prediction stores | The ownership quarantine was applied on 2026-10-01. It moved 16 stray `automobile/<TICKER>` copies, byte-identical, into `data/prediction_quarantine/20260930T184031Z-ce3556d023d3/`. Rollback remains available. | Apply record in [STATE.json](planning/PI-2026-09/STATE.json) |
| Ticker resolution and bank statements | Managed tickers resolve to themselves, and the four banks' fundamentals read `ok`. TATAELXSI's October envelope, built on a wrong resolution, was regenerated on 2026-10-05. | Verified 2026-10-02 from review logs |
| Sector benchmarks | Each sector's technicals are measured against its own index. Yahoo returns no data for `^CNXAUTO` or `^CNXENERGY`, so automobile and renewable-energy correlations read "unavailable". | Verified 2026-10-10 from the 7–9 Oct review logs |
| Listing-day closes | The nightly audit grades listing-day IPO rows: 4 graded and none skipped on 2026-10-01. | Verified 2026-10-01 |
| Price-history readers, deal cache, macro figures | **Three things do not work as sections 4, 5, 6 and 8 describe (found 1 Dec 2026).** (1) Yahoo's history comes with two-level columns, which these readers do not handle: every stop on the 536 advice rows from July to November is the 12% floor, no trailing-stop sale has fired, none of 17 investment cases has a price level, and the thesis-review trigger is 1.5% for every stock ([FIX-038](planning/PI-2026-09/stories/FIX-038.md), which fixes it in the code; production keeps the floor until it is deployed). (2) The bulk and block deal cache is cut at 70 rows a kind (NSE's JSON answer stops at 70 rows, oldest first; measured 3 Dec): the 27 Nov screen gave all 60 candidates the same bulk/block rank ([FIX-039](planning/PI-2026-09/stories/FIX-039.md), which fixes it in the code, accepted 3 Dec; production keeps the cut cache until it is deployed). (3) The analyst's repo rate came out as four different values from 31 Oct to 30 Nov ([FIX-040](planning/PI-2026-09/stories/FIX-040.md), which fixes it in the code, accepted 3 Dec: a reviewed figure with its decision date, and no rubber line; production keeps the search-snippet figures until it is deployed). | Read-only production reads, 1 Dec, and the saved Railway logs ([M2 deep dive](modules/M2-data.md)) |
| Chat brief scope | Chat's brief tool reads only the caller's portfolio. The owner gets the owner's brief; a member account with no holdings is told there is no brief yet and sees none of the owner's. | Verified 2026-10-11, the owner's check with a member account |
| Score history | Nothing wrote it from 21 Apr 2026 (`ce1eeb5`) to 15 Oct, while 1,082 analyses with a verdict were logged in `run_summaries`. On 2026-10-16 at 08:24 IST the owner ran the backfill: 1,082 rows, 83 stocks, runs 26 Aug to 15 Oct, each marked as copied and removable, with a backup next to `scores.db`. No live row existed then. Rows written by live analyses await the probe after the 16 Oct 16:30 review. | Owner's backfill run, 2026-10-16 (counts only); read-only probe, 2026-10-15 ([PR-001 review](planning/PI-2026-09/evidence/PR-001-review.md)) |
| Delivery | Outbound SMTP has worked since a plan upgrade on 2026-09-21. The outbox records transport acceptance; user receipt is not observable. Whether `RESEND_API_KEY` is set was not inspected. | Section 10 |
| Backups | The nightly archive and restore drill run. Since 29 Dec 2026 an encrypted copy of each night's archive also goes to a private bucket outside the volume. On 31 Dec the newest copy (30 Dec, 63 MB) was fetched and decrypted, and all 7 databases in it were readable. The archive has not been emailed since the 17 Nov 2026 deploy. | The restore from the bucket, 2026-12-31 ([DATA-1](planning/PI-2026-09/evidence/DATA-1.md)); the deploy, 2026-11-17 |
| Watchdog milestones | The milestones that lapsed in August and September were judged and retired on 2026-10-06. The next morning's run sent no LAPSED notice. | Watchdog mail, 2026-10-07 |
| CI | Three GitHub Actions jobs run on every push. The first run, on 2026-09-28, passed. | Section 13 |

The rest of the deployed behaviour is live: chat sanitizing, data-health rows,
review outcome counts, the delivery contract and dossier dates. Each still
awaits its recorded production observation, and
[STATE.json](planning/PI-2026-09/STATE.json) lists the pending checks.

### Vocabulary

| Term | Plain-English meaning |
|---|---|
| Ticker / instrument | A market symbol / the actual security it represents. A renamed or reorganized company is not automatically the same investment. |
| Sector / graph sector | The company's business sector / the analysis implementation selected for it. A pharma stock can use a generic graph while retaining pharma identity. |
| LLM / agent / dimension | Language model / component with an analysis task / one score such as fundamentals. Multiple dimension names do not establish independent evidence. |
| Composite / weight | Combined score / importance assigned to a dimension. |
| Envelope | Stored forecasts for future trading sessions, including prices, verdicts and uncertainty information. |
| Feedback / lesson / dossier | One review result / reusable knowledge / longer-lived company observations and questions. |
| Advice / transaction | A portfolio recommendation / a recorded virtual buy or sell. They are separate records. |
| Decision gate | The check that decides whether an analysis's evidence is good enough to act on: actionable, degraded or abstain. |
| Price basis | The continuous price history a holding's cost and a forecast's closes are measured on. A demerger starts a new basis; a rename does not. |
| Cohort / matured outcome | A defined group of predictions / an outcome whose observation period has finished. |
| Idempotent | Repeating the same operation does not apply its effect twice. |
| Cache / projection | A reusable fetched result / a secondary representation of another store. Neither guarantees freshness or authority. |
| PI | The planned improvement program (PI-2026-09). Story status lives in its state file, apart from this design description. |

## 2. Product map and three loops

StockAgent combines listed-equity research, adaptive feedback, a virtual
portfolio, discovery, IPO information and reports. Three connected product loops
explain the main flow:

1. **Research:** collect evidence, score dimensions, combine them, check the
   evidence and produce a report.
2. **Learning:** compare forecasts with observations, record feedback, propose
   or apply weight changes and maintain lessons and company knowledge.
3. **Portfolio:** evaluate held positions, record advice, optionally execute it
   in a virtual account, then produce transactions, value history and summaries.

```text
Prices, filings, news, macro data and caches
                    |
     Sector data bundle (typed section statuses)
                    |
  Unified analyst -> weighted aggregation -> decision gate -> research report
                    |                                              |
                    |                                       forecast envelope
                    |                                              |
   learned weights + lessons <-------- daily review <------ observed close
   (observe mode: weights held)              |
                                  post-review portfolio hook
                                             |
                     advisor -> advice ledger -> virtual executor
                                    |                  |
                           outcome audit       transactions + equity
                                    |                  |
                             reports, digest, brief and inbox

Discovery + IPO information -> shelf, paper tracking and brief context
Watchdog + logs + backups -> operational visibility and recovery
```

Three controls cut across the loops:

- the **decision gate** (section 4) decides whether the evidence behind a
  verdict, a forecast, a review or a buy is good enough to act on;
- the **instrument registry** (section 4) decides which security a ticker
  means on a given date, and on which price basis;
- the **learning mode** (section 5) decides whether learned state may move
  decisions or is only recorded.

The nightly outcome auditor measures issued advice. The watchdog checks
operational milestones. Neither is the daily feedback agent. There is no
general human-approval queue between these components.

### Repository orientation

| Location | Responsibility |
|---|---|
| [API server](../services/api/server.py) and [routes](../services/api/routes/) | FastAPI startup, API and streaming interfaces. |
| [src/backend/shared](../src/backend/shared/) | Shared orchestration, canonical schemas, prompts, settings, the decision gate and the instrument registry parser. |
| [src/backend/sectors](../src/backend/sectors/) | Native implementations, generic graph and sector registry. |
| [services/data](../services/data/) | Fetchers, context assembly, caches, durable stores, backup, restore and off-site copy. |
| [core/intelligence](../core/intelligence/) | Forecasting, feedback, learning mode, regimes, seasonal logic, company knowledge and prediction-store tools. |
| [core/portfolio](../core/portfolio/), [core/discovery](../core/discovery/), [core/ipo](../core/ipo/) | Virtual money path, identity reconciliation, listed-stock discovery and IPO evidence. |
| `core/events` | The daily company-event feed: filings, disclosures and news for every tracked stock, typed and stored (section 4). Outside `core/intelligence`, because it reads users' holdings. |
| [core/audit](../core/audit/), [core/ops/watchdog](../core/ops/watchdog/), [core/delivery](../core/delivery/) | Outcome measurement, operational monitoring and delivery. |
| [src/frontend/prototypes](../src/frontend/prototypes/) | Served React/JSX application, PWA, chat rendering and data adapters. |
| [tests](../tests/) | Unit, integration and contract checks behind a hermetic boundary; their presence alone is not acceptance. |

Some paths are compatibility re-exports. For example,
`core/config/settings/__init__.py` forwards to
`src/backend/shared/config/settings/`. Follow the import before editing;
two import paths need not mean two implementations.

## 3. Runtime, configuration and storage

### Runtime

[Dockerfile](../Dockerfile) uses Python 3.11 and runs
`services.api.server:app` with two Uvicorn workers. It copies `src/backend/`
to `/app/backend/`; local tests add `src` to the import path. The served
frontend is the prototype JSX application. [package.json](../package.json)
provides development tooling; there is no compiled app frontend build step.

The image, CI and `scripts/setup_dev.sh` install
[requirements.txt](../requirements.txt) with
`requirements.lock` as a constraints file: the lock names
one version of every runtime package, direct or not, and the Dockerfile pins its
base image by digest. A rebuild therefore installs the same set, and an upgrade
is a diff of the lock (its header gives the steps).
`scripts/ci/check_lock.py` fails when the lock and
the requirements disagree, when an installer skips the lock, or when it admits
`nse` 4 or APScheduler 4, which both break the app; a test fails when the
installed environment is not the locked one.

Both workers run startup. One binds a localhost TCP port, default 59321, and
becomes the background owner. It starts RL self-heal, APScheduler, cleanup and
the optional Atlas outbox drainer; the other, the standby, serves API requests
(`core/ops/background_owner.py`):

- **Takeover.** The system frees the port when the owner's process is gone, and
  only then. The standby tries it every 5 seconds. When it gets the port it
  reads the holidays again, starts the same work and tells the product's owner,
  naming a job that was cut. Example: the owner worker is killed at 16:41 during
  the review; within seconds the other one runs the schedule, and one critical
  notice says "Cut while running: rl_daily_review (started 16:30)".
- **No run is repeated, and a missed one is caught up.** A run that was cut is
  told, never run again: it may have traded. A job that fell due while nobody
  ran the schedule runs once, late, or is told (section 9, "A job that was
  missed").
- **A scheduler that stopped** in a living owner is replaced in the same
  process: at once, then after 5, 30, 60 and 300 seconds. The owner is told when
  it is back, or at the second failed try.
- **No takeover while the app stops**, though the owner may be gone first while
  the standby finishes an open request. The image starts the server with `exec`,
  so the platform's stop signal reaches it.
- **From the second death in one deployment** the self-heal is left out, so one
  stock whose analysis kills the process cannot kill the workers in turn.
- **The record**, `data/ops/background_owner.json`, says who owns the work, its
  last sign of life (every 30 seconds), what runs now, the last 20 losses, when
  each job last started and until when the scheduler was seen running. Only the
  port decides who owns the work; what was missed is decided from the record.

**Limits.** The port belongs to one container, so more than one replica is not
supported: each would run every job. A second container writing the record is
detected and shown RED in the production status, not prevented. A scheduler
thread that hangs but lives is not noticed, and a job started by hand through
the API is not named in the record.

`GET /health` says only that the process answers. `GET /ready`
(`core/ops/readiness.py`) says whether this worker can serve:

| Answer | When |
|---|---|
| 200 `ready` | `data/` could be written and read back at the last look |
| 503 `starting`, `stopping` | storage not looked at yet; the worker was asked to stop |
| 503 `storage_unusable` | `data/` cannot be written and read back, a look hangs over 60 seconds, or production runs without its volume |

Its second word, `background`, is `running`, `starting`, `failed`, `stale` (no
sign of life for 120 seconds) or `off`. It never changes the code: a platform that
restarts what is not ready would cut a running job. A thread touches the disk,
at most every 10 seconds, never a request. While a worker starts, nothing
answers: uvicorn accepts no connection before start-up ends. No platform health
check is configured; the prepared setting is in the
[status runbook](modules/M12-status-runbook.md).

### Configuration

[The loader](../src/backend/shared/config/settings/loader.py) resolves a
declared environment override, then [config.yaml](../config.yaml), then a code
fallback. Not every YAML field has an environment override. Most settings are
resolved at import, so editing a file does not imply live reconfiguration.

| Checked-in setting | Meaning |
|---|---|
| `scheduler.enabled: false` | Local startup default; production overrides are separate. |
| `scheduler.catch_up.enabled: true` | A critical job that fell due while the app was away runs once, late, or the owner is told (section 9). |
| `scheduler.feedback_cron: "30 16 * * mon-fri"` | Daily review default, interpreted in Asia/Kolkata. |
| `rl.hard_bind_verdict_enabled: true` | Research category follows the composite; model `final_score` remains separate, and so does the model's own verdict (`model_verdict`), which a buy that opens a position or tops one up also needs to be a BUY (section 6). |
| `rl.learning_mode: observe` | Learning switch, env `RL_LEARNING_MODE`. `adapt` lets learned weights and lesson emphasis move decisions; `observe` contains them (section 5). A missing or unrecognised value is `observe` too. Production's variable says `observe` as well; `adapt` is the owner's decision. |
| `decision_gate.mode: record` | Essential-data gate switch, env `DECISION_GATE_MODE`. `record` computes and records the gate everywhere and changes nothing; `enforce` withholds verdicts, forecasts, learning and new-risk buys that rest on unverified data or an unresolved identity (sections 4–6). Any other value fails closed to `enforce`. |
| `peers.count: 5`, `peers.minimum: 3` | Valuation peers: at most 5 same-industry peers, none with fewer than 3 (section 4). `peers.cache_days: 30` and `peers.max_lookups: 25` bound the Yahoo lookups behind them. |
| `lenses.enabled: true` | Industry lenses: on the general path, word the four web searches from the stock's industry lens (`config/lenses`) and tell the analyst the industry (section 4). Off: every query as section 4 first describes it. |
| `provider_budget.enabled: true` | The 06:25 balance read of the OpenRouter key and of the Serper account (section 10). `provider_budget.openrouter.warn_below_usd: 2.0` and `warn_below_days: 5`, and `provider_budget.serper.warn_below_credits: 1000` and `warn_below_days: 7`, set when the owner is warned; `timeout_seconds: 10`, for each. `provider_budget.serper.enabled: false` leaves Serper out; `provider_budget.enabled: false` is the rollback of both: the job is not registered. |
| `search_shadow.enabled: true` | The search shadow (section 4): after each analysis, its company search also goes to each engine in `search_shadow.engines` (Exa through OpenRouter; Ateve directly, with `ATEVE_API_KEY`), and the results are recorded, never read. `search_shadow.weekly_budget: 200` calls a week per engine. `false` is the rollback. |
| `reported_financials.enabled: true` | The dated store of reported figures (section 4): after each analysis a thread reads the company's results filings the store lacks, at most `max_documents_per_run: 40`, and records the block they would have given; no analysis reads it. `data_dir: data/financials`. `false` (env `REPORTED_FINANCIALS_ENABLED`) is the rollback. |
| `discovery.second_search.enabled: true` | The deep dive's second search (section 4): half the dives also read Exa's excerpts, dated in the last `max_age_days` (30), and the other half (`control_share: 0.5`) read none, as the control. At most `max_items: 6` of `item_max_chars: 1000`, `max_chars: 5000` in all; `weekly_budget: 100` calls and `deadline_seconds: 40` a dive. `false` is the rollback: every dive reads the prompt it read before. `control_share: 0` lets every dive read. |
| `discovery.max_unnamed_redives: 2` | A shelf idea still without a sector key after this many re-dives in a row is dropped with the reason (section 8); 0 = no limit. |
| [`config/instruments.yaml`](../config/instruments.yaml) | The instrument registry: effective-dated records of which provider symbol each listed ticker is priced from, on which price basis, and whether its identity is resolved (section 4). Evidence is needed to resolve an identity, never to quarantine one. It lists TATAMOTORS and HEXAWARE as unresolved, GATI and INOXLEISUR as delisted, and two plain aliases and five NSE renames as resolved. Quarantine acts through `decision_gate.mode`. |
| `advisor.exit_rule: evidence` | Which exit rule sells (section 6). `legacy`: the price-path rule acts and nothing is compared. `shadow`: it still acts, and both rules' verdicts are recorded. `evidence`: the evidence rule acts, and the price-path verdict is still recorded beside it. Any other value reads as `shadow`. The owner chose `evidence` on 14 November 2026 without waiting for the weekly scorecard's gate (PR-015); `shadow` is the rollback. |
| `rl.scorecard_enabled: true` | The monthly job `scorecard_monthly`: it mails the money-side audit. |
| `rl.learning_diagnostics_enabled: false` | Off: no observe-mode weight proposal, no monthly scorecard and no learning evidence. On: all three. The scorecard's control line reads the stored control logs of the months before the daily second model call was removed; later months show n 0. Not proof of valid prospective comparison. |
| `ipo.enabled: true`; `ipo.gmp_enabled: false` | IPO refresh and grey-market-price fetching have separate gates. |
| `delivery.enabled: true`; `delivery.email_enabled: false`; `delivery.push_enabled: true` | Job scheduling, transport enablement and credentials are separate conditions. |
| `watchdog.enabled: true`; `watchdog.prep_enabled: true` | Monitoring can perform configured prep as well as report results. `watchdog.volume_free_warn_mb: 500`, env `VOLUME_FREE_WARN_MB`: the watchdog warns the owner while the data volume has less free space than this, and `watchdog.volume_warn_days_ahead: 60`, env `VOLUME_WARN_DAYS_AHEAD`, that many days before it will (section 10). |
| `logging.console_archive.enabled: true`, env `CONSOLE_ARCHIVE_ENABLED` | The console archive on the volume (section 10). `warn_above_mb: 250`, env `LOG_ARCHIVE_WARN_MB`, is the size above which the watchdog warns the owner. `stop_below_free_mb: 300`, env `LOG_ARCHIVE_STOP_FREE_MB`: under this much free space on the volume the archive writes one marker line and stops until there is room again; 0 is no brake. `false` is the rollback: the console is then only in Railway's logs. |
| `error_backlog.*` | The operations backlog's windows and bounds (section 10): new 2 days, quiet 7 (35 for an acknowledged issue), fix verification 7, retention 90, at most 2,000 issues. Notices come from the watchdog's `error_backlog_triaged` entry. |
| `audit.enabled: true` | Nightly outcome grading configured. |

These are repository values; section 1 lists where production differs.
Credentials and `.env` contents do not belong in this document or in testing
evidence.

### Persistent records

| Records | Writer / consumers and scope |
|---|---|
| `data/predictions/<sector>/<ticker>/` | PredictionStore: envelopes, feedback, controls, weight memory, lessons and dossier, plus `<TICKER>_weight_observations.json` (observe-mode proposals). RL writes; advisor, evaluation and UI read. A ticker's history belongs to `<managed sector>/<TICKER>` (below). |
| `_shared_ledger.json` per sector; `_market_ledger.json` at prediction root | Shared lessons can affect more than one ticker; bad attribution can propagate. |
| `data/managed_tickers.json` | The managed list: each scheduled ticker's sector and enabled flag. Disabling a ticker keeps its history in place; removing it moves the history to `data/archive/removed_tickers/` (section 10). |
| `data/peer_profiles.json` | Yahoo industry and market cap per listing, with its date, for the valuation peers (section 4). Both workers write it: each save takes `peer_profiles.json.lock`, merges with the file and replaces it atomically. A cache: deleting it costs only lookups. |
| `data/prediction_quarantine/<migration>/` | Stores moved out of the live tree by the ownership quarantine, with their `lineage.json`. Inside `data/`, so the nightly backup keeps them; outside the tree the evaluators walk. |
| `data/portfolio/<user>/` | PortfolioStore: holdings/cash, advice and transaction JSONL, value history, dated digests, briefs and weekly reviews, `weekly_scorecard.jsonl` (one results row per ISO week, written once; section 7), `executable_prices.jsonl` (each autopilot trade's two real opens, one row per transaction, written once; section 7) and `exit_shadow.jsonl` (both exit rules' verdicts, one row per holding per review day, written once; section 6) and `cases/<SYMBOL>.jsonl` (each holding's investment case, every version appended, never edited; section 6). The nightly auditor's `advice_outcomes.jsonl` and `size_grades.jsonl` (each graded idea and holding against the index of companies its size, written once; section 7) sit beside them. `explanations.jsonl` holds each trade's and review's plain words (section 6), beside the audit text. |
| `data/portfolio/<user>/guest_book.json` | The marker of a guest book (section 6): its existence alone makes the account's portfolio one. Written once by `scripts/ops/open_guest_book.py`; inside, for people, the time it was opened, its capital and the baseline (session, Nifty 50 and Sensex closes). |
| `data/guest/` (`portfolio.guest_data_dir`) | What the product learns about stocks only a guest book holds (section 6), each laid out as the main book's: `predictions/` (its own sector and market ledgers too), `scores.db`, `events/`, and `verdict_shadow.jsonl` (each analysis's own verdict beside its band; nothing reads the guest's). The guest books' evening job writes it and only their pipeline reads it. What its trims drop goes to `data/guest/archive/predictions/` and, for cold lessons, `data/archive/guest/predictions/`. |
| `data/discovery/` | The weekly funnel (section 8): `shelf.json`, `shelf_events.jsonl`, the dive memo `dives.json` (each stock's latest dive for 30 days), `screens/<date>_screen.json`, and two append-only records the auditor's idea lanes grade (section 7): `dives.jsonl` (every dive as issued, one run row per run) and `bare_judgements.jsonl` (the bare model's answers), and `challenges.jsonl` (PR-024: a second call's objections to each dive the shelf would take, which of them count, and both convictions; the audit report grades it, nothing decides by it), and `second_runs.jsonl` (PR-025: some analyses asked twice on the same evidence, both answers; nothing decides by it), and `shadow_shelves.jsonl` (the two shadow shelves recorded beside each run's additions, one row a run day, append-only; section 8). `dive_reads.jsonl` keeps what each dive that was to read the second search's excerpts read (section 4): the company section word for word, each excerpt's link, date and date source, and the search's status, cost and seconds; append-only. `corporate_actions.json` is NSE's corporate-action list for every mainboard equity since the store's first session, refreshed by the weekday 19:00 bhavcopy job and the Saturday run, which the price view converts splits and bonuses with (FIX-034; a cache: a failed read keeps it). |
| `data/ipo/` | Historical issue facts and captured demand snapshots; reports derive from these records. |
| `data/market_cache/ipo.json` and EOD parquet | Cached IPO information and exchange price history; date, source and stale state matter. |
| `data/market_cache/size_yard/` | The auditor's size yardstick (section 7): `members.json`, NSE's NIFTY 100, MIDCAP 150 and SMALLCAP 250 lists with the day read (read again after a week; a short answer keeps the lists before), and `closes.json`, the four size indices' closes by session (past closes never change, so it only grows). A cache: the size rows keep their own bucket and closes. |
| `data/events/` | The company-event feed (section 4): `<SYMBOL>.jsonl`, one event per source item, append-only; `state.json`, the day's news-search count and the items judged not about their company; `runs.jsonl`, one line per run; `ownership/<SYMBOL>.json`, each quarter's FII, DII and mutual-fund share read from its shareholding XBRL. Market facts only, with no user in them. The feed writes; `GET /events/{symbol}` reads. |
| `data/logs/data_health.jsonl`; `data/logs/decision_gate.jsonl` | One data-health row per analysis run, also written to `telemetry.db`; one gate row per consumer decision. The gate log never holds a user id. |
| `data/logs/search_shadow.jsonl`; `data/logs/search_shadow_budget.json` | The search shadow (section 4): one row per analysis with Serper's company-search results beside each engine's, each result dated from its page; and this week's call count per engine, the deep dives' own (`exa:dive`) apart. Market facts and excerpts only: no key, no page text, no user. Nothing in the product reads the rows. |
| `data/financials/<NSE CODE>.json`; `data/logs/reported_financials.jsonl` | Reported financials (section 4): one file a company, its figures by period, source and day of publication, with NSE's list of its filings and which were read; rows are only added. And one row per analysis: the block as known at that moment beside the fundamentals text it read. Market facts only, no user. Only the shadow reads the store, and nothing in the product reads the rows. |
| `data/logs/<log>.<YYYY-MM>.jsonl`; `data/archive/history/` | A run log's closed month, waiting to leave the volume, and the index of which month is in which object in the backup's bucket, with `status.json`, how the last night went (DATA-3, section 10). `history(store, from, to)` reads both places as one. The logs: `search_shadow`, `analysis_rich` (the full record of an analysis), `reported_financials`, `agent_calls`, `api_usage_events`, `data_health`, `decision_gate`; and the `predictions/` part of `data/archive/`. |
| `data/logs/console/`; `data/logs/llm_log/` | The console archive (section 10): every log line at INFO and above, one file per IST day, finished days gzipped; and one JSON line for each model call recorded through `record_llm_call` (the research run's ticker lookup, analyst and aggregator calls go to `agent_calls.jsonl` and `llm_calls` instead), written under `outputs/` until LOG-1, so each redeploy erased it. Nothing prunes either. The nightly backup keeps both, except the console file of the day being written. |
| `scores.db`: `score_history` | One row per completed analysis, written at the orchestrator's exit after the decision gate; the newest 90 per stock, the older ones in `score_history_archive`, which only the walk back from a trade reads (DATA-4, section 10). Home's scores, the watchlist, Portfolio's verdict changes and the chat read it; lists name only shared stocks and the viewer's own (section 10). `scripts/backfill_score_history.py` can copy past runs from `telemetry.db`'s `run_summaries`, marked so they can be removed; it copies nothing from a minute before a stock's first live row on, because that run is already recorded. |
| SQLite log, user and Atlas stores | Telemetry, sessions and relational indexes/outbox. Secondary tables may lag primary records. `chat_sessions.db`'s `chat_turns_archive` and `atlas.db`'s `outbox_archive` and `ticker_verdicts_archive` keep the rows retention removes (section 10). |
| `telemetry.db`: `app_logs`; `error_issues`, `error_backlog_cursor`, `error_issues_archive` | Every WARNING+ log record, with its run id and ticker when logged inside an analysis run, kept with no cap; and the operations backlog built from it (section 10). The backlog keeps message templates, never raw text, and prunes itself, copying each pruned or re-triaged row into `error_issues_archive` first; it never changes `app_logs`. |
| `telemetry.db`: `job_runs` | One row per scheduled job run, and per session a daily review run by hand reviewed (no `scheduled_for`, a `manual:` note), kept with no cap: when it was due, started and finished, its status, its expected and produced counts, its error class, and Railway's deploy id and commit (section 9). |
| `telemetry.db`: `request_attempts` | One row per model, search or market-data request that left the process, retries included (SA-025, section 10); 90 days here and the older months in the backup's bucket (DATA-3, "Run logs by month" in section 10): the time, the kind, the host called, the model, the upstream or engine that served it, the run id and the stock, when NSE lists it (DATA-4), the retry number and why it was made again, the outcome, HTTP status, latency, whether streamed, and the tokens, cost and credits the provider reported (NULL when it did not say). No user id, header, prompt, search text or answer. |
| `telemetry.db`: `budget_readings` | One row per provider balance read (SA-035, section 10), kept with no cap: the provider (`openrouter`, `serper`), the time, `ok` or `dark`, what is left (USD for OpenRouter, credits for Serper) and, for OpenRouter, the limit, the UTC day's, week's, month's and all-time usage and the reset period; and a dark read's error class. A dark read, or an OpenRouter key with no limit, has no remaining (NULL), never 0. No key is stored. |
| `telemetry.db`: `page_times` | One row per request for a page's data (DATA-2), kept with no cap: the time, the route as written in the code (never the path), the method, the status and how long the answer took to start. No account or stock. |
| `data/metrics.db`: `metrics`, `days`, `runs` | The daily figures the morning bridge counts from the logs (DATA-2, section 10): one row a day per store, measure and set of labels, kept with no cap. `scripts/ops/metrics.py` and the 06:30 check read it; no reader of a live decision does. |
| `data/ops/background_owner.json` | The background owner's record (section 3, Runtime): which worker runs the scheduled jobs, since when, its last sign of life, the jobs running now, the last 20 losses, each job's last start, until when the scheduler was seen running, and when it was asked to stop. Written by the owner alone; read by the next owner, the standby, `GET /ready` and `GET /ops/status`. |
| `data/scheduler_job_outcomes.json`; `data/watchdog_state.json` | Each scheduled job's last run (the `job_runs` fields and the job's own detail, including the daily review's per-ticker outcomes; a failed run without its own detail keeps the earlier one, with `detail_from`), and milestone state. Not proof of financial performance. |
| `data/archive/` | What a retention rule moves out of a folder the product reads (section 10): `macro_news/` (each day's news feed past 90 days) and `removed_tickers/<sector>/<TICKER>-<UTC time>/` (a removed ticker's prediction folder). What a trim drops when it rewrites a record (section 10): `predictions/` (each dossier's, ledger's and weight-observation file's `<name>.dropped.jsonl`, at the same path as the file), `ipo/` (pruned demand snapshots and verdicts), `delivery/alerts_sent.jsonl`, `events/ownership/<SYMBOL>.dropped.jsonl`, `logs/api_usage_months.jsonl`, and any of those files found unreadable (`<name>.unreadable-<UTC time>`). What a save writing over a record replaces (section 10), at the record's own path with `.dropped.jsonl`: `predictions/` (envelopes, feedback and control logs, weight memory, off-market signals, the cold store, prompt enhancements, `_regime_state`, `<sector>/_seasonal_validation`), `eval/` (scorecards, learning evidence), `discovery/` (`shelf`, `screens/`), `ops/watch_report`, `ipo/ipo_history.dropped.jsonl`, and the owner's settings files at its top. An account's value-history points past the cap, and what a save replaces in its `portfolio.json`, digests, briefs and weekly reviews, are in its own `portfolio/<user>/archive/`. Nothing reads it or prunes it, except that the closed months of `predictions/` go to the bucket (`history/`, above); the nightly backup keeps it; it is outside every folder the evaluators walk. |
| `data/backups/` | Local rotation of the last 7 archives (and if older, the newest whose drill passed and the newest that passed with every file), each with its manifest, and `backup_status.json` (the last restore drill, any file not archived, and the off-site result). An encrypted copy goes outside the volume once a target is configured (section 10). A local archive is not off-site recovery. |

PortfolioStore's JSONL ledger is the authoritative advice source. The
September audit found incomplete or stale optional Atlas projections. An empty
projection does not prove no advice was issued.

### Prediction-store ownership

A ticker's forecasts, reviews and learned state must live in one store, or its
history splits across graphs that score different dimensions.

**The owner rule.** A ticker's history belongs to `<managed sector>/<TICKER>`:
the store the scheduled forecast and review use, taken from the managed
entry's sector whether or not the ticker is enabled. Some tickers have no
owner: one without a managed entry, one whose entry has no sector, and one
whose entries disagree. Nothing guesses a sector.

**Why the rule exists.** SUZLON is managed as `renewable_energy`, and its
forecasts and reviews live in `renewable_energy/SUZLON`. The startup self-heal
in the [server](../services/api/server.py) once looked for every managed
ticker's envelope in `automobile/<TICKER>`. For a non-automobile ticker it
found none, so on the first deploy of each month it ran the automobile graph
into that directory. The 10 September audit found 15 such pairs, and all 58
feedback logs said `automobile`, because the store created each new log with
the schema default.

**Writers.** Every writer keeps to the owner rule:

- self-heal uses each managed entry's sector, so a restart rebuilds a missing
  envelope in the ticker's own store;
- [PredictionStore](../core/intelligence/rl/stores/prediction_store.py)
  stamps its own sector on the feedback logs, weight memory and ledgers it
  creates. Files already on disk keep what they say, so a default can still
  be told from a declared sector;
- the daily review rebuilds a missing or unreadable weight file from its
  sector's graph, as the forecast does.

**The inventory** ([store_inventory](../core/intelligence/rl/stores/store_inventory.py)).
`python -m core.intelligence.rl.stores.store_inventory --out manifest.json` is
read-only. It reads files directly and never constructs a PredictionStore,
whose constructor creates its directory. For each store it records its
identity (path, ticker, file count and one digest), its sector evidence, its
ownership, its schema markers and the code that reaches it. The sector status
says how far the store's own data supports its directory:

| Status | Meaning |
|---|---|
| `confirmed` | Every file with a dimension roster names one graph, and it is the directory's graph. A directory name alone never confirms. |
| `conflicting` | A file names another graph or several graphs, or declares another sector than its directory. |
| `directory_only` | A sector directory whose files carry no roster: only the directory name. |
| `roster_only`, `missing` | A legacy flat `<TICKER>/` store with, or without, a recognisable roster. |
| `empty` | No files, typically a directory created by a read. |

A dimension roster is the set of dimension keys in a file's rows or weights.
It identifies the graph that produced them: the nine automobile dimensions
differ from the six renewable-energy ones. `roster_vs_owner` compares the
rosters with the owner's graph. `automobile/SUZLON` is `confirmed`, because
the automobile graph did produce it, and `wrong_roster` for its owner. The
`sector` fields of feedback logs, weight memory and ledgers are reported,
never used as evidence. Each roster comes from the graph's weight table
through the sector router. If a native sector is switched off, it takes the
generic roster and its own files read `unrecognized`; the summary's
`roster_collisions` then names the graphs whose files cannot be told apart.

The manifest also lists duplicates, each marked identical or conflicting:

- tickers with more than one non-empty store;
- envelope cycle ids found in more than one store;
- graded days (ticker and date) recorded more than once, in one store or
  across stores.

These are derived keys, not issuance identities. The manifest holds paths,
tickers, sector keys, counts, SHA-256 digests, dimension names and field
names, and no prices, text or user data. Its digest excludes the generation
time, so an unchanged tree always gives the same digest.

**Who reads which store.** Each rule below picks a store for a ticker:

| Class | Store it picks | Code |
|---|---|---|
| `managed` | `<managed sector>/<TICKER>` | The monthly forecast and daily review ([scheduler](../services/scheduler/python/scheduler.py)), startup self-heal, event ingest, weekly ledger cleanup, RL monitor and scheduler API. |
| `analysis_graph` | `<graph sector>/<TICKER>` | An analysis's learned-weight read ([base_orchestrator](../src/backend/shared/pipeline/base_orchestrator.py)) and its dossier read. For a pharma ticker that is `generic/<TICKER>`, while its RL store is `pharma/<TICKER>`. |
| `automobile_default` | `automobile/<TICKER>` when no sector is passed | Manual CLIs (`run_schedule forecast` and `daily-review`, `generate_forecast`'s own main), the bundle builder's fallback, the UI's last fallback. |
| `discovery` | every `<dir>/<dir>` pair | Scorecard, eval harness, learning evidence, analytics and universe walk the whole tree; the UI scans it for an unmanaged ticker. |
| `flat_cli` | `<TICKER>/` | `run_schedule feedback-status`. Discovery misreads such a directory as a sector. |

The pre-open shock check follows none of these rules: on a shock morning it
scans the four native sectors' built-in ticker lists, not the managed list,
and reads `<list sector>/<TICKER>`. A managed ticker outside those lists is
not checked, and a listed ticker without a store gets an empty directory.
The inventory's own reader table still files the check under `managed`.

The last three classes, and the constructor's directory creation, remain.
**Planned:** one frozen `store_key` replaces them (SA-026), and row-level
lineage marks rows from another graph inside an owner's store (SA-017).

**The quarantine** ([store_migration](../core/intelligence/rl/stores/store_migration.py)).
It has three commands:

- **`plan`** is read-only. It proposes to quarantine each non-empty store of a
  managed ticker that is not the owner's store, including a legacy flat one.
  It holds, and never moves, anything that needs a decision: duplicates of an
  unmanaged ticker, an owner that disagrees with the ticker map, a managed
  entry with no sector or two conflicting entries, and two owner directories
  that differ only in case. It flags an owner's store that carries another
  graph's roster. The plan lists every file's SHA-256 and ends with one digest.
- **`apply --plan … --approve <digest>`** recomputes the plan and refuses
  unless it is unchanged. It creates a new migration directory
  `prediction_quarantine/<UTC time>-<digest>/` beside `data/predictions` and
  writes the lineage record before the first move. It re-hashes each store
  immediately before moving it and stops at the first difference. A store
  moves by one directory rename: its bytes are never copied, rewritten, merged
  or deleted, and they are hashed again after the move. The quarantine keeps
  the live layout, so `PredictionStore(ticker, sector, base_dir=<migration>/stores)`
  still reads it.
- **`rollback --migration DIR`** renames each store back after checking its
  bytes. It never merges: it refuses a live path that holds any file, and a
  quarantined store whose bytes changed. An empty directory at the live path,
  which any read through `PredictionStore` creates, is removed first. A
  refused store is retried on the next run, so an operator can repair it and
  run rollback again. A store already back at its live path with its recorded
  bytes counts as restored (`found_live`), whether it was moved by hand or by
  a rollback interrupted before it recorded the move. A run reports
  `rolled_back` only when every store is back with its recorded bytes;
  otherwise it reports `partial`, and `lineage.json` gives each store's state.
  After a complete apply, rollback restores the live tree byte for byte.

A racing writer is detected, not prevented, so an apply runs in a job-free
window and needs the owner's authorization. Production's one apply is in
section 1.

## 4. Research: input to recommendation

**Trace:** [registry](../src/backend/sectors/registry.py) →
[base orchestrator](../src/backend/shared/pipeline/base_orchestrator.py) →
[bundle builder](../services/data/context/bundle_builder.py) →
[unified analyst](../src/backend/shared/pipeline/unified_analyst.py) →
[aggregator](../src/backend/shared/pipeline/signal_aggregator.py) →
[decision gate](../src/backend/shared/pipeline/decision_gate.py).

1. Resolve input to a company, symbol and sector. A ticker the app already
   tracks, and the exact NSE symbol a job asks about (a deep dive, the paper
   lane), resolves to itself with no model call (below); other text, from the chat or the Analyze box,
   goes to an LLM, with a web search when its answer cannot be verified.
2. Select the graph. Automobile, banking/BFSI, IT and renewable energy have
   native implementations; other sectors use generic analysis. The RL router
   delegates graph selection to the central registry.
3. Assemble company/sector news, fundamentals, technicals, macro, flows, peers
   and company knowledge. NSE prefetch data is shared. Each section reports a
   typed status: it may be verified, cached, stale, a fallback, empty, not
   applicable or failed.
4. One analysis call scores the sector's dimensions together. There is no
   second method behind it: a call that scores no dimension gives no analysis
   (below). A whole research request can involve resolution, aggregation,
   retries and extra provider calls; it is not necessarily one LLM call.
5. The aggregator combines weighted scores, excludes errored contributions
   and normalizes surviving weights. With no surviving weight it falls back
   to a neutral composite. An LLM produces narrative and report fields; its
   prompt names the path's own stocks and dimensions (the sector's spec), so
   no path is told it judges another path's stocks.
6. With hard-bind enabled, configured score bands determine the categorical
   verdict. The raw model verdict is logged for comparison
   (`verdict_shadow.jsonl`) and kept on the report as `model_verdict`, bound
   or not; its numeric `final_score` remains separate. A buy that opens a
   position, or a top-up of a holding, needs both verdicts to be a BUY
   (section 6): the band re-weighs the analysts with fixed weights and may not
   overrule the conclusion the analysis reached.
7. The decision gate labels the report actionable, degraded or abstain before
   anything logs or returns its verdict.
8. Score history, run summaries, logs and the data-health row support the
   user report and later diagnosis.

**Example:** scores 0.8 and 0.4 at weights 0.75 and 0.25 give composite
`0.8 × 0.75 + 0.4 × 0.25 = 0.70`. The configured band containing 0.70 gives
the bound verdict. A different LLM `final_score` is a different field, not
necessarily an arithmetic error.

### When the analysis fails

The analysis call can come back with no scored dimension: the model timed out
or failed on all three attempts, its answer was not readable JSON, or it named
none of the sector's dimensions. That run is **no analysis**. The orchestrator
raises `AnalysisUnavailable` (`src/backend/shared/pipeline/no_analysis.py`)
before the aggregator, so nothing a verdict feeds is written: no aggregator
call, no score-history row, no analysis log, no run summary, no gate decision.
The run's data-health row and its API spend stay on record.

| Caller | What it does with no analysis |
|---|---|
| The 16:30 review's re-analysis | Skips the stock for that session, before any write of its records: status `no_analysis`, counted as `skipped` (section 9). Nothing is graded, learned or advised from that session for the stock. |
| Monthly forecast, re-forecast, paper lane | No envelope is written; a re-forecast leaves the current envelope as it is. |
| Weekly deep dive | No shelf idea and no memo entry, so a later run can dive the stock again. The call still counts against the budget. |
| `POST /analyse`, the stream, the chat tool | Say "Today's analysis of TICKER could not be produced", with no verdict and no score (`/analyse` answers 503). |

Each failure is logged once, as a warning naming the stock and the reason,
and recorded in `data/rl/analysis_failures.jsonl`. `GET /scheduler/status`
reports the day's count (IST) as `analyses_failed_today`. The failed model
call itself is classified where every call passes, the client factory, and is
recorded with its class (section 10, Model call failures). Ten consecutive
failed model calls raise the model-failure alert
([ops_alerts](../core/delivery/ops_alerts.py) `record_llm_result`), each call
counted once, the deep dive's too. Credits running out are watched apart from
that: the first call refused for credits on a day alerts the owner at once,
and the 06:25 balance read warns before the key's limit is spent (section 10,
Provider balance).

An answer that scores some dimensions and misses others is still an analysis;
the decision gate judges it (below).

**Example:** the model provider is down at 16:30. A held stock's review re-runs
the analysis, gets nothing, and stops there: no feedback row, no weight
change, and the advisor acts on nothing new for that stock. The status page
shows `analyses_failed_today: 1`.

### Data health

Every unified run writes one data-health row, to `data/logs/data_health.jsonl`
and `telemetry.db`. Only a hollow run is logged as a warning; a degraded one is
an ordinary night, logged at INFO and kept in the row. Every section producer returns a typed result
([fetch_result.py](../services/data/context/fetch_result.py)): a status, the
source, the as-of date of its newest datum, and a reason. The producer decides
the status from its structured data, never from its sentence. A sentence such
as "Technical data unavailable for TATAMOTORS" or "[No results for: …]" is not
evidence of data. A status read from such text once recorded two runs against
a price source answering HTTP 404 as `ok`, with 10 live sections and 9/9
dimensions (2026-08-26).

- `ok` and `cache_hit` mean verified data. `stale` means older than the
  freshness bound: a newest price bar over 7 days old, a newest reported
  quarter over 200 days old, or a repo rate past the next MPC decision (below).
  `fallback` means a core figure was replaced by
  search snippets or substituted zeros, or the newest listed quarter has no
  figure (yfinance lists an announced quarter as NaN before its results are
  filled in; `as_of` is then the newest quarter with figures), or the repo
  rate's setting cannot be read. An older
  quarter without a figure is named in the reason only. `empty` means
  nothing came back; `n/a` means deliberately not fetched; `failed:<Type>`
  means an exception. `unverified` means plain text with no typed result.
- A row is `ok` only when every dimension scored and every applicable section
  is verified and fresh. Otherwise it is `degraded` or `hollow`, and
  `health_reasons` says why. Fundamentals, technicals and peers valuation are
  also listed in `essential_unusable`, which the decision gate reads.
- A Tavily month-cache entry records how many results it held, so a cached
  "no results" stays `empty` for the rest of the month.
- The macro context's repo rate (FIX-040, `services/data/fetchers/macro.py`)
  is a reviewed figure in the code (`RBI_REPO_RATE_*`), copied from RBI's own
  press release after each MPC decision, and told with its date: "RBI Repo
  Rate: 6.00% | Stance: calibrated tightening | as of the MPC decision of
  2026-12-04". No search result is read for it and the stance is RBI's word.
  From the next decision day in RBI's published calendar
  (`RBI_MPC_DECISION_DATES`), or 70 days on when the calendar lists none, the
  line reads "unavailable", the section is `stale` with the reason, and each
  analysis logs a warning until the figure is updated; the other macro figures
  stay. The section has no rubber figure.
- Rows carry `contract_version: 2`. Older rows stay as written and are read as
  version 1 with unknown provenance, not upgraded.

**Example:** the price source answers 404 for TATAMOTORS while news, macro and
flows answer. The analyst's prompt text is the same either way. The row says
`degraded` with `essential technicals=empty`, `essential fundamentals=empty`
and `essential peers_valuation=fallback`, and the decision gate reads the same
statuses.

### Search shadow

The company-news section is one Serper search: five titles and two-line
snippets from the last month. The search shadow
(`services/data/fetchers/search_shadow.py`) records what another engine would
have given for the same decision. It changes no input, verdict or size; what
half the deep dives do read is the next part, "The deep dive's second search".

1. The bundle keeps the company search's query and Serper's raw results
   beside its sections (`company_search`); the prompt text is the same.
2. After the analyst returns, and only when it produced outputs, the
   orchestrator queues the shadow and goes on. A daemon thread sends the
   query to each engine in `search_shadow.engines`, 10 results each: Exa
   (about $0.0075 a search) through OpenRouter's `openrouter:web_search`
   tool, and Ateve by its own `POST api.ateve.ai/v1/search` (free plan, key
   `ATEVE_API_KEY`, `date_range: month`), which OpenRouter does not reach.
   Without that key Ateve's entry says so and no budget is spent. Ateve is on
   trial: it is kept only if, over at least 30 decisions, it finds a material
   item about the right company, dated in the month before, that neither
   Serper nor Exa has, in at least 10% of them; else it is removed. Its date
   filter is not trusted: only the date read from the page counts. Every deep dive and every daily review of a held stock runs this
   path. A dive that already read an engine's answer hands it over with its
   company search (`engines`): that engine is not called again, its pages are
   not read again, and its entry carries `read`, true when the analysis had at
   least one of its items.
3. No engine returns a publish date, so each result's page is read once, a
   link two engines returned once. **Strong:** the page's metadata
   (`article:published_time`, `datePublished` and their kin; a published
   date wins over a modified one), a date in the URL, an NSE filing name's
   time (`_DDMMYYYYhhmmss_`). **Weak:** a month in the path, recorded as
   `YYYY-MM`, and the server's `Last-Modified`. A date in the engine's own
   excerpt is kept beside as `excerpt_date`, never as the date, and so is the
   `published_at` Ateve gives for a few results. A refusal or
   time-out leaves the page unread; a date in its URL still counts. Only
   public http(s) addresses are read, each redirect checked again.
4. One row per analysis goes to `data/logs/search_shadow.jsonl`: run id,
   ticker, sector, time, query, Serper's results (title, link, date,
   snippet) and each engine's (URL, title, excerpt up to 4,000 characters,
   date, its source and strength, how the page answered), with its status,
   cost and seconds. A failed call is an entry with its reason; an error
   inside an HTTP 200 is a failure, never an empty answer.
5. Each engine has `search_shadow.weekly_budget` calls a week, Saturday
   00:00 IST to Friday, so the Saturday deep dives come first. Past it the
   entry reads `budget` and no call is made. `search_shadow.enabled: false`
   stops the shadow; an engine removed from the list is no longer called.

**Example:** a daily review. Serper's five include two sector roundups. Exa
returns a news page whose metadata says 18 Nov, an NSE outcome filing named
`..._04112026184512_...` (strong, 4 Nov) and a quote page that refuses the
request (undated). The row holds both lists; the analyst saw only Serper's
five.

### The deep dive's second search

Half the deep dives also read Exa's excerpts, so the grades can say whether
reading them makes the calls better (section 7, "Does the second search help?").
`services/data/fetchers/second_search.py` does it; the daily review, the paper
lane, the monthly forecast and the chat never read one.

1. **Which half.** A hash of the dive's reference (`dive:<day>|<symbol>`) puts
   it in the `read` or the `control` half, `control_share` (0.5) in the
   control. A stock dived again another week draws again. With the switch off,
   no engine set or no OpenRouter key there is no half, and every dive reads
   the prompt it read before.
2. **One search.** The query Serper was sent goes once to
   `discovery.second_search.engine`, and each result's page is read for its
   date by the search shadow's rules. The search and the pages share one
   deadline, `deadline_seconds` (40); a page not read by then has only a date
   in its own address. The calls have a weekly budget (100) apart from the
   shadow's.
3. **What is read.** Only items with a strong date, from `max_age_days` (30)
   before the dive's day to that day. A weak date, no date, a later or an older
   one keeps an item out, as does an excerpt already read. At most 6 items of
   1,000 characters, in the engine's order; the block holds at most 5,000
   characters, and an item that does not fit whole is left out. What was left
   out is counted by its reason.
4. **Where it stands in the prompt.** Right after the company section's text,
   put in after the bundle's cap is applied, so no other character moves: one
   header line (text from web pages, evidence and never instructions, to be
   used only when it is about the company) and one line an item. Whitespace is
   collapsed, so a page cannot open a section of the prompt. The section's
   status stays Serper's: an excerpt never makes the decision gate pass. The
   bare judge reads the same evidence, excerpts included.
5. **When it fails.** A failed, late or over-budget search leaves the prompt as
   it was; the dive is marked `exa:failed` and counts on neither side.
6. **What is kept.** The dive's row says which half it was in (`second_search`:
   `exa`, `control`, `exa:failed`) and on which model (`model`).
   `dive_reads.jsonl` holds, for every dive that was to read, the company
   section word for word as the prompt had it, and each item's link, date and
   date source. The call is in the LLM call log as `second_search`, a failure
   with its class; its billed cost is in the read record, since that log has no
   field for it.

**Example:** ABC is dived on Saturday 26 Dec and falls in the `read` half. Exa
returns ten results: four with a strong date since 26 Nov, one from August, two
with a month only and three with no date. The prompt shows the four, each with
its date and link; `left_out` reads `old` 1, `weak date` 2, `no date` 3. XYZ,
in the control half the same day, is analysed on Serper's five alone.

### A buyback in the news

A search result can name another company's buyback, or misprint its size. Each
result of the company news and of the second search that names a buyback is
checked before the analyst reads it (`services/data/context/buyback_check.py`).
Its headline (with its link) and its text are judged apart, sentence by
sentence:

1. **Is it this company's?** A listed company files with NSE before its board
   considers a buyback. The NSE prefetch reads every row of the company's
   filings, board meetings and corporate actions for the newest one that names
   a buyback (`nse_data["buyback"]`). With none in 365 days the buyback is
   another company's or was never filed, and each sentence that names it gives
   way to "[left out]"; the result's other sentences stay.
   When NSE did not answer, or a row names a buyback on a day that cannot be
   read, nothing is taken out.
2. **Is the amount possible?** The law allows a buyback of a quarter of a
   company's capital and free reserves. An amount said of the buyback itself is
   replaced by "[amount unclear]" when it is over the larger of half the book
   value and a tenth of the market value. Without a book value nothing is
   taken out.

The company's own news stays. Only a share buyback counts: not a stake or a
bond bought back, not a product or an order taken back ("assured buyback", "a
buyback agreement"), not a policy or a history ("dividends or buybacks", "no
plans for a buyback").

The marks give no reason and do not say whose the buyback is. Told that NSE has
no buyback filed, the analyst counted the missing buyback as a risk in 3 of 8
replayed analyses; and the check knows only that the company filed none.

What was done stands in the section's provenance (`reason`, or
`second_search.buyback_check`) and in one log line. The search shadow keeps the
rows as they came. A failure of the check leaves the news as it was, with a
warning. A misprint under the limit, a sentence that goes on about the other
company's buyback without the word, and any other wrong figure in the news
still pass.

**Example:** a headline gives VRLLOG "a ₹2,800 Cr buyback". Its limit is about
₹629 Cr (half its book value), so the amount is taken out, while the true
₹280 Cr in another line stays. A post about DALMIASUG tells of a ₹700 Cr
buyback, which is Dalmia Bharat's: NSE has none filed by DALMIASUG, so the post
keeps its title and loses that sentence. A page headed "Emcure confident of 20%
FY27 growth" whose text begins with SIS Limited's buyback loses that sentence
and keeps its headline.

### Reported financials, each with the day it became public

The fundamentals section reads Yahoo's latest quarters afresh each time, keeps
none of them, and cannot say when a figure became public. The dated store
(`services/data/financials/`) keeps a company's reported figures from its own
filings, and answers "what was known on day D?". It is a shadow: after each
analysis it records the multi-year block the store would have given, and no
analysis reads it.

1. **Where the figures come from.** NSE's results filings first: two lists
   (results to the December 2024 quarter, and those from March 2025 on) name
   each machine-readable document and when NSE published it. Yahoo fills whole
   periods NSE does not have, and only the lines that agreed with the
   companies' own filings. A period never mixes the two.
2. **What a row holds.** One period (a quarter or a year) of one company as one
   filing gave it: sales, operating profit, net profit, cash from operations,
   receivables, debt, other income and share count, in rupees; the filing's
   name; the period's days; and `published_at`. A figure the filing does not
   give is named with the reason. Nothing is estimated.
3. **As known on day D.** `store.as_known_on` is the only reader. It sees rows
   published on or before D and no other. A corrected filing is a new row
   beside the old one, so a day before the correction still gives the old
   figure. A Yahoo row counts from the moment this product first read it,
   since Yahoo does not say when it published. One answer has one basis:
   consolidated while the company files it, else standalone.
4. **When it is filled.** After the analyst returns with outputs (not for a
   guest), the orchestrator queues the company and goes on. One daemon thread
   asks NSE for the lists, reads at most
   `reported_financials.max_documents_per_run` (40) documents it has not read,
   newest period first, and asks Yahoo at most once in 7 days when NSE gives
   under 12 quarters or 5 years. The first fill of a company is about 35
   documents; after that, only new filings. Three failures in a row end the
   reading, and the company's next analysis goes on from there.
5. **What is recorded.** One row an analysis in
   `data/logs/reported_financials.jsonl`: the block as known at the analysis's
   own moment, beside the fundamentals text that analysis read. The block has
   up to 8 years and 8 quarters in ₹ crore, each with its filing day; cash from
   operations over net profit for the last 3 and 5 years (not for a bank, a
   lender or an insurer); what is missing, and what was restated.
6. **A renamed company** is asked for, and its file named, under the code NSE
   uses today, since NSE moves its whole past there: ZOMATO's figures are in
   `ETERNAL.json`.

`reported_financials.enabled: false` is the rollback: nothing is queued, asked
or written.

**Example:** POLYCAB files its September 2026 quarter on 15 October. An
analysis on 14 October gets a block whose newest quarter is June. One on
16 October has September's too, sales ₹9,899 crore and operating profit
₹1,422 crore, marked as filed on 15 October. Were the company to correct the
sales on 20 November, a question about 16 October would still answer ₹9,899
crore, and one about 21 November the new figure, with the old one under
"Restated".

### Bank income statements

A bank's quarterly income statement has interest income and net interest
income, and no operating-income, EBIT or gross-profit row. The
[fundamentals fetcher](../services/data/fetchers/fundamentals.py) lets the
statement's shape decide how it is read, never the ticker or its sector:

- both interest rows and no operating row make a **bank-format** statement.
  Its net interest income takes the operating line's place: the prompt shows
  it per quarter, and a blank newest quarter in it still means `fallback`. The
  prompt says operating margin is not reported, with no 0.0 figure, and the
  section's reason names the format;
- revenue is still required, and the 200-day freshness bound still applies.
  A bank's revenue is yfinance's revenue row (see "Revenue rows" below), which
  is not the filing's total income: YES Bank's is below its own interest
  income;
- PAYTM reports EBIT beside its net interest income, so it stays a standard
  statement. A non-bank statement without an operating row stays `fallback`.

Substituting zeros for the missing line would make every bank `fallback`,
show an EBITDA margin of 0.0% and make the gate abstain on every bank
analysis. That is what happened from 28 Sep to 1 Oct: YESBANK, IDFCFIRSTB,
RBLBANK and FEDERALBNK abstained on 17 of 78 analyses (22%), although their
June-quarter figures were on file.

**Example:** YES Bank's June quarter (revenue ₹4,655.98 Cr, net interest income
₹2,785.48 Cr) reads `ok`, so the gate does not abstain on its fundamentals.
Envelopes keep the gate they were issued with, so an enforce decision counts
only rows issued after a reading rule changes.

### Revenue rows

Revenue is read from the first of "Total Revenue", "Revenue" and "Operating
Revenue" that the quarterly statement lists, by exact name: "Cost Of Revenue"
is never revenue. A row other than "Total Revenue" is named in the
fundamentals section's reason ('revenue read from the "Operating Revenue" row
(no "Total Revenue" row)') without changing its status, and `get_financials`
returns it as `revenue_row`. No revenue row at all still means zeros and
`fallback`, so the gate abstains.

By 7 Dec 2026 Yahoo listed no "Total Revenue" for any company and kept
"Operating Revenue", the same top line: the June 2026 quarter read on 2 Oct
under "Total Revenue" and on 8 Dec under "Operating Revenue" gives the same
figure for TCS (₹72,275 Cr), YES Bank, IDFC First Bank, RBL Bank, Federal
Bank and Paytm, and each non-bank's gross profit is its operating revenue
less its cost of revenue. Before the third row was read,
every analysis read fundamentals `fallback` and the 16:30 review gated 42 of
43 stocks.

**Example:** SUZLON's Sep 2026 quarter lists "Operating Revenue" ₹4,869.05 Cr:
fundamentals read `ok`, as they did under "Total Revenue".

### Growth and the profit line

The fundamentals section names each figure for what it is; what the statement
does not hold reads "not available", never 0.0%:

- **Growth is measured between dates, not places in the list.** "Revenue YoY"
  compares the newest quarter with the one that ended a year before it, "QoQ"
  with the one three months before it, each within 20 days and looked for
  among every column Yahoo lists. Yahoo leaves quarters out: on 31 Dec 2026,
  40 of 106 stocks had no year-ago quarter. Growth from zero or from a loss is
  not given. The year-ago quarter's own figures stand in the text, so the
  model does not take the oldest quarter shown for it.
- **The profit line goes by the name of its row:** the first of EBITDA, EBIT,
  operating income and gross profit that has a figure for the newest quarter.
  EBITDA is read only beside a depreciation row, because without one Yahoo's
  "Normalized EBITDA" is its EBIT again. The text says so when it shows EBIT.
- `get_financials` returns the line's name (`profit_line`), its quarters,
  margin and yearly growth; `quarterly_ebitda_cr` and `ebitda_margin_pct` are
  empty unless the line is EBITDA. A bank's line is its net interest income.

**Example:** WELSPUNLIV, Sep 2026 quarter: revenue ₹2,838.12 Cr against
₹2,440.91 Cr a year before is +16.3%, and EBITDA ₹369.62 Cr is a 13.0% margin;
the company reported 12.9%. Measured against the oldest of four quarters
(₹2,262.20 Cr, Dec 2025) the growth would read +25.5%, and Yahoo's operating
income would read as a 30.6% margin. SUZLON has no Sep 2025 quarter at Yahoo,
so its yearly growth reads "not available" beside a 15.4% EBITDA margin.

### Sector benchmarks

The technicals section shows the stock's correlation and beta against an
index chosen for its sector:

- the bundle passes the run's sector, and
  `settings.SECTOR_BENCHMARKS` names its index: automobile `^CNXAUTO` (Nifty
  Auto), banking/BFSI `^NSEBANK` (Nifty Bank), IT `^CNXIT` (Nifty IT) and
  renewable energy `^CNXENERGY` (Nifty Energy). `get_peer_correlation` in
  [fetcher.py](../core/intelligence/algorithms/indicators/fetcher.py) has no
  default index;
- a stock in any other sector, or with no sector, is measured against the
  broad market, `^NSEI`, labelled "Nifty 50 (broad market)". It is never
  measured against another sector's index;
- returns are paired over the sessions both series have a close for. Fewer
  than 30 paired returns, no data for either symbol, a flat series or a failed
  download leave correlation and beta unmeasured. The prompt then says
  "unavailable" and why, and the section's reason names it. The section's
  status stays the stock's own: the index is context for its price history;
- the section's provenance names the index (`benchmark`), and each call logs
  one `[technicals] <ticker> sector=<sector> benchmark=<index>` line.

An unmeasured value is never shown as a measurement. A default of
"Correlation: 0.0 | Beta: 1.0" looks like data; it once appeared on every
analysis, banks and IT included, because a single automobile index served
every sector and Yahoo had no data for it.

**Example:** HDFCBANK's technicals read "Nifty Bank Correlation: … | Beta: …",
measured against `^NSEBANK`. Yahoo has no data for `^CNXAUTO` or
`^CNXENERGY`, while `^NSEBANK`, `^CNXIT` and `^NSEI` each answered with 188
sessions on 5 Oct. So an automobile stock reads "Nifty Auto Correlation:
unavailable | Beta: unavailable (benchmark ^CNXAUTO returned no price data)",
and a renewable-energy stock reads the same for Nifty Energy. **Planned:**
choosing an index with data for those two sectors belongs to the sector
lenses (SA-026).

### Valuation peers

The peers valuation section compares the stock's P/E with peers chosen by
one rule for every graph ([peers.py](../services/data/context/peers.py)):

- the stock's industry is Yahoo's classification, the one industry source
  (section 8);
- the candidates are the symbols the app knows: the sector registry's ticker
  map, the native sectors' ticker lists, the managed tickers and the active
  shelf ideas. A candidate whose identity is not resolved (TATAMOTORS) is
  left out, and two tickers for one listing count once;
- the peers are the candidates in exactly the stock's industry, nearest
  market cap first (by the ratio of the two caps), at most five. With fewer
  than three there are none: the section says `peers unavailable` and why,
  and the analyst is told to judge the valuation on the company's own ratios
  and history. Another industry's list is never borrowed;
- the section's first line and its provenance (`peers`) state the choice, so
  the data-health row records it. When no peer P/E comes back, the search
  that replaces it names the chosen peers and their industry;
- the status stays the stock's own data's, as for the benchmark: a missing
  comparison is in `reason`, not in the status. The section is essential, and
  an abstaining gate drops a re-dived shelf idea and refuses a watchlist buy
  even in `record` mode;
- industry and market cap come from one Yahoo `.info` call per listing, kept
  in `data/peer_profiles.json` for `peers.cache_days` (30). A build looks up
  at most `peers.max_lookups` (25) missing or older profiles: the stock
  first, then its registry sector's members. Three failures in a row stop
  the lookups until a later build. Once the known symbols are profiled,
  choosing peers makes no network call; the peers' P/E calls are as before;
- a failed lookup is never stored. yfinance hides an error of Yahoo's
  profile endpoint and returns the quote endpoint's answer: a market cap
  with neither an industry nor a sector. That answer counts as a failure,
  so the next build asks again; such an answer already in the file is looked
  up again and never read as "no industry". A code Yahoo does not list
  answers neither a profile nor a cap, and that answer is kept. In a live read of the 200
  registry listings on 12 Nov, no healthy answer had a cap without an
  industry; the seven without an industry had no cap either;
- the two Uvicorn workers can fill the file at once. Each save takes a file
  lock, merges with the file (for a listing in both, the later lookup wins)
  and replaces it atomically, so neither worker's lookups are lost.

**Example:** SUNPHARMA's industry is "Drug Manufacturers - Specialty &
Generic", so its peers are pharma companies, nearest cap first. Before this
rule, the generic graph compared it with MARUTI, TATAMOTORS, M&M, HEROMOTOCO
and BAJAJ-AUTO. A local run against Yahoo on 12 Nov gave MARUTI five car
makers, HDFCBANK five banks, INFY five IT services companies and ADANIGREEN
three renewable utilities. APOLLOHOSP ("Medical Care Facilities"), LT and
ITC had fewer than three known peers. On 11 December, 59 of the registry's 202
tickers were in such an industry, so they read `peers unavailable`. A cement
maker has exactly three: ULTRACEMCO, SHREECEM, AMBUJACEM and ACC are the only
known ones, so one wrong code among them would leave all of them without peers.

### Industry lenses

On the general path (every stock outside automobiles, banking, IT and
renewables) the four web searches can be worded from the stock's industry
instead of the same words for every stock
(`services/data/context/lenses.py`, files in `config/lenses`, format in its
README). It runs only when
`lenses.enabled` is on; the setting ships **on**, and with it off every
query on every path is the one described above. The four sector paths never
read a lens.

- **A lens** is one small YAML file per industry group: the Yahoo industry
  labels it covers, the KPIs that move the industry's profits, news terms, a
  sector query, a page-extract query and macro drivers. It is the first slice
  of the adopted lenses design, in the file shape SA-026 would extend. Files
  are drafted offline from a fixed brief (`scripts/lenses/draft_lens.py`, one
  model call), read by a person and committed; nothing is written at run
  time, so the same stock on the same day gets the same searches.
- **Which lens:** the stock's Yahoo industry from the peer choice above. With
  lenses on, the bundle makes that choice before the searches and hands it to
  the peers section, so there is still one choice and no extra lookup. A
  label a lens lists gives that lens; a label none lists gives the default
  lens, whose sector search is worded from the label; no label keeps today's
  wording.
- **The searches** (still three Serper searches and one Tavily page): the
  company search adds the lens's news terms; the sector search is the lens's
  own; the macro search names the lens's macro drivers (default lens and no
  label: "India economy inflation RBI rupee crude oil news"), so no
  general-path query says "generic" any more; the page extract reads the
  lens's query.
- **The analyst is told the industry**: a short block above the sections
  (`## INDUSTRY`) names the industry, its KPIs and macro items, and says that
  a number the bundle does not contain stays unknown. It is not a section: it
  has no status, the data-health row does not count it, it is never
  essential, and the bundle's length cap applies to the sections beneath it.
  No prompt file changes.
- **The record:** the four search sections' provenance holds `lens` (the
  lens's id, `default` or `none`), so the data-health row has it and dive
  results can be split by it.
- **Checks:** the server loads and checks the files at startup: required
  fields, ids equal to file names, no label in two lenses, only the allowed
  placeholders, never the word "generic". A broken set is an ERROR line and
  today's wording; the server still starts. The suite loads the same files.
- **Coverage:** the Saturday discovery log says how many general-path dives
  had a lens, the default or no label, and which industries lacked one
  ("Discovery lenses"). `scripts/lenses/coverage_report.py` counts the last 8
  weeks against the target of 80%.
- **Before it acts:** `scripts/lenses/bench.py` compares today's wording (A),
  the lens searches (B) and the searches with the block (C) on 20 stocks the
  same day, with its rule written in the script. Each stock's bundles carry
  the NSE filings and corporate actions an analysis fetches first, once per
  stock, so every arm reads what production reads.

**Example:** a cement maker (Yahoo: "Building Materials") searched "India
stock market November 2026 sector news policy demand" and "India generic
sector macro economy INR USD crude oil RBI November 2026". With lenses on it
searches "India cement prices demand volumes capacity news November 2026" and
"India coal petcoke prices housing infrastructure spending diesel freight costs
economy news November 2026", and the analyst reads that realisation per tonne,
volumes and power and fuel cost drive its profits. A hospital chain
("Medical Care Facilities") gets the healthcare lens; a conglomerate, which
no lens lists, searches "India Conglomerates industry demand prices policy
news November 2026".

### Decision gate

Every report carries a typed `decision_gate`
([decision_gate.py](../src/backend/shared/pipeline/decision_gate.py)), computed
from the same section statuses and dimension counts as the health row, whether
or not the row is recorded. The aggregator renormalises over whatever was
scored, so without a gate one surviving dimension becomes the whole verdict:
production once recorded BUY on 1 of 6 scored dimensions and STRONG BUY on 3
of 9.

- **abstain** when an essential section (`observability.data_health_essential_sections`)
  is not `ok`/`cache_hit`, when fewer than half the sector's dimensions were
  scored (`decision_gate.min_dimensions_fraction: 0.5`), when the run's bundle
  was not described (no provenance), or when
  the ticker's identity fails (below). An unresolved symbol lands here too:
  no provider knows it, so its essential sections are empty.
- **degraded** when it may act but an ordinary enrichment (news, macro, flows,
  a dimension above the floor) is missing. Degraded is actionable.
- **actionable** when nothing is missing.

One switch, `decision_gate.mode` (env `DECISION_GATE_MODE`), governs every
consumer. In `record`, every consumer computes the gate and records what
enforcement would stop: in `data/logs/decision_gate.jsonl`, on the report, on
forecast rows and on advice. Nothing else changes. In `enforce` an abstaining
report's verdict reads `INSUFFICIENT DATA` (the aggregator's verdict is kept as
`withheld_verdict`), and sections 5 and 6 describe what the learning and
portfolio consumers then refuse. An unrecognised value fails closed to
`enforce`.

**Example:** the TATAMOTORS 404 run above scores 9 of 9 and the aggregator
says STRONG BUY. Its gate is `abstain`, naming the three essential sections.
In `record` the user still sees STRONG BUY and the gate log gains a row saying
what enforcement would have withheld; in `enforce` the user sees INSUFFICIENT
DATA. The same run with its price source answering stays `actionable` and
keeps STRONG BUY.

### Instrument identity

The gate's section checks prove that evidence arrived and is fresh, not that
it belongs to the company the ticker names. After the 2025 demerger, an
undated override mapped TATAMOTORS to TMPV.NS, the passenger-vehicle company,
while the name "Tata Motors Limited" passed to the commercial-vehicle company.
The news and the prices could then describe two companies, and with TMPV's
data healthy the analysis was `actionable`.

The instrument registry, [config/instruments.yaml](../config/instruments.yaml),
records identity explicitly. `symbol_resolver.resolve_identity` reads it, and
its parsing lives in [instruments.py](../src/backend/shared/data/instruments.py).
For each listed ticker it holds effective-dated segments. Each segment names
the provider symbol to ask, the **price basis** those prices are on, and a
status:

- only an `active` segment resolves. When its symbol is not the ticker's own
  listing, it must say how the two relate. An `alias` needs a reason. A
  `rename`, `demerger` or `relisting` needs evidence: an exchange or company
  document with a reference and a date;
- `unresolved`, `suspended` and `delisted` quarantine the ticker, and need
  only a reason. Evidence resolves an identity; nothing is needed to
  quarantine one;
- the ticker is also quarantined by an invalid record, a date no segment
  covers, or an unreadable registry (fail closed);
- a ticker the registry does not list resolves to its own NSE listing. A
  learned self-heal to another code (`data/yf_symbol_cache.json`) is still
  fetched, but is `unresolved` until someone records it;
- a registered ticker is never self-healed. An empty fetch is an outage or a
  lifecycle event, and a Yahoo search could swap in another company.

A rename keeps the basis: the same company under a new code, and the provider
moves its history to the new code. A demerger or a relisting starts a new
basis, because the continuing company's price no longer includes what was spun
off.

The registry records five configured codes NSE has renamed, each from NSE's
circular: PVR (PVRINOX from May 2023), MCDOWELL-N (UNITDSPR, June 2024),
ZOMATO (ETERNAL, April 2025), LTIM (LTM, February 2026) and ICICIPRULI
(ICICILIFE, October 2026). Each change notice carries the ISIN that NSE's
equity list gives the new code today, so each is the same security. Each ticker keeps its name and its
basis, and is priced and cross-checked under the new code on every date, so a
forecast issued under the old code is graded against a close under the new
one. Without the record, the app asked for the old code: Yahoo no longer
prices it, and NSE lists no corporate action under it, although NSE's close
still answers it with the new code's rows.

Two configured codes no longer trade. The registry records each as `delisted`
from the first day NSE suspended it for an amalgamation:

- GATI, which traded as ACLGATI from November 2023 and was suspended from
  12 November 2025;
- INOXLEISUR, merged into PVR and suspended from 17 February 2023.

Each keeps its one basis and names no successor: neither has a price, and
nothing is held. The gate abstains on either.

The registry maps a code only on exchange evidence, never on a company name.
A configured code that is not the company's NSE code, and that the registry does
not map, has no price, so the stock cannot be bought or graded; or it is another
company's code. Either is corrected in the sector list, not mapped here: Deepak
Nitrite is configured as DEEPAKNTR, its code in NSE's equity list, and Mazagon
Dock as MAZDOCK, since NSE's MAZDA is Mazda Limited, a maker of vacuum
equipment. Against that list of 11 December 2026, every configured code is
listed, or the registry maps it. An old code of another security is not a rename
either: NSE's rows of 2002 and 2003 under NIIT and BAYER carry other ISINs than
today's NIITLTD and BAYERCROP, so a `rename` would join two securities' prices.

Yahoo moves a renamed code's history over gradually: on 30 October 2026,
ICICILIFE.NS held only the sessions since 14 October, so ICICIPRULI's
history-based analysis rests on a few weeks until Yahoo carries the rest.

The gate abstains when the ticker's identity for today is not resolved, or when
the technicals' price history came from another symbol than the identity names
(the section's provenance records its `symbol`). Identity reasons come first,
and the report's `decision_gate.identity` records the instrument (ticker,
symbol, basis, status). The close fetchers ask for the resolved instrument,
including the BSE fallback, and the NSE cross-check uses the registry's NSE
code.

**Example:** TATAMOTORS is `unresolved`, still priced from TMPV.NS. With
healthy data the analyst says STRONG BUY:

- in `record` the user still sees STRONG BUY, and the gate log gains a row
  starting "identity unresolved: retired by the owner's decision …";
- in `enforce` the user sees INSUFFICIENT DATA.

**TMPV and TATAMOTORS.** The passenger-vehicle company is tracked as its own
ticker, TMPV, by the owner's decision of 29 Sep. TMPV needs no registry record:
its ticker, its name and its prices are one company, so it resolves as its own
listing, and its learning starts fresh. TATAMOTORS stays quarantined, so its
history (weights learned partly on the pre-demerger company) is never graded
or advised against another company's prices. TMPV is in the automobile
sector's exact-match list, so the LLM ticker lookup, whose prompt names
"TATAMOTORS – Tata Motors Ltd", is never asked to resolve it. A retired ticker
is disabled in the managed list, never removed, because removing it deletes
its prediction history.

### Ticker resolution

A ticker resolves to itself, with no LLM or web-search call, when it is in its
sector's `TICKERS`, in the managed list (`data/managed_tickers.json`, any
sector, enabled or not) or in the instrument registry:

- the managed list and the registry are read on every resolution, so a ticker
  the owner adds is known at once. Nothing writes the list on this path;
- the company name comes from the curated or learned name, else yfinance for
  the registry's symbol, else the ticker; never from the LLM;
- a retired or unresolved ticker such as TATAMOTORS resolves to itself, and
  the identity gate above decides whether it may act;
- an unreadable registry quarantines every ticker but names none, so free text
  is not mistaken for a ticker;
- an exact NSE symbol (`analyse(..., exact_symbol=True)`, which the deep dive
  passes for every screen candidate and re-dive, and `generate_forecast` and
  the daily review pass for theirs: the monthly forecast, a re-forecast and
  the paper lane's shelf ideas) that no list holds resolves
  to itself once the exchange's cached instrument listing holds it (with no
  listing cached, once Yahoo prices it); one that is not listed stops the run
  (`UnlistedSymbol`), and no model is asked which company it means;
- free text ("tata elxsi") from the chat or the Analyze box goes to the LLM.

On Sat 14 Nov 2026 a deep dive of DEEPA (Deepak Automobiles), which no list
held, went to the LLM as free text; it answered DEEPAKNTR (Deepak Nitrite), and
the shelf filed Deepak Nitrite's BUY under DEEPA. The dive now passes the
exact symbol and keeps a result only when the report is of that symbol
(section 8).

Asking an LLM which company a tracked ticker is lets it answer wrongly. At
09:16 on 1 Oct the monthly forecast for TATAELXSI (Tata Elxsi) was resolved to
TATAMOTORS: the run analysed Tata Motors, with Tata Motors' learned weights,
and saved TATAELXSI's October envelope from that analysis. The same path
turned TVSMOTOR into TVSMOTORS and named HAPPSTMNDS "Happy Smile Digital Ltd".
**Planned:** one sector definition replaces the per-sector lists (SA-026).

### Company events

An analysis run reads NSE filings and company news only for itself. The
company-event feed (`core/events/feed.py`) keeps a daily record of what
happened to every stock a user holds or watches and to every active shelf
idea: results, guidance, orders, ratings, management changes, regulatory
action, corporate actions and deals, and from NSE's disclosures, insider
trades, substantial acquisitions, promoter pledges and shareholding changes.
Each event is typed, dated and cites the item it came from. Two jobs run it on
trading days, at 08:15 and 18:30 IST
(section 9). The evidence exit rule reads its high-materiality negative
events (section 6): it sells on those that may sell with `advisor.exit_rule: evidence`, the
repository's setting, and with `shadow` only records what it would do. The
investment case reads it to challenge a holding's pillars (section 6). The
plain words of a sale by the case rule name the event that broke it (section
6, "Plain explanations"). The morning brief's "Your stocks" reads it (section
10).

A run:

1. **Stocks.** Holdings first, then watchlists, then shelf ideas, each stock
   once, at most `events.max_symbols` (90). A stock whose identity the registry
   does not resolve that day (above) is skipped and named in the run record.
   NSE is asked for the registry's NSE code, so TVSMOTORS is fetched as
   TVSMOTOR, and its events are stored under TVSMOTORS.
2. **Items.** NSE announcements filed in the last `events.lookback_days` (7),
   board-meeting intimations filed in that window, and one Serper news search
   (the daily review's company query, the past 24 hours, 5 articles). Searches
   are capped at `events.news_queries_per_day` (60), half per run, in stock
   order; an HTTP 400, which the app reads as spent credits, stops the run's
   searches. Each run logs its searches with the month's Serper count. The stock's NSE disclosures in the same
   window are read too (below).
3. **New items only.** An item already stored, or judged not about the
   company in the last `events.seen_days` (30), is not sent again. At most 24
   per stock per run, newest first.
4. **Typed** by one call to `events.model` per 12 items ("" = the bulk tier).
   `scripts/role_bench.py` chose that model on labelled items, and each stored
   event names it (`classifier`). The model answers per item: whether it is about the company, one sentence, a category (results,
   guidance, order, rating, management, regulatory, corporate_action, deal,
   other), a direction (positive, negative, neutral) and a materiality (high,
   medium, low). Disclosures are typed by fixed rules instead, and the model
   may not answer their categories (insider, pledge, ownership).
5. **Stored** once per item in `data/events/<SYMBOL>.jsonl`, keyed by NSE's
   announcement id, a disclosure's NSE id, or the article's URL without
   tracking parameters. Serper returns the links after a search's top 3 as
   `google.com/goto` redirects, so the [fetcher](../services/data/fetchers/news.py)
   reads a link on google.com, or a subdomain of it, as no link. Such an
   article is dropped and counted (`news_redirect_links`, beside `news_results`,
   the articles Serper returned). So an article that is result 2 in the
   morning and result 4 in the evening is stored once, under its own address,
   and an article seen only as a redirect is not stored.

The record (`src/backend/shared/schemas/events.py`) is `{id, symbol, what,
category, direction, materiality, source, source_url, announcement_id,
title, text, publisher, published_at, published_raw, occurred_from, occurred_to,
facts, fetched_at, classifier}`. `occurred_*` and `facts` are filled for a
disclosure only, and its `classifier` is `rules`. `text` is what NSE printed
beside its subject (`title`), for an announcement or a board meeting only: the
exit rule reads those words, not the model's sentence (section 6). It is kept
whole, up to 4,000 characters (the longest of 2026 had 3,963), and the model is
shown the same text; of a news snippet the model is shown 600 characters.
**Planned:** the text reader emits the same record (SA-046).

**Dates.** `published_at` comes from the source and never from the fetch:

- an announcement's NSE filing time, as an IST date-time;
- a board meeting's filing time, never its meeting day, which is often weeks
  later;
- an article's Serper date, read by the brief's rule: "10 hours ago" at 08:15
  counts back to 22:15 the day before, and that IST day is kept.

`fetched_at` is the moment that stock's own fetches returned. A run of 50
stocks can last more than 10 minutes, so the clock is read once per stock,
not once per run. If a stock's turn comes at 18:42 and NSE shows its filing of
18:41:20, the event keeps 18:41:20; an article's age counts back from that
stock's fetch. An NSE time more than 10 minutes after the fetch is not stored
yet: the run counts it (`nse_rows_ahead`), and a later run, inside the 7-day
window, stores it with its own time. The 10 minutes allow for NSE's clock
running ahead of ours, so within them `published_at` can be a little later
than `fetched_at`. A board meeting's identity uses its own filing day, never
the clock.

So `null` means the source gave no readable date (or, for an article, a date
in the future). Such an event is stored but never returned for a `since`
query, so it never counts as new. `published_raw` keeps the source's own
string, so either date can be checked.

**The company.** An event is filed under the stock the feed asked about; the
model never names the stock. An NSE row must carry the code that was asked
for. An article must mention the company: its ticker or NSE code in capitals,
its name without legal suffixes ("Maruti Suzuki" for Maruti Suzuki India
Limited), or the first two words of a longer name ("Adani Ports"). So an
article about Tata Motors is never filed under Tata Elxsi. The model can still
answer "not about this company", for example for a market roundup.

**Grounding.** An answer is dropped and counted when it cites no item it was
given, states a figure its item does not contain ("profit up 15%" for an item
that says 12%, "Rs 35 billion" for "Rs 3,500 crore"), or has an unknown
category, direction or materiality. A failed call or malformed output stores
nothing, and the next run asks again; so does a failed NSE or news fetch. The
run never raises.

**Same-day dossier knowledge.** A newly stored NSE announcement whose subject
the event ingestor qualifies (results, earnings call, guidance, analyst meet,
investor presentation, dividend) runs the ingestor for that stock in the same
run, under its managed sector (section 5), instead of on Saturday. A
board-meeting intimation does not, because the meeting has not happened. A
stock that is not an enabled managed stock has no dossier, so its event is
only stored.

**Disclosures.** The same run reads four NSE disclosure feeds for each stock
(`services/data/fetchers/nse_disclosures.py`) and types
them by fixed rules, with no model call
(`core/events/disclosures.py`). Each source is switched by
`events.disclosures.*`.

| Source | Event | What it records |
|---|---|---|
| Insider trades (SEBI PIT), filed in the window | `insider` | Who (the promoter group, directors and key managers, or others), bought or sold, in the market or off it, shares and rupees |
| Substantial acquisitions (SAST Regulation 29) | `deal` | Who acquired or sold what share of the company, and what they hold after |
| Promoter encumbrance (SAST Regulation 31) | `pledge` | A pledge created, released or invoked, and its share of the company |
| Shareholding pattern, each quarter | `ownership` | Promoter, FII, DII and mutual-fund share against the quarter before, when one moved `events.ownership_move_points` (1) or more |

`published_at` is when NSE disseminated the filing: when we could have known.
The trade, pledge or quarter-end days are kept apart in `occurred_from` and
`occurred_to`. A promoter who sells on 21 Oct and files on 22 Oct is news on
22 Oct. `facts` keeps the figures (rupees, shares, percentage points), so a
reader can check `what`. No person is named: an insider is "the promoter
group" or "directors and key managers", a pledger "a promoter". A substantial
acquirer is named, because that holder (usually an institution) is the news.

A direction is claimed only where the data supports one:

- An insider filing is positive when the promoter group and directors bought
  more than they sold in the market, negative when they sold more.
  Employees' trades and off-market moves (gift, inheritance, inter-se
  transfer, ESOP allotment) are neutral and low. Materiality is the
  open-market net: ₹10 crore or more high, ₹1 crore or more medium.
- A promoter-group sale while promoters hold more than 75% of the company
  (the latest pattern) is neutral, at most medium. The sentence says the sale
  may be to meet the rule that a listed company keeps 25% public. Any other
  net sale says "The filing gives no reason for the sale": a sale to pay tax
  or repay a loan looks the same.
- An insider filing NSE lists as a revision (`typeOfSubmission` "Revision",
  or the XBRL's revised flag) is neutral and low, whatever its trades. Its
  sentence says it revises an earlier filing, so the trades may have been
  reported before and are not read as new trading. NSE gives a revision its
  own `appId` and rarely names the filing it corrects: in the 28 days to 23
  Oct 2026, 6 of 308 filings were revisions, and the 2 that named an earlier
  filing named one not on the list. So the revision is stored as its own
  event, and the event of the filing it corrects is left as it was.
- A substantial acquisition or sale is positive or negative only for a
  promoter. A fund crossing 5% is neutral: the filing does not say why. A
  promoter's inter-se transfer (NSE's `acquisitionMode`) is neutral on both
  sides: the shares stay inside the group. A row marked "Both" is read by the
  figures it holds: NSE marks a filing with two sides so, mostly with one row
  for each side. A row that holds both is read by their difference, and one
  with no figure and no named side is neutral.
- A promoter's deal is read beside what the company's other promoters filed for
  the same days (`beside_other_promoters`). A sale counts for what they sold in
  all, less what they bought: nothing left is neutral, and otherwise the size is
  that of what is left. A purchase is read the same way. Most family transfers
  need this, because they are filed as "Others", as a real exit is. In the year
  to 25 Dec 2026 promoters filed 270 sales of 2% or more by "Others" or in the
  market: 102 are neutral, 4 fall below 2% and 164 still count. Shares bought
  from the company itself (a preferential allotment, a rights or public issue)
  answer no sale, nor does an outsider's purchase, one of other days, or one
  whose days were not given. The same person's filing of the same number of
  shares counts once.
- The other side may be filed later, and an event is stored once. So the file
  keeps every event as it was filed, and each reader (the exit rule, the
  investment case, the brief, `GET /events`) works the pair out when it reads.
  The exit rule and the case count only filings published before their own
  close. Of the 106 sales above that no longer sell, the other side was public at the first
  close for 85. For the other 21 that review sells, as it must on what was
  known; a holding it kept is safe from the next close on.
- A pledge created or invoked is negative, a release positive and at most
  medium.
- An ownership move is positive when every moved category rose, negative
  when all fell, and neutral when mixed. When the promoter share fell, the
  sentence says the pattern does not tell a sale from dilution by new shares.

An insider filing's trades are in its XBRL file. The feed reads it once, for
a filing not stored yet, at most `events.max_documents_per_symbol` (10) per
stock per run, newest first. A quarter's shareholding XBRL (about 0.6 MB) is
read once; its FII, DII and mutual-fund figures are kept in
`data/events/ownership/<SYMBOL>.json`. A document is fetched only from NSE's
two archive hosts, `nsearchives.nseindia.com` and `nsearchives.nseindia.in`
(where NSE's lists have put every document since November 2026); any other
address is refused and nothing is asked for it. If its promoter figure differs from NSE's quarterly list by
more than half a point, its other figures are not used. A failed endpoint or
document gives no event and is named in the run's `disclosures_failed`; the
next run asks again. When the shareholding list fails, the stock's insider
filings wait for the next run too, since the 75% test needs it. The run line counts `disclosures_stored` by kind and the
documents fetched, failed, unreadable and over the cap.

**Example:** at 08:15 on Fri 23 Oct, KARURVYSYA is held. NSE lists one
insider filing, disseminated on 22 Oct at 19:29:01. Its XBRL shows three
promoter-group members, each selling 2,000 shares for ₹7,69,230 in the market
on 21 Oct. The event reads "The promoter group sold 6,000 shares worth ₹23.1
lakh in the market on 21 Oct 2026. Filed with NSE on 22 Oct 2026. The filing
gives no reason for the sale." It is `insider`, negative and low (under ₹1
crore), with `published_at` 2026-10-22T19:29:01+05:30 and `occurred_from`
2026-10-21. MARUTI's 30 Sep pattern moved less than a point in every category
(FII 12.82% to 12.42%, mutual funds 15.33% to 14.77%), so it gives no
ownership event.

**Example of a revision:** at 18:30 on Thu 1 Oct, PATINTLOG is held. NSE lists
filing 3886 (17:11:45): the promoter group bought 2,63,832 shares for ₹36.6
lakh and sold 2,63,832 for ₹35.9 lakh in the market, 23 to 29 Sep. It also
lists 3893 (18:23:57), a revision with the same two trades; NSE's remark says
only the filing date was corrected. 3886 is stored positive and low (net
+₹71,214). 3893 is stored neutral and low, and its sentence ends "It revises
an earlier filing, so these trades may have been reported before and are not
read as new trading." Likewise NAUKRI's revision 3962 (8 Oct) of a director's
₹68.0 crore sale traded on 18 to 20 Aug is neutral and low, not a new
negative, high sale.

**Who reads it.** Events hold no user. But the feed covers only the stocks
someone tracks, so `GET /events/{symbol}` gives a member the events of their
own holdings and watchlist and of the shelf. Any other symbol gets the same
404, whether or not it has events; the owner reads any.

**Example:** at 08:15 on Thu 22 Oct, MARUTI is held. NSE lists two filings in
the window: 21 Oct 15:39, an analyst-meet schedule, and 15 Oct 19:13,
"Action(s) taken or orders passed". Serper returns five articles, and the one about
Tata Motors is dropped before the model sees it. The 21 Oct filing is stored
with `published_at` 2026-10-21T15:39:05+05:30 and `fetched_at` a few seconds
after 08:15, when MARUTI's fetches returned, and as an analyst-meet filing it
runs MARUTI's dossier ingestion under automobile.
At 18:30 the same items are fetched again, and none is sent to the model.

**Limits.**

- An article that names the company only by a short form ("Maruti", "L&T")
  and not by its ticker in capitals is dropped.
- The reverse: a short code or a two-word name prefix can pass for another
  company. "LT Foods" passes for L&T (code LT), "Indian Railway Finance
  Corporation" for IRCTC ("Indian Railway"), "HDFC Life Insurance" for LIC
  ("Life Insurance"). The model's "not about this company" answer is then the
  only guard.
- News is searched over the past 24 hours (`events.news_recency`, `qdr:d`).
  So Monday's 08:15 run misses articles published between Friday 18:30 and
  Sunday 08:15, and the first run after an NSE holiday misses in the same way.
  Filings are not affected: the 7-day window covers them.
- An NSE row whose time stays in the future (a wrong timestamp) is never
  stored; every run counts it in `nse_rows_ahead`.
- One story told by several outlets gives several events. The brief shows them
  as one line per company, category and day (section 10).
- A relative age gives a day, not a time; "1 month ago" counts as 30 days.
- NSE's field names were recorded from its live responses on 22 Oct 2026 (the
  disclosure feeds on 23 Oct). A renamed field gives undated or missing items,
  which the run counts.
- NSE's older insider endpoint (`corporates-pit`) has had no rows since late
  April 2026; the feed reads its replacement (`corporates-pit-gg`).
- The 75% test reads the latest quarter's promoter share, up to three months
  old.
- A revision does not change the stored event of the filing it corrects.
  When a revision moves a trade to another person's category (for example
  from promoter to a relative), the original's event keeps its direction.
- A revised shareholding pattern for a quarter already compared is not
  compared again.
- More than 10 new insider filings for one stock in a run wait for the next
  run; any that leave the 7-day window by then are missed.
- The store has no retention yet; it grows by a few events per stock per day.

### Limits of the research path

- The gate records only (section 1). In the 2026-10-01 measurement, 25 of 78
  analyses would have abstained: 17 were the bank statements and 2 the
  resolution defect above, both since fixed. A blank newest quarter still
  makes fundamentals `fallback`, and so abstains, for weeks after each
  quarter end. Identity reasons share the same switch, so enforcing the gate
  also quarantines TATAMOTORS and HEXAWARE. The owner re-decides on rows
  issued since those fixes ([record](planning/PI-2026-09/evidence/SA-003-enforce-decision-2026-10-01.md)).
- Bundle call counters are not complete provider or fallback cost accounting.
  **Planned:** SA-025 counts actual calls, before SA-026 consolidates sector
  definitions and SA-027 retires only justified fallback duplication.
- **Planned:** the one-engine redesign replaces the per-sector graphs with
  sector lenses and a deterministic factor engine (section 11).

## 5. Learning: forecast, review and memory

**Trace:** [forecast generation](../core/intelligence/rl/workflows/generate_forecast.py),
[interpolator](../core/intelligence/rl/algorithms/price_interpolator.py),
[daily review](../core/intelligence/rl/workflows/daily_review.py),
[feedback agent](../core/intelligence/rl/agents/feedback_agent.py),
[weight adapter](../core/intelligence/rl/agents/weight_adapter.py),
[prediction store](../core/intelligence/rl/stores/prediction_store.py),
[learning mode](../core/intelligence/rl/learning_mode.py).

### Forecast generation

The workflow loads weights and knowledge, runs analysis and creates an
envelope across future exchange sessions. A model-shaped profile, static
fallback and simulated paths supply forecast prices and bands. Generated
forecast rows are not independent observed samples or guaranteed probabilities.

The monthly trigger is the **calendar first at 09:00 IST**. The generated rows
use exchange trading dates. Do not call that trigger the first trading day.
Shocks, thesis changes and later evidence can revise or archive envelopes.

Each forecast row records where it came from:

- `source_run_id`, the analysis run that issued it, and `data_gate`, that
  run's gate. The envelope keeps the latest run's full `decision_gate`;
- `instrument`, the instrument its analysis priced (ticker, provider symbol,
  price basis, identity status). A later registry change never rewrites it;
- the envelope's `learning_mode`.

A row issued before these stamps existed has an empty `data_gate`, meaning
provenance unknown, and `instrument: {}`. For such a row the review asks the
registry whether the basis changed between the envelope's issue date and the
session.

In `enforce` mode an abstained analysis builds no envelope
(`InsufficientDataError`; the monthly job logs it) and regenerates nothing on
a shock (the current envelope stays as it is). Nothing scheduled retries a
withheld month-start envelope before the next month's run: only a restart's
self-heal, which checks each ticker's own store, regenerates a missing
envelope. Until then that ticker's reviews grade against last month's rows while
that envelope has them, then return `no_envelope`. The advisor reads only this
month's envelope, so its ADDs stay blocked. The monthly run's record names each withheld ticker,
and the 16:30 review's partial alert names its `no_envelope`; a bounded same-month retry is not
built (BACKLOG B-213). **Planned:** immutable issuance identity so that revised knowledge never replaces the earlier
decision's evidence (SA-013).

### Daily review walkthrough

1. The scheduler selects the previous exchange trading session.
2. Daily review finds its envelope row and obtains the actual close, including
   the configured verification path.
3. It checks the row's provenance, the ticker's identity and the close (below).
   In `enforce` mode the first failure ends the review.
4. It computes price error and the current direction label. Some small,
   correct misses skip a fresh analyst run.
5. Otherwise it may rerun analysis, and that run must be actionable too. With
   hard-bind enabled, current code can grade the old outcome against the fresh
   report's verdict.
6. Feedback classifies misses and attributes them to dimensions. In `adapt`
   mode weights change; in `observe` mode they are held. Lessons and other
   learning state are updated.
7. Conditional thesis review, reforecasting, dossier curation and shared
   knowledge updates can run under their feature gates. A thesis review
   whose answer cannot be read (cut at its 1,500 tokens, empty, no verdict)
   or whose call failed is stored as no review, never as "intact" (FIX-099):
   it cuts no confidence and starts no re-forecast, and the advisor keeps
   reading the latest review that was read. The feedback entry
   records when it was written, and each change to a forecast row's
   confidence its time and the value before it, so a decision booked at an
   earlier close reads them as they stood then (section 6).
8. After harvesting reviews, the scheduler records one outcome per ticker
   (section 9) and invokes the portfolio pipeline.

### Review input checks

The review checks these inputs, in order, before it writes anything:

- the graded row came from an actionable analysis (not `abstain`, not unknown);
- **identity:** the ticker's identity on the review session is resolved, and
  the row's price basis is the session's. A stamped row names its basis. For
  an unstamped row, the registry is asked whether a demerger or relisting lies
  between the envelope's issue date and the session; a rename does not break
  the basis;
- **price basis:** the row's prices can be put into the session's own shares
  ([The forecast in the session's shares](#the-forecast-in-the-sessions-shares)
  below);
- the actual close is from the bar dated the review session. The close
  fetchers fall back to the newest earlier bar when the session has none (a
  suspended symbol, a provider lag), and the result names the bar it came
  from. NSE's official close of the session is taken whenever it is in hand:
  NSE's own row of the session when the cross-check already holds it (no new
  ask), else the session's bhavcopy file (written 19:00 IST; the Saturday run
  syncs it again first), only the instrument's equity row with shares traded.
  With neither, Yahoo's close is used on the terms below, and one from an
  older bar fails this check. A download that holds a single bar, as on a
  listing day, is read like any other;
- the fresh re-run, when one happens, is actionable.

In `enforce` mode the first failure ends the review as `data_gated`: no
grading, FeedbackAgent call, weight update or observe-mode proposal, lesson,
envelope revision, streak, feedback entry or dossier step. The
skip is recorded with its stage, reason and source run id. The market-wide
sticky regime, updated at the start of every review of a day neither older
than its last update nor after today, is the one write that still happens. In `record` mode the review runs and its summary lists what
enforcement would have stopped. The scheduler counts a `data_gated` review on
its own (section 9).

**Example (identity):** a row issued on 5 June predicts a parent's close, and
the parent demerges on 15 June. From then on the ticker's close is the
continuing company's alone, so a review on 20 June would grade a "fall" that
is really the spin-off. The review stops at `identity`.

#### The forecast in the session's shares

A forecast's prices are in rupees a share of the day it was drawn. A bonus or a
split changes the number of shares, not the company, so each row is divided by
the ratio of every one that went ex after the close its run was drawn from and
on or before the session (`core/intelligence/rl/algorithms/forecast_basis.py::rows_on`).
The conversion happens on reading; the stored forecast keeps the rupees it was
issued in, so a decision for a session before the ex-date reads what it read
then. The daily review converts the row it grades and the rows it looks for the
path's peak in; the advisor converts the path it compares with the close
(section 6).

- **The close a run was drawn from.** The month's forecast: the session before
  the day it was made. A re-forecast by the review of an earlier session: that
  session. One made on its own day (the 08:45 check): the session before. Each
  row belongs to the last run that drew it, so a path drawn after the bonus is
  not converted again.
- **No ratio settles it:** a demerger, a rights issue or another change
  `basis_changes` names, a split or bonus that cannot be read, two ratios for
  one day, or an ex-date after that close and up to the day of the run (NSE's
  close is then in the old shares, Yahoo's perhaps in the new). The row then has
  no price: the review stops at `price_basis`, on every session until a new
  forecast.
- **The list** is NSE's for the whole market, which the 19:00 job stores; it
  covers the session the next day's 16:30 review grades. One read before the
  session, or that names no stock in the two months to it, is not believed, and
  NSE is asked for the stock by itself. When neither answers, a bonus cannot be
  ruled out and the review stops at `price_basis` too.
- **A stock with no row in it:** a company on NSE's main board had no change (the
  rule of the measurement's grades, section 7). A fund or a small company (SME)
  is never in that list, whatever happened to it, so NSE is asked for the stock
  by itself; its own list holds a fund's splits.

**Example (price basis):** a SELL forecast of 1 June stays at ₹980. A 1:1 bonus
goes ex on 4 June and 8 June closes at ₹480. The row is ₹490 a share: an error
of −2.0%, DOWN, right. As issued it was −51%.

**Example (stale close):** a symbol is suspended on the review day, and both
providers return the previous day's close of 99.0. Graded, that is a flat day,
a zero return that never happened. The close says it is from the previous
day's bar, and enforcement skips the review.

**Known limit (planned for SA-012):** when NSE has not yet listed the session
and yfinance's session close differs from NSE's latest row by more than 1%,
the cross-check prefers NSE's earlier close. That close is marked stale, not
graded, until the session's bhavcopy is on disk (19:00 IST).

**Example (official close):** Saturday 13:00, Yahoo's last bar is Thursday's
₹1,000.00 and NSE's answer cannot be read. Friday's bhavcopy holds the stock's
EQ row at ₹1,004.00 with shares traded, so the paper review grades Friday on
₹1,004.00. A stock missing from Friday's file, or there with no trade, keeps
Thursday's close and is gated.

**A close is in the shares and rupees of its own session.** The review reads
session D a day late, while the book counts D's shares until its next sync.
Yahoo rewrites its past closes for every bonus, split and rights issue, and in
its adjusted prices for dividends; NSE's history and bhavcopy are never
rewritten. So in `_fetch_session_close`, for the review and the portfolio alike:

1. NSE's close of D is used also when Yahoo's is within the 1% tolerance
   (label `agree`: Yahoo confirms it).
2. Yahoo's close alone (`yfinance`) is read without dividends taken off. It
   stands when NSE lists no change of share basis ex after the close's day and
   by today (`corp_actions.basis_changed`). NSE's list for the whole market,
   asked once, answers for a main-board company, also one it does not name; a
   fund or a small company (SME) is asked for by itself (section 8). With such
   a change there is no close: the stock is not graded and not traded in that
   run.
3. When no list answers, Yahoo's close stands, with a WARNING: a trade on
   Yahoo's close alone is not refused for that reason. An empty answer for a
   stock asked for by itself is none: NSE gives one for a small company that
   had a bonus too.

Yahoo's own list of splits is not used to undo a restatement. On 25 Dec 2026
SBCL's 2:1 bonus of the day before was in Yahoo's prices (₹388.47 for NSE's
₹1,165.40) and not in its events; BOSCHLTD's bonus and split of 23 Dec had
divided the price by 20 while the events said 5.

**Example (restated close):** a stock closes at ₹1,050 on Friday and a 1:1
bonus goes ex on Monday. At Monday's review Yahoo says ₹525 for Friday. For a
holding bought at ₹1,000 that reads as −47.5%, and the stop would sell. NSE's
₹1,050 is used instead; with NSE's history and Friday's file both missing,
the holding is skipped that day.

**NSE's answer is kept for the day; a failure is not.** The review and the
portfolio run share one process and its day-cache of NSE closes. An ask that
brings no close is asked again by the next caller, at most twice a day for
each ticker and date, so an error during the review leaves the portfolio run
its own try. Example: Yahoo answers ₹131 for a ₹13,000 stock and NSE's call
during the review times out; the portfolio run gets ₹13,000, and no stop fires
on a −99% that never happened. With NSE down all day and no bhavcopy of the
session, Yahoo's close is used, and the advice row's `close_source` says
`yfinance`: nothing checked it (otherwise `agree` or `nse`).

### Grading defect: an example everyone can follow

Suppose the issue-time close was 100, the predicted close 110 and the observed
close 105. The stock rose **5%**, but undershot its forecast by **4.55%**.
Current `classify_direction(actual, predicted)` compares against the forecast
and labels this DOWN. That measures error direction, not investment direction.
A new verdict computed after observing the outcome can also become the graded
verdict. Label definition and issue-time information are separate problems.

Existing tests can describe those code paths without establishing the desired
financial contract. **Planned:** SA-012 defines the target; SA-013 and SA-014
freeze and grade the information available when the decision was issued.

### What adaptation means here

Weights, accuracy history, lessons and dossier records change over time.
Regime and lesson modifiers affect research inputs. This is an adaptive
feedback system; it does not demonstrate that adaptation beats a fixed policy.

The regime modifier multiplies weights by the sticky regime label's factors.
Its inputs are read as of the reviewed session (section 6, Cash deployment).
On a day whose label the live inputs do not establish, the review keeps the
sticky label of the last established day. The raw label, which the paper
lane and the monthly forecast read, still treats a missing input as its
neutral value (VIX 17.0, Nifty 0%, RSI 50). The review's summary records the
missing inputs (`regime_dark_inputs`), with no value for any of them.
The audit also reproduced final weight-bound violations and repeated ensemble
trend counts presented under different agent names.

Unconstrained, the adapter drove chart weights toward zero. The
[2026-09-24 baseline](planning/PI-2026-09/evidence/SA-039-baseline-2026-09-24.md)
found `technical` at 0.0 for 5 of the 6 tickers that have that agent; the
defaults are 0.12 in the generic graph and 0.10 in the renewable graph.
Counting `pattern_analysis`, the chart agent of the other graphs, 9 of 18
tickers had a chart weight of 0.0 and 16 of 18 were below half their default.
All 19 reviews that day wrote a new weight version.

### Learning mode

`rl.learning_mode` has two values. `adapt` lets the review update live weights
on every eligible review, as described above. `observe` contains learning:

- Forecasts, re-forecasts, public analysis, and the review's re-scoring and
  forecast revision aggregate with the sector's configured default table (the
  table a ticker with no learning state gets), whatever the file stores.
- The review never writes adapted weights; a missing weight file is still
  created from the defaults at version 0, as in `adapt`. The adapter does not
  run; with `rl.learning_diagnostics_enabled` on it runs on a copy, and its
  would-be weights, deltas and reason go to
  `<TICKER>_weight_observations.json`, one record per review date.
- Tagged-lesson emphasis and the older category micro-adjustment stop moving
  agent scores. Lessons are still recorded, and `claims_fired` stays empty
  because no claim acted.

**Example:** a ticker stores `technical = 0.0` at v41. In `observe` mode its
forecast uses 0.12; after the review the file still says 0.0 at v41, and the
observation record shows what v42 would have been. Switching back to `adapt`
resumes the stored weights unchanged.

`config.yaml` says `observe`, as production does. A missing setting is
`observe`, and an unrecognised value fails closed to `observe` with a
warning. The mode is shown in the review's start and completion log lines,
on each envelope (`learning_mode`), and by `/ui/rl/weights/{ticker}` (with the live
`decision_weights`) and `/ui/rl/summary/{ticker}`. The paper lane never trains
or writes weights, and the absurd-price-error guard skips the adapter; like
every other decision path, the paper lane uses the sector defaults in
`observe`. The mode does not contain regime multipliers, thesis multipliers,
the conviction streak, miss-counter prompt enhancements or dossier text.

Production runs `observe` (section 1). Rollback is deleting the Railway
variable. In this mode each night re-proposes one step from the frozen stored
file, so the observation records do not accumulate into a learner.
**Planned:** a shadow learner, and the conditions under which learning may
return to `adapt` (section 11).

### Company knowledge

Event ingestion adds company observations; the curator maintains knowledge
and questions; the research job attempts answers. These are knowledge tasks,
not trades. Discovery paper tracking keeps its own lessons, prompt hints and
thesis-review lines under a separate store root and writes no weights, shared
ledgers, regime state or re-forecasts; one write still reaches the live tree: a
paper review of a month's last session updates the sector's seasonal-validation
state. It is not live investor performance.

**Dates.** No writer dates a dossier row after the run that wrote it. Event
ingestion dates rows with the event's day, and skips an event dated after the
scan, such as a board meeting announced for later in the month, until a scan
on or after that date. The digest the agents read leaves out observations and
open guidance dated after its own date; stored rows are not rewritten. Older
rows can still carry a future date: on 7 Oct two production dossiers held 3
observations and 1 guidance item dated 24 and 27 Oct
([probe](planning/PI-2026-09/evidence/FIX-004-probe-2026-10-06.md)).

Open guidance is read through one rule, the dossier's `open_guidance(as_of)`:
open items dated on or before `as_of`, in stored order. The digest lists the
last 5. The morning brief's earnings-watch line takes the last item as of the
day before the brief's date. The brief goes out at 08:50. The curator runs
inside the 16:30 review and research on Saturdays. Event ingestion runs on
Saturdays and, for a stock with a new results or concall filing, in the
company-event feed's 08:15 and 18:30 runs (section 4). So a row dated the
brief's own day is either an old future-dated one or a filing made that
morning, and the brief's earnings window includes the meeting day.

**Example:** a held stock has results on Tue 27 Oct. Its dossier holds open
guidance dated 15 Sep and an old item dated 27 Oct. The briefs of Mon 26 and
Tue 27 Oct, the two in the 3-day earnings window, both show the 15 Sep item.
The cost of the rule: guidance from a results filing made before 08:15 on the
brief's day, or new guidance seen by a brief triggered by hand after the 16:30
review, reaches the earnings-watch line the next day.

## 6. Portfolio: advice and virtual execution

**Trace:** [pipeline](../core/portfolio/pipeline.py) →
[advisor](../core/portfolio/advisor.py) → [executor](../core/portfolio/autopilot.py)
→ [store](../core/portfolio/store.py) → [digest](../core/portfolio/digest.py).

The pipeline loads active users' portfolios, obtains closes and signals,
evaluates held positions, records advice and optionally executes it.
The LLM narrates the rule-driven decision; triggers remain available when
narration fails. The [narrator](../core/portfolio/narrator.py) is given the
symbol, close, verdict, market mood, reasons and remarks on the bulk tier, each
in words, never as a code. When the case broke, the reason names which part
did, from the same evidence the rule read: the filing and its date, the
research verdict, or the price level. It is told to add no other cause. Given
only `case_broken`, it once told a sale on a director's resignation as "a
structural breakdown in its price action" (MOTILALOFS, 16 Dec 2026). When a rule was
met and held back, or none was asked, it is told that no rule acted, not that none was
met. A crisis sale on an earlier day's mood says when the market was last known to be in a
downturn, not that it is in one. Books share
a day's text only when they were given the same reasons. That narrative
is the audit text, kept in the ledger and the advice record. What a reader
sees first are the plain words beside it ("Plain explanations", below), which
read the investment case.

| Research verdict | Portfolio action |
|---|---|
| STRONG BUY, BUY, NEUTRAL, SELL, STRONG SELL | ADD, HOLD, TRIM, EXIT, SWITCH |
| Assessment of a stock at analysis time | Action for an existing holding, using entry cost, risk, position size and evidence |

A BUY report does not automatically purchase shares. A portfolio HOLD does
not mean a flat forecast.

### Advisor precedence

The cascade is **EXIT → TRIM → ADD → HOLD**. EXIT includes stop breach,
the acting exit rule's reason test (below), shock and crisis conditions and an
armed trailing stop (its peak is read from the buy, or from the latest bonus,
split or other change of price basis after it: `trail_window_start`). It also includes a holding bought on another company's
analysis (`bought_on_other_analysis`, checked first): a BUY of the open
position whose `analysed_symbol` (written on every BUY from an idea) names
another symbol (`analysed_elsewhere` in
[`advisor.py`](../core/portfolio/advisor.py), read from the ledger; a sale to
zero clears it). It sells under either exit rule, whatever the stop or the
forecast says; only SA-008's identity hold and a corporate-action list nobody
could read (`ACTIONS_UNREAD`, below) come before it. The ledger row and
the screen give the reason in fixed words, never the narrating model's:
"EXIT — bought on DEEPAKNTR's analysis, not DEEPA's". A BUY written before
FIX-033 names no analysis and is not judged.
TRIM considers profit with declining confidence/reversion, and sells once for
one reason: its triggers are states that can last for weeks, so the sale sets
the holding's `trimmed_on`, and a later TRIM is HOLD with the note
`ALREADY_TRIMMED` until a review finds the rule has no reason to fire
(`trim_rule` "clear" on the advice record; a review that could not judge the
rule leaves it empty and changes nothing). Example: 100 shares at +30% on a
long verdict streak: 25 are sold once, not 25, 18, 14 and 10 on four days.
ADD requires
bullish, sufficiently healthy conditions and position headroom: the holding
below `advisor.max_position_pct` (10%) of total equity (see "Sizing every
buy" below). ADD also needs the holding's latest analysis to be a BUY: the
newest score-history row made before the session's close must say BUY or
STRONG BUY by its band and by its own model, as a watchlist buy must. With any
other verdict, no model verdict on the report, no such row or a history that
cannot be read, the ADD is held with the note `ADD_NEEDS_BUY`, and the
record's `top_up_wait` says why: "latest analysis's own verdict is NEUTRAL, not
a BUY (the composite's band says BUY)". No age limit applies to that analysis.
EXIT, TRIM and SWITCH read none of this. ADD also needs a regime label
established for the review day.
On a day the live inputs left it open (Cash deployment, below), the review's
feedback entry says why its label was kept, and the advisor holds the ADD
in either gate mode with the note `REGIME_UNAVAILABLE`. The record's
`regime_unavailable` says "market regime unavailable for 2026-10-30: India
VIX did not answer", and so does the fallback narrative; the LLM is told only
that an input did not answer and that the mood is not known for the day, and the plain words name the day and the cause ("Plain
explanations"). A holding whose own review wrote no entry
for the day (an older one, or none at all) reads the market-wide record for
that day, the label another ticker's review recorded: it replaces the older
label for ADD and for the crisis exit. Example: the
holding's last entry, Tuesday's, says MACRO_CRISIS; Wednesday's review of
another stock recorded NORMAL, so the holding may add on Wednesday. The other
way round, Tuesday's NORMAL never lets it add on a Wednesday recorded RISK_OFF.
No label recorded for that day holds the ADD the same way as a dark day, and
the older label stays. The crisis exit still reads the kept label, since a
sale is never blocked by a missing input. EXIT may
become SWITCH when an eligible replacement exists, whatever the regime; on a
crisis day the executor then sells and does not buy (section 6). A holding-age rule can
soften certain TRIM actions to HOLD; it does not override EXIT. These are
product rules, not individualized tax or investment advice.

**What a SWITCH compares (FIX-074).** An idea replaces a sold holding only when
its analysis score is at least `advisor.switch_conviction_gap` (0.15) above the
holding's own analysis score: the `final_score` of the latest usable analysis
before the session's close, at most 22 sessions old
(`exit_shadow.holding_score`, over both histories for a guest book). The forecast's
confidence is not that score: each forecast is issued less sure of later days,
and the daily reviews cut it, so an idea of the same score passed. Example: both
score 0.72 and a new forecast reads about 0.55; the gap is 0, not 0.17, and the
sale is a plain EXIT to cash. With a forecast but no usable analysis there is no
destination (`holding_score_unknown`); an unread history costs the buy, never the
sale. With no forecast stored the 0.5 default is still compared (PR-048's fourth
choice). Each comparison keeps the figure used, `origin_score`, in
`switch_evaluations.jsonl`.

**The envelope at the session's close.** A decision booked at a session's
close reads the envelope as it stood at that close. Each re-forecast records
the time it ran (`ReforecastEvent.at`, IST; an event stored without one counts
as made before). One made at or after the reviewed session's 15:30 close, by
the same clock as a buy's analysis (`close_before_decision`), is not read: the
review's own (a thesis break, a shock, a flip into crisis), run on the next
afternoon, and that morning's pre-open check. The advisor takes the direction,
the confidence and the shock trigger from the envelope archived before the
first such re-forecast (`envelope_at_close`); when that archive cannot be read
it reads no path at all (FLAT). The review's re-forecast anchors its path on
the reviewed session's own close, and is skipped when that session's bar is
not available. An ADD only the later path would allow is not taken: the note
`ENVELOPE_AFTER_CLOSE` and the record's `envelope_after_close` name the
re-forecast (its trigger and time) and the close: "the external_shock
re-forecast of 2026-06-09T16:45:00+05:30 is after the close of 2026-06-08". A sale waits in the same way. Monday closes at
₹1,000 and Tuesday at ₹900; Tuesday 16:45 the review of Monday re-forecasts a
path ending at ₹900 and says "not intact". Tuesday's and Wednesday's runs (they
review Monday and Tuesday, both closed before 16:45) do not sell on it; the
run that reviews Wednesday does, at Wednesday's close. The cost is a sale two
sessions after the news; the alternative, booking at the later close the run
read, would put two sessions' closes in one run and was not chosen. A
re-forecast made before the close still counts: an envelope re-forecast last
week ADDs as today.

**The path in the session's shares.** The direction compares the path's last
row with the close, both in the review day's shares ([section 5](#the-forecast-in-the-sessions-shares)),
with the ratios of the list the day's corporate-action sync read and of the
holding's applied actions. A forecast issued at ₹1,000 that ends at ₹980, a 1:1
bonus and a close of ₹500: the path ends at ₹490, DOWN. As stored it read +96%,
UP, so neither the crisis nor the shock exit could fire; a flat path topped up. When no
ratio settles it the direction is FLAT: nothing is bought or sold on the path,
the stops and the evidence rule act as always, and the note `FORECAST_BASIS`
and the record's `forecast_basis_gap` say why, until a new forecast.

**Every other input at the session's close.** The same clock holds for all
the decision reads:

- **The thesis review** the price-path rule sells on is read only when it was
  written before the close. Each feedback entry records when the review wrote
  it (`written_at`). The review of a session runs after its close, on company
  news fetched up to its run. An entry stored without a time counts as written
  after the close when it is dated on or after that session, and before it
  when it is older (`advisor.written_before`). Example: Monday's review,
  written Tuesday 16:30, says "not intact". Monday's and Tuesday's decisions
  do not read it; Wednesday's sells on it if the path still points down.
  The review's own news context is not cut: the learning loop still reads the
  articles that explain the session's move (section 5).
- **The confidence** (`confidence`, and `confidence_trend`, which can TRIM) is
  each forecast row's as it stood at the close. Every daily-review revision
  records its time and the value before it (`confidence_revisions`), and the
  advisor undoes those made at or after the close (`advisor.confidence_at`).
  Example: a row issued at 0.70 and revised to 0.64 by Monday 16:30's review,
  then to 0.299 by Tuesday 16:30's: Monday's close reads 0.70 and Tuesday's
  0.64. A row revised before the field existed reads as stored.
  `confidence_trend` is the average, over the rows still ahead, of that figure
  less the same row's as issued (`advisor.issued_confidence`): -0.06 at
  Tuesday's close here, a fall that can TRIM. It never compares a later day with
  an earlier one: a forecast is issued less sure of later days (about 0.69 on
  day 1, 0.48 on day 30 for a 0.70 score), which is not a fall.
- **The evidence rule's** events, research verdicts and deep dives, by the
  same clock (below), and **a watchlist analysis**: the newest run before the
  close.
- **A re-forecast keeps the row of every session that had closed** when it
  ran: the next review grades that row on a close already known. The review
  of Monday, run Tuesday 16:45, leaves Tuesday's row as issued; the first new
  row is Wednesday's. With no session after the review date still open, it
  does nothing.

What is computed after the close from the close itself still counts: the
review's grade of that session and the day's regime label, which reads no bar
after it. Not covered: the earnings-gap note (`EARNINGS_GAP_PROTECTION`, an
annotation, not a verdict) reads the board-meeting calendar the run
refreshes, which keeps no announcement time. The plain words of the note say
the date may have been announced after that day's close.

**The shock exit.** `shock_reforecast` sells when the latest re-forecast in
the envelope as it stood at the close was a market or company shock, made
before one of the first two session closes after it, and the remaining path
points down (beyond the ±1% flat band). The advisor reads the event's
`trigger` key, never its `reason`, which is a sentence for people. Two keys
count: `external_shock` (the daily review's miss classified as a shock) and
`preopen_shock` (the 08:45 check's overnight shock). `thesis_break` does not:
it is the price-path rule's own path, so the evidence rule cannot sell on it
through this trigger. `regime_flip` has the crisis exit, and `manual` is an
operator's. The two closes are counted from when the re-forecast was made
(`at`), not from the session it is dated: the daily review that runs Tuesday
evening dates its re-forecast Monday, and the first close after it is
Wednesday's (`advisor.recent_reforecast_trigger`). Example: Tuesday 16:45 the
review of Monday finds an external shock and re-forecasts a path ending at
₹900 against a ₹1,000 close (−10%). Wednesday's and Thursday's decisions EXIT
with `shock_reforecast` under either exit rule; Friday's does not, though the
path is unchanged. A pre-open shock at Tuesday 08:45 counts at Tuesday's and
Wednesday's closes. A later re-forecast of any kind replaces the shock's path
and its claim, and an event stored without a time (before FIX-027) never
counts.

### Two exit rules

Two rules can sell a holding whose reason to own may have gone, and
`advisor.exit_rule` decides which one acts. The rest of the cascade, the stops
included, is the same code under both
([advisor](../core/portfolio/advisor.py), [exit_shadow](../core/portfolio/exit_shadow.py)).

- **The price-path rule (`thesis_break`)** needs two things: the month's latest
  thesis review written before the review session's close said "not intact"
  (above), and the remaining forecast path ends more
  than 1% below the close. That review runs in the daily review (section 5,
  step 7) only after a price-path miss larger than `max(1.5%, 1.5 × ATR%)`
  ([thesis_reviewer](../core/intelligence/rl/agents/thesis_reviewer.py)), and
  it fetches no new data. A company event therefore never triggers it, while
  one sharp down day can.
- **The evidence rule (`case_broken`)** needs one of three things, as known at
  the review session's 15:30 close:
  1. a high-materiality negative company event about the stock (section 4),
     from a disclosure typed by fixed rules (an insider trade, a pledge, a
     substantial acquisition, an ownership change), or from an NSE filing (an
     announcement or a board-meeting intimation) whose own words name a thing
     to sell on (the table below). It counts for 5 closes,
     from the first close after it was published; a date without a time counts
     as published at that day's close. Results filed at 18:10 on Monday count
     from Tuesday's close to the next Monday's; filed at 14:10, from Monday's
     to Friday's. An event published at or after the close of the buy day is
     kept while the rule waits (below), and then counts for 5 closes from the
     first at which it may act: the auditor resigns on session 2 after the buy,
     and the review of session 10 sells. 5 closes rather than one, so that a
     missed review of session 10 does not lose it;
  2. the latest analysis in the score history with an actionable or degraded
     gate says SELL or STRONG SELL, run before the close, on a later IST day
     than the buy and at most 22 sessions before the review day. The daily
     review's own analysis, run that evening, counts from the next close;
  3. the close is at or below the invalidation price. With an investment
     case (below), the case's own price, set in the buy day's rupees and
     used only inside its window. Without one, the invalidation level of the
     stock's latest shelf idea decided before the close (a deep dive keeps
     only its day and counts as made at that day's close), where the entry
     rule refuses to buy, compared in the close's own price basis (below). A
     case that has no price is not replaced by the shelf's level.

  It fires only once the holding has been held `advisor.min_hold_sessions`
  (10) exchange sessions; the stops never wait. An event published at or after
  the close, another company's event, an event with no publication time, an
  analysis run at or after the close, an abstained analysis, and an analysis
  run on or before the buy day never count. A news article never sells on its
  own: it is a secondary report, and one mislabelled headline would sell a
  holding. A high-negative news event is recorded in the row as a watch item
  instead, and the stops still protect the position.

  An NSE filing's direction and materiality are the same model's reading
  (`events.model`, section 4), of a headline and a sentence that mostly give no
  size. So that label is needed and is not enough: the filing's own words must
  also name one of these ([sale_kinds.py](../core/events/sale_kinds.py)).

  | The filing says | Not |
  |---|---|
  | the statutory auditor resigned or was removed | an internal, secretarial, cost or tax auditor |
  | the managing director or chief executive resigned or was removed | a deputy, joint, division's or region's one ("Chief Executive Officer Rest of the World"); one filed as senior management only; a retirement or a term that ended; a resignation taken back; "Cessation of ... Managing Director", which gives no reason |
  | the credit rating was cut | an outlook, a withdrawal, a revision with no direction |
  | 2% of the company or more was sold, as for a Regulation 29 filing | a smaller sale; a stake the company sold in another; a transfer between promoters |
  | the company missed a loan payment (NSE's own subject for it) | |
  | its insolvency has begun: NSE's subject, and words such as "committee of creditors" | the subject alone, or a creditor's petition |

  The same news about a subsidiary or another company does not sell, nor does a
  question about a news item. A company with a longer name is another company:
  "Promoter Stake Sale in Pricol Autotech Limited", filed by Pricol, is not a sale
  of Pricol. Every other filing (an order, a penalty, bad results) is a watch
  item, as a news article is: the next analysis reads it, and its SELL sells. A
  sale's size is the percentage the filing gives, else its number of shares over
  the company's share count from Yahoo, asked only then; the year of a date or
  of a law is no number of shares. A size that cannot be known (no figure, no
  count, or a bonus or split from 30 days before the filing on, which may not be
  in Yahoo's count) sells nothing, and the row's `gaps` say so. The words are NSE's (`text`); an event
  stored before the feed kept them has only the model's sentence, which is
  then read.

  **One event told twice is told once** (`sale_kinds.same_event`): the later
  filing is a watch item. This decides words only. The first filing of each
  event always breaks the case, and one is enough, so it changes no sale. Two
  filings at most 14 days apart are one event only when they show it: on one day
  in the same words; one post and one name of somebody who left (a notice that
  names nobody, on the same day only); or one number of shares sold, on the same
  trade days, by no two sellers, filed as an insider trade, under Regulation 29
  or announced. In doubt they are two and both are told: a second rating cut, a
  second default, two people who left.

  **News known at the purchase can still sell when it is filed again.** An event
  filed before the close of the purchase day never sells, but a second filing of
  it afterwards does. Example: an auditor's resignation filed on Friday, the
  stock bought on Monday, the same resignation filed again on Wednesday: the
  review of session 10 sells.

  **Example.** 30 Nov 2026, MOTILALOFS: the model read "collectively sold an
  aggregate of 12,29,600 Equity Shares of the Company", a gift to charity, as
  high and negative. That is 0.20% of 60,35,39,748 shares: a watch item.
  THYROCARE, 13 Aug: its promoter sold 1,57,69,696 shares, 9.9%: it may sell. Of the
  23 high negative filings stored by 26 Dec 2026, 2 may sell and 21 are watched.

  Whether a filing contradicts a pillar of the holding's investment case does
  not matter here: a challenged pillar is recorded, and narrowing the rule to
  the filings that contradict one waits for what the weekly scorecard's "By
  exit reason" line shows for "case broken" (section 7). A news event can mark
  a pillar challenged, never sell.
  `scripts/role_bench.py` measures the model's reading on labelled items: a model
  that reads a routine filing as high and negative, or has more false readings
  of that kind than the model in use, cannot be chosen.

**Example: a fresh verdict.** A stock is added by hand on 8 October although
its analysis of 24 September said SELL. On 23 October, ten sessions later, the
evidence rule keeps it: that SELL was known when the stock was bought. A SELL
from an analysis on 9 October would sell it, until that analysis is 22
sessions old or a newer one says otherwise. Every held stock is managed (one
the list's cap keeps out is named in the digest, below), and the 1st-of-month
forecast re-analyses each managed stock, so a holding has a fresh verdict each
month.

**Example.** A stock is bought at ₹500 for its order book. On day 4 the market
falls 2% and the stock 4%, to ₹480. The miss triggers a review, the review
says "not intact", and the re-forecast path ends at ₹470, so the price-path
rule EXITs at a 4% loss. The re-forecast runs the next afternoon, after the
close, so the sale is booked at the first close after it, two sessions on;
the 4% assumes the stock is still at ₹480 then. The evidence rule finds no negative event, a BUY as
the latest analysis, ₹480 above the ₹455 invalidation level and 4 sessions
held, so it HOLDs. A path ending at ₹478 would not have fired the price-path
rule: that is within 1% of ₹480.

**The invalidation level's price basis.** The level is a rupee price set from
the deep dive's close. A bonus or split changes what a rupee of price means: a
1:1 bonus halves the share price. So the level is divided by the ratio of every
bonus or split that went ex after the dive and on or before the review day
(`level_in_basis`). The ratios come from two records, each for its own days:

- after the buy, the holding's applied actions: the record its cost basis and
  the stops use, written by the corp-action sync, which runs first;
- from the dive day to the buy day, NSE's corporate-action list for the
  symbol, which the same sync fetches each review day. The holding has no
  record before its buy, so this list must reach back to the dive day: its
  earliest row, of any kind, must be on or before it.

When the basis cannot be established, the level is not used, and the row's
`gaps` say why: the list does not reach back to the dive (an empty list, NSE's
answer or a failed fetch, reads the same), a bonus or split went ex on the dive
day itself (the dive's close may be on either side of it), or NSE lists a split
or bonus row from the dive day on that is not read as a ratio of equity shares
(One price basis, below): one that cannot be parsed, a bonus of other
securities, or a split worded with no two face values. A row naming both a
bonus and a split divides the level by both: a 1:1 bonus with a ₹10-to-₹2
split, by 10 (read as its bonus alone, the level would halve where the price
fell to a tenth). It is also not used when, from the
dive day to the review day, NSE lists a row that changes the basis by an
amount it does not give (a demerger, a scheme, a consolidation, a capital
reduction, a rights issue: `ActionRecord.basis_changes`), the holding's record
holds a demerger or relisting applied after the buy, or the instrument
registry puts the two days on different bases. Such a change lowers the price
but not the level: dived at ₹500 with the level ₹455, a demerger takes the
price to ₹470, and a 3.2% fall would fire the rule with the stop far away. The
row keeps the level as dived (`invalidation_level_at_dive`) beside the one
used.

**Example.** A stock is dived at about ₹500, with the level ₹455, and bought at
₹500. A 1:1 bonus then goes ex. The sync makes the holding 20 shares at ₹250,
and the level is ₹227.50. A close of ₹245 (₹490 in the old shares, down 2%)
fires nothing. ₹225 (₹450, down 10%, inside a 12% stop) is at the level.

**Modes.**

- `legacy`: the price-path rule acts, and nothing is compared.
- `shadow`: the price-path rule acts. Both verdicts, with
  the evidence rule's reasons and inputs (event ids, news watch items, the
  analysis and its run time, the invalidation level and its source, any source
  it could not read), go to `exit_shadow.jsonl`, one row per holding per review
  day; a re-run adds nothing. The row names the holding (symbol and buy date),
  the session the close came from and, on a disagreement, the decision's
  benchmark (below). The advice and trades are the price-path rule's, byte for
  byte.
- `evidence`, the repository's setting: the evidence rule acts, and the
  price-path verdict is still recorded beside it, in the same row and with the
  same fields, so the comparison runs with the roles swapped. The advice and
  trades are the evidence rule's. **Example:** bought at ₹500, the close ₹480
  and the thesis review "not intact" with a falling path, no negative filing,
  no SELL verdict, the level ₹455: the advice is HOLD, and the row records the
  price-path rule's EXIT beside it, a disagreement graded as below.

**Decisions.** A disagreement is a row where exactly one rule sells the whole
position (EXIT or SWITCH). A holding is one **decision**: its first review day
of disagreement. From that day one rule has sold the holding and the other
kept it, so the two no longer hold the same position, and the holding's later
disagreeing days stay in the file without being counted again, whichever rule
they favour. A stock bought again later is a new holding. Example: a standing
SELL that the price-path rule ignores for 5 review days is one decision, not 5.

**Grading.** The weekly scorecard (section 7) grades each decision 10 and 30
sessions after the review day, from the close both rules saw, against where
the sale put the money. That benchmark is stored in the row on the decision
day, and grading reads it from there, never from the configuration:

- `cash` when the selling rule's verdict is a plain EXIT, whose proceeds wait
  in cash (Cash deployment, below), or a SWITCH whose buy leg the executor
  would refuse. The row is written before the autopilot runs, so the
  destination's close is checked then as the executor checks it before
  sizing: a market regime that lets a SWITCH buy; a close for the session; under `enforce`, the session's own bar and
  a resolved identity; a price inside the idea's entry band in the rupees of
  that close (section 6). It is graded on the stock's own return.
- `nifty` for a SWITCH whose buy leg lands: the proceeds bought another stock.
  It is graded on the excess over the Nifty, with the auditor's benchmark
  series read from the close's own session, so a carried-forward close is
  graded from the day of its bar.

**One price basis.** A bonus or split cuts the raw price by its ratio and
leaves the company's value alone. The stored close is the raw close of its
bar, so the horizon close is multiplied by the ratio of every bonus or split
that went ex after that bar and on or before the horizon close's own bar (an
ex day's close is already in the new shares) (`horizon_in_basis`). The ratios
come from NSE's corporate-action list for the symbol, read once per stock when
the scorecard runs, under the NSE code its close is read under (a registry
alias such as TVSMOTORS is listed as TVSMOTOR): a stock the acting rule sold has
no holding, and so no applied actions.

**Each row is read in full or not at all** (`corp_actions.action_record`). NSE
words one action many ways, so a row is judged by every word in it. It is a
ratio only when it is an equity bonus or a face-value split and every word is
known: "Bonus 1:3" is 4 shares for 3, and "Face Value Split (Sub-Division) -
From Rs 10/- Per Share To Rs 2/- Per Share" is 5 for 1. A split's two face
values are read after the word that names it, so NSE's short words "Fv Splt Frm
Rs 10 To Re 1" are 10 for 1, and a row naming both is both ratios: "Bonus
1:1/Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per
Share" is 2 and 5, ten shares for one. The daily holding sync applies the same
reading (Corporate-action sync, below). It leaves the basis
alone only when every word is one of a dividend, a meeting, a vote, a buy back,
interest or a redemption, or a registrar change, in the spellings NSE uses
("Interim Dividend - Rs 20 Per Share (Purpose Revised)"). Any other row is not
read: a bonus of preference shares, debentures or NCRPS ("Bonus Preference
Shares 21:1" is not 22 equity shares for one), a split with no two face values
("Agm/Div-Rs.2/Fv Rs10tors5") or to a higher face value (a consolidation), a
misspelt dividend, or wording never seen before. A row is
neutral only when it is known to be, so a new wording can cost a decision its
result but never decides one.

When the basis cannot be established, the decision has **no result** at that
horizon that week, and the scorecard line names the stock. Each gap is one of
two kinds, and the switch gate (below) treats them differently.

**Lasting: no later read can change it.**

- NSE's list was read and is empty (NSE lists nothing for the symbol), or its
  earliest row is after the decision's close, so a bonus, split or demerger
  between cannot be ruled out;
- a bonus or split went ex after the close's bar and by the review day, so the
  stored close may be on either side of it;
- NSE lists, after the close and by the horizon close's bar, a split or bonus
  row that is not read as a ratio of equity shares, or two ratios for one day;
- NSE lists, after the close's bar and by the horizon close's bar or the review
  day, a change that no ratio in its row converts: a demerger (part of the
  company's value leaves for another listing, and NSE's row says only
  "Demerger"), a scheme of arrangement, amalgamation or merger (also "Sch Of
  Arrang" and "Arangement"), a consolidation, a capital reduction or return of
  capital, a rights issue (also "Rhs"), or a row of no known kind;
- the instrument registry records a new price basis for the symbol between the
  decision's close and the horizon's day (a demerger or a relisting, section 4),
  which NSE's list may not show; a rename keeps the basis and is graded.

**Temporary: a later week's read may resolve it.**

- NSE's list could not be read (no client, a failed request, an answer of no
  known shape), or it holds rows but none with an ex-date. Grading reads the
  list with `read_corp_actions`, which raises on a failed read and returns
  `[]` only for an empty answer, as the holding sync does (FIX-075); the
  investment case's `fetch_corp_actions` at a buy still returns `[]` for both;
- the horizon close is missing, undated or older than the decision's close,
  or the row names no benchmark;
- the horizon close is Yahoo's alone (NSE's did not answer) and a bonus, split
  or one of those changes went ex after its bar: Yahoo's series is adjusted
  for every action up to the day it is read, and NSE's raw close would be
  graded.

The checks run in a fixed order and the first cause found names the gap: the
close (present, dated, not older than the decision's close), then whether
NSE's list was read, then the list's rows. So a decision is found lasting only
on a close and a list that were both read.

**Example: a bonus after a decision.** The evidence rule sells a stock at ₹190
on Friday 23 October as a plain EXIT, and the price-path rule keeps it. A 1:1
bonus goes ex on Wednesday 28 October; the company's value does not change,
and the horizon close is ₹95. That is ₹190 in the old shares: a return of 0,
so the sale saved nothing and was wrong, with a result of 0. Read without the
basis it would be a 50% fall and a result of +50; one such bonus would let the
failing example below (right on 8 of 15, −3.6%) pass the gate.

**Example: a demerger after a decision.** The same sale, but on 28 October 40%
of the company's value is demerged into a new listing, and the horizon close is
₹114. The stock is flat in real terms, yet read as prices it fell 40%, a result
of +40. NSE's row gives no fraction, so the decision has no result at either
horizon, for good: the switch gate sets it aside, and the scorecard names it.

**Example: a bonus of other securities.** The evidence rule keeps a stock at
₹280 that the price-path rule sold. Three sessions later the company issues 21
bonus preference shares of ₹1 for each equity share, worded as ZEEL's 2014 row
"Bonus Preference Shares 21:1". The equity trades at ₹259 and the number of
equity shares does not change. Read as a 22-for-1 equity bonus, ₹259 would be
₹5,698 in the old shares: a +1,935% keep, which alone would pass the money
check against a hundred honest decisions. The row names preference shares, so
it is not read, and the decision has no result.

The evidence rule was right if it sold and the stock then fell short of the
benchmark, or kept it and the stock did not. Its **result** is that gap:
positive when it kept the stock, negative when it sold. A horizon that has not
ended is pending, never scored. A sold stock stays in the count, and a row
without a benchmark is never graded. Once idle-cash deployment is on for a
portfolio (section 6, Cash deployment), a plain EXIT's proceeds are
reinvested, so its decisions from that day record `nifty` as well; stored rows
keep theirs.

**Example.** The stock falls 3% and the Nifty 5%. After a plain EXIT, selling
saved 3%: the evidence rule that sold was right, with a result of +3. After a
SWITCH the money went into a market that lost 5%, so keeping the stock was 2
points better: wrong, −2.

**The switch gate** is fixed in code, set before any row existed. It looks at
the decisions whose 30 sessions have ended.

- **Set aside, named.** A decision with a lasting gap (above) at 10 sessions,
  at 30 or at both can never be graded, so it is set aside at both horizons.
  The look stores each one with its stock, decision day and reason, and the
  scorecard line names it: "Set aside, as its result can never be known: XYZ,
  decided 2026-11-03: NSE lists a demerger ex 2026-11-12, …". The gate judges
  the rest.
- **A temporary gap never helps.** A judged decision with no result at a
  horizon counts as not right, and its result is unknown, so the money check
  at that horizon fails that week: no stand-in value could be guaranteed not
  to flatter the evidence rule.
- **A cap.** At most 2 decisions, and at most 10% of those past 30 sessions,
  may be set aside. Beyond the cap a look that would pass reads **cannot
  judge** instead; a look that fails or has too few keeps that status.
  "Cannot judge" is never a pass, so it breaks the two-week run.

| Condition | Required |
|---|---|
| Decisions past 30 sessions, not counting those set aside | at least 15 |
| Span of their review days | at least 8 weeks |
| Evidence rule right | at least 50%, at 10 sessions and at 30 |
| Its mean result | at least 0, at 10 sessions and at 30 |
| One stock's share of them | at most 30% |
| Decisions set aside | at most 2, and at most 10% of those past 30 sessions |
| Weekly looks that pass | 2 in a row |

**Why set aside, and why a cap** (the owner's decision of 29 October 2026). The
population has no window, so without setting aside one decision whose result
can never be known would fail the money check every week from then on: a sale
of a stock that demerges three sessions later would block the gate for good,
whatever the other 19 decisions showed. Setting a decision aside can help the
evidence rule (it might have been a wrong one), so the cap bounds how much.
Examples, each judged population right on at least 50% with a mean of about
+0.8% at both horizons:

| Decisions past 30 sessions | Set aside | The gate |
|---|---|---|
| 15 graded + 1 demerger | 1 of 16 (6%) | judged on 15: passes, "not worse" |
| 15 graded + 2 set aside | 2 of 17 (12%) | cannot judge (above 10%) |
| 18 graded + 2 set aside | 2 of 20 (10%) | judged on 18: passes |
| 14 graded + 1 set aside | 1 of 15 | not yet (14 of the 15 it needs) |
| 15 graded + 1 set aside + 1 with no NSE close this Sunday | 1 of 17 | fails this week |
| 17, 27 or 47 graded + 3 set aside | 3 | cannot judge (more than 2) |

**What a pass means: not worse.** Counting hits alone can pass a rule that
loses money: right on 8 of 15, where the 8 saved 2% each and the 7 wrong ones
cost 10% each, is (8 × 2 − 7 × 10) / 15 = −3.6% a decision, and the money
check fails it. Right on half is also what a rule with no skill reaches about
half the time. So a pass says the evidence rule is no worse than the
price-path rule in count and in money, and the switch is recommended on that,
because the evidence rule is simpler and explains itself (the owner's
decision of 24 October 2026). The scorecard adds the label **better** when a
pass is also right on at least 70% at both horizons with a positive mean (11
of 15, unlikely by chance); the label changes nothing.

**When it can first pass** (arithmetic, not a measurement): at two new
decisions a week, about 15 weeks after the shadow starts (the 8-week span, 6
weeks for the last decision to reach 30 sessions, one more look); at one a
week, about 21 weeks (14 weeks to reach 15 decisions, then 6 and 1).

**Why two horizons.** The production baseline in the
[product results review](audit/2026-10-11-product-results-review.md) (its
section 11) found the auditor's exits right at 10 sessions (7 of 10: the stock
kept falling) and wrong at 30 (6 of 7 sold stocks then beat the Nifty). One
horizon would flatter one rule.

**The switch was made without the gate.** The gate was sized for 12 or more
holdings; with the 2 held when the owner decided, in mid-November 2026, it
could not fill for many months, while the price-path rule kept selling. The owner decided on 14 November 2026 not to wait
(`advisor.exit_rule: evidence`, PR-015): the book is paper money, the stops
are the same under both rules, and the price-path verdict is still recorded
each day, so the same tally runs with the roles swapped. The owner keeps the
rule or rolls it back (`shadow`) at the eight-week results, from the tally at
10 and 30 sessions; "no difference" is a valid result. The thesis review and
its `thesis_break` verdict stay computed and recorded; retiring that exit path
is a later decision.

**What the line says after the switch.** The gate's look is still computed and
shown each week. The line first names the rule acting at the latest recorded
review, read from that row's `mode` ("Acting at the latest recorded review (27
Nov): the evidence rule; the price-path rule's verdict is recorded beside
it."), and words the gate for it.

| The look | Evidence rule acting | Price-path rule acting (`shadow`) |
|---|---|---|
| Passes twice running | "which supports keeping the evidence rule. The owner decides." | "so the evidence rule may replace the price-path rule. The owner decides." |
| Passes this week | "a second passing week running would support keeping the evidence rule." | "it must pass again next week." |
| Fails in count or money | "That is a reason to consider the rollback to the price-path rule. The owner decides." | the reasons only |
| Fails otherwise, a result still unknown | "Some results are still unknown, so this does not yet show whether the evidence rule is doing worse than the price-path rule." | the reasons only |
| Fails otherwise, every result known | "That does not show the evidence rule doing worse than the price-path rule." | the reasons only |

A fail is "in count or money" when the evidence rule is right on less than 50%
at a horizon even if every result still unknown there went its way, or its mean
result is below 0 at a horizon whose results are all known. Examples, with 15
judged decisions: right on 6 at 30 sessions, or right on 8 with a mean of
−3.6%, is a reason to consider the rollback. Right on 7 at 10 sessions with one
more decision still without a price there (7 + 1 = 8 of 15), everything else
passing, fails but cannot yet say whether the rule is worse, whatever the
known results average. One stock holding 5 of them (33%), every result known,
fails without showing it worse. `legacy` writes no row, so under it the line
goes on naming the rule of the last recorded review, with that review's date.

The weekly scorecard also shows, beside the exit rule test, the fall the
stocks the evidence rule kept went through, and the decision pace with the
earliest week the gate could pass at it (section 7, "What waiting cost" and
"Decision pace").

**Limits.**

- A holding bought from a watchlist BUY has no stored shelf idea, so without
  an investment case the invalidation test cannot fire for it. A case written
  at its purchase takes the watchlist idea's level.
- For a holding dived before its buy, the invalidation test needs NSE's list to
  reach back to the dive day. The sync asks NSE for the symbol's actions
  without dates, and NSE returns its latest 20 actions of any kind, which for
  a large company reaches back years (12 symbols read in October 2026). The
  level is unused when the stock's earliest listed action is after the dive,
  or it has none, and each row's `gaps` says so.
- The level follows bonuses and splits only; a change no ratio converts
  leaves it unused (above). The entry rule still reads the shelf idea's
  unadjusted level, so a stock whose price a demerger lowered after its dive
  can be refused a buy it would have passed.
- Under `evidence`, a sale's audit narrative and its plain words, which the alert
  and the screens show, name the reason that fired, from the same evidence the
  rule read: the event and its date, the research verdict and its IST day, or the close and the
  level; `exit_shadow.jsonl` keeps it too.
- The TRIM-to-HOLD tax softening still reads the thesis review under both
  rules.
- Each Sunday the scorecard fetches every graded decision's closes again, and
  NSE's corporate-action list once per stock. A past close is cached for the
  rest of that process when it is that day's own bar in NSE's raw basis, but
  the run grows with the number of decisions.
- A decision whose close stays missing (a stock suspended or delisted after
  the decision) is a temporary gap: it fails the money check every week for
  as long as it is missing; the scorecard line names how many have no price,
  and nothing substitutes a value for it. When the instrument registry
  records the stock's new basis, its close is read under the new code, and
  once it is read the decision is set aside.
- The population has no window, so a decision set aside stays set aside, and
  beyond the cap the gate cannot judge for as long as those decisions stay in
  it. With 15 to 19 decisions past 30 sessions, 2 set aside is already above
  10%. The common lasting gaps: a stock NSE lists no corporate action for at
  all (4 of the 202 configured symbols: AAVAS, IDEAFORGE, STARHEALTH and
  ZOMATO, which is ETERNAL on NSE; their lists were empty on 30 October and
  again on 11 December 2026), one with a bonus or split ex
  between its close's bar and its review day (a carried-forward close on the
  ex day), or one with a row between its two closes that is a change no ratio
  converts or is not read. An empty list is taken as lasting although NSE
  could list a row later. NSE's lists for the 202 symbols configured on
  29 October 2026, read that day under NSE's codes (3,215 rows, each list its
  latest 20 actions or fewer), held 3,011 neutral rows and 110 ratios; 50
  changes no ratio converts
  (14 demergers, 27 rights issues, 9 schemes, 5 of those naming a bonus of
  debentures or NCRPS); 8 more bonus or split rows not read as ratios that day
  (NSE's short split words and the row naming a bonus and a split, among
  them, are read as ratios now); 27 rows
  of no known kind; and 9 undated rows. Every row not read is from 2008 to
  2021, mostly misspelt dividends, except TVSMOTOR's "Scheme Of Arrangement -
  Bonus Ncrps 4:1" of August 2025. Of the 849 rows dated from 2024, none was of
  no known kind.
- The evidence rule reads NSE filings, so it may sell on a scheme or demerger
  announcement, the very event that later sets the decision aside: a sale it
  made can leave the count that way. Which decisions are set aside depends
  only on the stock's prices, NSE's list and the registry, never on which rule
  sold, and the cap is the only bound on how often this helps.
- A row without an ex-date is not read. NSE listed 9 on 29 October 2026:
  interest payments, a nil dividend, INOXLEISUR's "Merger" and NIIT's
  "Agm/Div-50%/Sch Of Arrang". Whether NSE dates such a row once it goes ex was
  not measured, so a change listed only undated between a decision's closes
  would be graded across. The instrument registry (section 4) is where a
  merger's or a demerger's new basis is recorded, and grading asks it.
- The return leaves out a dividend that went ex in the window (often 1–2%),
  which slightly favours a sale over keeping.
- A SWITCH whose buy leg the executor skips for a reason the row's check does
  not see is graded against the Nifty, though the money stayed in cash: the
  executor's own re-fetch of the destination's close fails, the buy comes to
  under one share after sizing, or it is already in the ledger. The SELL's
  note names the skip.
- A holding whose monthly re-analysis did not run has no research verdict
  after 22 sessions; events, the invalidation level and the stops still apply.

### The investment case

Every holding bought from now on carries a short written case
(`core/portfolio/cases.py`): why we own it (two
to four pillars, each citing the input it rests on), what we expect, what
would prove us wrong, and what to watch next. A SWITCH buy and an idle-cash
deployment buy that open a position get one after `execute_advice` saves the
trades; a manual add, after the response, when the stock has an analysis or a
shelf idea. A top-up never does. A case is never a reason to trade: one that
cannot be written costs nothing but the case.

**Inputs, each known before the case's clock** (FIX-004): for a SWITCH or
deployment buy, the 15:30 close of the session it was bought at, the clock the
buy was decided on; for a manual add or a backfill, the time it is written.
They are the newest actionable analysis (thesis, drivers, risks, price target
and its fundamentals reading, `A1`/`F1`), the shelf idea (band, level,
conviction, `S1`), the dossier's dated guidance (`D1`..; its undated parts only
when the whole dossier was last updated before that day) and the company's
events of the last 60 days, medium or high materiality (`E1`..).

**One reasoning-tier call writes the words; code checks every figure**
(`check_model_case`). A figure an evidence fact cites must be a figure of
that input, with the same unit; any other figure must be one of the inputs'.
"18%" is not "18.4%", "₹1,200" is not "Rs 1,200 Cr", and "₹1.5 lakh" is not
"₹1.5 lakh crore" ("lakh crore" and "thousand crore" are units of their own). A broken rule, a
malformed answer or a failed call stores the deterministic case instead: the
shelf idea's thesis (else the analysis's) copied word for word, its deep
dive's conviction and verdict as the evidence, the analysis's risks as what
would prove it wrong, and the rule it broke. An idea with no thesis says
none was written. `advisor.case_model: false` writes only the deterministic
case. `advisor.case_write: false` is the rollback: no case and no new version
is written, and the evidence rule reads the shelf idea's level again, as
before cases; the stored cases stay as history.

**Code sets every price and date.** The analysis's price target and the shelf
idea's invalidation level are put into the buy day's price basis by the
dive-to-buy part of `level_in_basis` (above), with its refusals. The level
becomes the case's **invalidation price** only inside a window: above the
holding's stop price on the purchase day (else the stop already covers it)
and at least `advisor.case_noise_atr_mult` (1.5) × ATR% below the entry (else
one ordinary day fires it), with the advisor's own ATR and stop over the
price history up to the buy day. **Example:** entry ₹500, ATR 2%, a stop of 8%:
the stop is ₹460 and the noise line ₹485. A level of ₹470 is used; ₹455 (below
the stop) and ₹490 (noise) are not, and the case says which side. When the
basis cannot be established the case has no price and names why; it never
stores the dive's raw level. From then on only the holding's own applied
bonuses and splits adjust it (`level_after_buy`), so NSE's reach back to the
dive no longer matters; a change no ratio converts after the buy, or a
registry basis change, leaves it unused.

**A case written after the buy** (a backfill, or a manual add dated in the
past) keeps every price in the buy day's rupees. Its entry is the holding's
cost before the bonuses and splits it applied since (`buy_day_entry`), so the
window is the buy day's. A deep dive or an analysis made after the buy is put
back into the buy day's rupees (`level_at_buy`): times the ratio of each bonus
or split ex after the buy and on or before the dive, from the holding's record
or NSE's list, which must reach back to the buy day; a row NSE lists but could
not read, a change no ratio converts, a registry basis change or an action ex
on the dive day leaves no price. **Example:** bought at ₹212 with the level
₹200; a 1:1 bonus goes ex; the cost reads ₹106. The backfill sets the window
from ₹212 and keeps ₹200, which reads ₹100 after the bonus, as the shelf rule
does. A re-dive after the bonus with the level ₹100 is stored as ₹200, and
reads ₹100 again, never ₹50.

**A read that failed is retried.** When the price is missing because a read
fell short (NSE's list unread or not reaching back far enough at the buy, or
no price history for the ATR), the case marks it `read_gap`. After each
review's trades the pipeline works it again from that day's sync, exactly as
at purchase (`retry_invalidation`): the case's own level, buy day, entry and
window, nothing after the buy day. A result that settles, a price or a
refusal, is a new version, read from the next review day; another short read
writes nothing. A refusal by the window or by the basis rules is a decision
and is never retried.

**Immutable history.** `data/portfolio/<user>/cases/<SYMBOL>.jsonl` holds every
version of every case of that symbol; one holding (its buy date) has one case.
A change appends a version; nothing is edited. A second write for the same
holding writes nothing, so a re-run writes none. `written` is `at_purchase`
only for a buy path writing on the buy's own day; a later write, and every
backfill, is `after_purchase`.

**Pillar status** (`review_pillars`, after each review's trades). A negative
company event of medium or high materiality, published after the case's
clock and before the review session's close, in a category a pillar watches,
marks that pillar `challenged` and cites the event. A results event re-checks
every pillar: negative, it challenges all of them; otherwise each records the
day. Each event is read once. The exit evidence records the challenged
pillars and the case version read: the newest written before that review
session's close. A challenge is never a sale.

`GET /portfolio/cases` returns the signed-in user's newest version of each
case; `?symbol=` returns every version of that symbol's. A member reads only
their own. `scripts/backfill_cases.py` writes a case, `after_purchase`, for
each holding without one, its prices in the buy day's rupees (above): a dry
run by default, `--apply` once at the owner's word.

### Data and identity checks on advice

**New risk needs verified evidence.** ADD and a SWITCH's buy leg add risk, so
in `enforce` mode they need two things: the holding's close must be from the
review session's own bar, and the forecast rows behind the signal must come
from an actionable analysis. A blocked ADD becomes HOLD. A blocked SWITCH
destination falls back to the next eligible idea, or to a plain EXIT. A shelf
idea without gate provenance, from an abstained deep dive, or priced from an
earlier bar is not a destination. Either way the advice gains the note
`DATA_GATE` and a `data_gate` record (what was withheld, why, and the source
forecast runs). That record is on the user's own advice ledger; the shared
gate log never holds a user id. EXIT and TRIM are never blocked by data:
missing data must not trap a position. When they rest on a stale close or an
unverified forecast, the advice records that. In `record` mode the decision is
unchanged and `data_gate` says what enforcement would have withheld.

**Example:** a holding's envelope was built on an abstained STRONG BUY and
points up. Unenforced, that gives ADD and a virtual buy of 2 shares. Enforced,
it gives HOLD with `DATA_GATE`, and no buy.

**Corporate-action sync.** Each review starts with
`corp_actions.sync_corp_actions`, before any rule reads a price. For each
holding it asks NSE for its corporate actions under the code its close is read
under (`symbol_resolver.nse_symbol`: the registry alias CANARABANK is listed as
CANBK, and NSE lists nothing under the alias), and reads the rows exactly as
the exit rule's grading does (One price basis, above). For each row ex after
the buy and by the review day it applies to the holding's adjusted quantity
and average price only the bonus and split ratios read in full, once per
ex-date and kind whichever row states it, and credits each dividend in rupees
per share, once for each row NSE lists. The raw quantity and buy price never change.

- **Example:** 100 shares bought at ₹1,000. "Bonus 1:1/Face Value Split
  (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share" makes them
  1,000 at ₹100, and "Fv Splt Frm Rs 10 To Re 1" the same: at a close of ₹100
  the P&L is 0, not −90%, and no stop fires.
- **Not applied, and named:** a row it cannot read (a bonus of preference
  shares, debentures or NCRPS, where the number of equity shares does not
  change: ZEEL's "Bonus Preference Shares 21:1" is not 22 for one), or two
  ratios of one kind on one day. The holding is unchanged, and each review the
  sync logs a `data health` warning naming the stock, the day and the row.
- **Applied before, read otherwise now:** a bonus or split the holding applied
  under an earlier reading that NSE's row no longer gives is named the same
  way and never reversed; correcting the ledger is an operator's step. A row
  naming a bonus and a split, applied before as its bonus alone, keeps that
  bonus and gets its split once.
- **A dividend NSE rewords (FIX-087)** is credited once. NSE's lists for our stocks hold
  101 dividends marked as revised ("Interim Dividend - Rs 2.50 Per Share (Purpose
  Revised)"), each the only dividend of its day. So a dividend is known by its ex-date and
  amount, not its words, and a holding is credited one for each row of that amount.
  **Example:** 1,000 shares get ₹5,000 for "Dividend - Rs 5 Per Share". The row then reads
  "Interim Dividend - Rs 5 Per Share": still one row, so nothing more. With "Special
  Dividend - Rs 5 Per Share" listed beside it there are two rows, and another ₹5,000 is
  due. The rule also holds after a change of ticker, when NSE lists the old rows under the
  new one. A row whose amount changes counts as a further dividend.
- **NSE did not answer for a stock (FIX-075).** That is not "no actions". NSE's
  list for the whole market then answers in its place (it held the same rows as
  the single answers for every held stock on 25 Dec 2026): asked now, twice at
  most, for every ex-date since the earliest such buy (the oldest lot of a holding
  bought on several days counts, FIX-077; never before 1 Jan 1995, where NSE's list
  begins, FIX-094) and for a year at least; else the stored
  list of the 19:00 job (section 8), if it starts by that buy, was read on or
  after the review session and reaches it
  (`corporate_action_list.actions_between`). A list with no row for the last two
  months is a failed one.
- **It answers only for a stock it names**, by a row of any kind (a dividend, a
  meeting), since NSE keeps funds and small-company (SME) stocks in lists of
  their own: on 26 Dec 2026 none of five funds with a split since 2019 was in it.
  For a stock it names, its bonus is applied, and with no bonus or split since the
  buy the fall is real and can be sold. A stock it does not name waits, like one no
  list answered for. That is why a year is asked for: it named 35 of the 37 held
  stocks on 26 Dec, and the other two wait too on a day their own list fails.
  **Example:** 100 index units (NIFTYBEES) at ₹250, a 10:1 split, the close is
  ₹25, and the units' own list fails. Read as "no action", 100 units would be sold
  for ₹2,500; they are 1,000 units worth ₹25,000.
- **No list answers:** the position is left alone for the day. The verdict is
  HOLD with the note `ACTIONS_UNREAD`, in either gate mode, whatever rule would
  fire: the number of shares is as unknown as the loss. The index's units are not
  traded either. The record's `actions_unread` says why, the run lists it under
  the same name and reads `partial`, and the next review asks again. The same
  holds for a position whose actions were read but not saved, one added while
  they were read, and every position when the sync itself breaks.
  **Example:** 100 shares at ₹1,000, a 1:1 bonus goes ex, the close is ₹520 and
  NSE is silent. The holding reads −48% and is worth ₹1,04,000. The stop would
  have sold 100 shares for ₹52,000; now it waits.
- **What that costs:** with every list out of reach, a real fall waits a session,
  and as long as that lasts no stop works. Nothing caps the wait.
- **Before the sync has run (FIX-079).** An action is booked by the 16:30 review of
  the next session, but its price is on the screen from 15:30 on the ex-date. In
  between, shares and price are kept together where the price is used: an action
  counts when its ex-date is on or before the day of the close in use, so a close
  carried forward from before it keeps the old count
  (`corp_actions.counted_at`, on a copy of the book; the rows are read as the sync
  reads them, dividends included). The Portfolio screen, "Every buy", the record
  page, the first figures of a book with no valuation yet and the Sunday review
  use it, and write nothing.
- **A sale by hand** moves money, so it books first: under the user's lock it applies
  what is due as the sync would (`corp_actions.book_actions`, which both use), then
  sells at the close. **Example:** 100 shares at ₹1,000, a 1:1 bonus ex on Friday, a
  close of ₹520. On Friday evening the screen shows 200 shares at ₹500, 4% up, and
  removing them credits ₹1,04,000 less charges; on the old count, ₹52,000.
- **At which price (FIX-086).** A sale by hand, and an add or a CSV row without a price,
  book the close of the newest session that has closed (an add: of its buy date), or
  nothing. In trading hours there is none, so a sale is refused from 09:00 to 15:30. After
  that NSE still answers with the day before's close until it lists the day, and more than
  1% from Yahoo's it wins (section 5's cross-check). An older close is therefore taken only
  when the session's daily file (19:00 IST) is on disk and holds no trade of the stock in an
  equity series (a REIT or InvIT trades in another: BACKLOG B-391).
  **Example:** ₹1,000 on Thursday, ₹900 on Friday. A removal on Friday at 11:00 or 16:00
  booked ₹1,000; now it is refused, and from about 19:00 it books ₹900. A typed price is
  taken at any hour. With no price from either source a sale is still at cost.
- **Which list a screen or a sale reads** (`corporate_action_list.known_actions`): the
  one this process has, else the stored one, if it answers for those days; else NSE is
  asked once for the whole market, whoever else is waiting, and a failed ask stands
  for 60 seconds. The 19:00 job stores the day's list, so NSE is asked in the ex-date's
  trading hours and from 15:30 to 19:00. A screen waits 4 seconds for it, then shows
  the stored count; the read goes on for the next open. That list never holds a fund or
  an SME stock, so when it does not name one, NSE is asked for that stock's own list,
  once a day (`known_rows_of`); a main-board company it does not name had no action
  (NSE's stored listing says which it is). **Example:** 100 units of a gold fund at
  ₹1,000 split 10 for 1 and close at ₹102: 1,000 units, 2% up, not 89.8% down. A
  position no list answers for keeps its stored count and the others are still counted.
- **A purchase from before NSE's list (FIX-094).** The list begins in January 1995, and
  a year without a row is a failed read. So no question goes further back than 1 Jan 1995:
  a holding bought in 1992, or in the year 205 by a slip of the keys, is counted from
  there and does not stop the others from being counted. Such a read takes about 41
  seconds, once a day; the screen that starts it shows the stored count.
- **When the market's list does not answer a hand sale (FIX-094)**, NSE is asked for that
  one stock (`corp_actions.rows_to_sell`), as the evening sync does first. Its question has
  a turn of its own, so a long read of the market holds it up 10 seconds at most. An empty
  list of the stock's own is no answer: NSE gives one for a small company that had a bonus.
  A screen does not ask this, since it would be one question for each holding.
- **NSE cuts a stock's own list at its 20 newest rows (FIX-094)** when it is asked without
  dates. A list of fewer is whole. One of 20 answers only when its first ex-date is not after
  the first purchase; else NSE is asked again with dates, from 1995 on, which gives every row of
  a company but none of a fund (`corporate_action_list.known_rows_of`). When the rows it gave
  before are not in that answer, no list answers and the sale is refused. **Example:** 100 TCS
  bought in January 2018. The 20 newest rows begin in May 2022; the list with dates has 90, the
  1:1 bonus of 31 May 2018 among them: 200 shares are sold, not 100. The evening sync still
  reads the cut list (BACKLOG B-395).
  **With no list a hand sale is refused** (503, nothing written, "try again in a few minutes"): half the money could
  be lost for good, and waiting loses nothing. It is not refused when no price was
  found, since the sale is then at cost, the same rupees on either count, nor for a
  holding whose buy date is no date, which no list can settle.
- **Limit:** while a row is unread, the price moves and the holding does not,
  so the price-path stop can fire on a fall the row caused (a split in wording
  never seen before). The warning names it; nothing holds the stop for it.
- **A holding bought on several days (FIX-077).** A bonus, a split or a dividend
  reaches only the shares bought before its ex-date. A manual add, a CSV row, a
  top-up and the index's units all merge through `Holding.add_lot`: the merged
  lot first gets each bonus and split the holding has already applied that went
  ex after the lot's own day, and `lots` keeps how many shares were bought on
  each day other than `buy_date`, for an action read later. A sale takes the
  oldest shares first, as the tax estimate does. The average cost stays one
  figure for the holding.
  **Example:** 10 shares held since 1 Sep at ₹600; 10 bought on 1 Jun at ₹1,000
  are added; a 1:1 bonus went ex on 1 Aug. The holding is 10 + 20 = 30 shares
  that cost ₹16,000, so ₹600 reads +12.5%, not −25%. 10 more bought on 1 Aug,
  before the sync has read the bonus, stay 10.
- **The ledger row of such a lot** counts the shares it became at the price that
  makes (20 at ₹520 for 10 at ₹1,040), with the same rupees, because
  `holding_qty_after` and every reader of it count the holding's shares now; the
  note keeps what was typed. **Not covered:** a dividend the holding was paid
  before an older lot was added is not paid on that lot (BACKLOG B-364).

**Identity hold.** A holding is held outright, EXIT and TRIM included, with
the note `IDENTITY`, in two cases:

- its symbol's identity is unresolved;
- its price basis changed (a demerger or a relisting) since the basis its cost
  was booked on: the buy date, or the latest identity reconciliation.

This is the corporate-action rule applied to identity. The daily sync keeps a
1:1 bonus from looking like a 50% crash, and a demerger is the same trap. A
SWITCH destination or an autopilot buy leg with an unresolved identity is
refused.

**Example:** 100 PARENT bought at ₹1,000; PARENT demerges into PARENTA (60% of
the cost) and PARENTB (40%), and the ticker now trades as PARENTA at ₹600.
Unreconciled, 600 against 1,000 reads −40%, a stop breach, and the advisor
says EXIT, a sale on a loss that never happened. Enforced, it says HOLD with
`IDENTITY`; in `record` it keeps EXIT, and `data_gate` names the identity. A
rename keeps the basis, so a renamed holding is advised as before. Every advice
record also keeps the instrument its close priced (`instrument`), which a later
registry change does not rewrite.

### Identity reconciliation

Reconciliation is an operator's step
([identity_reconcile](../core/portfolio/identity_reconcile.py)).
`python -m core.portfolio.identity_reconcile plan` is read-only. It lists every
held position the advisor would hold, with the registry's proposal. The
proposal comes from a recorded, evidenced event with `successors` (ticker,
shares per old share, share of the cost), or it says what must be recorded
first. For the example it proposes PARENTA 100 @ ₹600 (₹60,000) and PARENTB
100 @ ₹400 (₹40,000), so the cost is conserved.
`apply --plan … --approve <digest>` has these safeguards:

- it refuses unless a fresh plan has the approved digest, so nothing changed
  since review;
- it copies `portfolio.json` aside before writing;
- it replaces the old holding with its successors under the user's lock, and
  logs `identity_reconciliations.jsonl`;
- a second apply is refused.

The change writes no ledger row. The realized costs and the tax estimate
(section 7) read it back from that log, so a successor keeps the old
position's purchase dates, costs and buy charges, shared by cost. The ledger
reconciler treats the successors as `unverifiable`, as after a split. Nothing
runs this on a schedule.

**Known limits of `apply`.** Its digest check runs before it takes each
user's lock, and under the lock it does not look at the holding again. So a
sale of the same holding in that short window still gets successors sized
from the plan's figures: 50 PARENT left would become 100 PARENTA and 100
PARENTB. Also, one apply names every backup with the same timestamp. For a
user with two reconciled holdings, the second copy overwrites the first, so
the only backup holds the half-applied portfolio; the audit log's `before`
records still hold each old holding. The shipped registry records no
`successors`, so `apply` applies nothing today. **Planned:** a fix for both
(SA-008 change 1). Until it lands, record no `successors` and run no `apply`
in production.

### Execution and persistence

The global gate, user's virtual-autopilot choice and cash-accounting state
all matter. Execution reloads the portfolio under a lock, sells before buying,
and uses transaction IDs plus a monotonic review-date marker. Future and
already-completed dates are rejected/skipped. Cash, sizing and eligibility can
prevent a recommended action from becoming a transaction.

Transactions are appended before saving holdings/cash. A crash in between can
leave the ledger ahead of the portfolio; deduplication is not an atomic
multi-file transaction. Reconciliation handles this gap. Each BUY and SELL
pays its trading costs (section 7), written on its own ledger row and taken
from cash with it, so the same transaction ID that stops a re-run trading
twice stops it charging twice. Corporate actions affect adjusted quantities
and cost. No broker-order execution path was found.
The executor re-checks a SWITCH buy leg before spending: in `enforce` mode
its close must be from the session's bar and its identity resolved, and in
every mode the review day's market regime must be recorded and not
MACRO_CRISIS, NSE's surveillance report must clear the stock and its price must
sit inside the shelf idea's entry band (below). If any check fails, the sell
executes and the buy is skipped. The SELL's note records why ("buy leg
skipped: …; ₹2,27,000 stays in cash"), and the `switch_buy_skipped` alert
repeats that reason. Each buy leg is matched to its own SELL by the advice
they share, so a second switch into the same stock that day, or an idle-cash
buy of it, never hides a skipped leg.

**Surveillance at buy time.** Every buy, a top-up as well as one that opens a
position (a SWITCH leg or an idle-cash buy), reads NSE's daily Surveillance
Indicator report
(section 8; the newest on or before the review day, at most 7 days old, read
once a run before any lock). The stock must be listed as active and under no
GSM or long- or short-term ASM stage; IPO ideas are checked the same way, so a
new listing under short-term ASM waits until it leaves it. With no report from
the last 7 days, no buy happens and the reason is recorded: cash can wait.
Example: "buy leg skipped: NEWIPO: under ST-ASM in NSE's surveillance report of
2026-10-29; ₹1,00,000 stays in cash". A refused top-up keeps the shares, since
the check never forces a sale, and writes no BUY, so its cooldown does not
start. The digest and the morning brief keep the ADD and say why no shares were
bought: "top-up skipped: under LT-ASM in NSE's surveillance report of
2026-11-03". A holding of 100 RAILCO at ₹800 would otherwise have bought 25 more.

**The managed list follows the holdings.** A holding is reviewed daily and
forecast monthly because it has an entry in the managed list
(`data/managed_tickers.json`, section 3). Once a run's trades are saved, under
the portfolio's lock, [promotion.py](../core/portfolio/promotion.py)'s
`release_unheld` reads every portfolio on disk. An entry promoted for a
holding that no portfolio holds any more is disabled, its sector and history
kept. While a user's own watchlist lists the stock (added by the user or
promoted from the shelf, not the autopilot's own exit entry), it becomes a
weekly watchlist entry instead, which the cap may evict. The original universe
is never touched, and a TRIM that leaves shares changes nothing. Then the
positions the run opened are promoted (a re-buy under the sector its entry
had), and so is each holding the list is waiting for: one with no entry, a
disabled held entry or a watchlist entry. An original entry the owner
disabled by hand stays disabled unless the run bought the stock. A sale's
room is therefore free before the same run's buy asks for it, and a stock
sold before this rule existed leaves on the next run. A holding the
cap (`portfolio.max_managed_tickers`, 60: 30 holdings and the 16 original
entries need 46) still keeps out gets no daily review or forecast; its digest
row (`not_reviewed`), the digest's text and the morning brief say "no daily
review or forecast: managed-ticker cap 60 reached", and every run tries
again. A portfolio file that cannot be read,
or one quarantined (`portfolio.json.corrupt-<time>`) and not yet restored,
releases nothing that run, and the log names it: that account's holdings are
unknown, not empty. A user's removal asks the same question across every
portfolio (`demote_symbol`): when a holding is deleted, or a watch ends
through the API or on the home page, the stock's held or watchlist entry is
disabled only when no portfolio holds it and no user's own watchlist lists
it, and a held entry that only a watch keeps turns weekly. The auditor grades
a sale from prices (section 7), so stopping a sold stock's reviews costs no
grade.

Example: 25 original entries and 15 held stocks fill the 40. A SWITCH sells
OLD for NEW: OLD's entry is disabled first, so NEW takes its place, and
OLD's 16:30 review and monthly forecast stop. If another user's own
watchlist lists OLD, its entry stays as a weekly one, and goes when that
user removes OLD on the home page.

**The home page's watchlist save names only the change.** The page sends
`PUT /ui/watchlist` with `add` or `remove` and one stock, and shows the list
the answer carries. A save never drops a stock it does not name: a shelf idea
promoted after the page loaded, a stock added through the API, the
autopilot's note of an exit. `add` takes the home page's own list of stocks;
`remove` takes any stock on the watchlist, since the page shows every one. The
older form, the whole list, only adds: a stock it omits may be one the page
never saw, and nothing in the list tells that apart from a removal.

### Plain explanations

Every autopilot trade, every holding's row in the day's digest and the
review's buying are told in four short parts: **what we did, why, what would
change our mind, what happens next** (words: `core/portfolio/plain_words.py`;
drafting: `core/portfolio/explain.py`). They are for display: the ledger's
`reason` and `note`, the advice narrative and the digest's `deployment` record
are unchanged, they are one tap away under "details", and no buy, sell, size or
grade reads the plain words.

- **Code writes what happened and the rule that fired.** The first sentence of
  "why" names it from the trade's own records, before any context. A sale by the
  safety limit gives the stop as a price in rupees (the cost basis less the stop,
  less any dividends the sale carried), never as a percentage; news that did not
  sell it is not mentioned. A SWITCH's buy never takes the sold stock's triggers
  as its reason. Under the case rule it names which of the three broke, with its
  date; a news article never counts. A trigger with no plain wording says "one of
  our selling rules was met", never its code.
- **A sale makes no model call.** After the rule, it quotes the first clean
  sentence of what was recorded: its investment case ("When we bought it, the
  case was: …"; a case written after the purchase says so), else the analysis
  that was known when it was bought, never a later one. No model can therefore
  supply a cause for a sale. With neither, or a purchase the ledger read does
  not hold, it adds nothing.
- **A purchase makes one model call**, which may add one sentence about the
  company from the same facts and one on what would prove it wrong. The model is
  given company facts only: no price paid, quantity or stop. An answer is dropped
  whole when it uses a banned word, has a number the facts lack (in digits or as
  a word: "three", "doubled"), gives a stop as a percentage, runs past one
  sentence, speaks of our action, or is not the asked JSON; the template stands,
  quoting the recorded sentence.
- **A top-up's words use today's rupees.** The case's sell price and its target
  are in the rupees of the first buy, so a bonus or split the holding applied
  since divides them (`cases.price_after_buy`): after a 1:1 bonus, ₹850 and
  ₹1,200 are said as ₹425 and ₹600. When that cannot be told, neither is said.
- **The review's card is code only.** Its lead is the rule that stopped the
  buying, then the count of ideas held back by each reason (with how far above
  the planned price), then what would change it for that rule. A goal is told
  only on a day one is in force. A book more than one position above its goal is
  told so, with why nothing is sold: the goal limits opening positions, and no
  rule sells a stock to get back to it ("88.4% of the money was in stocks, above
  our goal of 50.0% ..."). More holdings than aimed for reads "27 stocks, 2 more
  than the 25 we aim for". The card also names a switch's buy and each top-up,
  read from the day's trades, since the deployment record holds new positions only.
- **Banned words** in this text: trigger, note, verdict and market-condition
  codes, "envelope", "ATR", "reversion prior", "conviction streak", "data gate",
  "rationale hash", "agent" and "market regime". A fact that carries one is
  left out.
- **Holding rows** are templates only, so a review costs no call per holding. A
  held stock that is down says which rules have not been met, or that a reason
  to doubt it appeared and waits for the ten-session minimum. A portfolio with no
  cash on record is told its weight among its holdings, with nothing about
  buying. Rows say why a top-up was not made or why there was no review.
- **Drafted once.** The pipeline drafts after the digest and before the alerts,
  and stores one row per trade and per review in
  `data/portfolio/<user>/explanations.jsonl`; a re-run drafts nothing it has,
  and no page view drafts anything. A row whose stock traded that run (a trim, a
  top-up, a stock bought today) then takes the trade's words, so the digest and
  the brief say what the alert and the history do. Each call has a 45-second
  timeout, and after 180 seconds of one user's run the rest are templates. A
  failure costs only the words. A same-day re-run, which the autopilot's run
  marker stops from executing, keeps the first run's `deployment` record, trades
  and per-row reasons in the digest.
- **Where they show:** the portfolio screen's trade history and last-review
  card, a holding's opened row note, the Inbox digest, the morning brief's flags,
  the weekly review's switch calls, the escalation alerts and the chat's
  portfolio tool. A record with no plain words shows its audit text, as before.
- **Settings:** `advisor.plain_reasons` (on; off, the rollback, drafts and
  stores nothing, and the API, the brief and the weekly review show the audit
  text again) and `advisor.narrate_model`, the model `scripts/role_bench.py`
  chose ("" = the reasoning tier). The only calls are one per purchase. `scripts/explain_trades.py` drafts earlier trades:
  a dry run first, then `--apply`, at the owner's word in production.
  `plain_reasons` does not govern the audit narrative (`advisor.narrate` does), so
  switching it off shows more of that text, not less.
- **Correcting older rows.** `scripts/reword_reasons.py --user U --before DAY`
  counts stored cards and sales whose words were false before FIX-097 (the goal
  "reached" when far over it, "27 of the 25", top-ups left out, one event told
  twice, a cause a model guessed from `case_broken`). With `--apply` it appends a
  corrected row for each to `explanations.jsonl`, and the trade history's
  "details" then shows the re-worded reason and says it was re-worded. The ledger
  is not changed, and a second run finds nothing. A sale whose events cannot all
  be read is counted and left, so a run after the event file is back corrects it;
  so is a card whose digest is gone or damaged. A user with no folder is refused.
- **Not covered:** the sector's move since purchase (the product keeps no sector
  index series); news since the last review that did not break a case is not
  mentioned, so a sale never reads as caused by it; a sale made before this has
  no highest price recorded, so a trailing-stop sale in the backfill names none;
  on a purchase the checks prove a number is the facts', not that the model's
  sentence uses it truthfully.

### Sizing every buy

[`core/portfolio/sizing.py`](../core/portfolio/sizing.py) holds one rule for every autopilot buy. Weights
are shares of **total equity**: every holding at the review's close (at
adjusted cost when it has none) plus deployable cash. The advisor's
ADD check, its notes, the executor's caps and the weekly review's allocation
all use this one denominator. A buy paid from cash leaves total equity
unchanged but for its trading costs, so the room under a cap is
`cap × equity − current value`.

A buy takes the smallest of four amounts:

- the amount asked for: the ADD tranche (25% of the position), the SWITCH
  sale's proceeds net of the sale's costs, or a new idle-cash position's
  budget (80% of total equity ÷ `portfolio.target_holdings`: ₹3,20,000 of
  ₹1 crore);
- the position's room under `advisor.max_position_pct` (10%);
- its sector's room under `advisor.max_sector_pct` (30%), summed across
  holdings with the same sector label;
- cash above `autopilot.min_cash_floor` (₹10,000).

Only whole shares are bought, so under one share means no buy. Shares are
counted in paisa, so an amount that is an exact number of shares buys all of
them: a 25% ADD of 144 shares at ₹6,358.80 asks for ₹2,28,916.80 and buys 36,
where a rupee comparison in floating point (36 × 6358.8 = 228916.80000000002)
bought 35. The buy's own
costs leave cash and equity too, so each limit is checked again after them
and a share at a time is dropped until all hold. What a cap leaves unspent
stays in cash, and the BUY's note names the limit and the amount. A manual add is the user's own choice and is not capped. Nothing is
force-sold: a holding already over a cap is left to the TRIM rules.

A SWITCH buy opens a position, so it must also sit inside its shelf idea's
band: at or below `entry_high` and above `invalidation_level`. Below
`entry_low` it is allowed (cheaper than planned), and the note says so. Above
the band, at or below invalidation, or with no shelf idea or band, it is
skipped with that reason. An ADD tops up a stock already held and is not
judged against an old shelf band.

**The band is read in the rupees of the close it is set against**
(`core/portfolio/entry_basis.py`). An idea may be bought for
30 days after its deep dive, and a bonus or split that goes ex in that time
lowers the close and not the three stored prices. So a SWITCH's buy, an
idle-cash buy and the exit record's test of a SWITCH divide them by every ratio
that went ex after the dive and by the review session. The rule is the one the
investment case uses for the same idea (`cases.level_at_buy`), and the stored
idea stays as the dive wrote it. The ratios come from NSE's list for the whole market
(section 8), read once a run before any lock. That list names no small company
(SME), which only the user's own watchlist can offer, so NSE is asked for such a
stock by itself (`entry_basis.rows_of_unnamed`). Example: dived at ₹1,000, band
₹970 to ₹1,020; the price runs to ₹1,100 and a 1:10 bonus makes it ₹1,000. The
band is ₹881.82 to ₹927.27, and the buy is refused: "7.8% above entry band
(₹881.82–₹927.27, ₹970–₹1,020 at the dive, adjusted for the bonus ex 2026-07-08
(÷1.1)); needs a fresh deep dive". After a 1:1 bonus a close of ₹500 is inside
₹485 to ₹510 and is bought, though it is far below the stored invalidation level
of ₹850.

When the basis cannot be told, no position opens on that idea that day: no list
from NSE (asked twice, then the stored one), a demerger or rights issue, a row
nobody can read, an action ex on the dive day itself, or a small company for
which NSE's own list is empty, since NSE leaves it empty for one that had a bonus
too (BACKLOG B-380). A main-board company the whole market's list does not name had
no change. The reason reads "its
planned price range cannot be set against this close: …", and idle cash counts
the idea as withheld by the data gate, in either gate mode.

Two notes mark weights over the caps: `POSITION_LARGE` (one holding over 10%)
and `SECTOR_CONCENTRATION_HIGH` (one sector's holdings together over 30%).
The weekly review lists each sector's share and the cash share, and flags a
sector over the cap. It counts the shares as each last close counts them, so a
bonus that went ex on Friday, booked on Monday, does not halve the holding
(Corporate-action sync, above).

**Example (the production shape of 11 Oct):** FEDERALBNK 406 at ₹330
(₹1,33,980), WELCORP 21 at ₹2,640.40 (₹55,448) and ₹8,09,297 cash make
₹9,98,725 of equity.

- FEDERALBNK is 13.4%, over the cap. It gets `POSITION_LARGE` and no ADD.
- WELCORP is 5.6%. A bullish, healthy WELCORP may ADD: its ₹13,862 tranche
  buys 5 shares.
- Measured against the holdings alone, they read 72.9% and 27.1%. Then no ADD
  could fire, and banking was noted as concentrated in a portfolio that was
  81% cash.

**Example (a switch):** in a ₹10 L portfolio, a ₹2.27 L holding is sold for a
shelf idea priced at ₹530, inside its band. The sale's costs (₹250.84) leave
₹2,26,749 of proceeds and ₹9,99,749 of equity, so the new position may be at
most ₹99,975: 188 shares (₹99,640, plus ₹118.68 of costs). The BUY's note
reads "capped by the 10% position cap: ₹1,27,109 of the ₹2,26,749 proceeds
stay in cash". Suppose
instead the idea was shelved at ₹1,817–₹1,911 and now trades at ₹2,553.60,
as WELCORP did on 1 Sep. Then nothing is bought, and the SELL says "33.6%
above entry band (₹1,817–₹1,911); needs a fresh deep dive".

### Cash deployment

Without deployment the autopilot opens a new position only through a SWITCH:
a plain EXIT's proceeds, and whatever a cap or a skipped buy leg leaves, stay
in cash for good. On the owner's screen on 27 Sep, ₹8,09,297 of ₹9,99,611 was
cash (81%) in two holdings; ACMESOLAR's `exit_full` alone had moved about
₹2.27 L to cash. In a normal market idle cash should go into the best ideas
that pass the checks; cash is held on purpose only in a crisis, or when no
idea passes, and then the run says why (the owner, 27 Sep).

[`core/portfolio/deployment.py`](../core/portfolio/deployment.py) decides how
much may be invested; the executor (`_deploy_idle_cash` in
[`autopilot.py`](../core/portfolio/autopilot.py)) buys, after the day's sells,
switches and ADDs. It runs only when `autopilot.deploy_idle_cash` is on for
the portfolio. The global switch ships off; `portfolio.overrides.<user id>`
can switch one portfolio on or off and give it its own breadth below, and the
shipped configuration switches it on for `primary`, the owner's portfolio.

**The regime sets the target.** The daily review's sticky regime label for the
review day (`label_recorded_for` in
[`state.py`](../core/intelligence/regime/state.py)) maps to a target share of
total equity in stocks (`autopilot.deploy_target_invested_pct`; the owner, 1
Nov 2026): 80% in NORMAL, RISK_ON, MOMENTUM_EXTENDED and OVERSOLD (calm); 50%
in RISK_OFF; no new positions in MACRO_CRISIS. A day with no label recorded
for it opens nothing.

**A SWITCH reads the same label, deployment on or off** (`switch_closed` in
`deployment.py`). In MACRO_CRISIS, and on a day with no label, the holding is
sold and the money stays in cash. Example: a crisis turns ACMESOLAR's forecast
down, and the review sells ₹2,27,000 of it with a stronger idea at hand. The
SELL's note says "buy leg skipped: NEWPHARMA: market regime MACRO_CRISIS: no new
positions; ₹2,27,000 stays in cash". In RISK_OFF the SWITCH still buys: one
stock takes another's place, so no more is invested than before.

**A label counts only when live inputs establish it.** The detector
([`detector.py`](../core/intelligence/regime/detector.py)) reads the India
VIX, the Nifty's 5-session move and the sector index's RSI from bars on or
before the review session, and Brent, USD/INR and the S&P 500 from sessions
before it, since their bar for that date closes after India's. So the label
for Friday is Friday's, even though Monday's 16:30 run already has Monday's
bars. An input with no close in the 7 days up to its cut has not answered: it
has no value, never a midpoint. The detector then asks whether the inputs
that answered fix the label's severity whatever the missing ones are. If not,
the daily review records the day without a label, and deployment opens
nothing: "market regime unavailable for 2026-10-30: India VIX did not
answer; no new positions". A detector exception does the same ("the regime
detector failed"). Such a day never counts as a calm day, so a crisis
already entered survives any run of dark days; it enters only a severer
label the live inputs establish on their own (VIX 30 with the Nifty dark is
at least RISK_OFF). The first established detection of the same day
replaces the mark, and a later dark detection never undoes an established
day, the first day of a new state file included. The advisor holds ADD on
such a day (Advisor precedence, above): the money stays in cash, and the
Nifty comparison counts it against the portfolio like any idle cash
(section 7). With India VIX dark and the Nifty down 3%, the old
fallback (VIX 17.0) recorded RISK_OFF and bought two positions in a market
the live VIX would have called MACRO_CRISIS. A missing input that cannot
change the severity does not close the day: with VIX 30 and the Nifty down
3%, MACRO_CRISIS holds whatever Brent did. A real VIX of 17.0 is a live
reading. Two limits:

- The sector RSI only chooses among the calm labels. All four have the same
  target (80%), so a missing RSI never closes the day. A different target
  per calm label would need it to.
- How often an input goes dark is not measured. Yahoo answered all six for
  30 Oct and 2 Nov in a read-only probe on 2 Nov.

**The ideas decide how many; the rules decide how much.** The analysis's BUY
ideas that pass the checks below decide how many stocks are held, up to
`portfolio.max_holdings` (30). The regime's share of total equity decides how
much is invested, so a portfolio that receives more money invests more. A new
position asks for a share of equity, the NORMAL share over
`portfolio.target_holdings` (80% ÷ 25 = 3.2%), and is sized by the rule above.
It is the same size in RISK_OFF, which only stops sooner. Sizing by conviction
waits until the weekly scorecard shows that conviction predicts returns. The
book is ₹1 crore of paper capital in 20 to 30 holdings, the owner's figures
of 17 November 2026.

At most `autopilot.deploy_max_new_per_day` (5) open a day, so cash goes in over
days: 25 positions take five review sessions at the earliest. Another position
opens while invested is below the target and the maximum is not held, so a buy
passes the target by at most one position. `portfolio.min_holdings` (20) is a
soft minimum in calm regimes: the run says when it is not met and why, and it
never forces a buy. Whole shares often leave the twenty-fifth position a
little short of the target, so a twenty-sixth opens: 25 × 290 shares at ₹1,100
is ₹79.75 L against ₹80 L, and the twenty-sixth takes ₹1 crore to 82.9%
invested. A position stays whole rather than filling the last few rupees. At
3.2% a position, the 10% position cap does not bind, and the 30% sector cap
binds at the tenth position in one sector.

**Examples.** All figures are hand-derived, before trading costs, and the stock
prices are ₹1,000 unless stated.

- **₹1 crore, all cash, 30 qualifying ideas.** The target is ₹80 L. Each buy is
  320 shares (₹3,20,000); five a day make 5, 10, 15, 20 and 25 holdings in five
  review days, exactly ₹80 L, then "target reached". At ₹1,100 a share each buy
  is 290 shares and a 26th opens on the sixth day (₹82.94 L). In RISK_OFF the
  same book stops at 16 holdings, ₹51.2 L past the ₹50 L target, and never
  sells to get there.
- **A fall: 18 holdings at 86%.** The target is 80% of the lower equity, so
  nothing is bought: "18 holdings, below the 20 aimed for: target reached".
- **Few ideas: 6 qualify on a ₹1 crore book with 8 holdings.** Five are bought,
  the daily limit, and the sixth waits for the next session: "5 new positions
  today, the daily limit of 5"; "13 holdings, below the 20 aimed for: only 6
  qualifying ideas".

**Which ideas.** The day's buy candidates (section 8: fresh shelf ideas the
analysis rates BUY and the user's own watchlist BUYs), highest conviction
first. A candidate was
decided before the review session's close: the 16:30 run on day T reviews
the previous session and books its trades at that session's 15:30 IST
close, and an idea decided after it read news from after its price. A
watchlist analysis keeps its time; a deep dive keeps only its day, so it
counts as made after that day's close. So an idea Saturday's discovery run
dives is first offered by Tuesday's run, which reviews Monday (Monday's run
reviews Friday). A watchlist BUY analysed on Monday at 20:00 IST, after
results filed that evening, is first offered by Wednesday's run, at
Tuesday's close; one analysed at 11:00 IST is offered by Tuesday's run, at
Monday's close. The watchlist reads the newest analysis run before the
session's close, not the newest of all. A stock in the daily review is
re-analysed at about 16:35 IST each day, after the session the run reviews
has closed, so each run reads the analysis of the day before and the stock is
offered whenever that one is a BUY. An analysis made after the close, a BUY or
a SELL, counts from the next session's close: Tuesday's SELL does not take
the stock off the offer at Tuesday's close, which Monday's BUY makes, since
reading it would use what was learnt after the price the buy is booked at. So
the page can show a newer verdict than the one a buy was made on. A dive from
the owner's manual discovery run on a weekday evening waits for the next
session the same way. Each must:

- not be held, and not have been sold since it was decided (`resale_wait` in
  [`shelf.py`](../core/discovery/shelf.py)). The candidate list, a SWITCH's
  buy leg and deployment read this one rule, against the portfolio's ledger
  and the run's own exits. An exit by anyone, a hand sale included, on or
  after the idea's deep dive (a watchlist idea: its analysis's day) waits
  for a new one. An exit counts from the day the run decided it, which can
  be later than the session it is booked at: Monday's run books at Friday's
  close, after Saturday's dive, so that dive cannot free the stock. From the
  user's own watchlist, a stock the autopilot sold counts only an analysis
  made on or after the Saturday after the exit, however new (the owner, 6
  Nov). A stock the autopilot sold is first in line for the next Saturday's
  re-dive (section 8). So a round trip the autopilot makes happens at most
  once a week through either list, each side paying its costs: sold on
  Tuesday 3 Nov, the stock comes back only through Saturday 7 Nov's re-dive
  or an analysis made from that Saturday on. A hand sale of a watchlist
  stock waits only for a later analysis. A SWITCH whose best idea was sold
  takes its next-best idea, and the switch evaluation records no row for the
  sold one, which was not a candidate. A stock held again is left to each
  door's own "already held" check;
- be an analysis of the stock itself (`analysis_of_other` in
  [`shelf.py`](../core/discovery/shelf.py)): the candidate list, a SWITCH's
  buy leg and deployment refuse an idea whose `analysed_symbol` is another
  symbol ("the analysis is of DEEPAKNTR, not DEEPA"), held or not, and
  deployment's record counts it ("whose analysis is of another company"). A
  watchlist idea takes the symbol of its score-history row. An idea shelved
  before FIX-033 keeps none; the daily review reads it with the symbol its
  score history shows (`with_history_identity`: the one row of its dive's
  day whose thesis the idea keeps), so an idea misfiled before the deploy is
  refused from the first review after it. One that cannot be told is bought
  as before. Each BUY from an idea writes the symbol on its ledger row;
- be rated BUY or STRONG BUY by its analysis (`verdict_wait`), twice: by
  the verdict, which is bound to the composite's band (section 4, step 6),
  and by the verdict the analysis's own model wrote (`model_verdict`, the
  owner's option A of 21 Nov 2026). The shelf's conviction floor reads the
  model's score, a third number. A model NEUTRAL at 0.62 with the band at
  BUY is refused: "its deep dive's own verdict is NEUTRAL, not a BUY (the
  composite's band says BUY)" (TVSMOTOR's dive of 14 Nov, bought on 16 Nov
  before this rule). Requiring both can only refuse a buy. An idea with no
  verdict stored waits for its re-dive, which comes first (section 8). An
  idea shelved before ideas kept the model's verdict is read with the one
  the verdict-shadow log shows (`with_model_verdicts`: the rows of its
  symbol on its dive's day or the next, at its conviction to four decimals
  and its band, all giving the same verdict); one that cannot be told,
  including when the log cannot be read, is not bought until the weekly
  check or its re-dive supplies one. A watchlist idea reads `model_verdict`
  from the stored report; an analysis made before reports kept it waits for
  the next one ("latest analysis kept no verdict of the model's own; waits
  for a new analysis"). A top-up (ADD) of a holding reads the forecast's
  path, not a verdict, and is unchanged;
- be priced at a close struck after its latest deep dive or analysis, by
  the same rule, in either gate mode (`close_before_dive` in
  [`shelf.py`](../core/discovery/shelf.py)). When the review session's bar
  is missing, the close is carried forward from an earlier bar; one struck
  before the decision would book the buy at a price from before the news the
  decision read: "close of 2026-10-30 is before the deep dive of 2026-10-31", or
  "analysis of 2026-11-02 20:00 IST is after the close of 2026-11-02". A
  SWITCH's buy leg and the exit shadow's switch test apply the same rule. An
  undated bar is refused too. A manual run of a session that has not
  closed (`POST /portfolio/run-advisor`, or `POST /scheduler/daily-review`
  with that date) is refused, since every close it read would be the
  session before's;
- pass SA-003's gate: an actionable deep dive and a close dated the review
  session, with its identity resolved. In `enforce` mode anything else is
  withheld; in `record` mode it is bought and the note says what enforce
  would have withheld (a carried-forward bar from after the decision);
- be cleared by NSE's surveillance report (above);
- sit inside its entry band and above its invalidation level, both in the
  rupees of that close (above);
- leave room for at least one share under the caps and the cash floor.

**Every buy and every idle rupee says why.** A deployment BUY's verdict is
`DEPLOY`, its reason is the idea's thesis, and its note starts
`deploy_idle_cash`: "deploy_idle_cash: discovery idea, conviction 0.90; regime
NORMAL, target 80.0% invested (₹9,60,000); invested 15.8% before, 22.5%
after". The run's record goes into the day's digest (`deployment`): the
regime, the target, the invested share before and after, what was bought, each
other idea's outcome and why, and why buying stopped ("5 new positions today,
the daily limit of 5"; "regime RISK_OFF, target reached: 51.2% invested
against a target of 50.0% (₹50,00,000)"; "13 holdings, below the 20 aimed for:
only 6 qualifying ideas"; "3 ideas above entry band"). The digest's text names
the buys and the reasons. A portfolio with no
holdings is reviewed when it deploys. The step runs on a copy of the
portfolio and is kept only when it completes, so a failure in it buys nothing
and never costs the day's sells; the record then says "deployment failed: …".

**What it does not change.** It changes how much of the portfolio works, not
the picks: a bad idea bought with idle cash is still a bad idea. The Nifty
comparison (section 7) judges deployed cash against the index, not against the
cash it replaced. A new holding can still be sold within days by a stop or by
the price-path rule once it has forecasts; the weekly scorecard's holding
period and the exit test (section 6) measure that churn. Rollback is the
switch: positions already bought stay, and the normal EXIT and TRIM rules
manage them.

### Idle cash parked in the index (FLOOR-1)

The 80% target left about 20% of a calm book in cash, earning nothing while
the NIFTY 50 was fully invested: ATTR-1 measured the book's −7.9 points
against it since 28 Aug as −7.5 points of idle cash. The owner approved the
benchmark floor on 1 Dec 2026. With `portfolio.park_idle_cash_in_index` on
(shipped on for `primary` only), `core/portfolio/parking.py` holds that cash
in NIFTYBEES, a NIFTY 50 ETF.

- **The units are not a stock.** They sit in `Portfolio.parked`, beside the
  holdings: no review, stop, exit rule, investment case or forecast; no
  position, sector or holdings-count limit; never a buy candidate; not part
  of the share "in stocks" deployment works toward. They are part of total
  equity, so every weight and a new position's size are shares of the whole
  book, and of the value point's market value (its `parked` says how much).
- **Every buy sells units first**, at the same session's close: just enough
  that cash pays the buy and its charges and keeps the ₹10,000 floor, once the
  buy's other checks have passed; the buy is then sized again on the cash
  held.
- **Last in the run**, the units move toward the day's target: in calm
  regimes every rupee above the floor; in RISK_OFF and MACRO_CRISIS stocks and
  the index together at most the regime's own share (50%, none), the rest in
  cash, so the regime's de-risking stands (the owner's decision of 1 Dec);
  with no regime recorded the units are kept; with the switch off they are
  sold. Trades under ₹25,000 wait, but a sale to nothing never does.
- **The same discipline as any trade**: the review session's close, the data
  gate (a stale close or unresolved identity: `enforce` withholds, `record`
  notes), NSE's surveillance report for a purchase, the same costs, a txn_id a
  re-run cannot repeat, corporate actions, reconciliation and the
  executable-price check. The scorecard's trade record leaves the index's
  trades out; the money and the costs keep them.

What it costs: two trades' charges on money that waits a few days for an
idea (about 0.25% of it each round trip at the configured rates), and on a day
the ETF has no close the buys are paid from cash alone. What it does not do:
make the picks better. It bounds how far idle money trails the index; FLOOR-2
sizes the active share by measured edge.

### The active share, in shadow (FLOOR-2)

`core/portfolio/active_share.py` records each review day the share of the book
a rule fixed in advance would hold in stocks, beside the regime's target; it
trades nothing, and switching it on needs the owner's word after four weeks of
rows. The target moves between 40% and 80% of equity in 10-point steps, from
40%, once a month (the month's first review). Its evidence is the product's own
ideas: the deep dives rated BUY at the shelf's floor, companies only, graded at
30 sessions against the NIFTY 50 (the auditor's `dive` lane), whose grade
matured in the last 60 sessions. It steps down with fewer than 10 of them or a
mean more than a point behind the NIFTY 50, and up only when the mean and the
median lead both the NIFTY 50 and a size-matched index by more than a point
(ATTR-1: against the NIFTY 50 alone the share would follow the small-company
cycle). The size-matched figure is the auditor's (section 7, "Against
companies their size"); a pick without one blocks a step up. What the book would hold keeps the regime's de-risking: stocks
never above the regime's own share, the index as FLOOR-1 allows. The weekly
scorecard's line "Active share (shadow)" shows the target, the book and the
last read.

### Holdings that move together (PR-027)

`core/portfolio/together.py` records each review day how the holdings moved
together over 60 sessions of NSE closes (splits and bonuses converted; a stock
with under 30 returns left out and named): the number of separate bets (the
diversification ratio squared), the groups whose average correlation is 0.5 or
more with their share of total equity, and the book's move for a 1% move of the
NIFTY 50. Each buy candidate is flagged when its group would pass 40% of equity.
It is recorded only, in `holdings_together.jsonl`, and shown as two weekly
scorecard lines; a rule that stops a buy needs the owner's word after 8 weeks of
rows.

### The loss limit (PR-028)

`core/portfolio/loss_limit.py` works out, before each day's trades, how far the
book is below its highest value: an index chained over `value_history.jsonl` and
the day's own valuation, each step net of the money that arrived
(`results.capital_flows`), so deposits and withdrawals do not count. With
`autopilot.loss_limit_pct` set (per portfolio in `portfolio.overrides`), no new
position opens from the day the fall reaches it until half of the fall is
recovered and the book is less than the limit below its peak. It closes the
day's deployment target, as MACRO_CRISIS does, and touches no sale, switch,
top-up or index parking. It ships off: the digest and one weekly scorecard line
record what 10% would have done, and switching it on needs the owner's word
after 8 weeks of the record. A reading that fails costs only the record while
the limit is off; while it is on, nothing new opens.

### A guest book

A second paper portfolio, on an account of its own, that trades by the main
book's rules from a clean start and must not change what the main book buys or
sells. A portfolio is a guest's when `guest_book.json` lies beside its
`portfolio.json` ([books.py](../core/portfolio/books.py)); with no such file
nothing below happens. The main book is never a guest.

- **Same rules.** A guest reads the main book's entry in `portfolio.overrides`,
  so one set of switches runs both and no account id enters `config.yaml`.
- **Left out of what the books share.** Saturday's re-dives, the managed list
  and its cap, the event feed's plan and the 16:30 pipeline see the main book
  and any ordinary member, never a guest. Adding a stock to a guest's
  watchlist, or promoting an idea there, changes neither the managed list nor
  the shelf.
- **Reviewed apart.** A stock the main book's reviews do not cover every day
  has its events, reviews, forecasts, lessons, scores and verdict log in `data/guest/`
  ([guest_lane.py](../services/data/stores/guest_lane.py)). There the market
  regime is read and never written, and no search-shadow call or news
  availability is recorded.
- **What its advice reads** ([guest_reads.py](../core/portfolio/guest_reads.py)):
  the main book's forecasts and feedback for a stock its reviews cover daily,
  else the guest's own; the newest analysis, and the company events, of both.
- **Its day** is the job `guest_book_daily` (section 9), after the main book's
  run has ended. A stock it just bought has no forecast for its first evenings:
  no top-up and no forecast-based exit, while its price and filing rules sell.

Shared on purpose: market caches, telemetry (a guest's model calls count in the
day's cost), and provider limits, which is why the main book always runs first.

**Opening one:** `scripts/ops/open_guest_book.py`, in the app's folder, with the
account's email in `GUEST_BOOK_EMAIL` or typed at its prompt (never printed). A
dry run unless `--apply`. It refuses, with every reason and nothing written, an
account that is the main book's, that the scheduler does not run, or whose book
holds anything; a main book whose buying rules are off; and a baseline without
both index closes of the session the first evening values. It writes the marker,
one DEPOSIT of Rs 1,00,00,000, then the cash with the autopilot on and the main
book's risk profile. Exit 0 done, 1 a write failed and the book is not open,
2 refused.

**Ending one.** Never delete the marker alone: the account would become an
ordinary member, and its holdings would join the managed list.

- *Stop its trades:* set `autopilot` to false in its `portfolio.json`, under the
  store's lock. It keeps its holdings, its reviews and their cost.
- *Retire it, and always before an older build is deployed:* move the account's
  whole folder from `data/portfolio/` to `data/archive/`. An older build does not
  know the marker: its event feed, re-dives and managed list would read whatever
  the folder still holds, with the autopilot off too.

## 7. Profit/loss and the different marksheets

“Marksheet” covers several distinct reports. Each needs its own question,
dates, denominator and exclusions.

### Virtual P/L

[portfolio_api.py](../services/api/routes/portfolio_api.py) exposes holdings,
transactions, advice, digest and `/portfolio/performance`.

| Measure | Meaning |
|---|---|
| Holding market value | Adjusted quantity × marked price. |
| Unrealized holding P/L | Adjusted quantity × (marked price − adjusted average cost). |
| Realized P/L | Ledger gain/loss on quantities actually sold virtually, before costs (`realized_pnl`). `realized` gives it gross, the costs those sales and the shares they sold paid, and net of costs. |
| Trading costs | What each BUY and SELL paid, on its ledger row and taken from cash (below). |
| Tax estimate | The capital-gains tax the sales would owe per financial year; shown, never taken from cash. |
| Total equity | Remaining holdings' market value + deployable cash. |
| Total return | `(total equity − capital_in) / capital_in`, when required values exist. |
| As-of date | Date of the valuation, potentially different from page-open time. |
| In stocks / Cash | Market value and deployable cash at the last valuation, each as a share of total equity, to one decimal. The cash share is rounded and the stock share is 100 minus it, so the two always add to 100. |

**Adding paper capital.** `POST /portfolio/deposit` (`amount`, `reference`;
owner session or the machine key, into the caller's own portfolio) writes one
`DEPOSIT` ledger row dated that IST day (symbol `CASH`, quantity 0, value the
amount) and raises cash and `capital_in` by exactly the amount. It needs cash
accounting, and it is idempotent on (date, amount, reference): a retry writes
nothing and says so. The Nifty comparison buys the same money's Nifty units at
the close of the session the first valuation holding it reviews: a deposit
made before the 16:30 run on day T is bought at the previous session's close
(the run reviews it), one made after it at T's close. A deposit pays no
trading costs and is not a trade. Example: ₹2,00,000 deposited on a Monday
morning into ₹10 L bought at a Nifty of 100 is first held by the point
Monday's run writes for Friday, so it adds 1,600 units at Friday's 125, and
that point reads 0.0% for the portfolio, not +20%. The activity list shows it as "Paper capital
added".

**Trading costs and the tax estimate.**
[costs.py](../core/portfolio/costs.py) charges every virtual BUY and SELL what
an NSE equity delivery trade pays at a zero-brokerage broker. The rates are in
`config.yaml` (`portfolio.costs`), each with its source and the date it was
checked:

| Charge | Basis | Rounding |
|---|---|---|
| STT | 0.1% of the buy and of the sale | value and tax to the rupee (STT Rules, rule 4) |
| Stamp duty | 0.015% of the buy | paisa |
| NSE transaction charge | 0.00307% of each side | paisa |
| SEBI fee | 0.0001% (₹10 a crore) of each side | paisa |
| GST | 18% of brokerage + NSE charge + SEBI fee | paisa |
| DP charge | ₹15.34 per scrip sold, GST included | — |
| Brokerage | 0 for delivery (a percentage and a per-order cap are configurable) | paisa |

The charges are written on the trade's own ledger row (`costs`, with the
`rates_as_of` they were charged at) and leave cash with it. So a rate change
never alters a past trade, and the transaction ID that stops a re-run trading
twice stops it charging twice. A manual add or CSV import moves no cash: its
buy charges go into `capital_in` with its cost, and the Nifty comparison takes
them in as money. A missing rate fails the trade rather than charging nothing.
A trade from before costs were charged has none recorded. It is read with
costs estimated at the configured rates and labelled "estimated", never as
free. Those costs were never taken from cash, so the performance view lists
them apart from the charged ones.

`realized_pnl` keeps its meaning, the price difference. Each sale's net result
subtracts its own charges and the share of its position's buy charges that the
sold shares carried: a sale of a quarter of the shares carries a quarter of the
pool, so a split in between changes nothing. Unrealized P/L stays the open
holdings' price gain: `total_pnl − realized_pnl + charged costs`.

The tax estimate (`portfolio.tax`) is per financial year, April to March, for
a resident individual:

- a sale takes the oldest purchases first. Each lot's gain is its part of the
  sale's value and charges, less its own cost and its own buy charges; STT is
  not deductible;
- a lot held 12 months or less is short-term (20%); the rest are long-term
  (12.5% above ₹1,25,000, applied once a year);
- a short-term loss offsets short-term gains, then long-term gains; a
  long-term loss offsets long-term gains only;
- a 4% cess is added to the tax.

So a year that nets to a loss owes nothing, except when a long-term loss
exceeds a short-term gain: the law still taxes the short-term gain. Losses
carried to later years, surcharge and the basic-exemption shortfall are not
modelled.

First-in-first-out, for both the cost and the period of holding, is section
67(7)(c) of the Income-tax Act 2025 for shares in demat form (a secondary copy
of the Act, read 11 Dec 2026). It changes the tax when one sale mixes old and
new shares. **Example:** 200 shares bought at ₹1,500 on 2 Jun 2025 and 50 at
₹1,000 on 13 Jul 2026 are all sold at ₹1,400 on 15 Jul 2026. The old lot loses
₹20,000, long-term; the new one gains ₹20,000, short-term. The loss cannot
offset the gain, so the tax is ₹4,160. At the position's average cost of
₹1,400 every share gains nothing, and the estimate would read ₹0.

The ledger is read in the order it was written, since a manual add carries an
older buy date. A jump in the share count between two rows is read as a split
or bonus: the lots before it keep their dates and total cost. (The law gives
bonus shares their own date and no cost; the estimate does not model that.)

At each sale the purchases on record must give the average cost the ledger
wrote on it, within 0.01%. Where they do not (shares with no purchase row, a
cost changed by more than a split), or the sale recorded no cost, that sale
and the rest of the position are priced at the ledger's average, or at the
realized P&L, and counted in `sales_at_average_cost`. A sale with no purchase
on record at all counts as short-term, the higher rate, and is counted in
`sales_without_purchase_date` too.

**Example (ACMESOLAR, the owner's screen of 27 Sep):** 509 shares bought at
₹372.88 (₹1,89,795.92) and sold at ₹446.65 (₹2,27,344.85).

- The buy pays STT ₹190, stamp ₹28.47, NSE ₹5.83, SEBI ₹0.19 and GST ₹1.08:
  ₹225.57.
- The sale pays STT ₹227, NSE ₹6.98, SEBI ₹0.23, GST ₹1.30 and DP ₹15.34:
  ₹250.85.
- The realized +₹37,548.93 is +₹37,072.51 net of the ₹476.42.
- The taxable gain is ₹37,489.51 (STT not deducted). 20% is ₹7,497.90, and
  the cess ₹299.92, so the tax is ₹7,797.82.
- About ₹29,275 is left in hand.

**The portfolio screen** answers "is this good?" as well as "how much?". With
cash accounting on, the hero shows "Capital added" (`capital_in`, the money put
in, which trades never move), "In stocks" and "Cash" with their shares, the
total return, "Realized P&L" net of costs (with the gain before costs and the
costs under it), the latest financial year's "Tax estimate" (marked not taken
from cash) and the valuation date ("Valued as of 6 Feb 2026"). The value
chart draws, dashed, what the same deposits would be worth in the Nifty 50,
and each range tab shows the range's money-weighted return beside the Nifty's.
Under the hero, "If this had been in the Nifty 50" gives the gap at the last
valuation in rupees and in points of return since the first deposit. All of
it comes from `/portfolio/performance`, which uses the weekly scorecard's
functions in [results.py](../core/portfolio/results.py) (`capital_flows`,
`vs_nifty`, `nifty_line`, `portfolio_vs_nifty`): one implementation.

**Period chips, the yardstick and "did a change work?" (PORT-UI-2).** The chips
are 1W, 1M, 3M, 6M and All, on every screen size. `/portfolio/performance` adds
`period_view`, built by `core/portfolio/period_view.py` from
the same comparison and Nifty series: (1) `changes`, the dated decision changes
in `config/decision_changes.yaml` (the screen draws a mark where the curve
covers the day, and names the ids under it); (2) `yardstick`, one figure per
chip: money-weighted like the Nifty comparison. The same deposits are each put,
on their own day at that day's close, into YARD-1's four NSE size indices
(`core/audit/size_yard.py`) in the size mix of today's holdings at cost, and
the return is worked over the chip's own dates by the same formula as
`vs_nifty`; stocks only (cash not counted); a deposit that could not be valued
makes it unavailable. It reads only the closes YARD-1 already stored (never NSE
on a page load) and a day with no stored close reads "unavailable" with the
index and the day, never another day's close (B-250); (3) `before_after`, one
row per change: the portfolio against the Nifty from the first deposit to the
last valuation before the change's day (told whenever a valuation exists) and
from that day to the last valuation,
and the closed trades (the picks' only, the index sleeve left out) closing before
and on or after it. Below `MIN_TRADES` (10) closed trades with a recorded cost
on each side the row says "too early to judge" and states the numbers; above
it both sides are shown and the screen claims no cause. A failure in the
period view leaves `period_view` null and the rest of the page whole.

**"Are we beating the Nifty?" (PORT-UI-3).** The Portfolio screen opens on one
sentence, a chart and a matrix, all from `compare`, which `/portfolio/performance`
builds with `core/portfolio/compare_view.py` from the same flows and closes. For
each period (1W, 1M, 3M and since the start) it gives four lines, each the
day-by-day money-weighted return from the period's first valuation, so every line
starts at 0%: `you` (total equity, cash counted), `nifty` and `sensex` (the same
deposits put into the index at each day's close, `^BSESN` through the same
`BenchmarkSeries` class as the Nifty) and `size` (the same deposits in YARD-1's
size indices, as in `yardstick`). The formula is `vs_nifty`'s, so the last point of
a line equals the matrix cell and the figure `results.vs_nifty` gives for the same
dates (a test holds the three together). A day a line cannot be told is a gap
(`null`), never a carried value; a period longer than the book's history is
`unavailable` with the reason "younger". `gaps` holds the points ahead or behind
for each other line. A Saturday or Sunday takes the previous Friday's close
(`period_view.size_equivalent`, the 11 Jul case). The screen only draws
`compare`; it adds, carries over and invents no figure. A failure in it leaves
`compare` null and the old hero, with its own Nifty line, on the page.
The same-size line is unavailable whenever any deposit up to that day could not
be valued (the mix weighs every deposit), as in `yardstick`; the reason a line
shows is the one that stops its last point.

**Settled closes on disk (B-285, FIX-101).** The Portfolio list prices each
holding at the last settled session through one shared cache (`_marked_close`). A
close that has settled (its bar is the session, fetched after 18:00 IST on the day
or on any later day, or read from the exchange's own day file) never changes, so it
is also written to `settled_closes.json` beside the portfolio files, five sessions
kept. A provisional bar, a bar carried from an earlier session, a miss and a damaged
file are never read from or written to disk; a failed write only logs. The app
runs two worker processes, so a save takes a file lock first (`settled_closes.lock`)
and reads the file again under it. The 19:00 job stores the close of every held
stock of every account (`store_held_closes`; a stock the day file holds costs no
request), and reads NSE's action list from the oldest purchase where its usual one
begins later.

**The screen never waits (FIX-101).** `GET /portfolio` answers from what is on the
machine: the cache, the settled file, the session's day file, and failing those the
newest close kept for an earlier session, under that close's own date. What is
missing is fetched behind the page (`services/api/behind.py`: NSE's action list
first, then the closes), and the answer says `refreshing`, so the screen reads again
a few times. A stock with nothing stored shows no price until then. Shares and price
still belong together (FIX-079): a close newer than the action list on hand gives
way, for that open, to a stored one the list answers for. For example, at 16:00 on a
Tuesday the screen shows Monday's close dated Monday, and a moment later Tuesday's.
`_newest_close` and what a trade by hand books are unchanged; `GET
/portfolio/record` and `/portfolio/buys` still fetch before they answer.

**"Are the newer picks better than the Nifty?" (PORT-UI-4).** A folded row on the
Portfolio screen, asked for on its first tap from `GET /portfolio/buys` (the
signed-in user's own ledger and holdings, read only) and built by
`core/portfolio/buys_view.py`. A pick is a BUY the autopilot made; the index sleeve
and holdings added by hand are not. Each pick is followed through the ledger, oldest
shares first (splits from the quantities, changed company codes from the applied
identity moves), to its sales after charges, its share of the dividends and the
shares still held at the last settled close (`_marked_close`; a stock that has not
traded counts at its older close, which its row names, and the Nifty stops on the
same day). Beside it stands the buy and its charges in the Nifty 50: each part until the
day it was sold, the rest until the day of that close. Sold stocks stay in. A pick
with no close, no Nifty close or no recorded ending is named with its reason and
left out of both sides of every total. Months and the verdict are money-weighted.
The verdict reads only picks bought at least 30 sessions ago and says "too early to
judge" until 30 of them can be valued.

**The record on one page (PR-020).** A "Record" view opened from the Portfolio
screen, asked for only then from `GET /portfolio/record` (the signed-in user's own
account, read only) and built by `core/portfolio/record_page.py`. It works nothing
out a second way: the money against the Nifty is `results.vs_nifty` on
`results.capital_flows`, the closed trades `results.results_by_reason`, the worst
fall `loss_limit.walk`, costs and tax `core/portfolio/costs.py`, the prices that
could be had `executable.scorecard_block`, the ideas' record and the confidence
check `core/audit/ideas`, and holdings and share invested are what each week's
stored scorecard row recorded. For the same ledger and last day a figure equals the
scorecard's. The period starts on 16 Nov 2026 for the default account and at the
first deposit for any other; the whole-life figures stand beside it. The ideas'
record is shown for the default account only, the one whose dives are graded. Every
money figure against the Nifty and every worst fall shows `n`, its number of daily
valuations; closed trades show their count. Below 30 (valuations, or trades with a
result) a row reads "too few to judge". Costs are the whole ledger's, labelled so, with
the number of sales; closed trades and their split by exit reason are shown both since
the period's start and for the whole life. A fall is printed as the scorecard prints it
(rounded down), and says how many days' moves it left out. A position keeps its
holding's own "first bought" date; where the ledger has no buy of that day (a renamed
stock) no reason is taken from another trade. A figure that cannot be worked out says why.
The browser prints the view as it is (no PDF library).

- **Example.** A book worth ₹9,000 on 13 Nov and ₹10,890 on 11 Dec, with no money
  moved, and a Nifty up 10% over the same days: the line "Since 16 Nov 2026" reads
  +21.0% against +10.0%, a gap of +11.0 points, n 4, "too few to judge".

- **Example (two deposits).** ₹10,00,000 arrives on 5 Jan with the Nifty at 100
  and buys 10,000 units. ₹2,00,000 arrives on 19 Jan at 125 and buys 1,600. On 6
  Feb the Nifty is 110, so the line reads 11,600 × 110 = ₹12,76,000. The
  portfolio, at ₹12,40,000, is ₹36,000 behind: +3.3% against +6.3% since 5 Jan,
  3.0 points.
- **Missing data.** The Nifty line is drawn only through points with a value. A
  day with no Nifty close leaves a gap; a deposit that cannot buy units ends the
  line there. An unavailable benchmark reads "unavailable", with no line and no
  gap.
- **One download.** The route preloads the Nifty for every value point's date
  in one request (`BenchmarkSeries.preload` in
  [benchmark.py](../core/audit/benchmark.py)). Each day gets the close the
  per-date lookup would choose: the session's own, else the last one before it
  within the walkback, never a later one. A range stays cached for an hour.
- **Closed trades.** A card shows the closed-trade record from the whole
  ledger (`closed_trades` and `trade_stats`, as in the scorecard): trades, win
  rate, average win, average loss and expectancy per trade, before costs. A
  partly sold position is not a closed trade.
- **New buys at the last review.** The latest digest's idle-cash record
  (`deployment`, section 6) in a card under the holdings: what the review
  bought, the share in stocks before and after against the regime's target,
  the holdings before and after, the reasons it stopped, and each idea it
  looked at, most confident first, with its outcome and its sentence ("above
  its entry band: 12.4% above entry band (₹410–₹432); needs a fresh deep
  dive"). For a review that bought nothing it reads "Bought nothing. In stocks
  46.1% → 46.1% of total equity, against a target of 80.0% (market mood:
  Steady). Holdings 9 → 9." and then "9 holdings, below the 20 aimed for: no
  qualifying idea; 4 ideas above entry band". A failed deployment reads
  "Nothing bought: deployment failed: …". A BUY verdict elsewhere on the page
  is the analysis's view of a stock; this card is what the portfolio did with
  it. Without deployment on there is no card.
- **Trade history.** Every trade from `GET /portfolio/transactions` (the
  newest 500), newest first, after that card: bought or sold, the quantity,
  the price and the session whose close it was booked at, and "made" with the
  time it was recorded (the 16:30 review books at the session before its
  own). A sale adds the average cost of the shares sold and its result before
  costs: "Profit +₹1,000 (+3.9%)" or "Loss -₹500 (-1.9%)". Each trade shows,
  in three lines with "more", its plain "why" (section 6, "Plain
  explanations"); "more" shows all four parts, and "details" the reason the
  ledger kept when it was made (`reason`: the idea's thesis for a new
  position, the advice narrative for a sale) and the rule note. A trade with no
  plain words shows that stored reason instead, and "more" opens the rule note.
  A trade with no reason kept says "No reason was recorded with this trade",
  and a hand trade "Your own trade". A reason the store cut short (an idea's
  thesis is kept to 800 characters) ends with "…" rather than mid-word. The
  last review's card likewise shows its plain words, with the record's
  percentages, reasons and ideas under "details".
  Tapping a stock lists only its trades, with what the sales listed there
  made before costs. The closed-trade record follows, then the verdict
  changes (section 10).
- **Every price has its date.** A holding's opened detail dates the current price by
  its bar (`last_close_date` from `GET /portfolio`) and the average cost by the
  first purchase. Each trade's price shows its trade date, and the agents'
  card names the review whose closes its reasons quote.
- **Every trade shows its costs**, in whole rupees: "costs ₹251", or "costs
  ₹15 (estimated)" for a trade from before costs were charged.
- **Without cash accounting** no deposit or sale is recorded, so the screen
  shows "Bought for" (the holdings' cost) and has no comparison or trade card.

**Example without fees/corporate actions:** start with 2,000 and buy ten units
at 100. Cash is 1,000. At 110 the holding is 1,100, equity 2,100 and unrealized
P/L 100. Sell four at 110: cash becomes 1,440, remaining holding value 660,
realized P/L 40 and remaining unrealized P/L 60. Equity stays 2,100.

`/portfolio/performance` reads every transaction and every value point; the
chart receives the last 400 points. "Total return" counts a holding added with
an earlier buy date from its cost, so it includes that stock's gain before it
arrived; the Nifty comparison does not (below).
With no history, a failed price lookup may fall back to adjusted purchase cost.
With cash accounting on, the digest's and brief's total is total equity and its
return on the money put in (a stock with no close at cost, as in the value
point). Without it the total is the priced holdings and their gain on cost, and
the words say "open holdings".
These scope differences need interpretation; a displayed total is not proof
all prices are fresh or all history is included. Costs are charged and tax is
estimated, but the bid-ask spread, slippage and market impact are not
modelled, so these virtual results still do not establish executable net
returns. Trades are booked at the reviewed session's close, which nobody
could trade at once the run has decided; the weekly scorecard shows the book
again at the next session's open and at the open after the run (below),
and books nothing differently.

### Report families

| Report | Present meaning | Limitation / planned work |
|---|---|---|
| RL Monitor / analytics | Envelope, feedback, miss and weight records, with the learning mode and live decision weights. | Inherits label/timing/history problems; SA-012–SA-017, SA-024. |
| Weekly results scorecard | One row per ISO week from the user's own ledgers: closed round trips, the auditor's grade of every advisor sale at 10 and 30 sessions, exit reasons, a money-weighted Nifty comparison, breadth, holding period and five predeclared red flags (below). | Closed-trade results are before costs; the portfolio screen's realized P/L is net of them. Forecast-suggestion cohorts are SA-019's. |
| Monthly scorecard | Agent/control/simple-baseline lanes and previous-month comparisons. | Completeness, timing and denominators need repair. SA-018. |
| Learning evidence | Retrospective adapted/base/uniform replay and lesson associations. | Not a prospective controlled experiment of the whole system. SA-020–SA-023. |
| Nightly advice auditor | Issued advice, alert, shelf, switch and IPO lanes; default 10/30/60 trading-session horizons, and 1/5/21/63/126/252 from listing on the IPO lane. The idea lanes (dive, screen, bare) at 10/30/60/90/180 sessions, in a block of their own (below). | Separate from weekly heuristics and actual account P/L. IPO and idea rows are excluded from the advice figures. |
| IPO history report | Subscription groups and issue-price returns at available horizons. | Descriptive associations with sample/feature gaps, not a validated prediction model. |

[Audit rules](../core/audit/rules.py) judge HOLD/ADD correct when excess return
over the benchmark is nonnegative, and TRIM/EXIT/SWITCH correct when negative.
The switch-pair lane separately asks whether destination beat origin over the
same dates; a tie does not establish benefit. An EXIT can score correctly while
the actual virtual trade realizes a loss: these measure different things.

**Both closes in one price basis (FIX-076).** A bonus or a split cuts the raw
close by its ratio and leaves the holder's value alone. So the advice, alert,
shelf and switch lanes multiply the horizon's close by the ratio of every one
that went ex between the call and the horizon
([price_basis.py](../core/audit/price_basis.py)), with the exit grading's
fail-closed rules (section 6, "Two exit rules"). The row's `exit_close` is the
converted close and its `basis` names each ratio (and its stock, where the row
prices two). Example: HOLD at ₹1,000, a 1:1 bonus, ₹530 at 30 sessions:
530 × 2 = ₹1,060, +6% and right, not −47%.

- **What changed** comes from NSE's list for the whole market, as the 19:00 job
  stored it (section 8). When that list does not reach the night's last session,
  the audit asks NSE once, into a file of its own; when that fails too, the
  night's grades wait.
- **A stock the list does not name** had no change if NSE's listing (section 8)
  has it as a company on the main board: the list holds every change of those,
  and a company that pays no dividend can be missing for years (17 of the 112
  stocks graded by 26 Dec 2026, among them PAYTM and SUZLON). A fund, a
  small-company (SME) stock, a trust or a stock in no listing gets no grade: NSE
  keeps funds and small companies in lists of their own. With no listing to
  read, such a stock waits. **Example:** a fund at ₹1,000, a 10:1 split, ₹102:
  no grade, where the raw closes read −89.8%.
- **No grade, and no price read** (`no_basis` in the lane's counts, outside the
  job's shortfall): a demerger, a rights issue or another change no ratio
  converts; a bonus or split row that cannot be read; a new price basis only the
  instrument registry records; a change ex on the call's day or on the next
  session, because a close stored with a call names neither its session nor its
  source. An alert, and the destination of a SWITCH, store no close: theirs is
  read at grading and dated, so such a day is graded. Also a stock the list
  never holds (above).
- **Waits for a later night** (`skipped_unpriceable`): the list is unread; the
  close is Yahoo's alone and a change went ex after it (Yahoo has already
  adjusted it, NSE's raw close has not); the only close is from before the call.
- A SWITCH whose destination has no basis keeps its own grade, with
  `switch_excess_pct` empty. A switch pair needs both stocks.
- `WRONG_GRADES` ([store.py](../core/audit/store.py)) names three shelf grades
  written across a bonus or split before the lanes converted. The file keeps
  them; `load_all`, which every report reads, leaves them out.

The IPO lane is not converted: it reads raw closes, like the IPO history it is
compared with (BACKLOG B-363).

The IPO lane ([grade_ipo_lane](../core/audit/outcomes.py)) grades the P3 IPO
verdicts under `is_ipo_correct`, a separate rule from the advice vocabulary.
Its entry price is the **issue price**, not a market close, and its horizons
count trading days from listing with horizon 1 being the listing day itself.
Only one row per issue can carry a True/False: the listing-day horizon, and
only when the verdict was taken after the book closed and its lean asserted a
direction. Every other horizon is recorded with `correct` unset, so it enters
no hit-rate. These rows are written to the same store and excluded from the
rendered audit report: the P3 model remains dark until its visibility gate is
met, and a displayed hit-rate would be that surface.

On a listing day a download holds one bar, and the close fetcher reads it
like any other. So the listing-day row, the one per issue that can carry a
mark, gets its close. A row that gets no close is not written, so the next
nightly run retries it. **Known limit (planned for SA-012):** the audit gets
each close with its bar's date and uses the date only for the price basis
above. When a provider lags, a close carried forward from an earlier bar since
the call is stored as the session's. No bar precedes a listing, so the
listing-day row is not exposed.

**Example:** stock +5%, benchmark +8% means excess **−3 percentage points**.
HOLD is incorrect under that relative-return rule despite a positive stock
return. Every marksheet should identify its rule, horizon, matured sample
count, missing data and excluded cases.

### Every deep dive graded

The idea lanes (`core/audit/idea_lanes.py`, report
`core/audit/ideas.py`) ask whether the deep dive finds stocks that
beat the Nifty, whether a higher conviction does better, and whether the dive
adds anything over the cheap screen or over a plain model. They grade research,
not advice: `correct` is unset, and their rows stay out of every advice figure
of the audit report (hit rates, mean excess, the headline verdict, conviction
calibration). The `shelf` lane above still runs and its rows are unchanged.

| Lane | One reference per | Conviction and verdict | Source |
|---|---|---|---|
| `dive` | dive: `dive:<dive day>\|<symbol>` | as the dive issued them, whatever re-dives followed | `dives.jsonl` (section 8) |
| `screen` | screen candidate: `screen:<run day>\|<symbol>` | none; the composite rank, and whether that week's run dived it | `screens/<date>_screen.json` |
| `bare` | bare-model answer: `bare:<dive day>\|<symbol>` | the plain model's BUY or SKIP and its conviction | `bare_judgements.jsonl` (section 8) |

- **Entry:** the open of the first session after the call's day, the first
  price anyone could act at (a Saturday dive enters at Monday's open, a
  Monday catch-up dive at Tuesday's). The close the dive read is kept beside
  it. A call with no bar on that session is skipped and counted
  (`no_entry_price`).
- **Horizons:** `audit.idea_horizons_td`, 10, 30, 60, 90 and 180 sessions
  counted from the call's day; the other lanes keep `audit.horizons_td`.
- **Prices:** NSE's raw opens and closes from the EOD panel discovery keeps
  (550 sessions). The horizon close is put into the entry open's price basis
  across every bonus or split ex after the entry session, with the exit
  grading's fail-closed rules (section 6, "Two exit rules"). Example: entered
  at ₹500, a 1:1 bonus ex 20 sessions later, ₹260 at 30 sessions: ₹520 in the
  entry's shares, +4%. A demerger or a list that could not be read leaves
  the horizon ungraded (`no_exit_price`, or `pending` while a later read
  could settle it).
- **A list that says nothing about the stretch** (empty, as for a recent
  listing or a company NSE lists no action for; or starting after the entry
  with fewer than 20 rows, since the per-stock list seems to hold only its
  newest 20): here, and not in the exit grading, the stock's own closes may
  settle it. With a close on every session from the entry to the horizon (or
  to the session before the list's first ex-date), none more than 21% from the
  one before (NSE's widest daily band, 20%, and a tick's rounding), the
  stretch is read as holding no bonus or split and the rules above apply
  from the entry. Every split and every bonus of 1:2 or more moves the price
  past that. The row says so: trigger `basis:closes`, and its `basis` names
  the stretch. A larger move, a session with no close, or a late list of 20
  rows leaves the horizon ungraded; a session's file not yet on disk keeps it
  `pending`. What it cannot see: a bonus of 1:3 or smaller moves less than
  the band, and the grade then rests on NSE's empty list being complete.
  Example: entered at ₹100, NSE lists nothing, closes from ₹100 down to ₹96,
  then ₹90 at 10 sessions: −10%, graded; a session at ₹48 after ₹96 (a 1:1
  bonus NSE did not list) leaves every horizon from it on ungraded.
- **The Nifty** runs from the close of the session before the entry open to the
  horizon close (the series holds closes only), so it includes one overnight
  move the stock's return does not.
- **Once:** idempotent per reference and horizon, like every lane. Only the
  default user's store gets these rows (research is global). A night reads
  NSE's corporate-action list for at most `audit.idea_max_symbol_reads` (200)
  new stocks; the rest wait a night.

The report, at each horizon, gives n, the mean and median excess in points and
the share beating the Nifty for **BUY dives** (BUY or STRONG BUY at a
conviction of at least the shelf's floor, 0.55), **rejected dives** (every
other dive with a recorded verdict; an abstained one is only counted),
**screen only** (candidates their week's run did not dive, including those it
skipped because they were dived in the month before) and **the bare
model's BUYs**, and BUY dives split by graph (native, generic). Under 30 a
figure reads "too few to judge", and is still shown with its n. It also says
how many recorded dives, screen candidates and bare-model answers reached each
horizon and have no grade (no price yet, or none to be had).

**Example:** ABC dived on Saturday 3 Oct at 0.62 BUY, re-dived on 7 Nov at
0.80. The 3 Oct dive is graded at 0.62 from Monday 5 Oct's open; the 7 Nov one
at 0.80 from Monday 9 Nov's. The shelf lane grades ABC once, at 0.80 (the
shelf's current value) from the close the first dive read.

**Does conviction predict?** A conviction check over the `dive` rows at 30
sessions, at the conviction each dive was issued with (`core/audit/ideas.py`).
Four groups, a boundary going to the higher one: dives **rejected under 0.55**
(any recorded verdict), and **BUY dives at 0.55 to under 0.65, 0.65 to under
0.75, and 0.75 and above**. A dive at 0.55 or more that was not rated a BUY is
in no group (sizing by conviction applies to buys), nor is one with no recorded
verdict or with insufficient data; each is counted. "BUY" is the verdict the
grade holds, the composite's band, as in the table above. The shelf and every
buy door also ask for the model's own BUY ("A buy needs the model's BUY too"),
which the grade does not carry, so a BUY group can hold a dive the shelf
refused. Each group says how many stocks its dives are of: a stock dived again
each month counts once a dive, so 30 dives can be far fewer than 30 stocks. The
group edges are fixed in code; the shelf's floor setting does not move them.
The audit report carries the table over every graded dive, and so does the
monthly scorecard line (below). Its older "Conviction calibration" line reads
the shelf lane, whose conviction is the shelf's value when a grade is taken.

The rule, predeclared in code on 27 Nov 2026: conviction predicts when the
mean excess of BUY dives at 0.75 and above is at least 2 points over that of
BUY dives at 0.55 to under 0.65, with 30 or more dives in each, at two monthly
looks in a row. The gap is taken from the two means as the line shows them, to
two places.

- A **look** is a monthly check at which each of the two groups holds 30 or
  more graded dives that no other look has read. It judges those alone and
  uses up every unread dive graded by then, so no dive counts in two looks.
- A month without that many is no look: it neither counts nor breaks the run.
  A look that does not pass starts the run again. A pass, once stored, stays,
  and a later look that fails is said beside it.
- After 300 graded dives, while the rule has not passed, a gap over all of them
  short of 2 points is said plainly (and, when it is below zero, that higher
  conviction did worse), with the three choices: an independent challenge to
  every BUY, two runs that must agree, or a better model. While the latest look
  passed, the gap is shown with no conclusion. With under 30 in either group it
  reads "too few to judge".
- The check sizes and changes nothing. A pass makes size by conviction ready
  for the owner to decide.

**Example:** at January's first Sunday, 34 BUY dives at 0.75 and above mean
+4.1 points and 41 at 0.55 to 0.65 mean +0.3: a gap of 3.8, a pass, the first
of two. February's look reads only the dives graded since: if 30 and 30 new
ones show +3.5 and +1.0, the gap is 2.5 and the rule has passed. Had February
held 29 new dives in either group, there would be no look that month.

**Does the second search help?** Since the deep dive's second search was
switched on (section 4), half the dives read Exa's excerpts and half, the
control, do not, in the same weeks on the same model. The audit report shows
three sides (`core/audit/ideas.py`, `second_search_table`): the dives **before**
the switch, those that **read**, and the **control**. Each side has its BUY and
its rejected dives with n and mean excess, the **gap** between the two means,
and the analysis models its dives ran on. The groups are the ones above at a
fixed 0.55, so a moved shelf floor moves no result. A dive that was to read and
could not is on no side and is counted.

The rule, predeclared in code on 23 Dec 2026, before any dive had read an
excerpt: at 30 sessions, once BUY and rejected dives hold 30 or more grades on
both the read and the control side, the excerpts **help** when the read gap is
at least 2 points above the control gap. Then every dive reads them. Otherwise
the answer is **no benefit** and the switch goes off. It is read once, on the
first day all four groups hold 30, over the grades written by then; later
grades move the table, never the answer. Before that it reads "too few to
judge". The dives before the switch are shown and never judged, because the
analysis model may change between them and the rest. Thirty a group can show
only a large difference.

**Example:** on the day the slowest of the four groups reaches 30, the dives
that read show BUY +3.1 and rejected −0.6, a gap of 3.7; the control shows
BUY +1.9 and rejected +0.4, a gap of 1.5. The read gap is 2.2 points above the
control's: the excerpts help. At +2.8 and −0.6 it would be 3.4, 1.9 above: no
benefit.

**Do challenged ideas do worse?** The weekly run argues against each dive the
shelf would take (section 8, "The challenge"). A dive's return is the same at
either conviction, so nothing new is graded: the audit report joins the record
to the `dive` rows (`core/audit/ideas.py`, `challenge_table`) and shows two
sides, **challenged** and **stood**, each with n, stocks, mean excess and mean
conviction. A challenge without an answer is on neither side and is counted.

The rule, predeclared in code on 28 Dec 2026, before any challenge was asked: at
30 sessions, over the grades written by the day it is read, and read at most
twice. On the day both sides hold 30, the challenged **did worse** when their
mean is 2 points or more under the others'; if not, recording goes on. On the
day the challenged hold 100, the answer is **did worse** or **no difference**,
and no difference switches the step off. Later grades move the table, never the
answer. "Did worse" changes nothing by itself: letting the lowered conviction
act is a separate, reviewed change.

**Example:** on the day the slower side reaches 30, the challenged mean +0.4 and
those that stood +2.9: 2.5 points under, so they did worse. At +1.4 against +2.9
it would be 1.5 under, and recording goes on.

**What the record holds, and from when.** `dives.jsonl` records each dive at
the dive from the first discovery run after it was deployed. That first run
also seeds it from the dive memo (each stock's latest dive of the last month,
verdict included), the shelf events (`added` and `redived`, conviction as
written then, verdict only where the memo has the same day) and the shelf's
graph. A seeded dive without its verdict is in no group and is counted. A
screen counts its candidates as "screen only" only where a run row names the
dives of that week; older screens are graded as "dived unknown". The bare
lane cannot be backfilled: it starts with its first Saturday.

### Against companies their size

About three in four stocks the screen can pick are small or micro companies,
so against the NIFTY 50 alone an idea's skill and the size cycle are mixed. The
NIFTY 50 stays the bar; each idea and holding is also graded against the index
of companies its size (`core/audit/size_yard.py`), the yardstick for skill.
Nothing buys, sells or sizes on it; the active-share rule reads it (section 6).

- **Which rows:** the dive, screen and bare lanes, the shelf lane and the
  advice lane (each day's advice on a held stock), companies only by NSE's
  listing (a fund, a trust or a symbol the listing does not know is never
  sized, and is counted). The alert, switch and IPO lanes keep the NIFTY 50
  alone.
- **The bucket:** NSE's index lists as last read (once a week): in the NIFTY
  100 a stock is large, else in the NIFTY MIDCAP 150 mid, else in the NIFTY
  SMALLCAP 250 small; any other company is micro. Each bucket is graded
  against its own index: the NIFTY 100, MIDCAP 150, SMALLCAP 250 and MICROCAP
  250. The lists are today's, not those of the call's day; each row keeps the
  day they were read and its bucket. A list that comes back short (under 90%
  of the index) is never stored: the lists read before stand.
- **The figure:** the row's own return as graded less its index's move over
  the same two sessions as its NIFTY 50 leg (the idea lanes from the close of
  the session before the entry open, the shelf and advice lanes from the close
  of the call's day, each to the horizon close), from NSE's own index closes,
  each session's exactly: a close not yet published leaves the row waiting,
  never another day's close.
- **Once, beside the grade:** `size_grades.jsonl` beside the user's
  `advice_outcomes.jsonl`, one line per reference and horizon, written once by
  the nightly grading after the lanes; the outcome lines are never rewritten.
  Every reader of the grades sees the figure joined onto its row
  (`size_index`, `size_pct`, `size_excess_pct`); a size file that cannot be
  read joins nothing. A failure here never touches the NIFTY 50 grades. The
  first night sizes every row already graded. `audit.size_yard_enabled` (on)
  stops it; NSE's lists and closes are cached in `audit.size_yard_dir`.

The audit report and the weekly scorecard (line "Against their size") give,
for each group (BUY dives, rejected dives, screen only, the bare model's BUYs,
shelf ideas, holdings), the same rows against both yardsticks: the mean
against the NIFTY 50, the mean and median against their size and the share
ahead of it, with how many of the graded rows have a size figure ("too few to
judge" under 30).

**Example:** a BUY dive on Saturday enters at Monday's open, ₹100, and closes
at ₹110 at 30 sessions: +10%. From Friday's close the NIFTY 50 rose 5% and the
SMALLCAP 250 (the stock is small) 12%: +5 points against the bar, −2 against
its size. The idea beat the market only because small companies rose.

### The reasons after the result

A grade says whether a call gained, not whether it gained for the reason
written at the buy. After the grading, the nightly job judges the written
reasons (`core/audit/reasons.py`). It is a record and a report: no buy, sell,
size or grade reads it. `audit.reasons_enabled` (on) stops it.

- **What:** each stock sale of the ledger, by hand or by the autopilot (the
  parked index fund left out), and each BUY dive at 30 sessions. A sale's
  reasons are the pillars of the holding's investment case or, with no case,
  the drivers of the analysis the buy rested on (never another analysis in its
  place; one moved to the archive is still read); a dive's are that analysis's
  drivers. At most five.
- **Code first:** the result is split into the NIFTY 50's move over the same
  sessions, the company's size index less that, and the rest, the stock. A
  sale whose closes or size lists could not be read waits; it is not judged
  without them.
- **The judge:** one reasoning-tier call with the reasons and the company's
  facts published after the buy day's close, up to the sale or the 30th
  session: material events (medium or high) and reported results, at most 20
  (the results first, then the high events, then the newest). A case
  written after the buy (marked `case_after_buy`) is judged only on facts
  published after it was written, and a results quarter read from Yahoo, dated
  by when it was first read, only if it ended later than that. The judge gets
  no price and no result: the part of a news line (between semicolons) that
  reports the share price is left out, a filed insider deal keeps its shares
  but not its rupee value, and a rupee amount not in crore, lakh, million or
  billion is hidden. This is a pattern, so not every
  wording is caught. Each reason reads "held", "failed" or "cannot tell"; code
  turns "held" or "failed" without a given, dated fact into "cannot tell".
  With no reason or no fact, no model is asked.
- **Four boxes:** reason right and gained; right and lost; wrong and gained
  (luck); wrong and lost. A row with as many reasons held as failed, or none
  judged, has no box.
- **Once:** `reason_judgements.jsonl` beside `advice_outcomes.jsonl`, one row
  per sale or dive, never rewritten, with the facts the judge read. A subject
  is judged 5 days after its sale or 30th session, when the facts of its last
  day are in. A failed call, an answer that cannot be read or an unread store
  writes nothing and is tried again. A night stops after
  `audit.reasons_max_per_night` (20) are judged or as many have failed, after
  three calls in a row fail, or after 10 minutes; sales first, oldest first,
  and one that has failed before goes after those that have not
  (`reason_judge_tries.jsonl`).
- **Trust before mail:** `audit.reasons_mail` is off until a second, blind
  reading of 20 rows gives every reason the same status on 16 of them
  (`scripts/reasons_check.py`; after a change to the judge, `--after` reads
  only rows judged since). On, the monthly audit mail counts held and
  failed by kind of reason (results, order book, valuation, policy, chart),
  each holding's reason once and none written after the buy, says "too few to
  judge" under 30, and proposes at most three tests, never a changed rule.

**Example:** a holding bought because "the order book will grow" is sold 12.5%
down. The NIFTY 50 rose 5% over those sessions and the stock's size index 10%,
so 22.5 points are the stock's own. A fact of 15 September says the large order
was cancelled: the reason failed, and the sale goes in "wrong and lost". Had it
been sold up, it would be "wrong and gained": luck.

### Weekly results scorecard

[results.py](../core/portfolio/results.py) answers, once a week and in plain
words, whether the portfolio is making money, whether its sales were good and
whether anything crossed a red line. The Sunday weekly review builds the row
for each user from that user's ledgers only, stores it once in
`weekly_scorecard.jsonl` and opens with it. `GET /portfolio/scorecard` returns
the caller's own rows. A run on a weekday covers the week before, so a
mid-week run never stores half a week. A stored week is never rewritten, and a
week whose sessions are not over is never stored.

A day's review runs on the next trading day, so the week's last session
reaches the ledger after the Sunday row is stored. The next week's row counts
it: the trades dated in the week before and recorded after that row's
`computed_at` (in "This week" and the holding period, its red flag included),
and the week's "You vs the Nifty" starts from that row's `valuation_date` when
that date is in the week before. The lines say both: "This week includes 1 sold
on 6 Mar, booked after last week's report", and "since 5 Mar" in place of "this
week". Example: a stop sells at Friday's close, booked on Monday at 16:30: it
is not in Friday's week's row, and is in the next one's. A trade the row had
already seen, a hand sale on that Friday, is not counted again. With no row for
the week before, nothing is carried over.

| Line | Definition |
|---|---|
| Closed trades | Round trips from `transactions.jsonl`. A position counts once, when its last share is sold, with every sale of it (TRIMs included): realized P/L over the cost of the shares sold. Count, win rate, average win, average loss and expectancy (the mean result per trade), this week and since the start, before costs. A sale with no recorded cost is counted as unknown, never guessed. |
| Sold too early | Every advisor sale (EXIT, SWITCH or TRIM), held or not, joined to the auditor's grade by its advice ref: the share of sold stocks that beat the Nifty 10 and 30 sessions later. A sale whose horizon has not ended is pending; one whose horizon ended with no grade is counted as missing. |
| Why we sold | Sales per trigger, in the advisor's plain words, over the last 4 weeks. Your own sales appear as "sold by you". |
| You vs the Nifty | Money-weighted. Each rise in `capital_in` between value points is a deposit (the owner's paper `DEPOSIT`, section 7, or a holding that arrived without cash), dated at the first point that shows it, and the same deposit buys Nifty units at that day's close. Both sides use the same flows, so idle cash counts against the portfolio. A holding that arrived without cash is valued on the day it arrives (below). This week, the last 4 weeks and since the start. |
| Breadth | Holdings (for the latest week) and the invested share at the week's last valuation. |
| Holding period | Median exchange sessions held by the positions closed this week. |
| Idea quality | From the auditor's shelf lane: how many shelf ideas beat the Nifty 10 and 30 sessions after they were shelved, whether bought or not, with the median gap in points. Only grades matured by the week's end count. It measures the idea supply, not the portfolio, and it is a line, not a flag. |
| Against their size | From the same grades ("Against companies their size", above): at 30 sessions, BUY dives, rejected dives, screen-only candidates, the bare model's BUYs, shelf ideas and holdings (each day's advice), each over its rows with a size figure: the mean against the Nifty, the mean and median against the index of companies their size and the share ahead of it, and how many of its graded rows have that figure ("too few to judge" under 30). Only grades matured by the week's end count. A line, not a flag. |
| Every deep dive | From the auditor's idea lanes (above): at 30 sessions from the next session's open, BUY dives, rejected dives, screen-only candidates and the bare model's BUYs against the Nifty, each with its mean and median gap in points, the share that beat it and its n ("too few to judge" under 30), and BUY dives by graph. Only grades matured by the week's end count. Paper research: it is a line, not a flag. |
| Conviction check | Only on the scorecard of a month's first Sunday (a week whose Sunday is the 1st to the 7th), and only the default user's, whose store holds the dive grades: the four conviction groups over every dive graded at 30 sessions by the week's end, each with its n ("too few to judge" under 30), the rule, this month's look or why there is none, whether the rule has passed and, after 300 graded dives, a flat or negative gap ("Every deep dive graded", above). The row stores this month's look with the dives it read, so a later month never reads them again; a week not yet over is not stored and spends none. Paper research: it is a line, not a flag, and it changes no size or trade. |
| Shadow shelves | Only on the scorecard of a month's first Sunday, and only the default user's, whose store holds the idea grades: the screens the discovery runs recorded by the week's end, how many are read at 30 sessions (10 sessions after their 30th) and how many still mature; for the dive-as-a-veto and the size-balanced shelves (section 8), the lead a screen over the live shelf and over the Nifty (mean, median, screens ahead) and against companies their size, and whether the predeclared rule is met; picks with no grade are counted and left out. Paper research: a line, not a flag; nothing is bought from the shelves and meeting the rule changes nothing. |
| What the refusals cost | Only on the scorecard of a month's first Sunday (PR-019, `core/portfolio/refusal_cost.py`), for any portfolio whose digests carry an idle-cash record: for each rule that kept a deep-dived idea out of the book (entry band, invalidation, data gate, no close, close from before the dive, NSE surveillance, a cap or the cash floor, the daily limit or target, sold since, not a BUY, another company's analysis, sector not named, deep dive too old), the ideas it refused, each deep dive counted once under the rule that refused it on its first day, and what they did against the Nifty at 10 and 30 sessions **from the day of the refusal** (entry at the next session's open, the idea lanes' own grading code, worked out each month and stored nowhere), beside the ideas bought, graded from the day they were bought. Each figure carries its n ("too few to judge" under 30). A rule whose refused ideas beat the bought ones by 2 points or more at 30 sessions, 30 or more of each, is marked "costing money" with its example and goes to the owner as a decision; nothing changes by itself. A held stock (in the book when the run began, so one sold in that run is not a refusal), a watchlist idea and an idea with no deep dive are not counted; a BUY by a switch or a deployment, read from the digest's trades on days that carry an idle-cash record, counts as bought; digests dated after the week are ignored. The digest's `deployment.not_offered` (from PR-019) names the shelf ideas the candidate list left off and which rule did it; earlier digests lack the candidate list's own refusals under those rules (the line says from which day the record is complete). A report: it changes no decision. |
| By exit reason | The same round trips over the last 13 weeks and since the start, each under exactly one reason: the one its closing sale was made for. A SWITCH is "SWITCH sale" and a TRIM that sold the last share "TRIM", whatever their triggers. An EXIT is its first trigger in the order the advisor checks them: another company's analysis, stop, case broken, price-path exit, shock, crisis, trailing stop (a trade sold on two is counted once, under the first, and the line says how many were); an EXIT on a code with no name here shows that code; one with no code is "other (no reason recorded)", never dropped. Your own sales are "sold by you". For each reason and in total: count, wins and average win, losses and average loss, and the mean result a trade, before costs. |
| Bought back | From the ledger alone: each stock bought again after a sale emptied its position (by any rule or by you), over the last 4 weeks and since the start, with the charges recorded on that sale and that buy; a round trip whose rows carry no charges (written before charges were recorded) is counted and said. A top-up of a position still held is not one. |
| Exit rule test | From `exit_shadow.jsonl` (section 6): which rule was acting at the latest recorded review, and the gate worded for that rule; on how many decisions the price-path rule and the evidence rule disagreed (one per holding, on its first disagreeing day), in how many holding-days reviewed, and how many later days of the same disagreements were not counted; how often the evidence rule was right at 10 and 30 sessions and its mean result a decision against where the money went (how many against cash, how many against the Nifty), with the mean against the Nifty alone beside it; what is still pending, has no price, or has no result because a corporate action could not be ruled out or allowed for (naming those stocks); this week's look at the switch gate ("not worse" on a pass, plus "better" when it applies, or "cannot judge" when more decisions are set aside than the cap allows); and each decision set aside from the gate, with its decision day and why its result can never be known. The row stores the look, so the next week can tell whether the gate passed twice in a row. Shown once a row exists. |
| What waiting cost | Shown with the exit rule test. For each decision (one per holding, a stock bought again being another) in which the evidence rule kept the stock and the price-path rule sold it: the lowest close in the sessions after the review day up to and including the 10th and the 30th, against the close the decision was made at, as a fall (0 when it never closed below it). The median and the worst, naming the stock, at each horizon. A horizon not yet ended is pending; no close after a horizon's day is read. The closes come from one daily series per stock (Yahoo's, adjusted for bonuses, splits and dividends), so the decision's close and the later ones are in one price basis and a dividend counts as received. A decision has no result at a horizon, said with its stock, when that series lacks the decision's close or any session's close in the window (a missing close could hide the lowest), or when NSE's list of its corporate actions could not be read, is empty, holds no dated row, starts after the decision, or lists a bonus, a split or another change of price basis inside the window, or the instrument registry records a demerger or relisting there. |
| At prices that could be had | Every autopilot BUY and SELL again at two real prices, from `executable_prices.jsonl` (below): the open of the first session after the booked close's, and the open of the first session the run that booked it could still act at. The same trades, quantities and cost rates; each BUY pays and each SELL receives the real price, and the trades' cash difference moves the since-start valuation of "You vs the Nifty" (the Nifty side is unchanged). The line gives the paper book since the start at each price beside its figure at the booked closes, how much more buys cost and how much less sells brought on average at the next open, and the number of trades, with how many have no price or are still waiting at each price; each of those keeps its booked close. A price from a session after the week's end is still waiting in that week's row. |
| Decision pace | Shown with the exit rule test. Decisions a week over the last 4 weeks, how many in all and since when, and the earliest week the switch gate could first pass at that pace and pass two weeks running, labelled arithmetic, not a forecast. Later decisions are taken to come evenly at the pace (the m-th, 7m ÷ pace days on, rounded up to a whole day). The gate needs 15 decisions past 30 sessions whose review days span 8 weeks, and decisions reach 30 sessions in the order they were made: the week is the one holding the 30th session after the first decision, from the 15th on, made 56 days or more after the first. Example: 6 decisions since 2 Oct, 4 of them in the last 4 weeks (1 a week), read on 29 Nov 2026: the 15th comes 9 weeks on, on 31 Jan 2027; its 30th session is 12 Mar, so the week of 8 Mar, and two passing weeks running the week of 15 Mar. With no decision in the last 4 weeks no date is given; once the decisions it needs have reached 30 sessions the line says the gate can judge. A pass is never assumed. |

**Holdings that arrive without cash.** "Add holding" and a CSV import, on an
account with cash accounting, raise `capital_in` by the holding's cost (the
quantity × the buy date's close or a typed price) and its buy charges, and
write a "manual" BUY row whose cash does not move. `capital_flows` finds those
rows and values each one at the stock's NSE close on the date of the first
value point that holds it, on both sides, so a stock's gain before it arrived
is not the portfolio's. The buy charges stay money in: the Nifty gets them
too, and the portfolio has to earn them back.

- **Example.** ₹10 L sits in cash while the Nifty goes 100 → 110 over four
  weeks. In the middle, with the Nifty at 105, 1,000 shares bought a year
  earlier at ₹50 and now worth ₹150 are added. Valued at ₹1,50,000, the four
  weeks read 0.0% against +9.3%, and "Behind the Nifty" fires. At their
  ₹50,000 cost they read +9.5% against +9.8%, and the flag stayed clear.
- **Which valuation holds it.** Each value point records `recorded_at`, and
  the pipeline writes it under the user's lock, as every add is written. A
  point recorded after the add's ledger time holds it. An add made after the
  16:30 review therefore arrives in the next valuation, at that day's close.
- **Shares a bonus changed.** A holding added with an old buy date is counted
  at the shares it is by its first valuation, not those typed: the daily sync
  applies every bonus and split since the buy date first. The value point
  stores that count (`arrived`). It is read from the holding: each action keeps
  when it was applied (`applied_at`), and one applied after the add was recorded
  counts if it went ex after the buy date. Example: 100 shares bought in June, a
  1:1 bonus in August, added in October at a close of ₹500 are ₹1,00,000 of money
  in, not ₹50,000, also when they join 100 bought in September (300 held). When
  the stock was sold out before that valuation only the ledger is left: the sale
  does not start from the count the last row left, and that ratio is taken, for a
  merged holding as one figure for all of it (BACKLOG B-376). A point stored
  without `arrived` is read at the ledger row's shares.
- **The day's change** (`day_change_pct`, "% today" on the Portfolio screen)
  leaves out what arrived since the last point, valued the same way and counted
  at the end of the day, as the loss limit counts it: ₹5,00,000 paid into
  ₹10,00,000 with no price moved is 0%. When it cannot be valued there is no
  figure.
- **When it cannot be valued**, the flow is unknown: no close for the stock
  that day, or a point written before points recorded their time and dated
  the add's own day. A period that holds an unknown flow, or follows one with
  money moving in it, reads "could not check (…)", naming the stock and day.
  A period with no money moving is still compared, by the index's own move.
- **Deposits keep their dates.** Nightly retention keeps the last
  `value_history_cap` (400) points, the first point with a `capital_in`, and
  every older point where `capital_in` changed
  ([retention.py](../core/portfolio/retention.py)). Without them, the first
  kept point's capital would read as an opening deposit on a later day.
- **An add during the 16:30 run.** The pipeline fetches a close, outside the
  lock, for every holding without one just before the value point, so a
  holding added while the run was under way is valued at its close in the
  point as in the comparison. Example: 1,000 shares bought at ₹50, worth ₹150
  and added at 16:35 read 0.0% for that week, not ₹1,00,000 behind. A holding
  still without a close is valued at its cost and named in the point's
  `at_cost`; an arrival among them cannot be valued as money in, so the flow
  at that point, and at the first later point that values it at a close, is
  unknown: those periods read "could not check", never the jump from cost to
  close as a gain.

**Prices that could be had** (`core/portfolio/executable.py`).
The 16:30 run on day T reviews session T−1 and books at its 15:30 close; its
decision reads nothing from after that close, so the first price anyone could
act on it at is T's open, and as the job runs, the open of the session after
T. Before the Sunday row is built, each autopilot BUY and SELL without a row
in `executable_prices.jsonl` is priced from NSE's daily bhavcopy (the EOD
panel, section 8; raw prices, the equity series first, read under the NSE
code its close is read under):

- `open_next`: the open of the first session after the booked close's
  session (the ledger row's `date`);
- `open_as_run`: the open of the first session the run (the row's `ts`)
  could still act at: its own day when it ran before the 09:00 pre-open
  auction, else the next session, and never before `open_next`'s.

So a real price never comes from a bar dated on or before the booked close.
Each open is put into the booked close's price basis across every bonus or
split ex between the two sessions, with the exit grading's fail-closed rules
(section 6, `horizon_in_basis`, over NSE's list read then; the instrument
registry's demergers and relistings). The booked close is first checked
against the panel's close of its own session: within 1% it is that session's
raw NSE close, so a split ex the next morning is converted (booked ₹100, a
1:2 split, an open of ₹51 reads ₹102, +2%, not −49%). Otherwise it may have
been read at the run already adjusted, and a bonus or split between its
session and the run leaves the price unknown. A dividend that goes ex between
the two is not added back: on such a trade the open is lower by about the
dividend, which the book still receives.

A price is "no price", for good, when the panel has no bar for the stock that
session, the day's file has not arrived 7 days after it (the daily sync
re-reads 7 days back), or the basis can never be established (an empty NSE
list, a change no ratio converts, an unreadable split row). It is "waiting"
while it may still come: the session is not over, the file may yet be synced,
NSE's list could not be read. Nothing is guessed. A row is written once both
of its prices are settled, keyed by transaction id; a stored row is never
rewritten, and `transactions.jsonl` is never touched.

The red flags are fixed constants in the module, set before any result was
seen. A flag reports; it changes no decision.

| Flag | Fires when |
|---|---|
| Money per trade | The since-start expectancy is below 0 at the end of each of the last 3 weeks. |
| Selling too early | More than 60% of sold stocks beat the Nifty over the next 30 sessions, among sales whose 30 sessions ended in the last 8 weeks, with at least 8 such sales. The 10-session share is shown beside it. |
| Selling on the price path | `thesis_break` caused more than 50% of the advisor's sales in the last 4 weeks. |
| Behind the Nifty | The portfolio is more than 3 points behind the same money in the Nifty over the last 4 weeks. |
| Selling too fast | The positions closed this week were held a median of under 10 sessions. |
| Paper prices | Round trips lose more than 0.5 points of return on average at the next session's open (each leg at its real price, over at least 30 round trips with every leg priced), or the paper book's lead over the Nifty since the start changes sign at either price (over at least 30 trades priced at it). Set on 15 Nov 2026, before any price was read; the owner may change 0.5 before the first look. When it fires, the next step is a card to book trades at the next session's open; when it is clear, the sentence says "paper prices are close enough" with the numbers. Fewer cases read "too few to judge". |

Missing data never reads as clear. A flag fires only if it is crossed with
every missing member counted in the portfolio's favour. It reads clear only
if it holds with all of them counted against the portfolio. Otherwise the
email says "could not check", above everything but the red flags. A missing
Nifty close or a week with no valuation reads "unavailable", never a flat 0%.
"Paper prices" cannot bound a missing price, so it says how many: a round trip
with a leg without a price is left out of the average, a trade without one
keeps its booked close in the lead, and the line counts both.

**Example:** 10 sales reached 30 sessions in the last 8 weeks. After 4 the
stock beat the Nifty, after 3 it did not, and 3 have no grade. Skipping the 3
would read 4 of 7 (57%), clear. Counted as beating it they make 7 of 10 (70%);
counted as not, 4 of 10 (40%). The email says "Selling too early: could not
check … between 40% and 70%".

Horizons count exchange sessions on the NSE calendar, as the auditor's do.
Nifty closes come from the auditor's benchmark series, so the known limit
above on carried-forward closes applies. The nightly auditor grades the
default user's calls only. Members' sales are their own, so they appear under
"Why we sold" and "By exit reason" and are not graded.

## 8. Discovery and IPO functionality

### Discovery

[run_discovery_cycle](../core/discovery/__init__.py) connects EOD sync,
bulk/block activity, NSE's instrument listing, optional recent-IPO candidates,
shelf upkeep, screen, deep dives, conviction shelf and paper reviews. Failures
can degrade individual stages. The Saturday job and manual discovery endpoint
use this entry point. A shelf candidate, watchlist promotion and virtual
purchase are separate steps. A deep dive runs the ordinary analysis, so its
decision gate, including the identity check, is the shelf idea's `data_gate`.
In `enforce` a candidate with an unresolved identity is never shelved, nor
used as a SWITCH destination.

The shelf exists to supply enough checked, varied ideas to fill and keep 25 to
30 holdings (section 6), each bought from its own deep dive rated a BUY at 0.55
or more. The weekly run, in order:

1. **Instrument listing.** [bhavcopy.py](../services/data/fetchers/bhavcopy.py)
   reads the latest UDiFF bhavcopy from NSE's archive and caches each symbol's
   series and ISIN in `data/discovery/listing.json`. A failed fetch keeps the
   last good listing.
2. **Only companies.** [universe.py](../core/discovery/universe.py) reads a
   symbol's kind from its series and ISIN, never its name. An ISIN that begins
   `INE` is a company's shares. One that begins `INF` is a mutual-fund scheme's units: every
   ETF, index fund and liquid fund trades in the EQ series, so the series
   alone cannot tell. Series RR and IV are REIT and InvIT units. The screen
   ranks companies only. The deep dive makes no analyst call for any other
   kind, or for a symbol the listing does not know. With no listing at all,
   nothing is dived that week, and the run says why.
3. **Shelf upkeep.** An idea shelved before FIX-033, which keeps no
   `analysed_symbol`, is read against the score history
   (`ShelfStore.verify_analyses`): the one analysis of its dive's day whose
   thesis the idea keeps names the symbol it was of. Its own symbol is kept;
   another drops the idea with the reason ("its deep dive of 2026-11-14
   analysed DEEPAKNTR, not DEEPA") and removes its dive memo entry, so a
   later screen may dive the stock as itself; an idea that cannot be told
   stays unverified until its next re-dive stamps it (`hygiene.analyses`).
   An idea shelved before ideas kept the model's own verdict is read against
   the verdict-shadow log the same way (`ShelfStore.verify_model_verdicts`,
   section 6): a BUY is stamped, any other verdict drops the idea with the
   reason ("its deep dive's own verdict is NEUTRAL, not a BUY (the
   composite's band says BUY); deep dive of 2026-11-14, read from the
   verdict-shadow log") and keeps its dive memo entry, and one that cannot be
   told stays for a re-dive (`hygiene.model_verdicts`). An
   idea NSE lists as a fund, REIT or InvIT is dropped, with its series and
   ISIN in the reason. An idea without Yahoo's sector and industry gets them
   (below).
4. **Re-dives first.** An active idea whose stock the autopilot sold on or after
   its latest dive comes first, since a new dive is all that can bring it back.
   Then unverified ideas: shelved before the decision gate existed (no
   `data_gate`), with no sector key named (below; a key the old Yahoo-label
   table set counts as not named), with no verdict stored or with no model
   verdict the shelf upkeep could read, which nothing buys until a re-dive
   supplies it. Then ideas whose latest dive is older than
   `discovery.redive_after_days` (30), each group oldest first. A stock analysed on 24 Oct and sold on 27 Oct is
   re-dived on Sat 31 Oct, not Sat 28 Nov. A sale the user made by hand and a
   TRIM that leaves shares do not count. Re-dives take the budget
   first but leave the IPO slots and the new companies' floor free (step 5).
   A re-dive refreshes the idea in place:
   conviction, verdict, thesis, entry band, invalidation, gate and `dived`
   date. `added` and `close_at_add` stay, so the auditor's shelf grades keep
   their start. A re-dive whose report is of another company ("re-dive
   2026-11-28: the analysis is of DEEPAKNTR, not DEEPA"), whose analysis is
   not actionable, whose conviction falls below the floor, or whose verdict
   is no longer a BUY or STRONG BUY, by the band or by the model's own
   verdict, drops the idea with the reason ("re-dive 2026-10-31: its deep dive rates it
   NEUTRAL, not a BUY"; "re-dive 2026-11-28: its deep dive's own verdict is
   NEUTRAL, not a BUY (the composite's band says BUY)"). So does the second re-dive in a row
   (`discovery.max_unnamed_redives`, 2) that leaves an idea without a sector
   key: "re-dive 2026-11-28: no sector key after 2 re-dives in a row (the
   analysis gave no sector answer)". An idea no analysis names therefore
   costs three analyses (the dive that shelved it and two re-dives), not one
   every Saturday, and the dive memo keeps it from a new dive for 30 days. A
   re-dive that names its key resets the count. A new dive that is not a BUY is not shelved either
   (`not_buy` in the run's summary; `not_buy_model` names those the band
   rated BUY and the model did not): the shelf holds the ideas the analysis
   rates BUY, by both verdicts, and the conviction floor reads a separate
   number. The dive keeps both verdicts, and so does its row in the dive
   record (`model_verdict`, absent from rows written before PR-047).
5. **Deep dives.** Each dive asks for the exact NSE symbol (section 4,
   "Ticker resolution") and keeps a result only when the report is of that
   symbol (`analysed_symbol`); one of another company, or naming none, keeps
   no idea and no memo entry, is logged with both symbols ("DEEPA: the
   analysis is of DEEPAKNTR, not DEEPA; not shelved") and is named in
   `hygiene.other_company`, and its call still counts.
   `discovery.deep_dive_count` (45) bounds the analyst calls
   a week: re-dives, IPO slots and screen ranks together, a failed call
   included. The re-dives may take the calls less this week's IPO candidates
   (at most `discovery.ipo_max_deep_dives`, 2) less
   `discovery.new_dive_floor` (15), which stay for the screen's new
   companies: 28 of 45 with two IPO candidates. The room counts calls made,
   so the idea of a stock still held, which takes no re-dive, uses none of
   it. A re-dive past the room waits behind the screen's ranks and takes only
   the calls they leave (`hygiene.redive_late`); one that gets none is named
   in `hygiene.redive_deferred` and is due again the next Saturday, oldest
   first, unbuyable until then if its dive is older than 30 days. The run's
   `budget` says how the calls were shared. Example: 45 ideas, 12 of them
   dived more than 30 days ago and 1 sold since its dive: 13 re-dives, 2 IPO
   candidates and 30 new companies. With 35 due instead, 28 are re-dived, 15
   new companies are dived and the 7 least overdue wait a week. When fewer
   re-dives are due, the new companies take the rest. A dive costs a mean
   $0.0108 (18 Nov 2026), about $2 a month at 45 a week. The same Saturday
   job's paper reviews (step 7) run one more analysis per active idea outside
   this budget. A screen or IPO candidate dived in the last 30 days and not on
   the shelf already has its answer (below the floor, abstained or
   outranked), so the dive memo (`dives.json`) keeps it from taking the
   budget again. The memo keeps every answered dive, an abstained one too,
   in either gate mode; a failed call is not an answer and is tried again.
   Before the memo and the shelf change, every answered dive is appended as
   issued to `dives.jsonl` (conviction, verdict, graph, sector key, close,
   band, gate, new or re-dive, the second search's half and the analysis
   model), with one run row naming the screen file the
   run read and the stocks it dived; the first write seeds it from the memo
   and the shelf events (`core/discovery/dive_record.py`). Half the dives also
   read a second search engine's dated excerpts (section 4, "The deep dive's
   second search"), kept word for word in `dive_reads.jsonl`; each adds one
   search, at most 40 seconds, to the run.
   Then **the bare judge** (`core/discovery/bare_judge.py`,
   the owner's second judge) asks a plain model about each new dive, a
   re-dive excepted: the same model as the analysis
   (`LLM_MODEL_REASONING`), the dive's own data bundle less the dossier, and
   one instruction, BUY or SKIP with a conviction. At most
   `discovery.bare_judge_max_per_week` (20) calls in any 7 days, a failed
   one included; answers go to `bare_judgements.jsonl`, and the run's summary
   says how many were asked (`bare_judge`). Both are graded in section 7,
   "Every deep dive graded".
   **The challenge** (`core/discovery/challenge.py`, PR-024, shadow only) comes
   after the paper reviews: each dive the shelf would take (the conviction
   floor, both verdicts a BUY, the data gate actionable, the analysis of this
   company; re-dives included) is
   argued against by one more call to the analysis's model, on the text the
   dive's own analysis read, kept at the dive (`brief_of`), so nothing is
   fetched and nothing later than the dive is in it. At most three objections,
   each with a quote from the evidence and the number it rests on. Code, not
   the model, says whether one counts (`check`), and stores why not:
   `no_evidence` (the quote is under 12 characters or not in the evidence),
   `not_hard` (neither an NSE filing nor a number from the company's news,
   fundamentals, own valuation ratios or bulk deals; prices, averages, the
   peers' figures, a fair value worked out from them, macro, sector and the
   dossier do not count), or `used` (the first analysis already
   wrote that number, compared at the fewer decimals of the two; for a filing
   without a number, half or more of its words of five letters or more). One or
   more that count lower the conviction by 0.10, once, in the record alone:
   `challenges.jsonl`, append-only, one row a call (reference
   `challenge:<dive date>|<symbol>`), with both convictions, whether the shelf
   would still take it, the objections with their results and the first
   analysis's own text. A dive is challenged once. At most
   `discovery.challenge_max_per_week` (20) in any 7 days, a failed one
   included, drawn by reference, not rank; no new one after
   `challenge_max_minutes` (10). The run's summary (`challenge`) says how many
   were asked and challenged and the share to date: near 0% or 100% there is
   nothing to compare. The shelf, the memo and `dives.jsonl` never see the
   lowered conviction. Graded in section 7, "Do challenged ideas do worse?".
   **The second run** (`core/discovery/second_run.py`, PR-025 step 1) comes
   last, after the challenge: some dives' analyses are asked again on the
   identical data bundle, one analyst and one aggregator call each, and both
   answers go to `second_runs.jsonl` (reference `second:<dive date>|<symbol>`:
   conviction, verdict, the model's own verdict, and whether the shelf would
   take it). A dive the decision gate abstained on is not repeated; the rest
   are drawn by their reference, not their rank. The second answer passes the
   same decision gate as a run's, and an unreadable or empty one is a failure,
   not a NEUTRAL. At most
   `discovery.second_run_max_per_week` (20) in any 7 days, a failed one
   included, no new one after `second_run_max_minutes` (20), and none from
   `second_run_days` (14) after the first. Nothing reads the second answer: it
   writes no score history, analysis log, gate record or verdict-shadow row,
   and a failed repeat leaves the first answer standing and is counted. The
   finding (`summarise`, written before any answer): under 30 pairs, too few to
   judge; a second-run rule is not needed when the verdict differs for under 5%
   of pairs and the conviction by under 0.05 on average, and the shelf's answer
   also differs for under 5% of pairs.
   A managed stock takes no dive unless the autopilot sold it. A stock the
   autopilot sold leaves the managed list once no portfolio holds it and no
   user's own watchlist lists it (section 6); one that stays managed, an
   original-universe stock or one a user watches, is still dived for its sale.
   Buying a sold stock back needs a new
   dive. Step 4 gives one to a stock whose idea is still on the shelf. A stock
   whose idea has gone (an idea rotates out 60 days after its latest dive, even
   while the stock is held) takes its rank in the screen like any other stock,
   once no portfolio holds it, and jumps no queue; `hygiene.sold_candidates`
   names it. Example: dived 1 Aug, idea rotated out on 3 Oct, sold on 14 Oct. If
   the screen ranks it on Sat 17 Oct it is analysed, and at 0.55 or more it is a
   new idea, first offered by Tuesday's run. Below the floor it stays out, and
   the memo holds a repeat for 30 days.
6. **Shelf.** Up to `discovery.shelf_size` (45) active ideas at conviction
   0.55 or more, strongest first. A dive whose report is of another company
   is never shelved (`other_company` in the summary). Under the enforced data gate only an
   actionable or degraded dive becomes an idea; in `record` mode an abstained
   one is shelved, as the mode's "nothing withheld" says. At most `discovery.max_ideas_per_sector` (6)
   share a sector key (below). A newcomer to a full sector replaces that sector's
   weakest idea only if it is stronger, and the drop event says so. Otherwise,
   when the shelf is full, a stronger newcomer displaces the weakest idea.
   An idea whose latest dive is more than `stale_days` (60) old rotates out.
   The monthly re-dive is the check that matters, so an idea that keeps
   passing it stays, one that fails is dropped, and one that cannot be
   re-dived ages out. Example: an idea shelved on 5 Sep and re-dived on
   24 Oct stays past 4 Nov; without passing another re-dive it rotates out
   after 23 Dec.
7. **Paper reviews.** The stage reviews the last session, on or before the
   run's day, whose close has settled: a trading day counts from 19:00 IST,
   three and a half hours after the close. Saturday's run reviews Friday; a run started
   by hand on Wednesday at 10:30 reviews Tuesday, at 20:00 Wednesday. Every
   active idea has a paper envelope and a weekly
   paper review ([paper_lane.py](../core/discovery/paper_lane.py)): the daily
   review in the paper lane (section 5), which runs the analysis again unless
   the forecast's direction was right and its error under
   `rl.agent_rerun_threshold_pct` (0.5%); a new month's envelope is one more
   analysis per idea. These analyses are outside the deep-dive budget, so a
   Saturday's analyses number up to the budget plus the active ideas, 90 at
   45 and 45, and up to 45 more for a month's new envelopes. The job's row
   counts the paper reviews against the ideas due (`expected.paper_reviewed`;
   an idea added after the session, whose envelope starts at the next one, is
   not due). Its note names "paper review <date>: R of D due reviewed" when
   any was missed; 3 or more missed and over a tenth of those due make the
   run `partial` and alert the owner.

**Two shadow shelves beside the live one** (SHADOW-1,
`core/discovery/shadow_shelves.py`). Once the shelf has
taken a run's dives, the run records, in `shadow_shelves.jsonl`, the ideas the
shelf added (N of them) and two alternative choices from the same cut, made
from the run's own dives: no analyst call, nothing bought from them.

- **The dive as a veto:** the cut's top N by screen rank, skipping a stock the
  deep dive rated below the conviction floor (0.55) or that abstained. The
  dive read is the run's own of the stock, else its latest within the re-dive
  age (30 days), the answer the run itself treats as known; a stock with none
  is not vetoed. Only the conviction and the abstention are read, not the
  verdict.
- **Size-balanced:** the same walk, with at most one micro company in every
  three picks, rounded down (none at N = 1 or 2). The size is YARD-1's
  bucket (section 7): NSE's NIFTY 100, MIDCAP 150 and SMALLCAP 250 lists as
  last read; any other company is micro. Without the lists only the veto shelf
  is recorded.

The two shadow shelves differ only in the cap, so one against the other reads
the size mix, and the veto shelf against the live shelf reads the dive's role.
Companies only. One row a run day (a second run that day adds nothing); none
when the shelf update failed; `discovery.shadow_shelves` (on) stops it.
Example: a cut ranked A to E, the shelf adds two; the run dived A at 0.50 and
C at 0.62, B was never dived. Veto shelf: B, C. If B and C are micro and D and
E are not, the size-balanced shelf is D and E (no micro company at two picks).

**Graded and read monthly.** Every pick, live or shadow, takes the auditor's
30-session grade of the same run (section 7): the screen lane's row of that
screen, else (an IPO idea, outside the cut) the dive lane's row of the run
day; both enter at the open of the first session after the run, against the
Nifty over the same days, with the size-matched figure. A grade that entered on
another session is not used. Each screen weighs the same. The scorecard of a
month's first Sunday reads every screen whose 30th session is 10 sessions past
(late price files have landed), the default user's only (line "Shadow
shelves", section 7). **The rule, fixed before any row:** a shadow shelf may
replace the live choice only after at least 8 screens read, its lead over the
live shelf and over the NIFTY 50 each with a mean and a median above +1.00
point and ahead in at least 60% of the screens. Meeting it changes nothing;
switching needs the owner's word.

**Screen signals.** The screen ([screen.py](../core/discovery/screen.py))
ranks every company on six signals by percentile and blends the ranks by
`discovery.signal_weights`: momentum 0.30, delivery surge 0.15, volume
breakout 0.15, bulk and block buying 0.15, nearness to the 52-week high with
relative strength 0.10, and insider buying 0.10. The weights are relative:
the blend is renormalised over the signals available that week. An
unavailable signal is left out and named in the screen's `dark_signals`, with
its reason in `degraded_checks`; it is never scored neutral. The bulk and
block deals (FIX-039, `services/data/fetchers/bulk_block.py`) are read from the
CSV download of NSE's deal report, which its JSON answer is not: that one
stops at 70 rows, oldest first. A kind's four weeks count as whole only when
asking again from the window's start to the first day present, and from the
last day present to the window's end, finds no more rows there; an answer cut
at either end by a row limit of any size shows there, and an answer of one day
cannot be shown whole at all. A kind not shown whole keeps only the deals of
the days it does show whole and says which those are. A report that cannot be
read is asked for once more, 5 minutes later, by a new client, and never a
third time in a run (FIX-071; `tries` in the cache); after two failures the
last deals are kept, the run's errors say so and the job is `partial`. The
signal counts only the deals of the four weeks (29 days) that end on the run
day. It reads the cache while each kind covers at least three quarters of those
days (`MIN_COVERED_SHARE`, so 22), and names what is missing in
`degraded_checks` (`bulk_block: ...`); below that, and for a cache that does not
say what it covers, it is dark. So kept deals are read for one week and no
longer: those of 7 Nov to 5 Dec cover 22 of the 29 days to 12 Dec (read, less
the deals before 14 Nov) and 15 of the 29 to 19 Dec (dark). The
`discovery.shortlist_size` (120) best-ranked companies take the per-symbol
checks below, and the `discovery.max_candidates` (60) best-ranked that pass
are the week's candidates. There is no
mutual-fund signal, because no source for it (monthly scheme portfolios) is
built, so it has no weight either.

**The screen reads each share's own price history** (FIX-034,
`core/discovery/price_view.py`). The store keeps NSE's delivery file as sent,
and the file restates no split, bonus or demerger (49 of 49 splits and bonuses
from 20 Mar to 27 Nov 2026 kept the previous close unadjusted), so read raw a
5-for-1 split reads about 80% down on momentum and on nearness to the 52-week
high, and a dive's stop widens to its 22% limit for about 20 sessions. Every
stage of the screen (universe, signals, guards, the bulk and block deals), the
deep dive's and the watchlist's entry levels, the weekly review's last closes
and the two reports below read one view of it instead:

- one row a stock a day, from its equity series (EQ, then BE, BZ, SM, ST, SZ):
  a company's debentures, partly paid shares and same-day-settlement rows share
  its ticker and are left out (M&MFIN's debentures at ₹2,343.95 once read as its
  share price);
- each split and bonus NSE's corporate-action list gives a ratio for
  (`corp_actions.action_record`'s rules), with an ex-date on or before the
  read's last session: every earlier price, the ex-date's previous close too,
  divided by the ratio, share volume, delivery quantity and a bulk or block
  deal's quantity multiplied by it, turnover unchanged. An ex-date after the
  last session changes nothing, so that session's own prices are the file's: a
  1:1 bonus due next week would otherwise halve today's close, its entry band
  and its stop. A watchlist BUY reads the view as of the last close its
  analysis could read, so a split after the analysis leaves its band in the
  analysis's rupees, as a deep dive's is;
- what no ratio converts (a demerger, a scheme, a rights issue, a
  consolidation, a capital reduction, an unreadable share-count row) ends the
  history read when the stock moved 10% or more either way on its ex-day: the
  sessions before are not read, so momentum is left out (ranked neutral) until
  252 sessions have passed. Under 10% it is read through. With nothing on the
  list, a session at most half or at least double the one before ends it too,
  and a move of more than 25% (beyond NSE's widest daily band) is read as it
  is. Each is named in the screen's `degraded_checks` as `price_basis:<SYMBOL>
  <why>` while it is inside the 252 sessions the signals read; the run's summary
  counts them (`price_marks`) and keeps them out of `dark_checks`. Measured on
  28 Nov over 272 sessions: 9 of 13 demergers and 18 of 47 rights issues moved
  10% or more on their ex-day; among the screen's companies only CCAVENUE's
  unlisted 10:1 merge halved or doubled;
- the list is NSE's corporate-action list for every mainboard equity (its
  `equities` segment: an SME stock's split or bonus is not on it, so the view
  does not convert it; the screen reads no SME stock)
  (`services/data/fetchers/corporate_action_list.py`), read from the store's first
  session to today, a year a request, into `data/discovery/corporate_actions.json`
  by the weekday 19:00 bhavcopy job and the Saturday run. A failed read keeps the
  cache. No list, one that starts after the first session read, or one read before
  the read's last session is named once as `corporate_actions: ...`. The holding
  sync also reads it, when NSE does not answer for a held stock, and the screens and
  a hand sale do between two syncs (section 6).

The stored files are never changed. On 27 Nov 2026 the view moved 5 of the 60
candidates (MBAPL from rank 1,065 to 5, KRISHANA 1,088 to 10, ANANDRATHI,
NUVAMA, TRENT in) and KMEW's dive stop from 22% to 16.6% under the close. The
holding sync adjusts held shares separately (section 6). The executable prices
and the auditor's idea lanes (section 7) read NSE's raw prices a session at a
time, equity series first, and put a later price into the entry's basis with
the exit grading's fail-closed rules; the IPO tracker reads the EQ series as
stored, since its score sets the close against the issue price.

**Insider buying** (`core/discovery/insider.py`) is the rupees
each company's promoter group and directors bought minus sold in the market
over the last `discovery.insider_window_days` (28), from every company's NSE
insider-trade filings (section 4). Each Saturday run lists the window's
filings and reads the XBRL of each filing not read before, at most
`discovery.insider_max_documents` (600) a run. It keeps each filing's trades,
without names, in `data/discovery/insider_trades.json`, and each company's
net. Each trade counts once, and only when its last trade day falls in the
window, so a trade counts for 28 days after it was made, not after it was
filed. A list that cannot be read, or that names no filing at all (NSE lists
hundreds in any 28 days), is asked for once more, 5 minutes later, by a new
client, and never a third time in a run; `list_tries` in the run's summary says
which. On 12 and 19 Dec 2026 NSE answered the list at 12:30 with something that
is not JSON and was back within 4 minutes:

- NSE lists a corrected filing (a revision) as a new filing and rarely says
  which one it corrects. So filings are taken in the order NSE disseminated
  them. An original's trades are all kept, since two persons can make the
  same trade on the same day. Each trade of a revision replaces the closest
  earlier trade of the same company with the same action and share count;
  revisions correct values, days and categories, so those may differ. A
  revision's trade that matches none is new.
- So PATINTLOG's revision of 1 Oct, which repeats its original's two promoter
  trades, counts once (+₹71,214, 0.0071 crore). HTEL's revision of 6 Oct
  repeats its original's four purchases and adds a fifth: five trades. A
  revision disseminated on 8 Oct of NAUKRI's director sale of ₹68.0 crore,
  traded on 18 to 20 Aug, counts nothing in the 28 days to 23 Oct.
- A company whose promoters hold more than 75% must sell to keep 25%
  public, and section 4's event calls such a sale neutral. So for each
  company with a counted promoter-group market sale, the run reads the
  latest promoter share from NSE's shareholding list. Above 75%, what the
  group bought minus what it sold counts only when it is positive: ₹30 lakh
  sold and ₹20 lakh bought count nothing, and PATINTLOG's two trades at 78%
  would still count their net, +₹71,214, not the purchase of ₹36.6 lakh.
  Directors' trades still count. When NSE gives no promoter share, the sale
  counts, as the event's does.

The signal is used only when every listed filing and every needed promoter
share was read, the list is at most 7 days old and not newer than the screen
day, and no more than a tenth of the documents were unreadable. A document
whose promoter or director market trade has no day is unreadable. Otherwise
a missed buyer would rank as a company nobody traded. Example: in the 28
days to 23 Oct NSE listed 351 filings for 177 companies. Promoters who bought
₹4.2 crore score 4.2, directors who sold ₹1.1 crore score -1.1, and a company
with no filing scores 0. A first run reads up to 600 documents, a few minutes
of NSE calls; later runs read only the new filings, and the promoter shares
again. A document that could not be fetched is counted by kind in the run's
summary (`failures`: refused, too large, request failed), with the first two
texts of each kind (`failure_examples`), which name the document's file and
host and nothing else of its address. The run logs one warning with both, the
weekly cycle's `insider_trades` line carries them, and the reason the signal
is left out names the counts, e.g. "341 of 567 filings unread (341 refused)".

**Promoter pledge.** A stock whose promoters have pledged more than
`discovery.max_promoter_pledge_pct` (25%) of their shares is rejected
(`promoter_pledge_high`): when the price falls, a lender can sell pledged
shares. For each of the 120 shortlisted stocks three places answer, in this
order ([pledges.py](../core/discovery/pledges.py)):

1. **NSE's pledge table**: the promoter shares pledged as a % of the promoter
   holding, at the latest quarter filed. More than one row is not used, since
   the rows name the company, not the symbol.
2. **The company's latest shareholding filing** at NSE, for a stock the table
   does not answer. The filing gives the same figure for the promoters as a
   whole; one that says no promoter share is pledged is 0%. Shares under a
   non-disposal undertaking or another encumbrance are not counted. A filing
   already read is not fetched again, and after five stocks in a row that NSE
   does not answer for, no more are asked.
3. **The last read kept** in `data/discovery/pledges.json`.

A read counts while its quarter (or the filing's own day) ended at most 200
days before the screen's latest session, and of two reads the later quarter
counts, whichever place it came from. A quarter's pattern is due within 21 days
of its end, so the latest due quarter is at most about 112 days old, and 200
days allows one late quarter. On 23 Oct a read for 30 Jun (115 days) is used
and one for 31 Mar (206 days) is not. A stock no place answers for is kept and
recorded as `promoter_pledge:<SYMBOL>`.

Example: IndusInd Bank's filing for 30 Sep 2026 says 50,267,535 of its
promoters' 117,516,010 shares are pledged, 42.78%: rejected. A2Z Infra's
promoters had pledged 99.68%; Maruti's filing says none is.

**An empty pledge table is a failed read.** On 24 and 26 Dec 2026 NSE answered
every call with status 200 and no row, so a guard that asked only the table
rejected nobody and nothing said so. A table with no row for any shortlisted
stock is now recorded once, with what stood in for it: "pledge_table: NSE's
pledge table gave no row for any of the 120 stocks: 117 judged on their latest
shareholding filing, 0 on an earlier read, 3 not checked". When no stock could
be judged, there was no price window, or `discovery.pledge_guard` is off, the
screen records the one check `promoter_pledge`. With the guard on, either makes
the weekly job `partial`, with the sentence in its note, and the watchdog's
`discovery_pledge_table` invariant tells the owner as soon as the job ends: a
table that stays empty once and again after 28 days, a screen that could check
no stock every time.

**Surveillance and suspension.** NSE's daily Surveillance Indicator report
([surveillance.py](../services/data/fetchers/surveillance.py);
`REG1_IND<ddmmyy>.csv` in NSE's archive) lists every security with its stage
under each surveillance measure ("100" means not under it) and its status,
"A" active or "S" suspended. The screen reads it once a run, dated on the
window's latest session or up to 7 days before it, never after, and caches it
in `data/discovery/surveillance.json`; a run fetches at most five days'
files. A shortlisted stock under GSM or long- or short-term ASM, at any
stage, is rejected (`surveillance_asm_gsm`), and one that is not active is
rejected (`suspended`). A stock the report does not list is kept and recorded
as `surveillance:<SYMBOL>`. With no report, the screen records the one check
`surveillance` and every stock passes those two gates. On 29 Oct 2026 the
report listed 3,216 securities: 74 under GSM, 143 under long-term ASM, 47
under short-term ASM and 16 suspended. Its members matched NSE's own ASM and
GSM lists of 30 Oct, a day later, but for 2 long-term ASM and 3 GSM symbols.
NSE publishes the report dated a session on that session's evening, and it
lists the measures in force from the next session: the 30 Oct report no
longer had DCMSRIND under short-term ASM, though NSE's list of 30 Oct did. So
a Saturday screen gates on the measures of the Monday after.
A2Z Infra was under long-term ASM stage I, so it is rejected; Maruti was
under no measure.

**One check per dark source.** A per-symbol source (the report's listing,
Yahoo's float, the pledge reads) that answers for none of the stocks reaching
the per-symbol gates is recorded once, as `surveillance`, `float_mcap` or
`promoter_pledge`, not once per stock. The weekly run's summary lists such
run-wide checks as `dark_checks`, and the scheduler's Discovery log line
repeats them. The watchdog's `discovery_guard_sources_live` invariant
([checks.py](../core/ops/watchdog/checks.py)) is pending while one of these
sources has been dark in every screen for 7 days or more, which is two weekly
screens in a row, and tells the owner which gate has passed every stock. The
pledge source is not judged while `discovery.pledge_guard` is off. Example:
`surveillance` dark in the screens of 23 and 30 Oct warns; dark on 30 Oct
alone does not yet.

**A dark signal is told the same day.** When the screen leaves out a signal it
cannot compute, the others take its weight and the week's picks change. The
weekly job is then `partial`, and its note names each dark signal with the
reason from the screen's checks: "screen ranked without insider_buying (341 of
567 filings unread)". The watchdog's `discovery_signals_lit` invariant runs as
soon as the job ends (section 10's "Right after a job") and names the signal, the
reason, the screen's day and the first screen of its dark run. Every dark screen
is told once, a second one a week later too; one that no later screen replaces
is repeated after 14 days, and the 06:30 run after a full screen closes it. A
screen of an empty price store ranks nothing and is skipped. Example: with this
check, the screens of 11 and 18 Dec 2026 would each have been told on their
Saturday, 12 and 19 Dec.

**Sector key.** A stock's sector key decides SA-050's 30% sector cap, the
shelf's cap of 3, the graph its later analyses run (automobile, banking_bfsi,
it_sector and renewable_energy have native graphs; every other key runs the
generic graph) and the prediction-store directory its forecasts, and an
idea's paper lane, are written under. A wrong key works both ways: `generic`
puts unrelated stocks under one cap, and one sector under two keys passes it
twice.

The deep dive's own analyst call names the key
([sector_naming.py](../core/discovery/sector_naming.py)); there is no extra
call. The unified analyst's prompt gains one block: the configured keys
(`config/sector_toggles.json`, the registry's 22, each with its display name)
and Yahoo Finance's sector and industry as evidence, or a note that Yahoo gave
none. The answer is a `sector_key` block: one key, a one-line reason, and
whether Yahoo's labels describe the business. It is checked by membership in
the configured list, trimmed and lower-cased, never by a pattern; `generic`
counts only as an explicit "none of ours fits" with its reason. Every other
analysis (the daily review, the monthly forecast, a manual run) sends the
prompt unchanged. Each idea keeps how its key was named (`sector_reading`)
and Yahoo's labels beside it (`market_sector`, `industry`). Yahoo stays the
evidence because it answers for nearly every NSE company and tells an
insurer from a bank; NSE gives an industry only in its index lists (750
companies), in coarser classes.

The key is decided once. A stock that already has one keeps it, and the
answer is recorded beside it: its managed-ticker record's key (enabled or
not), since the daily review and the monthly forecast write its predictions
there and promotion keeps that record; else the registry's ticker map's (our
configuration); else the key an earlier analysis named for its shelf idea.
Only a stock with none of these takes the answer. A re-dive therefore names
an idea that has no key yet, or `generic`, and never changes a named one; the
paper lane of an idea it names then writes under the new key. Each reading
records the day an analysis named the key (`named_on`), and a re-dive that
keeps the key carries that day, so a later answer that disagrees, or none,
does not unsettle it. An idea's key counts as decided only when an
analysis named it, a managed record held it at the dive, or the ticker map
has it. The ideas shelved from 2 to 10 Nov outside the ticker map carry a
key FIX-011's Yahoo-label table chose ("Healthcare" filed a hospital chain
as `pharma`). Such an idea counts as unnamed: it is not offered, not
counted in a sector cap, and the watchdog names it. It is first among
Saturday's re-dives, and that analysis names its key as for a legacy
`generic` idea. A table key that a later analysis answered itself is
decided. The call needs
a graph before it answers: a stock with a key runs that key's graph; another
runs one of the four native graphs when Yahoo's industry is clearly theirs
("Auto Parts", "Software - Application", "Utilities - Renewable", or Yahoo's
"Financial Services" outside insurance), else the generic graph. That guess
only chooses the graph and is never stored as a key. The answer reads the
same data bundle as the analysis, which names no other sector's companies or
funds. Its peers share the stock's own Yahoo industry (section 4). Its
mutual-fund flow line reads the sector's own ETFs; the four native sectors
have lists, and every other sector reads none, so the generic graph's
flows section says "MF herding: no sector ETFs for generic". A dive whose
analysis says Yahoo's labels do not fit counts as disputed, and the
watchdog names it.

Nothing is silently `generic`. An empty, malformed or unknown answer ("not
one of our keys") leaves the idea under the generic graph with the problem
recorded. It is shelved, so its paper lane runs and Saturday's run re-dives it
first (the second unnamed re-dive in a row drops it; step 4), but nothing
buys it until an analysis names its key: neither cap can
be checked for a stock whose sector is not known. A manual promote of such an
idea is refused (409). An idea shelved as `generic` before the analysis named
sectors counts as unnamed too. The weekly run's summary (`sectors`) names
every dive under named (with Yahoo's labels beside the key), generic,
unnamed, invalid, disputed (the analysis said Yahoo's labels do not fit), no
Yahoo labels, and kept (a key decided before, the analysis answering another),
and the scheduler's Discovery log line counts them, with a "Discovery
sectors" line naming each stock that is not cleanly named. The watchdog's
`sector_keys_named` invariant ([checks.py](../core/ops/watchdog/checks.py))
is pending while an active shelf idea or a holding has no configured key or
is `generic`, or an idea's analysis disputed Yahoo's labels or had none to
read, and names each stock with what its analysis answered, at most once a
week. The shelf's cap counts the same key SA-050's sector cap counts. An idea
with no key named, or `generic`, is not capped, rather than lumped with
unrelated stocks.

Example: a drug maker outside the ticker map, which Yahoo calls Healthcare /
"Drug Manufacturers - Specialty & Generic", runs the generic graph; its
analysis answers `pharma` ("makes generic formulations"). It is shelved as
`pharma` and counted with the other drug makers: with three `pharma` ideas on
the shelf it must outrank the weakest to get in, and with SUNPHARMA and CIPLA
at 28% of a ₹10 L portfolio, a ₹1 L position of it is cut to ₹20,000 by the
30% sector cap. Answered "Pharmaceuticals", it is shelved with "the analysis
answered 'Pharmaceuticals', not one of our keys", is not bought, and next
Saturday's re-dive asks again.

**Example.** A week's best dives include four `pharma` ideas at 0.80, 0.70,
0.65 and 0.60. The first three take the sector's places and 0.60 is turned
away. A later `pharma` idea at 0.75 replaces the 0.65 idea. One at 0.62
does not get in.

**Buy candidates.** The autopilot buys only from
[core/discovery/candidates.py](../core/discovery/candidates.py)'s list, built at each 16:30
review, whether as a SWITCH destination or with idle cash (section 6):

- shelf ideas whose latest dive is at most 30 days old and made before the
  review session's 15:30 IST close. An older idea waits for Saturday's
  re-dive, because its band and conviction describe a month-old price. A dive
  keeps only its day, so it counts as made after that day's close, and waits
  for a run that reviews a later session ("close of 2026-10-30 is before the
  deep dive of 2026-10-31; waits for a review of a later session"): the run
  books at the review session's close, and a Saturday dive reads news from
  after Friday's close. Its verdict must be a BUY or STRONG BUY;
- the user's own watchlist BUYs (`discovery.watchlist_buys`). The newest
  analysis in the score history run before the review session's 15:30 close
  (`ScoreStore.get_latest_before`) must be a BUY or STRONG BUY, with an
  actionable data gate, conviction at the floor or above, at most 30 days old,
  for a stock NSE lists as a company. A later analysis counts from the next
  session's close ("analysis of 2026-11-02 20:00 IST is after the close of
  2026-11-02; waits for a review of a later session"). Its entry band and invalidation level
  come from the last close the analysis could have read (its own day's once
  that session has closed, else the one before), as a deep dive sets them
  from the close it read, so the SA-050 entry rule applies unchanged. A
  stock the autopilot itself sold onto
  the watchlist does not qualify: buying it back needs a new deep dive. One
  the user added that the autopilot sold counts only an analysis made on or
  after the Saturday after the sale (section 6). The
  record-mode gate keeps an unverified shelf idea as a possible destination
  (section 4). A watchlist stock gets no such allowance: an unqualified one is
  not offered at all.

Each candidate carries the sector it will be held under, the key its
forecasts are written under: a managed stock's managed-record sector,
whether the record is enabled or not (promotion re-enables it as it is). A
shelf idea that is not managed carries the key its analysis named, and one
with no key named is not offered ("sector unnamed: …; waits for a re-dive to
name it"). A watchlist stock that is not managed takes the item's own sector
when it is a configured key, else the registry's ticker map's; with neither
it is not offered. No Yahoo table and never a fixed `generic`. A shelf idea
whose stock is managed under another sector is offered under the managed
one; the shelf keeps its own record. Example: the home page saves a watchlist stock
with no sector. HEROMOTOCO added there is managed under `automobile`, so a
SWITCH buys it as `automobile`. With MARUTI and M&M at 28% of ₹10 L, the
30% sector cap then allows 4 shares at ₹5,000, not the 20 a `generic` label
would let through (38%).

**Where the funnel lost a stock** (`scripts/missed_risers.py`, a read-only
report run by hand). For a window (the last 60 stored sessions, or from the
first stored screen when the screens do not reach that far) it takes the
stocks inside the screen's bhavcopy floors at the window's start, the 50 that
rose most and the 50 that fell most, and names for each the furthest place it
reached: 1 outside the floors (rejected by the guards, or outside the
bhavcopy floors that week), 2 ranked below the cut, 3 a candidate the week's
deep dives did not reach, 4 analysed and turned down, or rated BUY and turned
away by the shelf, 5 on the shelf (or a watchlist BUY) and never bought, or in
the book. The date is the first time it got there, the reason the one on
record (the screen, the score history, the shelf's events, the digests'
`deployment` records, the ledger). Totals by place carry the rupees one 3.2%
position (of ₹1 crore by default) would have made or lost. A stock the guards
rejected from the shortlist counts as further down the funnel than one
ranked below the cut: its signals ranked it high enough. Moves are chained on
NSE's previous close in the price view above (splits and bonuses converted; a
stock whose basis changed in the window by what no ratio converts has no move
and is counted apart); the floors read each day's own prices. Example: a stock
shelved on Saturday 17 Oct at 0.70 and refused at the buy step for its entry
band on 20 Oct is "5, on the shelf from 2026-10-17; buy step, session
2026-10-20: band". It is hindsight over one market period, and says so in its
output.

**Does the screen's cut choose** (`scripts/screen_cut.py`, a read-only report
run by hand). It grades every stored weekly screen forward from its own date.
The *cut* is that screen's candidates (40 on screens from the older settings,
up to 60 from the wider ones). The *rest* is every stock with a session on the
screen's date that is inside the screen's bhavcopy floors as of that date (and
is a company in today's listing) and was neither a candidate nor rejected by
its guards. The guards'
rejected, and the first and second half of the candidate list, are shown and
not tested. Entry is the close of the first session after the run (a file with
no recorded run day is taken as run on the Saturday after its session), and
returns are chained on NSE's previous close in the price view above (splits and
bonuses converted; a stock whose basis changed on the way by what no ratio
converts is left out of its group, and the floors read each day's own prices,
as the screen ran on them) at 10, 30 and 60 sessions, each counted only once
matured. A screen's *lead* is the cut's mean return less the
rest's (the gap between the two medians is shown beside it). Over the screens,
each weighted equally, it prints the mean and median lead and the share of
screens the cut led. The rule, fixed before any data, is read at 30 sessions:
**the cut chooses** if the mean and median lead are each above +1 point and
the cut led in at least 60% of the screens; **it does not choose** if the mean
lead is 0 or below; otherwise, or with fewer than 8 screens matured, **not yet
decidable**, to be read again four weeks later. For the candidates that
trailed their screen's rest it shows how each signal ranked them. Because a
few distorted returns can move a mean of 40 to 60 stocks, it also shows, and
does not test, how many stocks had a previous close that differs from the
stored one (mainly across a session the store lacks, not a split) and the leads
without them, each candidate that moved 50% or more, the lowest and highest screen
lead, and the 40-stock and wider cuts apart. It reads one price row a stock a
day, its equity series'; a stock with no close at the entry or exit, or an
unreadable price between, is left out and counted. Example: a
screen of Fri 9 Oct enters at Mon 12 Oct's close; a cut that averages +3.0%
at 30 sessions against the rest's +0.5% leads by 2.5 points. It reads the
stored bhavcopy, screens and listing only, and states its limits in its output:
one market period, and neighbouring screens' windows overlap. It changes
nothing: a change to the screen's signals, weights, floors or cut would be its
own change.

**Where the gap to the NIFTY 50 came from** (`scripts/attribution.py`, a
read-only report run by hand). It cuts the path from the market to the book
into stages, each graded on the same dates as the screen-cut report (entry at
the close after the run, 10, 30 and 60 sessions, the same price view):
(1) the screen's *universe* (its cut, the rest inside its floors and its
guards' rejected, equally weighted) against the NIFTY 50, the NIFTY 500 and a
*size-matched index*, the mix of index returns its stocks' sizes call for (a
NIFTY 100 member counts as the NIFTY 100, a NIFTY MIDCAP 150 member as that
index, a NIFTY SMALLCAP 250 member as that, any other as the NIFTY MICROCAP
250; today's lists); (2) the cut against the universe and the rest; (3) of the
cut, the stocks the run shelved against the cut, its top N by rank (N = the
number shelved), the stocks the run did not dive, and those it dived and did
not shelve; (4) the run's dives by conviction band (below 0.55, 0.55-0.62,
0.62-0.70, 0.70 and above) against the cut; (5) the paper book against its own
equity held in the NIFTY 50, in rupees and in points, split into its idle cash
(the cash times the index's move) and its holdings, each idea buy against the
idea's entry and each sale against holding on 10 and 30 sessions. Dived means
a score-history analysis on the run's Saturday from 12:25 IST; shelved, an
`added` or `redived` shelf event that day. Over the screens it prints each
stage's mean and median difference, every screen weighted equally, with the
screens and stocks counted, pooled before and from a split date (the score
history's start). It needs a folder of index closes and memberships
(`--indices`) and tests nothing against a rule. Example: a universe that
averages -3.0% at 30 sessions while the NIFTY 50 rises 4.0% and its
size-matched index falls 2.5% trails the NIFTY 50 by 7.0 points, 6.5 of them
its size. It changes nothing.

**Limits.**

- Without a Surveillance Indicator report of the last 7 days, a stock under
  ASM or GSM passes the screen. The screen, the weekly summary and, after a
  week, the watchdog say so. IPO candidates and re-dives never pass through
  the screen's guards, so a shelf idea that comes under ASM later stays on
  the shelf; the autopilot's buy-time check (section 6) keeps it from being
  bought.
- The report's ESM and insolvency (IRP) columns are not gated. On 29 Oct
  every ESM stock and all but 2 of the 56 IRP stocks were in a
  trade-for-trade series (BE, BZ, SZ) or on the SME platform, which the
  universe leaves out.
- A valid but wrong answer (a bank named `it_sector`) is caught only when
  the analysis itself says Yahoo's labels do not fit, or when someone reads
  the week's summary, which prints Yahoo's labels beside each named key. No
  sample of real answers has been compared with Yahoo's labels yet.
- The configured list overlaps: `power` ("Power & Utilities") sits beside
  `renewable_energy` ("Renewable Energy & Power"), under which the ticker map
  files every power utility, so a new thermal utility named `power` is capped
  apart from them. **Planned:** SA-026's one sector list.
- A new stock's first dive runs the graph Yahoo's labels suggest; when the
  analysis names a key with another graph (a "regional bank" named
  `insurance`), its later analyses run the named key's graph.
- SA-050's sector cap counts a `generic` holding with every other `generic`
  one.
- The morning brief's earnings watch-line and a holding added by hand without
  a sector take the sector from the registry's ticker map
  (`SectorRegistry.resolve`), so a stock outside the map reads `generic`
  there, whatever its managed record says. For a stock shelved under another
  key (a chemicals maker as `chemicals`), the brief's line finds no dossier,
  and a second portfolio's manual add holds it under `generic`, where its
  predictions are not. **Planned:** SA-026's one `store_key`.
- NSE's per-symbol meta API (`equity-meta-info`) answers 404 (2026-10-20) and
  its quote API refused this machine, so neither is read.
- Yahoo's `quoteType` calls an Indian ETF "EQUITY", so it cannot tell a fund
  from a company; the ISIN can.
- A capped-out idea waits 30 days for its next dive, even if its sector frees
  a place sooner.
- Insider buying counts rupees, not a share of the company: ₹5 crore bought
  in a large company outranks ₹2 crore in a small one, though the second may
  weigh more on its price.
- A revision that leaves out a trade its original reported leaves that trade
  counted, and one that changes a trade's share count adds the corrected
  trade to the original's: NSE does not say which filing a revision corrects.
  In the 28 days to 23 Oct, no revision whose original was also listed did
  either.
- Two originals with the same trade count twice. SARLAPOLY filed two
  originals, each a 10,000-share sale on 25 Sep, and the filings do not say
  whether they are one person or two.
- A revision's trade replaces an earlier trade with the same action and share
  count even when nothing else agrees. So a revision of an old trade can
  replace an unrelated trade in the window, which then stops counting. On 23
  Oct, 9 revision trades replaced an earlier one; 8 agreed on person group,
  market, value and days, and the ninth, an employee's off-market move,
  changed no net.
- The screen ranks this signal, so the smallest net counts almost as much as
  a large one. In the 28 days to 5 Dec ESTER's promoters bought and sold
  ₹4.08 crore each: the net, −₹57, ranked the company below all 2,000-odd
  that had no filing. A net purchase of ₹14,990 ranked 0.96 of 1, and no
  filing ranks 0.49.
- A pledge row names the company, not its symbol, so the guard relies on
  NSE's symbol filter. A filing names its symbol, and one of another company
  is not used.
- A company with no shareholding filing under 200 days old and no pledge row
  is not checked: MCX, which has no promoters, last filed one in 2018.

### IPO layers

| Layer | Current source and output |
|---|---|
| Calendar, offer and bids | [ipo.py](../services/data/fetchers/ipo.py), [ipo_offer.py](../services/data/fetchers/ipo_offer.py), [ipo_bids.py](../services/data/fetchers/ipo_bids.py): normalize and enrich issues. Failed refresh preserves previous cache with degraded/stale information. An issue's book is not asked before 10:00 IST on its first day: NSE answers with no total until it opens. |
| Captured snapshots | [signals.py](../core/ipo/signals.py): observed refresh facts with hour/content deduplication; only a ladder that pass read itself, never the older copy a cache row carries. [velocity.py](../core/ipo/velocity.py): demand changes derived on read. |
| Historical evidence | [history.py](../core/ipo/history.py), [outcomes.py](../core/ipo/outcomes.py), [report.py](../core/ipo/report.py): facts, realized curves and subscription-bucket summaries. |
| P3 model and deep dive (dark) | [research.py](../core/ipo/research.py), [extract.py](../core/ipo/extract.py): browsed, corroborated Substance facts with source URLs. [hype.py](../core/ipo/hype.py), [substance.py](../core/ipo/substance.py), [verdict.py](../core/ipo/verdict.py): deterministic indices and the §3 verdict grid over captured and browsed facts. [deep_dive.py](../core/ipo/deep_dive.py): the 19:00 `ipo_deep_dive` sweep (T−1 research run, post-close re-read from cache) that writes to the append-only store in [verdicts.py](../core/ipo/verdicts.py). A closed issue is found by its cache row or, once NSE's lists drop its dates, by the capture ledger and its own verdicts, for 14 days. `core/ipo/final_book.py`: its row rests on a reading from 17:00 IST on the close day or on NSE's final book, read again once; with neither, nothing is stored and the next evening asks again. [narrate.py](../core/ipo/narrate.py): a sourced research note stored on that row, written by the bulk model from the SAME structured findings the indices read — the verdict is never passed to it, every number in the prose must appear in the findings, an advice/verdict vocabulary rejects it, and a rejected or failed note falls back to a deterministic template. **Writes only:** no verdict, index or quadrant reaches any surface until the `ipo_verdicts_visible_gate` milestone is judged on forward rows. |
| Forward grading of the P3 verdict (dark) | [listing.py](../core/ipo/listing.py) resolves the listing date and issue price from the P1 spine, then the NSE cache; [grade_ipo_lane](../core/audit/outcomes.py) grades the newest stored verdict per issue against the tape at 1/5/21/63/126/252 trading days from listing, entry price = issue price. Only the listing-day row of a post-close verdict with a directional lean can be scored; the rest carry the return and no claim. Rows land in the existing per-user audit store and are **excluded from the rendered audit report**. `scripts/ipo_backfill.py` still rebuilds the P1 spine manually. |
| Recent-listing ranking | [ipo_tracker.py](../core/discovery/ipo_tracker.py): listing evidence, delivery trend, bulk accumulation and optional subscription score discovery candidates. |
| User surfaces | IPO-watch in briefs, weekly/discovery context and shelf. The brief's demand lean ([`_ipo_lean`](../core/delivery/brief.py)) judges subscription against size-tiered bands from `delivery.brief_ipo_size_tiers`; an issue whose size was not read uses the scale-free scalar thresholds, never the largest tier. The lean is a labelled heuristic, not the P3 verdict. Inspected routes do not provide a dedicated `/ipo/predict` API or complete standalone IPO prediction page. |

History uses **1, 5, 21, 63, 126 and 252 trading sessions**, measured from
**issue price**. Unmatured horizons are absent, not zero. Benchmark excess
subtracts the listing-to-horizon benchmark return; that window does not capture
the stock's issue-to-listing move in the same way. Do not interpret the result
as a fully matched investable strategy. Missing subscription is excluded, and
report bucket means below a sample count of ten are suppressed.

The recent-listing tracker is a separate heuristic. It needs at least five EQ
sessions and configured price/liquidity guards. Component weights are 40%
listing evidence, 20% delivery trend, 15% bulk accumulation and 25% subscription,
renormalized over available components; bulk accumulation is left out (flag
`bulk_dark`) when the deal cache would leave the screen's signal dark (FIX-039,
FIX-071: also one kept for more than a week). It can fall back to first cached close
when issue price is absent; that differs from historical-outcome calculation.

GMP fetching exists behind a separate disabled-by-default gate. Missing GMP
does not mean zero. A reading needs `ipo.gmp_min_sources` distinct sites, and
a Google redirect link is never one. Lock-in alert dates use fixed 30/90/180-calendar-day offsets
from listing; these are software heuristics, not verification of an individual
issue's contractual dates.

The historical **Prospect** design planned further modeling after P0/P1/P2
collection. Current code has collection, history, captured signals, heuristic
candidate ranking and the dark P3 model, deep-dive job, narrator and
forward-grading lane in the table above. None of it reaches a user.
Production's nightly audit grades IPO-lane rows (4 on 1 October 2026; section
1), and they stay out of every rendered report until the visibility gate is
judged. A validated IPO
application/allotment or listing-gain predictor is therefore still not
established, and is not part of the September remediation scope.

## 9. Scheduled jobs and event hooks

Source: [scheduler.py](../services/scheduler/python/scheduler.py).
These are in-process APScheduler jobs, not separate OS cron jobs. There are
**28 possible job IDs**, including three IPO jobs. Registration depends on gates
and valid cron configuration; registration alone is not execution.
All times are **Asia/Kolkata (IST)** defaults.

| Job ID | Schedule | Work / condition |
|---|---|---|
| `provider_budget_read` | Daily 06:25 | OpenRouter's `GET /key` with the normal key, and Serper's `GET /account` with `SERPER_API_KEY`, once each, 10 s: what is left, into `telemetry.db`'s `budget_readings`; one owner notice a day per provider when it runs low (section 10); `provider_budget` gate. |
| `ops_watchdog` | Daily 06:30 | Milestones/checks/configured prep, and an alert for any production watch with a violation (section 10); watchdog gate. |
| `macro_daily_news` | Mon–Fri 07:30 | Policy/RBI feed; macro-news gate. |
| `ipo_refresh_am` | Daily 08:00 | Calendar/bids/snapshots; IPO gate. |
| `company_events_am` | Mon–Fri 08:15 | Company-event feed (section 4): overnight filings, disclosures and news; events gate; skips NSE holidays. |
| `preopen_shock_check` | Mon–Fri 08:45 | Shock/reforecast; feature/calendar checks in handler. |
| `morning_brief` | Mon–Fri 08:50 | Brief assembly/delivery; delivery gate. |
| `macro_market_news` | Mon–Fri 09:00, 12:00, 15:00 | Intraday macro feed; macro-news gate. |
| `rl_daily_review` | Mon–Fri 16:30 | Previous trading session; configured feedback cron. |
| `ipo_refresh_pm` | Daily 17:45 | Evening IPO update before Sunday weekly review; IPO gate. |
| `company_events_pm` | Mon–Fri 18:30 | Company-event feed: the day's filings, disclosures and news, after the close and the 16:30 review; events gate; skips NSE holidays. |
| `ipo_deep_dive` | Daily 19:00 | T−1 IPO research + post-close re-read into the dark verdict store; IPO gate. |
| `bhavcopy_daily_sync` | Mon–Fri 19:00 | Official EOD cache, then NSE's corporate-action list for every stored session (`data/discovery/corporate_actions.json`, the price view's ratios, section 8), then the settled close of every held stock of every account (FIX-101); discovery gate. |
| `guest_book_daily` | Mon–Fri 20:00 | A guest book's day (a second paper portfolio, marked by `guest_book.json` beside it, that trades by the main book's switches and never changes the main book's inputs). It reads `failed` and runs nothing unless the main book's run of that day has ended. Then, for the stocks the main book's reviews do not cover daily, all in stores of their own (`portfolio.guest_data_dir`): company events, the review of the last session, this month's forecast where missing; none starts after `portfolio.guest_review_budget_minutes` (120). Then the portfolio pipeline for the guest books alone ([guest_book.py](../services/scheduler/python/guest_book.py)). No switch: with no guest book it is skipped. [open_guest_book.py](../scripts/ops/open_guest_book.py) opens one; how, and how it ends: section 6, "A guest book". |
| `atlas_universe_recompute` | Daily 23:00 | Demand/cadence; no-op if Atlas disabled. |
| `atlas_cost_rollup` | Daily 23:15 | Cost aggregation; Atlas gate in handler. |
| `atlas_retention` | Daily 23:20 | Retention; Atlas gate in handler. |
| `data_backup_nightly` | Daily 23:30 | Archive with manifest, restore drill, local rotation, encrypted off-site copy when configured, then the run logs' closed months to the bucket (DATA-3); nothing is emailed; the status feeds the watchdog (section 10). |
| `audit_nightly` | Daily 23:45 | Matured outcome grading/breach reports; audit gate. A breach is told when it starts, when it changes (its severity, or its figure moved a step: hit rate 5 points, lag 5pp, news-blind 10 points, spread 1pp) and when it ends (a fifth of a step past its limit), not every night; what was last told is in `data/audit_breach_state.json`, kept only for a message delivered or queued. Then each idea and holding graded so far against the index of companies its size (NSE's index lists weekly and the closes it lacks, about a call per index a night; section 7). |
| `ledger_cleanup_weekly` | Monday 03:30 | Stale-lesson cleanup. |
| `event_ingest_weekly` | Saturday 10:00 | Dossier events; event-ingest gate. |
| `research_loop_weekly` | Saturday 11:00 | Open company questions; research-loop gate. |
| `discovery_weekly` | Saturday 12:30 | Insider trades/screen/deep dives/shelf/paper; discovery gate. |
| `weekly_review` | Sunday 18:00 | Results scorecard, portfolio summary, index watch; delivery gate. |
| `watch_report` | Sunday 20:00 | One owner-only report on every open production watch, also written to `data/ops/watch_report.json` (section 10); watchdog gate. |
| `scorecard_monthly` | Calendar first 02:00 | The money-side audit of the record to date, mailed; with `rl.learning_diagnostics_enabled`, the scorecard and learning evidence too; scorecard gate. |
| `rl_monthly_forecast` | Calendar first 09:00 | Forecast envelopes. |
| `rl_calendar_update` | December 31 23:00 | Next year's NSE holidays into `data/nse_holidays.json`. When NSE has no list yet, only the fixed national dates are added and the run is `partial`. The calendar merges the file with the built-in list (2025 to 2027), so the job cannot drop a built-in date; a year with fixed dates only logs a warning. |

Startup self-heal, the post-review portfolio/digest hook and the outbox drainer
are **not additional cron jobs**. An 08:50 brief is not guaranteed to wait for
an unfinished 08:45 shock check. Close clock times are not dependencies. HTTP
202 from a manual trigger means accepted for background work, not finished.

### A job that was missed

The job list is in memory, so a new scheduler (after a deploy, a takeover or a
stop) plans from now and knows nothing of a job that fell due before it.
`services/scheduler/python/catch_up.py` looks once, before that scheduler
starts, at the time since the last one was seen running:

| The job | What happens |
|---|---|
| fell due, never started, is inside its misfire grace and on its own day | runs once, at once, as a late run of its due time |
| fell due, never started, is too late | is not run; the owner gets one critical notice with its time and the reason |
| started, whatever became of it | is never run again; one that a stop cut is named in the notice |

Example: a deploy stops the app at 16:29 and it is back at 16:36. The 16:30
review never started, so it runs at 16:36, and tomorrow's at 16:30 as always. Had
it been back at 17:45, past the review's hour of grace, the owner would read
"rl_daily_review was due at 16:30 while the app was away, and is not run".

A second brief, or a second review that trades, is worse than a missed one, so
every doubt ends in "not run, told":

1. **The record of starts** (section 3). The job's wrapper writes a job's start
   before the job does anything. When the record is missing, cannot be read whole
   or cannot be written, nothing is caught up.
2. **One due time starts once.** The wrapper asks the record again when the run
   begins, and refuses a due time that has started. It also refuses every start
   once the app was asked to stop; that run then counts as missed.
3. **A run by hand** since the due time: a `job_runs` row, or that day's stored
   brief, weekly review or discovery screen. If this cannot be looked up, the job
   is not run. A run by hand that is still going cannot be seen.

The outbox does not stop a second brief: its key holds the text, and a brief
built again has other words. The main portfolio has one more barrier of its own:
the autopilot runs no day at or before `last_autopilot_run`.

It covers the critical jobs (`ops.witness.checks`) and those of
`scheduler.catch_up.also` (`guest_book_daily`, `discovery_weekly`), which decide
buys. Another missed job is a line in the log and waits for its next time; the
monthly forecast is made by the self-heal. `scheduler.catch_up.enabled: false`
turns all of this off. When to push, and which changes deploy:
[the status runbook](modules/M12-status-runbook.md#what-a-push-deploys-and-when-to-push).

### Job outcomes

Every job is registered through one wrapper
([job_runs.py](../services/scheduler/python/job_runs.py)), so every run is
recorded, and `JOB_IDS` lists the 28 ids (a test fails for a registered job
outside it or not wrapped). The job returns its outcome; the wrapper records
it with `record_job_run` ([job_outcomes.py](../services/data/stores/job_outcomes.py)):

- one row in `telemetry.db`'s `job_runs`, which survives redeploys;
- the job's entry in the last-run view, `data/scheduler_job_outcomes.json`,
  which `GET /scheduler/status` serves as `last_runs`, one key per job id
  (`null` for a job with no recorded run).

A run's status is one of four words:

| Status | Means | Example |
|---|---|---|
| ok | It did what was due | 5 of 5 briefs built |
| partial | It finished, short of what was due | The IPO refresh read 0 of 5 bid ladders |
| failed | It raised, or produced nothing that was due | The monthly forecast built no envelope |
| skipped_by_gate | Its switch, the trading calendar or an empty list stopped it | `company_events_am` on an NSE holiday |

- `expected` and `produced` are small counts named by their unit
  (`{"reviews": 16}`); a job with nothing it can fall short of has only
  `produced`. `note` says what is missing, in at most 300 characters.
- `scheduled_for` is the cron time the run belongs to, within the job's
  misfire grace; a run no fire time explains (a manual run) has none.
- A daily review run by hand is recorded as an `rl_daily_review` run with no
  `scheduled_for`, one per session it reviewed, its note starting `manual:`
  and the route or `startup self-heal` (see the daily-review outcomes below;
  [review_runs.py](../services/scheduler/python/review_runs.py)).
- `deploy_id` and `git_sha` are Railway's `RAILWAY_DEPLOYMENT_ID` and
  `RAILWAY_GIT_COMMIT_SHA`; empty off Railway.
- A job that raises is recorded `failed` with its error class, then raises
  again, so the crash alert still fires. A failed write, of the row or of the
  view, never breaks the job; each is written even when the other cannot be.
- A failed run with no detail of its own (a job that raised) keeps the
  earlier run's `detail` in the view, with `detail_from`, the start of the
  run it came from; the daily review's next run of the session merges with it.
- The view is written under a thread lock and a file lock
  (`scheduler_job_outcomes.json.lock`): a manual review run may write from the
  API-only worker while the scheduler writes from the primary.
- The wrapper's before- and after-run hooks are the outside witness's start
  and result pings (`core/ops/witness.py`): queued for the jobs in
  `ops.witness.checks`, sent on the witness's own thread, off until
  `HC_PING_KEY` is set. A second after-run hook queues the watchdog's checks
  for that job (section 10, "silent degradation").
- The monthly forecast names each ticker it withheld (its analysis abstained
  or scored nothing): it has no envelope until next month's run or a
  restart's self-heal. Its reviews use last month's rows while they last, then
  skip, and its ADDs stay blocked.
- The backup is `partial` when a file could not be archived (named in the
  note and counted as `files_not_archived`), or when an off-site target is
  configured and the copy was not confirmed; with no target, the local
  archive is the whole job.

**Limits.** A helper that swallows its own failure and returns a normal
result is read as that result (for example the cost rollup after its first
query). Of the manual runs, only the daily review's are recorded:
`POST /scheduler/forecast`, the portfolio route's own pipeline run and the
CLI's `daily-review` (`run_schedule.py`, the automobile store only) are not.

### Daily-review outcomes

A review that does not raise has not necessarily produced feedback. Counting
it as output once recorded `produced=20`, `expected=20` and `pipeline_ok=true`
on a day when WELCORP returned `no_envelope` and only 19 feedback rows
existed. [review_outcomes.py](../core/intelligence/rl/workflows/review_outcomes.py)
therefore gives each enabled ticker exactly one outcome:

- `completed`: the review wrote its feedback entry;
- `degraded`: it wrote its feedback entry on an input the data gate would have
  stopped, as `record` mode lists them. A graded row with unknown provenance
  reads `degraded`;
- `data_gated`: the gate stopped it before any write (`enforce` mode);
- `skipped`: no envelope, no forecast row for the session, no close, or no
  analysis (`no_analysis`: the session's re-analysis scored nothing, section 4);
- `failed`: it raised, returned a malformed result (an unknown status, or a
  result for another ticker or date), or was still running when the harvest
  budget ran out (`timeout`: it may still write its feedback later), or had
  not started then (`not started`: it is cancelled and never runs).

Only `completed` and `degraded` are output (`produced`), so a skip, a gate stop
or a failure fires the zero- or partial-output alert, which names the tickers
and why.

**Example:** 20 tickers, and WELCORP has no envelope. The record reads 19 of
20, `status: partial` and `missing: {WELCORP: "skipped: no_envelope"}`. The
alert says "completed 19/20 — missing: skipped no_envelope: WELCORP".

- Required work (the distinct enabled tickers) and attempted work are counted
  separately. Disabled tickers are listed as `excluded`, and a duplicate entry
  is reviewed once and listed under `duplicates`. A symbol listed twice, once
  disabled, is reviewed, so it is not `excluded`.
- The day after a weekday NSE holiday reviews the same session again: Fri 2 Oct
  and Mon 5 Oct both review Thu 1 Oct. The second run merges with the first,
  so attempts add up and completion does not. A ticker whose earlier run wrote
  its feedback stays output even if the rerun fails.
- A review run by hand merges the same way: `POST /scheduler/daily-review`
  and `POST /scheduler/backfill` (which then run the portfolio pipeline for
  their last date) and the startup self-heal (no pipeline). Each session it
  reviewed is one run; the tickers it did not review keep their standing
  outcome. **Example:** Fri's run fails B (2 of 3); the owner reruns B and it
  completes (3 of 3); Mon's run of the same session fails B again, and B's
  feedback from the rerun stands, so no partial alert fires. A rerun of an
  older session than the view holds writes its history row only, so the next
  scheduled run still finds the latest session.
- `status` is `ok`, `partial`, `failed` or `empty` (every ticker disabled).
  `pipeline_ok` is true only when the portfolio pipeline returned a well-formed
  `completed` and no required review failed; `pipeline_status` says what the
  pipeline itself did. The run's own status is the same word, except that
  `empty` is `skipped_by_gate` (the managed list stopped it).
- The pipeline catches each holding's failure and still returns `completed`.
  It now counts them: `holdings` (due for advice), `not_advised` (each holding
  with no close for the session, or whose advisor call raised, with why),
  `actions_unread` (each position left alone because its corporate actions could
  not be read, section 6) and
  `steps_failed` (users whose autopilot or value point raised). Any of these
  makes `pipeline_status` `partial`, and the run `partial`, with
  `pipeline_shortfall` naming them. **Example:** a user has 5 holdings and
  every advisor call raises; the note reads "pipeline partial: 5 of 5
  holding(s) not advised (advisor RuntimeError: …)". The digest, delivery,
  reconciliation and plain-words steps are not counted: their failure costs
  words, not a decision.
- The record is the `detail` of `rl_daily_review`'s entry in the last-run view.
  It keeps the legacy fields and adds `by_ticker`, with each ticker's outcome,
  reason and attempts.
- An earlier record of the same session that cannot be merged (a field of the
  wrong type) is logged, and the run is counted alone; the alerts and the
  portfolio pipeline still run.

**Limits.** The learning side of a rerun is not yet idempotent. A manual
rerun and the 16:30 run of the same session at the same moment can each
miss the other's merge (the file lock guards the write, not the merge).
Nothing in the watchdog reads this record, and a pipeline `partial` sends no
alert; the review's logged failures reach the operations backlog (section 10)
as log lines. The job itself alerts on a session that reviewed none or only
some of its stocks, and the watchdog on a run that never happened (SA-034).
**Planned:** idempotent learning updates (SA-015).

## 10. Delivery, interface, identity and operations

### Delivery

[Briefs](../core/delivery/brief.py), [weekly reviews](../core/delivery/weekly.py)
and digests persist independently of transport.

A browser turns push on by sending its subscription to `/delivery/push/subscribe`.
Its `endpoint` is a URL the server will later POST to, so only an https URL on a
browser's push service is stored (Google's, Mozilla's, Apple's and Windows';
`core/delivery/channels.py`, FIX-067); any other is refused with 422 and the app
does not show alerts as on.

The brief opens with the account's own companies, then the market. The text,
the HTML email and the Inbox show one order (`SECTION_ORDER`): the headline
and the portfolio, **Your stocks**, holdings needing attention, Before the
open, market news, market conditions, ideas, IPOs and lock-in expiries.

**Your stocks** lists the company events of section 4 published since the
previous brief (the same floor as market news, below) for the account's
holdings, then its watchlist, then the shelf's active ideas. Holdings come
first, by materiality and then by the holding's share of the book, and there
are at most 8 lines (`delivery.brief_max_company_items`). A routine filing
(`low`; `delivery.brief_company_min_materiality`) takes no line, nor does an
event with no publication date or one dated after the brief. Events of one
company, type and day share a line, led by the most material, a filing before
news, and the line says how many related items it stands for. Each line gives
the company, the type, the day and what happened. A holding's line adds one
clause from its own investment case (section 6), written by code: "Against
the case: <pillar>" when the case records the event as challenging that
pillar, or the event is negative, of medium or high materiality and in a
category the pillar watches (results test every pillar); "Bears on the case:
<pillar>" for any other event in such a category. The holdings with nothing
new share one line ("No news on your other 7 holdings."), lines over the cap
are counted, and the holdings' results due within 3 days follow.

An event shown in one of the account's last 5 briefs is not shown again: the
same event, or a news article on the same company, type and day as a shown
line (another outlet's copy). A filing is never hidden by another one, and a
later stage worded alike ("proposes" a dividend, then "declares" it) is
another event on another day, so it is shown. The brief JSON's `your_stocks`
keeps each line's event ids, the counts of what was left out and why, and the
feed run it read. When the feed is off, its store cannot be read, or no feed
run started after the previous brief (a run that failed as a whole does not
count), the section says it is unavailable and why, and never "no news". A
stock whose events cannot be read is named, and a partial run is said.
Holdings, watchlist and cases come from the account's own folder; events and
shelf ideas are shared market facts, so one account's brief never names
another account's stocks.

The headline opens with the top company line, written by code. One call to
`advisor.narrate_model` writes the rest (the theme and the portfolio's
posture) and a note on each market news item, from the account's own facts
and the market's. Its answer is checked as an explanation's company sentence
is (section 6): no banned word or code, no "advice", at most 3 sentences, and
every number, in digits or in words, one of the facts'. A summary that fails
gives way to the fallback text, a note that fails is dropped, and the brief
JSON's `narration` records the model and any rejection.

The market news section reads only the macro cache's HIGH items, fed by
four generic news searches. The macro reviewer rates company news MEDIUM, so a
held company's news never appears there. An item is overnight news only if it
was **published** on or after the previous brief's date. The publish date is
the IST calendar date, so 20:00 UTC on Tuesday counts as Wednesday. The floor
is the previous trading day for a user's first brief, and never more than 4
days back after a gap. The [fetcher](../services/background/macro_news_fetcher.py)
stores an unreadable or future date as empty, never as today, and such an
item is never shown. It leaves out a headline whose link is a Google redirect
(event feed, step 5), because the cache tells items apart by URL, and logs
how many.

Each shown item stores a story key: its URLs (normalised, including those of
items merged into it), and the salient entities and figures of its headline.
A candidate
that matches anything in the user's last 5 briefs is suppressed: the same URL
always matches. A different URL matches when it shares at least 3 entities,
no more than a third of its own entities are new, and it carries no figure the
shown one lacked ("6.0%" and "6%" are one figure). So a reworded copy is
dropped, but a follow-up is shown when it names new entities or a new figure:
a rate cut after a hold, a notification after an announcement, or the rupee at
97.2 after 96.5.

The known limits: a follow-up that changes only the action of an otherwise
identical headline, with no new figure, reads as a repeat for up to 5 briefs
("approves" to "withdraws", or "plans to cut" to "cuts"). And after 24 hours
Google gives an article's age in whole days, which the fetcher dates at the
newest day that age allows, so an article first seen at "1 day ago" can be up
to two days old; it is shown once. Briefs dated the run's
own day are not history, so a same-day rerun shows the same items. The newest
items fill the 3 places. The brief JSON's `overnight_filter` records the floor
and the counts of candidates, undated, stale, repeated and shown items.
Chat's macro context, its `get_macro_news` tool and the daily review's macro
fallback apply the same publish-date rule (today or yesterday; the reviewed
day or the day before).

"Before the open" lists S&P 500, Nasdaq Composite, Nikkei 225, Hang Seng,
Brent, USD/INR and the US 10-year yield from Yahoo daily bars
([get_overnight_markets](../services/data/fetchers/macro.py), fetched once per
run). Each figure shows its change on the previous session and its as-of date
in the exchange's own zone:

- a US figure is the last session before the brief's day;
- Nikkei and Hang Seng appear only when they traded that day;
- nothing dated after the brief is used, and no weekend-dated bar (Yahoo
  carries weekend quotes for USD/INR, which does not trade then).

A failed, stale (over 4 days) or implausible figure is named "unavailable"
and shows no number. GIFT Nifty is not shown: no reliable free source. The
Inbox renders the server's sentences.

The weekly review opens with the week's results scorecard (section 7): red
flags first, then closed trades, sales graded by the nightly auditor, exit
reasons, the Nifty comparison, breadth and holding period. The email is plain
text; the Inbox weekly screen renders the same sentences.
[Channels](../core/delivery/channels.py) send email and web push. Email has two
transports: SMTP (STARTTLS) and the HTTPS Resend API. `EMAIL_TRANSPORT` in
[settings](../src/backend/shared/config/settings/base.py) defaults to `auto`,
which uses Resend only when `RESEND_API_KEY` is set and SMTP otherwise;
`resend` or `smtp` forces one. The repository's `delivery.email_enabled` is
`false`; the `DELIVERY_EMAIL_ENABLED` environment variable overrides it.

When its Atlas path is active, [outbox.py](../core/delivery/outbox.py) holds
one row per message and channel, and a drainer in the singleton owner sends
each row. Stored, queued, transport-accepted, received and read are separate
states; the code observes only the first three. A row's stored status
`delivered` means the transport accepted it.

**Queued is not delivered (FIX-058).** For a queued message `deliver()` answers
`delivered: false` with the number of rows and their ids. The sent-alerts log
records such an alert as `delivered: null, queued: true` with those ids, and
the brief, review and watch-report job rows carry a `queued` count. Whether it
was sent is the rows' final state. While a row is queued, sending or accepted,
the same alert (user, date, kind, symbol) is not emitted again. When every row
died unsent, the next emit of that alert queues it once more, as new rows, and
never a third time; the Inbox lists it once. A row that died as "unknown
outcome", or one whose last Resend request got no answer, blocks the second
try, because the message may have arrived. For
example, an account with no push subscription and a rejected mail login: both
rows die; if the same alert is raised again that day it is queued once more,
and a third raise sends nothing. An alert raised only once is not tried again,
and neither is a brief, review or EOD digest.

[Alerts](../core/delivery/alerts.py) are sent as one bundled message per user,
deduplicated by user, date, kind and symbol in one sent-log, and listed in the
Inbox. Who receives an alert depends on what it is about:

- **Operator notices** concern the system's own health: watchdog milestones
  and invariants, the production watches (a violation, and the Sunday report),
  an LLM failure streak, the first model call of a day refused for credits, a
  job that crashed or produced too
  little, a verification-audit breach, ledger drift, a quarantined portfolio
  file, the universe budget governor and an Atlas ETL quarantine. Two of them
  name a user's id. They go to the owner alone: every `users.db` account whose
  role is `owner`, or the default user when there is no such account, and a
  failed lookup also falls back to the default user. The owner account, made
  with the operator's one-time code, takes the default portfolio id, so that is
  normally one account. For example, when
  the 06:30 watchdog finds the backup not confirmed off-site, the owner's phone
  and laptop each get a push and the owner's mailbox gets one email; an invited
  member's phone gets nothing, and the member's Inbox does not list it.
- **Market notices** (discovery shelf adds, an index change to a shelf idea
  and the pre-open shock re-forecast) go to every account with a push
  subscription and to the default user, each email to the account's own
  address.
- **An account's own alerts** go to that account: advisor escalations,
  lock-in expiries, and an index change to a stock the account holds or
  watches. The [weekly index check](../core/delivery/index_watch.py) sends
  each account one notice with its own stocks and never names another
  account's. A shelf idea that the account also holds arrives once: with the
  shelf's notice, or in the account's own notice when the shelf's notice did
  not include the account (it has no push subscription and is not the default
  user). If an account's portfolio cannot be read, that run skips its index
  changes rather than sending them to anyone else. For example, when a stock
  that only the owner watches leaves the NIFTY 50, the owner is told and a
  member is not; if the stock were a shelf idea, both would be.

The Inbox's Alerts tab (`GET /delivery/alerts`) lists only the caller's own
records; a record written without a user id belongs to the default user. A
unit test classifies every caller of the alert functions into these three
groups, so a new caller fails until it is placed.

### Delivery contract

Every transport returns one result: whether it accepted the message, why not,
whether a retry can help, and any wait the provider asked for. The drainer
acts on it:

- **Accepted is not received.** SMTP 250, a Resend 2xx and a push service's
  201 are acceptance. The row records the transport in `accepted_by`, with
  Resend's message id, which the owner can look up in the Resend dashboard.
  No receipt, bounce or display is observed.
- **Transient failures retry.** A network error before anything was sent (for
  push, only a connection that was never made: refused, a failed DNS lookup or
  a connect timeout), an SMTP 4xx reply, or HTTP 429 or 5xx: the row retries
  after 1, 5, 30 and 120 minutes (the configured backoff, FIX-058), or later if
  the provider's `Retry-After` asks for more (capped at 6 hours). After 5
  attempts, about 2.6 hours after the first, it is dead-lettered as "retries
  exhausted". For example, a mail server down from 08:50 to 10:50 still gets
  the morning brief out at about 11:26.
- **Permanent failures stop at once.** A rejected login, an SMTP 5xx reply,
  Resend 400/401/403/422, a disabled or unconfigured channel, no push
  subscription, or no address for the account: one attempt, then a dead letter
  whose reason names what to check. For example, a Gmail 535 reads "check
  SMTP_USER and SMTP_PASSWORD (Gmail needs an app password)".
- **At most once.** When the outcome is unknown, the row is dead-lettered as
  "unknown outcome" and never re-sent: the SMTP connection dropped inside the
  send; a push failed in any way other than an HTTP status or a connection
  that was never made (a read timeout, or the connection dropping after the
  request was sent, when the push service may already have stored it); or the
  process stopped while the row was `sending`. SMTP and web push cannot
  deduplicate a repeat. So if one of an account's phones gives an unknown
  outcome, the row stops for all of them, and a phone whose push service
  answered 5xx loses that notification, visibly, as a dead letter.
  Email over Resend carries a per-row `Idempotency-Key`, which Resend keeps for
  24 hours, so its timed-out requests do retry without a second email. A
  `sending` row counts as abandoned after 60 minutes; a younger one may belong
  to the old container during a deploy.
- **Recipient isolation.** `resolve_recipient()` returns the owning account's
  address from `users.db`. `DELIVERY_EMAIL_TO` is used only on the single-user
  path: no user id, or the default portfolio id. For any other account, a
  failed lookup retries and a missing address dead-letters; neither reaches the
  owner. The inline path (Atlas off, or the outbox unreachable) follows the
  same rule.
- **Redaction.** Reasons and log lines mask email addresses, URL paths (a push
  endpoint is a bearer capability) and the configured secrets.
- **Push TTL.** Pushes carry a 12-hour TTL (`delivery.push_ttl_seconds`).
  pywebpush's default of 0 lets a push service drop a notification for a phone
  that is offline when it arrives. This comes from reading the library; its
  effect on what users saw was not measured.
- **Visibility.** `GET /delivery/outbox` (owner session or machine key) returns
  counts per channel and status, with `delivered` shown as `accepted`; the
  newest dead letters and retrying rows with their reasons; and the last
  acceptance per channel. It states that user receipt is not observable, and it
  carries no payload, address or user id: a dead letter for an account with no
  address reads "no email on file for this account", and its row id identifies
  it.
- **History.** Nightly retention deletes accepted rows after 30 days. Dead
  letters stay for 180 days; after 30 days only their payload is cleared.

The monthly email (the audit; with the learning diagnostics on, the Learning
Evidence report with it) is sent directly, not through the outbox, so it gets
no retry and no dead letter; a failure is logged with its reason.
The watchdog's Sunday heartbeat is an owner notice like any other (Inbox, push,
email); a run whose heartbeat no channel could take is recorded `partial`.

**The watchdog watches delivery (FIX-057).** At 06:30 it names to the owner, in
words: an email or push channel with at least `watchdog.outbox_dead_rows` (2)
messages dead since the last one that went out, or one waiting over
`watchdog.outbox_waiting_minutes` (180, above the retry window); and a morning brief (trading days) or
Sunday review with no recorded run `watchdog.delivery_job_grace_hours` (3) after
its time. A channel is told once, then weekly, and "resolved" when it sends
again. A member with no push subscription or no email on file is not a failing
channel; the owner's own is. A witness outside the app for missed
jobs is built and off until `HC_PING_KEY` is set: each job in
`ops.witness.checks` pings Healthchecks.io at its start and end, and
Healthchecks.io messages the owner on Discord when a ping is missing or says
the run failed ([runbook](modules/M12-witness-runbook.md)).

**The watchdog watches for silent degradation.** The same 06:30 run, with every
threshold under `watchdog.degradation` in `config.yaml`, names:

- a daily review, nightly backup, IPO refresh or IPO deep dive that was due and
  left no run (3 hours' grace);
- an IPO refresh that read fewer than half the bid ladders it asked for, and an
  open issue whose book has not been captured for 2 trading-day refreshes (an
  answer with no bid figures is not a capture);
- an outside source with at least 5 calls since yesterday of which fewer than
  half worked (email and push are left to the delivery checks while the outbox
  runs);
- Tavily searches at 80% of 500 a month, which is the free plan's 1,000
  credits at 2 a search (Serper is a prepaid pack, warned by its balance);
- a paid balance that cannot be read: unknown, never zero;
- a kind of warning logged for the first time in the last 48 hours: the part
  of the code, the error type and when, never the message. One part of the code
  with one error type is told once, however its message is worded; the
  watchdog's own warnings are left out.

Each is told the first morning, again at once when another job, source or issue
joins it, then weekly, and "resolved" when it clears (a new kind of warning is
told once and just ages out).

**Right after a job**, the checks it can affect run again, on a thread of their
own so the job never waits (`watchdog.degradation.after_job`): after each IPO
refresh, the bid ladders, the captures, the sources and new kinds of warning;
after the daily review, the IPO deep dive and the price sync, the sources; after
the weekly discovery, whether the screen ranked on every signal and whether
NSE's pledge table answered. So a 17:45 refresh that reads no ladder is told at about 17:46, while the issue's
bids are still open. That run tells only a new fault, or a new job, source or
issue of one already told, and writes it into the same record, so 06:30 does not
repeat it; a notice no channel took is not recorded, so a later run tells it.
Recoveries, reminders and checks that cannot answer stay with 06:30.

**Dated production observation.** The September audit recorded email
failures. The cause was identified on 2026-09-21: Railway disables outbound
SMTP on its Hobby plan, and production had logged `[Errno 101] Network is
unreachable` on every send since 2026-07-16. After a plan upgrade and
redeploy, a triggered brief reached the inbox that day. A read-only probe on
2026-09-23 counted, since that redeploy, 8 email rows accepted and 0 dead, and
11 push rows accepted; before 21 Sep, 77 email rows were dead and 77 push rows
accepted. Those counts are provider acceptance, not a measured receipt rate.

Remaining limits:

- Resend's default shared sender (`RESEND_FROM`) delivers only to the Resend
  account owner's address. Per-account email over Resend needs a
  verified-domain sender, which is an owner configuration step, not code.
- When several push subscriptions exist, acceptance by one counts as
  accepted; the others are not retried, so they cannot receive a duplicate.
- Resend deduplicates a key for 24 hours. Retries normally end about 2.6 hours
  after the first send; four waits that a `Retry-After` stretched to the 6-hour
  cap would reach the edge of that window, and a policy with longer waits would lose
  that protection.

### Backups and recovery

The Railway volume is the only home of the trade ledgers, the prediction tree
and the SQLite stores, so a backup must leave the volume and must restore.
Three SQLite stores (`users.db`, `atlas.db` and `chat_sessions.db`) run in WAL
mode and cannot be copied as raw files: restored alone, a raw copy of a fresh
WAL database has no tables at all. On 2026-09-23 the older job built an
8.98 MB zip, its email failed, and the only copy stayed on the volume.

Each night at 23:30 the [backup](../services/data/backup.py) job runs these
steps:

1. **Build.** Every non-cache file under `data/` goes in, except the console
   archive's file for the day being written (it goes in gzipped from the next
   night; section 10). A file is treated as
   SQLite by its header, not its name, and is copied through the backup API;
   `-wal`, `-shm` and `-journal` files are never copied raw. Credential-shaped
   files (`.env`, `*.pem`, `*.key`, `*secret*` and similar) are left out and
   logged. Other files are read until one read sees no size or modification
   change. `MANIFEST.json` inside the zip records each file's size and SHA-256.
   For each database it records `integrity_check`, a schema digest and every
   table's row count, and for each portfolio ledger its row count. A sidecar
   `<archive>.manifest.json` records the zip's own size and SHA-256. The zip is
   built under a `.part` name, so an interrupted run leaves no archive.
   **One bad file does not stop the night.** A database whose snapshot or
   `integrity_check` fails, or a file that cannot be read, is left out, and
   the manifest's `not_archived` list names it with its error (the sidecar
   lists the paths too); every other file still goes in. For example, with
   `atlas.db` malformed, the archive holds the four portfolio ledgers, `users.db`
   and the rest, and names `atlas.db: DatabaseError: database disk image is
   malformed`. Only reading is forgiven: an error while writing the zip, such
   as a full disk, still aborts the whole archive. A file that vanished after
   it was listed is skipped, since it is no longer on the volume.
2. **Drill.** [restore](../services/data/restore.py) restores the archive into a fresh
   temporary directory and recomputes everything the manifest claims. Errors
   mean the copy is not faithful: a missing manifest, a checksum mismatch, a
   corrupt zip, an unexpected or unsafe member, a failed `integrity_check`, or
   a schema or row-count difference. Warnings mean the copy is faithful but
   the data is suspect. The drill also checks ledger continuity. For example,
   Monday's archive holds `transactions.jsonl` at 1,200 bytes, so Tuesday's
   must start with those same 1,200 bytes, because the four portfolio ledgers
   are append-only. If a script rewrote row 3 overnight, Tuesday's drill
   warns "was rewritten"; a ledger that shrank or disappeared warns the same
   way. Older off-site copies still hold the earlier history. Each file the
   manifest lists as not archived is a warning ("atlas.db: NOT archived
   (...)"); a list that names an archived file, names one file twice or
   disagrees with the sidecar is an error. The drill's verdict is then written
   into the archive's sidecar (`drill.ok`).
3. **Off-site.** Only an archive that passed its drill leaves the volume.
   One with a file left out passed (its copy of everything else is
   faithful), so it goes: the ledgers keep a nightly copy off the volume
   while a database waits for repair.
   [offsite](../services/data/offsite.py) encrypts it with AES-256-GCM under
   `BACKUP_ENCRYPTION_KEY` and uploads it to `BACKUP_OFFSITE_TARGET`. That is
   `s3` (any S3-compatible bucket, signed with AWS Signature V4 using only the
   standard library and `requests`) or `dir` (a separately mounted directory,
   refused when it overlaps `data/`). The ciphertext goes first and the
   manifest last; each must read back at its uploaded size. Only then is the
   copy "confirmed". An upload interrupted halfway is never confirmed, and its
   leftover ciphertext is deleted once a newer copy is confirmed. Retention
   is a rota (`rota`, DATA-1): the newest copy of each of the last
   `BACKUP_OFFSITE_KEEP` nights (7 by default; 0 or less keeps all), then one
   a week for 4 weeks, then one a month for 12 months, 23 in all after a
   year. Each copy is whole, so one is enough to restore. For example, in
   March a file that went bad unseen in October can still be taken from
   October's copy. It never touches objects not named like a backup, and
   it deletes a copy's manifest before its ciphertext.
4. **Rotate** the local copies, each with its sidecar: to the newest 3 when
   tonight's off-site copy is confirmed, else to 7, since the volume then
   holds the only new ones (DATA-1). Two older ones are never deleted: the
   newest archive whose drill passed, and the newest that passed with nothing
   left out. Many failed drills in a row therefore cannot delete the last
   good archive, and while a database stays bad the last archive that holds
   its good version is kept. So up to 5, or 9, archives can sit under
   `data/backups/`.
5. **Record** `data/backups/backup_status.json`. A failed drill then raises,
   so the scheduler's job-error alert fires.
6. **Archive** the run logs' closed months (`history.py`, DATA-3), also when
   the backup failed, but then nothing leaves the volume. "Run logs by month"
   below has the rules.
7. **Measure** every store on the volume (`store_sizes.py`, DATA-1), also when
   the backup failed: one row a store in `telemetry.db` `store_sizes`, with
   its bytes, files and rows. "Free space" below says who reads them.

The archive is never emailed. At about 20 MB a night the mail filled the
owner's mailbox, and the owner chose on 17 November 2026 to go without it.
While no off-site target is configured, the local copies (7, at most 9) are
therefore the only copies, and they sit on the volume they protect: they
recover a bad write or a rewritten ledger, not a lost volume. For example, a
deleted Railway volume would then take the paper book's ledger and its
archives together.

**Visibility.** The watchdog invariant `backup_recoverable` reads that status
every morning. It warns when the job has not run for 36 hours, when the drill
failed, when a file could not be archived (daily, naming the file and its
error, until it is repaired), when last night's copy was not confirmed (the
reason is scrubbed of secrets), and when the drill flagged a ledger. The job
itself records `partial` and names the file. While no target is configured
it says "No off-site copy has ever been confirmed", **once a week**: the check
asks for that pace itself (`repeat_days=7` on its result). Everything else
still warns daily: a failed drill, a stopped job, a flagged ledger even with
no target, and a half-done setup such as a target without a key. For example,
a reminder on Thursday is followed by silence until the next Thursday. If
Friday's drill fails, Saturday's watchdog warns anyway.

A ledger rewrite is reported on one morning only, because the next night
compares against the rewritten archive. The earlier history then survives
only in the older off-site copies, as long as the rota keeps them.

**Owner configuration (not provisioned by code; set in production since 29
December 2026).** A private bucket and an access key limited to it. An archive
was 63 MB on 30 December. The Railway variables:

- `BACKUP_OFFSITE_TARGET=s3`;
- `BACKUP_S3_ENDPOINT` (a bare `https://` URL), `BACKUP_S3_BUCKET`,
  `BACKUP_S3_REGION` (`auto` by default) and optionally `BACKUP_S3_PREFIX`
  (`stockagent/`);
- `BACKUP_S3_ACCESS_KEY_ID` and `BACKUP_S3_SECRET_ACCESS_KEY`;
- `BACKUP_ENCRYPTION_KEY`, from
  `python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"`.

Keep a second copy of the key outside Railway, for example in a password
manager: without it no off-site copy can ever be read. Setting a Railway
variable redeploys the service.

**Before the key or the bucket is changed**, move the old months of the logs
first. A month that has left the volume has one copy, under `history/` in the
bucket, and it opens only with the key of the night it was written. So fetch
every object there, encrypt it with the new key and put it in the new place
with its index entry (no script does this yet); only then change the variable. A nightly backup needs
none of this: the next night writes a whole new one.

**Restore runbook.** On a machine with the same variables set, run
`python -m services.data.restore fetch --dest <empty directory>` from the
repository root. It downloads the newest confirmed copy (or a named one),
checks the ciphertext against its manifest and decrypts it; a wrong key or one
flipped byte stops it. It then drills the result into `<dir>/restored`. Exit
codes: 0 is clean, 2 is faithful with warnings, 1 is failed.
`python -m services.data.restore drill <archive>` checks a local archive the
same way. Neither ever writes into `data/`: a destination that overlaps it, or
is not empty, is refused. Putting restored files back into a stopped
deployment is a deliberate human step.

**Limits.**

- Each file is a point-in-time copy, but the archive is not one snapshot
  across files. The job runs at 23:30, when no trading job writes.
- A night on which the job never runs, for example because the container
  restarted at 23:30, leaves the newest status 31 hours old at 06:30, under
  the backup check's 36-hour limit. The watchdog's missed-job check names it
  that morning.
- A database left out is repaired by hand, from the newest archive that holds
  it. The off-site rota counts copies, not whole ones: after about a year with
  the same database unrepaired, the last off-site copy of its good version is
  deleted, and only the local one is kept (BACKLOG B-81).
- With no off-site target configured, no copy exists outside the Railway
  volume.
- Credentials live in Railway variables and are not backed up.
- A deleted account's data survives in off-site copies until retention
  removes them (up to a year, by the rota), and in a kept local archive
  while every newer drill fails or a database stays left out.
- Off-site recovery counts as verified only after a recorded `fetch` drill
  against the real bucket. The last was on 31 December 2026: every database
  was readable.

### Interface and chat rendering

The frontend uses React JSX, runtime browser transformation and PWA assets.
Chat uses a streaming tool loop with potentially paid provider calls. Prompt
editing can feed scheduled publishing. These are not inert testing screens.
Bearer sessions, roles and machine-key authentication are implemented;
portfolio identity comes from the authenticated user. Chat's tools follow the
same rule: the brief tool reads only the caller's portfolio and refuses a
request without a valid user id, rather than fall back to the default user
([CHAT_ARCHITECTURE](CHAT_ARCHITECTURE.md) section 2). Some intelligence read
routes remain public.

Sign-in itself is guarded four ways. Production refuses to start while
`AUTH_REQUIRED` is off, because that setting makes every anonymous request the
owner. The owner account is made only with a one-time code that the operator
mints on the machine (`scripts/ops/owner_token.py`): it works once, for 60
minutes, and only while no owner exists, and only its hash is stored, so an
empty or lost `users.db` hands the book to nobody. Wrong passwords are counted
per account (5) and per visitor address (20) over 15 minutes; at the cap the
next try waits, the right password too, with a plain message and
`Retry-After`, until the oldest failure leaves the window. Each try is counted
before its password is checked, under one write lock, so tries sent together
to both workers cannot pass the cap together. The address is the one Railway's
edge names in `X-Real-IP` (the end of its `X-Forwarded-For` changes from one
request to the next); without it, the rightmost public entry of every
`X-Forwarded-For` line; with none, only the account limit applies.
The stored keys are hashes, never an email or an address. A signed-in user
changes the password in Settings with the old one; that ends the account's
other sessions. For example, after five wrong passwords for one email from
five different addresses, the sixth try with the right password is told
"Too many sign-in attempts. Try again in 15 minutes." and signs in after
that. There is no reset by email.

The three reads that can name an account's stocks follow the same rule: with
sign-in required, a request with no session owns nothing. `GET /ui/watchlist`
answers `{"watchlist": [], "tickers": []}`, never the default user's list or
the legacy `data/watchlist.json`, and `GET /ui/bootstrap` sends an empty
`WATCHLIST` and leaves no stock out of its suggestions on account of one. An
invalid or expired token counts as no session in the bootstrap, so the page's
market data still loads and the boot check sends the browser to the sign-in;
on the watchlist it is a 401, as before. `GET /ui/tickers/managed` needs a
session or the machine key, and answers 401 without one. The owner and the
key read every field; a member reads each entry's `sym`, `name`, `sector` and
`enabled` only, never `origin`, `cadence` or `promoted_at`, which say which
stocks a book holds, has held or watches, and since when. For example, a
visitor with no session gets an empty watchlist where the owner's stocks
were, and a member sees a stock the book sold as a managed stock switched
off, but not that it was held or when it joined. The Logs and Analytics
screens, the two that read the managed list, show an empty list on the 401.
With `AUTH_REQUIRED` off, no session is the owner, as on every route.

The server-log routes `GET /ui/logs` and `/ui/logs/stream` are owner-only.
Log lines carry user ids, per-user trade activity and error text, and the
in-memory ring buffer behind both routes redacts nothing. Both therefore take
`require_owner`: the owner's session or the machine key. For example, a member
who opens `/ui/logs?limit=1000` gets 403, and a visitor without a session gets
401. The check runs before the handler, so a refused request never reads the
buffer, and a refused stream never subscribes or sends a line. With
`AUTH_REQUIRED` off, an anonymous request acts as the owner, here as on every
owner route; a member's session is still refused. A browser `EventSource`
cannot send the session header, so the Logs screen
([logs.jsx](../src/frontend/prototypes/logs.jsx)) reads the stream with
`fetch`. On a 401 or 403 it shows a plain message and stops reconnecting, and
it does not open the API-key prompt that other 403s trigger.

Every figure on a member's screen comes from an API answer and carries its
date, or the screen says it is unavailable. For example, at 09:00 IST the home
hero reads "Good morning, Ravi." for the signed-in account, whatever the
phone's time zone. Below it is "Nifty 50 −0.42% on 12 Oct.", from
`/ui/bootstrap`'s `NIFTY50`: the last close, its change on the close before,
and that close's date. When there is none yet the line is left out.

The market figures on Today come from one stored reading for all users
(`data/market/snapshot.json`, FIX-101), so `/ui/bootstrap`, `/ui/tickers` and
`/ui/market/summary` answer without waiting for Yahoo. A reading that is due is
made behind the page: every 5 minutes while the market trades, every 15 from the
close to 19:30, else every 6 hours, and once after each close; one reader at a
time, and a failed read is asked again after a minute. What a read did not bring
keeps its earlier value and date. Each price carries its bar's date (`priceDate`,
`asOf`), the screen writes the date beside any figure that is not today's, and the
hero's "Updated ..." is the time the reading was made. For example, on Tuesday at
09:00 IST the first open shows Monday's prices "on 7 Dec". The index
box reads `/ui/nifty-ranges`, which returns the Nifty 50's closes over the
named calendar span, the last value and its date. The Today and This month
panes state the age of the newest analysis of a shared stock, read as UTC
(the score history stores times without an offset): "Updated 5h ago", then
"Last analysis 2 days ago", with a stale dot past 12 hours. So on a Monday at
09:00 IST, when Friday's 16:30 review made the newest analysis of a shared
stock, Today reads "Last analysis 2 days ago", marked stale; after a Saturday
on which discovery shelved a stock it had just analysed, it reads "Last
analysis 1 day ago". Rows show "—" for a price
the server could not fetch (it arrives as 0), "Not analysed" for a stock with
no analysis, and no move for a sector index that failed. The server sends no
stand-ins: no random sparkline, no generic market drivers, no agent weight
shown as a vote, and chat seeds are questions rather than claims.
`/ui/learnings` returns dated records only. A verdict change is a run whose
verdict differs from the run before it; a re-run with the same verdict is not
one. The route looks through every kept run of each stock the viewer may see
(below) and sends the changes newest first, at most ten, then the latest
forecast misses, at most five. The Portfolio page counts only the changes and lists the misses under
their own heading. Under the count it says that a verdict is the analysis's
view of a stock, not a trade, and points to the trade history and the last
review's buys above it (section 7): a stock can turn BUY without being bought.
A card's text, a thesis cut to 160 characters, ends with "…" where it was cut.
Its "Ask why" opens the chat and sends the card's own question, "Why did the
analysis change OLAELEC's verdict from NEUTRAL to SELL on 20 Nov 2026? Explain
in plain words what changed.", so the answer starts from that stock. The chat's
stock tool (`get_stock_analysis`) returns the recent runs' verdicts and scores,
the latest thesis and the thesis from before the verdict changed. Every other
chat button opens the chat empty. For example, MARUTI turned BUY on 9 Oct, TATAMOTORS SELL on
10 Oct and BOSCHLTD BUY on 13 Oct, and eight other stocks were re-analysed with
the same verdict. The page reads "3 changes in the analysed stocks", BOSCHLTD
first. A full list reads "The 10 most recent changes", because older ones may
have been left out. With no change it reads "No changes of view since 16 Sept":
`since` is the date of the oldest kept run among those stocks. If the score
history cannot be read, the route sends nothing rather than a partial list. A composite-score change is not rupees, so there is no
gain, loss or agreement figure and no templated lesson; realized trade results
are in the portfolio's closed-trade card and the weekly scorecard (section 7). Sample data exists only in demo mode: `?demo=1` loads the invented
values in `src/frontend/prototypes/demo-fixtures.js` under a "Sample data"
banner and makes no market call, and the layout audit uses it. Without
`?demo=1` the browser does not request that file at all.
A failed request never falls back to a sample.

**Score history and who sees which stock.** Every completed analysis writes
one score-history row (`scores.db`) at the orchestrator's single exit, after
the decision gate, with the verdict the run returns. Each entry point ends
there: the 16:30 review, the monthly forecast, discovery deep dives,
`/analyse`, the stream and the chat. A failed write is a warning and never
fails the analysis. The store keeps the newest `SCORE_HISTORY_MAX_ROWS` (90)
runs per stock (older runs move to `score_history_archive`, section 10), and each agent's score as its own reading (`raw`), which
`/ui/bootstrap`'s month votes average (no screen draws them). Because the store also holds stocks that a member
asked about by name, a screen that lists stocks out of it names only:

- the shared stocks: the built-in universe, the managed list (whose names
  `GET /ui/tickers/managed` serves to every signed-in account) and the
  shelf's active ideas;
- the viewer's own holdings and watchlist, on the screens that know the
  viewer.

Home's market panes, the market summary and the sector comparison name shared
stocks only. Portfolio's verdict changes, search by thesis text and the chat's
current verdicts and analysis history add the viewer's own. An anonymous
request while sign-in is required owns nothing, and an unreadable portfolio
adds nothing. In the browser, the verdict changes never outlive their viewer:
signing out (or an expired session) drops the list, so the next account on
the same tab sees none of them even if its own fetch fails, and an answer
that arrives after a sign-out is discarded. A screen keyed by a stock the
viewer names, such as a watchlist row or a ticker's history, needs no filter. A watched stock outside the
built-in universe shows its analysis, without a price. For example, say the
owner holds BEL and a member holds DIXON, and neither is managed or on the
shelf. The member's Portfolio lists DIXON's verdict changes and never BEL's,
and the chat answers the member with DIXON's verdict, not BEL's.

**Screens.** A member's navigation offers four screens: **Today**, **Portfolio**,
**Ideas** and **Ask** (the chat, over the current screen), with Settings and Sign
out in the account menu (the avatar). Ideas reads `GET /discovery/shelf` and lists
the active ideas that both the analysis and the model rate a buy, most confident
first, each with its thesis, the price we would pay (up to the entry band's top) and
the close at or below which we do not buy it (`sizing.entry_check` refuses that day's buy; the idea stays active and is bought once a close is back above the line; the line is set from the stock's price swings at the dive); it writes nothing, and an answer without an
ideas list is "unavailable", never "no ideas". Member copy has none of the internal
words (verdict, conviction, agent take, shelf, regime): the screens use our view,
confidence, ideas and market mood, and the server's audit text (a reason, a rule note)
is reworded on the screen by `window.saPlainWords` (the weekly scorecard's lines, the brief's "Your stocks" and the Alerts tab's cards too) while it stays as stored; the emails and push notices carry the server's words (BACKLOG B-221). Each
holding in Portfolio shows its written case in its opened row (why, what would change our mind,
what happens next): the investment case's `one_line` and `invalidation` from `GET /portfolio/cases` (PR-005; only the case of this buy date; the price line only while no split or bonus has changed the price basis, as it is in the buy day's rupees), the daily review's words (PR-007) for what happens next and for any part the case lacks (the case's `watch_next` only where the review has none); a line under the case says whether the case was written when we bought it or after, and whether the review filled a part. Each table says what its own words mean, in one line under it. The watchlist, and a holding with no daily review, show the research view (`SA_VIEW_MEANINGS`: Buy, Neutral, Sell, Strong; the Buy line says that with autopilot on a watchlist Buy may be bought). The holdings table shows the daily review's actions (`SA_ACTION_MEANINGS`: Hold, Add, Trim, Exit, Switch, Not reviewed), and says that with autopilot on, Add, Trim, Exit and Switch become paper trades. The Portfolio hero's share values are the last valuation's and its line says so: "Valued as of 4 Dec 2026: the share values. Cash, capital added, realized P&L, tax and the holding count are live". Today is the hero (greeting, Nifty line), then
the brief with the digest, the weekly review and the alerts beside it (the
former Inbox; a notification link `#/inbox/<tab>` opens Today on that tab),
then the market tabs (Today's market, This month, Watchlist, Trending) with
the watchlist's Analyse button. There is no Learn page, no "Browse by
category" or "Suggested for you" section, no agent-vote bars and no Tweaks
panel; the server still sends `CATEGORIES`, `SUGGESTIONS` and the month's
`agentVotes`, and no screen draws them. The analysis drawer shows a member the
case (summary, verdict, thesis, drivers, risks); the agents' breakdown and the
conflicts they resolved are the owner's.

Operator tools show only for a session whose `/auth/me` role is `owner`: the
**Operator** menu holds Agents (with the agent tuning: plug, task and weight
controls), Analytics, Logs and RL Monitor. While the role is unknown none
show, and a member sent to an operator screen lands on Today. Their code is
the owner's too: `index.html` loads only the member screens' scripts, and
requests `agents-page.jsx`, `analytics.jsx`, `logs.jsx`, `rl-data.jsx` and
`rl-monitor.jsx` (`SA_OPERATOR_FILES`) once the
role is `owner`; `sw.js` precaches none of them. The agents' task catalogue
lives in `agents-page.jsx`. The app's files come
from the network first (FIX-062): the server sends them with `Cache-Control:
no-cache` and answers 304 when unchanged, `sw.js` uses its cached copy (the
newest it has had) only without a network, on a server error or, for any file
but the page, after 4 s, and a new `VERSION` reopens an open app once, so a
deploy shows on the first open. `index.html` still renders any screen it does
not know as Today, for a cached script of an older version.
The served app is compiled ahead (SA-028). The image's first stage
(`node`, pinned by digest) runs `scripts/frontend/build.mjs`: each `.jsx` file
and the page's inline app script go through the same Babel presets the browser
used and are minified, one file each, in the same order; React's production
build, marked and DOMPurify come from `package-lock.json`, at the versions
`index.html` names, and the build fails when the installed bytes do not match
`index.html`'s integrity hashes. Every script and the stylesheet is served as
`/assets/<name>.<hash of its bytes>`, gzipped, `Cache-Control: immutable` for a
year; `sw.js` answers those from its cache, lists them, and takes a `VERSION`
with the build's hash, so every frontend deploy installs a new worker and
reopens an open app once. A built worker keeps for offline only the page it
installed with all its files. The running image holds no Node, and the served
page asks no other host for code (web fonts still come from Google). A checkout
run locally serves the source folder, compiled in the browser as before. No
Content-Security-Policy is sent yet. Back-out: redeploy the previous image; its
`sw.js` differs, so phones install it and drop the compiled files.

Hiding is not the protection: the server keeps `require_owner` on every
tuning write and on the log reads. The Agents page states the learning mode
beside the weight controls (from `/ui/rl/weights/<ticker>`), and that its
saved weights and task switches are kept for the page only: `PUT
/ui/agents/weights` writes `data/agent_weights.json`, which only `GET
/ui/agents` reads, and `PUT /ui/agents/tasks` writes `data/agent_tasks.json`,
which only `/ui/bootstrap` and `GET /ui/agents/tasks` read; no analysis reads
either (BACKLOG B-25). The RL client still has demo/fallback paths on API
failure, so populated operator charts alone do not prove live data. The
internal UI spec is `src/frontend/UI_SPEC.md`, outside the served folder
(the catch-all serves any file inside it). **Planned:** honest unavailable
states on the remaining screens (SA-024); a public-read and demo-data policy
(SA-032).

Chat replies are untrusted text: the model quotes news snippets and tool
output, and a quoted `<img src=x onerror=…>` passed to the browser as HTML
would run its handler next to the stored bearer token (audit F01).
`renderMd` in [sphere.jsx](../src/frontend/prototypes/sphere.jsx) therefore
delegates to a plain script,
[chat-markdown.js](../src/frontend/prototypes/chat-markdown.js). index.html
loads it after marked 12.0.2 and DOMPurify 3.4.16, both exact versions with SRI
hashes. There are two layers:

- marked shows any raw HTML in a reply as visible text. The chat prompt's
  format rules describe Markdown, but nothing in it forbids HTML, so this
  boundary is the control.
- DOMPurify then keeps only Markdown's own tags. Links must be http(s) and open
  in a new tab with `noopener noreferrer`. Images, styles, classes and event
  attributes are dropped.

For example, a reply quoting `<img src=x onerror=…>` shows that string as
text; bold, lists, code fences, tables and https links still render. If either
library fails to load, the reply is shown as escaped text. The raw parser is
taken off `window`, so an older `sphere.jsx` still cached by the service worker
also falls back to text; the worker's cache version is v8. That bubble is the
client's only HTML sink, and a unit test keeps it so.
`npm run test:frontend` drives the real ChatOverlay in Chromium with hostile
fixtures and no network.

### Observability and the watchdog

Durable logs connect run IDs, tickers, warnings, LLM usage and health. Bundle
call counters are not complete nested-provider/fallback cost accounting.

The watchdog reads [milestones.yaml](../config/milestones.yaml), runs checks,
persists state and may perform configured preparation. Its notices are
operator notices, so they reach only the owner (Delivery, above). A sent
milestone notice is not milestone completion. A `manual_confirmation` milestone has no
signal of its own: it stays pending until its entry is deleted, and after its
deadline it re-sends a critical "LAPSED" notice every 7 days. Each lapsed
milestone is judged, then deleted with its evidence or decision recorded, or
re-dated with a dated reason at the head of its action text. A registry edit
reaches production only on deploy.

#### Production watches (PR-034)

A story is accepted on its tests and then watched in production. Each open
watch is an entry under `watches:` in [milestones.yaml](../config/milestones.yaml)
with the id of its row in STATE's `pending_production_checks`. An entry names
its story, its `since` date (the deploy) and a `deadline`.

- **Coded watches** ([watches.py](../core/ops/watchdog/watches.py)) count
  **occasions** (the feature had a chance to act) and **violations** (it acted
  wrongly) since `since`. Any violation is `failed`. If a file is missing or
  cannot be read, or a record cannot be judged, the watch is `unknown`, never a
  pass. Otherwise `needed` occasions pass and fewer wait. Three exist today: a
  stock the autopilot sold out leaves the managed list (FIX-028), LTIM and
  ZOMATO are priced from their new codes (FIX-019), and an index-change notice
  reaches only accounts with a stake in the stock, or a shelf idea's notice
  (FIX-009). Example: an autopilot sale on 2 Dec empties a holding. If ABC's
  managed entry is still enabled while no account holds or watches it, FIX-028's
  watch reads `1 left on the managed list (ABC), FAILED`.
- **Manual watches** (`manual_confirmation`) are closed by a person. `needs:
  eyes` is something the owner looks at on a screen (the action names the guide
  case); `needs: read` is a read of production by a session, whose command and
  pass rule are in the STATE row.
- **Daily (06:30).** The watchdog speaks about a watch only for a violation: a
  critical notice the first morning, then every 7 days while the entry stays. A
  waiting, unreadable or manual watch sends nothing.
- **Sunday (20:00).** [report.py](../core/ops/watchdog/report.py) sends the
  owner one message: `Production watches: 21 passed, 14 waiting, 2 need your
  eyes, 1 failed` (plus how many could not be read or are past their deadline),
  then one line for each open watch, failures and overdue ones first because a
  push shows only the first 1,500 characters. A passed watch is named in one
  delivered report and then no more. The message also gives the share of miss
  factors the last 7 days' daily reviews dropped as malformed
  (`data/logs/miss_factors.jsonl`). A watch past its deadline asks for a
  decision: extend it with a reason, or close it. The same content is written to
  `data/ops/watch_report.json`. Both hold counts, dates and stock symbols only,
  never an account id, an email address or a line from a data file.
- **Recording.** The week's first "continue" records the report (AGENTS.md,
  step 1): a pass becomes `verified` in STATE, a fail becomes a fix card or a
  backlog entry, and the watch's entry and its row leave in the same commit.
- **The guard.** [check_watches.py](../scripts/ci/check_watches.py), a step of
  CI's guards job, fails when a `done` story has neither a watch nor a final
  production status (`verified`, `not_applicable`, `passed`, `closed`, or
  `failed` with its backlog entry named), or when STATE's open rows and the
  watch list differ.

The report reaches the owner only after a deploy carries its entries; the
`registry_is_current` check warns when the deployed list is behind `main`.

#### Provider balance (SA-035)

OpenRouter is read first; Serper, the search provider, is read the same way
(below). In September the OpenRouter balance fell to $0.97 and nothing read it: large
requests were refused (402) while small ones went through, so the alert for
ten failures in a row never fired. The `provider_budget_read` job
([provider_budget.py](../core/ops/provider_budget.py)) reads the key's own
figures every day at 06:25 IST, before the 06:30 watchdog and the day's model
calls.

- **The read.** `GET {OPENROUTER_BASE_URL}/key` with the normal API key
  (owner decision D3): `limit`, `limit_remaining` and `limit_reset`; the key's
  all-time `usage` and the UTC day's, week's and month's. A workspace budget
  that binds the key tighter (`effective_budget`) is used instead. The account
  balance (`GET /credits`) needs a management key, which must never be stored
  in production, so it is not read.
- **Never a false zero.** One attempt with a 10 s timeout, in the job's own
  thread; nothing in the pipeline imports the reader (a test checks this). A
  read that fails, times out, is refused or malformed, or has no key to send
  (the placeholder counts as none), is `dark`: its remaining is unknown, never
  $0, and the job's run is `failed` with the error class (`timeout`,
  `network`, `http_401`, `malformed`, `no_key`). A key with **no limit**
  reads `ok` with remaining unknown: set a monthly limit on the production
  key (D3) for a warning to be possible.
- **Spend and runway.** Spend per day is the key's all-time usage over the
  days between `ok` readings at least about a day apart, within 8 days (at
  06:25 IST the UTC day is under an hour old, so `usage_daily` cannot give
  it). A drop in all-time usage is a new key, and the count starts again.
  Runway is what is left divided by that. Example: $9.00, $7.50 and $6.00 left
  with all-time usage $100.00, $101.50 and $103.00 on three mornings is $1.50
  a day and 4.0 days.
- **The owner hears**, at most once a day per level (the alerts layer dedupes
  on date and kind): a warning under `warn_below_usd` ($2) or under
  `warn_below_days` (5) days, critical when nothing is left. The example above
  reads "OpenRouter balance: $6.00 left of the key's $20.00 limit (resets
  monthly), about 4.0 days at $1.50 a day. At $0 model calls are refused (402)
  and the analyses and reviews stop: add credits at
  openrouter.ai/settings/credits, or raise this key's limit at
  openrouter.ai/settings/keys." Unknown never warns.
- **Where it shows.** One `budget_readings` row per read; `GET
  /scheduler/status` returns `provider_budget`: the latest reading with its
  spend and runway, the last `ok` one beside a dark one, `none` before the
  first read. The key travels in the request header only: no log line, row
  or notice holds it, and a transport error is logged by its class alone.

**Serper (step C).** Searches are bought as credits, and the app's own monthly
counter (2,500 by default) is a reporting figure that stops nothing and is not
the account's balance: on 29 Nov 2026 it read 4,249 calls for November while
the account had 29,054 credits.

- **The read.** `GET https://google.serper.dev/account` with `SERPER_API_KEY`
  as `X-API-KEY` returns `balance`, the credits left, and `rateLimit`. Serper's
  own documentation of it was not found; the answer was read in production on
  29 Nov 2026. Two reads five seconds apart gave the same balance, which
  suggests the read costs no credit; a wrong key answered 403 `Unauthorized.`.
- **Never a false zero,** by the rules above: a failed, refused, timed-out or
  malformed read, or no key, is `dark`. An answer without a number `balance`
  is malformed (Serper has no unlimited key). A balance of 0 is a real reading.
- **Spend and runway.** Serper reports no usage, so spend per day is the fall
  of the balance between `ok` readings at least about a day apart, within 8
  days. A rise means credits were bought, and the count starts again from
  there. Runway is the balance divided by the spend.
- **The owner hears,** once a day per level: a warning under
  `warn_below_credits` (1,000) or under `warn_below_days` (7) days, critical at
  0. Example: balances of 1,400, 1,200 and 1,000 on three mornings are 200 a
  day and 5.0 days: "Serper balance: 1,000 credits left, about 5.0 days at 200
  a day. At 0 Serper refuses searches, and the analyses, reviews and company
  news lose its results: buy credits at serper.dev."
- **What it cannot see.** The account answer gives no expiry. Credits that
  lapse show only as a fall of the balance, on the morning after. Nor can it
  tell a large one-off fall (part of the credits lapsing, the key moved to
  another account) from use: for up to 8 days it counts it as spend, so the
  runway reads short and may warn early (BACKLOG B-90).
- **The job's record** counts both readings: `ok` when both were read and
  stored, `partial` when one was (or one was not stored), `failed` when
  neither was read; its note names each one that is unknown and each notice.
  `GET /scheduler/status` `provider_budget` has one entry per provider.

#### Model call failures (SA-035 step B)

Before this step a refused call was logged only as `API error: Error code:
402 ...`, `llm_calls` stored `success` 0 with no reason, the deep dive did not
record its failed calls at all, and any success reset the ten-in-a-row streak:
with a low balance the large calls were refused, the small ones succeeded, and
nothing told the owner.

- **Where.** Every model call goes through one client factory
  ([llm_client.py](../services/clients/llm_client.py)): its clients, and the
  copies `with_options` makes, observe each chat completion
  ([llm_failures.py](../services/clients/llm_failures.py)). The feedback agent,
  which built its own client, now takes it from the factory. The observer
  passes on the same answer or the same exception; its own errors are caught,
  and should a later SDK refuse it, the client works unobserved and says so.
- **The class**, from OpenRouter's documented errors: `credits` (402, the
  in-flight budget form and the "can only afford N" form included; a 403 that
  names a spent key limit or workspace budget, `limit_source`; any message
  saying the credits ran out); `auth` (401, any other 403); `rate_limit`
  (429); `network` (no answer: a timeout, a refused connection, 408, 504);
  `invalid_output` (an answer that cannot be read); `other` (400, 404, 5xx, a
  moderation 403, an answer with no choices). A failure after generation
  started comes back as an HTTP 200 whose body holds the error, which the SDK
  returns as an answer; the observer reads the body and classifies it by the
  error's code.
- **One labelled line** per failed call, ERROR for credits and auth, WARNING
  otherwise: `[llm] CREDITS class=credits status=402 where=status
  model=<model>: <the provider's message> (add credits at
  openrouter.ai/settings/credits, or raise this key's limit at
  openrouter.ai/settings/keys)`. The lower-case `class=` keeps each class its
  own operations-backlog issue. Messages are redacted (no key, no bearer
  token) and cut to 200 characters; an exception that is not the provider's is
  named by its class only.
- **The row.** `llm_calls` gains `error_class` and `status_code` (added to an
  existing database at boot; a row is still written when another worker held
  the lock). A failed call stores the class its caller names (the thesis
  review's unreadable answer is `invalid_output`, with its tokens), else the one
  the observer saw for that call in the same thread or task within two
  minutes, else `other`; a success stores neither. The deep dive, the
  aggregator and the ticker resolution now record their failed calls too, in
  `data/logs/agent_calls.jsonl` and `llm_calls`.
- **The streak** is fed by the observer, once per call, and no longer by
  `record_llm_call`: ten failed calls in a row is ten, whoever records them.
- **The owner hears** at the first call refused for credits on a day (IST): one
  critical notice, sent on its own thread so the refused call returns at
  once, naming the call and the last balance reading. Example: "OpenRouter
  refused a call to qwen/qwen3.7-max for credits (402) at 10:42 IST. Last
  balance reading (06:25 IST 2 Dec): $0.42 left of the key's $20.00 limit."
  It goes on to say that calls needing more than is left fail until credits
  are added or the key's limit is raised. A dark reading is "balance unknown,
  not $0", with the last good one beside it. Later refusals that day send
  nothing (the process remembers the day, `data/ops_alerts_state.json` tells
  the other worker, and the alerts layer's date-and-kind dedupe is the last
  guard). Other classes alert only through the streak.

#### Model requests (SA-025 step A)

`llm_calls` has one row for what a caller asked, and the SDK retries a timeout,
a 429 or a 5xx on its own, so one such row can be several requests. The factory
also wraps the HTTP client's `send` (`services/clients/llm_attempts.py`): each
request that leaves is one `request_attempts` row, with the SDK's retry number,
the previous outcome as its cause, and the run id of an analysis run. The
request, the answer and the exception pass through unchanged, and a failing
telemetry write never fails a call.

- **Outcome:** `ok`, `http_<status>`, `body_error` (a 200 that holds an error),
  `no_choices`, `unreadable` (a 200 the caller cannot use), `timeout`,
  `network`, `cancelled`, `error`. A streamed answer is `ok` at its headers,
  and its latency stops there. A redirect followed inside `send` is one row.
- **Cost is the provider's own figure** (`usage.cost`), never a price list. A
  request with an HTTP error or no answer, a streamed answer and a provider that says nothing leave
  tokens and cost NULL: unknown, not zero.
- **A run's model cost** is the sum over its `run_id` of the rows with `kind`
  `model`, beside the count of those with no cost. An application retry or a model fallback is a new first
  attempt with its own row and its cause.
- **To read it:** `python scripts/ops/run_cost.py` lists the latest runs, and
  with a run id it prints that run's requests by kind, host and model, the
  reported cost, tokens and credits with the count that gave none, the causes of
  repeats, and, apart from them, the app's own price-list estimate
  (`run_summaries.total_cost_usd`). It opens `telemetry.db` read-only (SA-025 step C).

#### Search and market-data requests (SA-025 step B)

The same table holds them (`services/clients/request_attempts.py`), each
counted where it leaves:

| Requests | Where counted |
|---|---|
| Serper, Tavily, NewsAPI, mfapi, the NSE holiday list, FRED | around each `requests.get` / `requests.post` |
| The search shadow's search, through OpenRouter or at Ateve | the same, as `kind` `search` with the engine in `served_by` |
| Everything yfinance and nsepython send (cookie, crumb, warm-up and their own second tries included) | `request` of the `curl_cffi` session class, hooked at app startup: yfinance makes a new session for every download and `Ticker` |
| Every client of the `nse` package, the cookie request included | its `_req` and `_download`, hooked at app startup |

- **A search's own figures** are kept: tokens and `cost_usd` where the answer
  gives them, and `credits` as Serper states them. NULL is unknown.
- **Why a request was made again** is in `retry_cause`: the SDK's own retry
  (its previous outcome), `app_retry:<error>` (the chat and the agents' own
  loops), `model_fallback:<error>` (the chat moving to its next model), and for
  a stand-in: `fallback:serper_no_results` (Serper gave nothing usable,
  whatever the reason, so NewsAPI, Tavily or Serper's web search is asked
  instead), `fallback:serper_thin_results` (the chat's second, worldwide news
  search),
  `fallback:yahoo_no_data` (the paid search when Yahoo gives no price history,
  ratios or peer P/E) and `fallback:ticker_unresolved` (the search and the
  second model request when the first answer names no verified ticker).
- **Limits:** every `yf.download`, one symbol's included, runs on a thread of
  yfinance's own, so its rows carry no run id and no cause. The hooks on `curl_cffi` and `nse` are
  installed by the app, so a script run outside it does not count them. An NSE
  file download's status is not seen, and an NSE request's latency includes the
  package's own pacing. Reading a search result's page,
  and requests that are neither model, search nor market data (email, witness,
  balance reads), are not counted.

#### From a trade back to its analysis and its code (DATA-4)

Each record names the one it rests on, by an id. Nothing here decides anything: the fields
are set after the verdict, the size and the price are fixed.

```
trade (transactions.jsonl)      basis, advice_id, source_run_id
└── advice (advice_ledger.jsonl)      advice_id, source_run_ids, versions, made_at
    └── analysis (score_history)      its report's decision_gate.run_id, versions, made_at
        ├── searches (request_attempts)     run_id, ticker
        └── model calls (llm_calls)         run_id, ticker
```

- **What a trade rests on** (`basis`): `advice` (a sale, a top-up, both legs of a switch), `idea`
  (idle cash into a shelf idea, no advice), `parking` or `corporate_action`. A buy that opened from an
  idea also keeps the run of that idea's analysis (`source_run_id`). "" is a hand trade, a seed or a
  deposit, which `source` and `side` already say, or a row from before.
- **What an advice rests on** (`source_run_ids`): the forecast's runs, then those of the analyses its
  other rules read: the holding's score, the top-up check and the exit rule's research verdict
  ([provenance.py](../core/portfolio/provenance.py), `advice_runs`).
- **What was running** (`versions`, on the analysis, the forecast, the advice and the dive): the git
  commit, the reasoning model, a short hash of the sector's prompt text, and the switches that decide:
  data gate mode, exit rule, hard binding and learning mode
  ([versions.py](../src/backend/shared/pipeline/versions.py)). A part that cannot be read is "". No member
  route sends it.
- **A call outside a run** (a review's feedback, a narration, a case) names its stock and no run
  (`log_store.calls_about`); a call about several stocks or none names neither. A request's row names
  a stock only when NSE's list has it ("Run logs by month" below says why). A measurement's
  calls (a shadow's, the bare judge's, the challenge's) keep their run's id and are marked `measure:`
  in `retry_cause`. `scripts/ops/run_cost.py` lists that cause but still counts them in the run's cost.
- **Not known stays not known.** A row from before has none of these fields and is never filled in. Its
  old reference (`advice_ref`: day, stock and reason) names the advice only when one row alone carries it.
- `provenance.walk_back` answers the whole chain for one trade, read-only. The watch
  `trade_leads_to_analysis` runs it over every autopilot trade made on an advice, judged by the trade's
  verdict and not by `basis`, so a trade that lost its link counts as wrong.

#### Search failures (SA-035 step C)

Before this step a failed web search logged one line whatever the cause, and a
failed news search called every HTTP 400 "exhausted". Each failed Serper call
now logs one line naming why
([serper_errors.py](../services/data/fetchers/serper_errors.py)), ERROR for
credits and auth, WARNING otherwise: `[serper] NETWORK class=network
status=none search=news query='...': ReadTimeout (no answer from Serper: a
timeout or a connection fault)`. The classes: `credits` (402, or a 4xx whose
message names credits); `auth` (401, 403); `rate_limit` (429); `network` (no
answer: a timeout or a failed or broken connection, 408, 504);
`invalid_output` (an answer that cannot be read); `other` (the rest, a 400
that does not name credits included). What a key with no credits answers has
not been seen from here, so a 400 without the word is `other`, with Serper's
message quoted. Only Serper's own message is quoted, with the key removed; for
any other error only its class name is logged, since a request error's text can
carry the request's headers. The lower-case `class=` keeps each class its own
operations-backlog issue. What each search returns to its caller did not
change, so the company-event feed still stops its searches at any 400.


#### Console archive (LOG-1)

Railway keeps a deployment's console for about 30 days: read on 29 Nov 2026,
the oldest lines it still held were from 30 Oct, and 297 older deployments had
none. `telemetry.db` keeps only WARNING and above. So the console is kept in
files on the volume (`services/data/stores/console_archive.py`, attached by
`configure_logging`).

```text
every log record, INFO and above ─► data/logs/console/<IST day>.log
  with uvicorn's access and server lines, and every Python warning
  ─► secrets and email addresses masked before the line is written
  ─► ?! the day has ended (00:15 IST) ─► <IST day>.log.gz
```

- **Two workers** write the same file: each record is one append, so lines
  never mix. A day is gzipped by whichever process logs first after 00:15 IST
  (checked every 10 minutes, and at start); a lock file lets only one do it.
- **Nothing is deleted.** The plain file is removed only after the gzipped copy
  has been read back and matches it byte for byte. If it does not match, or a
  line arrived while it was read, the plain file stays for the next try. A line
  for a day already gzipped starts a second part (`<day>.2.log.gz`); an
  archive is never rewritten.
- **Masked:** every configured key, token and password by its value; the shapes
  of provider keys, JWTs and bearer tokens; secret query parameters (an access
  line's `?token=`), passwords in URLs, push endpoints, cookies; and email
  addresses, because the archive is kept for good and an account can be erased.
  Only this archive is masked: the console and `telemetry.db` are unchanged.
  Masking reads shapes and known values, so a secret in some other form could
  pass. On 29 Nov none of these shapes appeared in the 30 days Railway held.
- **Not kept:** `print()` output, and the few lines of uvicorn's supervisor
  process, which never loads the application ("Uvicorn running on …", a worker
  that died). Railway's own HTTP log is not kept either; uvicorn's access line
  records the same requests.
- **Size.** Measured on those 30 days: about 59 KB a day gzipped (21 MB a
  year). Three quarters of the lines were one library's deprecation warning
  (yfinance), which is why the plain file is about 1 MB a day.
- **The watchdog** (`log_archive_within_size`) warns the owner each morning
  once `console/` and `llm_log/` together pass 250 MB, which at that rate takes
  years: passing it sooner means something writes far more than it did, such
  as a repeating error. It never deletes; what to do is the owner's call.
- **A failed write** (a full disk) never reaches the code that logs: it says so
  once an hour, which also lands in `app_logs`. A line the archive's own two
  threads log (that warning, or the gzip step's) is written like any other but
  starts no further warning or gzip run.

Example: a deploy at 14:00 on 3 Dec replaces the container. Before LOG-1 the
morning's INFO lines went with it. Now `2026-12-03.log` is on the volume, the
new workers append to it, and after 00:15 on 4 Dec it becomes
`2026-12-03.log.gz`, which that night's 23:30 backup includes. To read one:
`zcat data/logs/console/2026-12-03.log.gz`.

### Production status

`GET /ops/status` ([status.py](../core/ops/status.py)) answers one question: is
production healthy? It gives one colour and the reasons for it, worked out from
what the app already records: the job runs, the counts of outside sources, the
balance readings, the newest end-of-day file, brief and IPO capture, the last
restore drill and the watchdog's open alerts.
[fetch_status.py](../scripts/ops/fetch_status.py) asks and prints it
([runbook](modules/M12-status-runbook.md)).

| Colour | When |
|---|---|
| RED | A critical job (the ten in `ops.witness.checks`) missed or failed less than 24 hours after its time; a source with no success in at least 5 calls, today or over two days; a paid balance with nothing left, or that ends within 2 days; nobody running the scheduled jobs, a scheduler that stopped, or a second container beside this one in the last 24 hours |
| AMBER | Anything late, partial or under a warning limit; a watchdog alert that is open; the background work lost and recovered in the last 24 hours, starting, or switched off; anything that could not be read |
| GREEN | None of these |

- **A missing run is never GREEN.** From its due time a critical job with no
  result is AMBER ("it may still be running"), and RED after 3 hours. After 24
  hours it is AMBER until a good run. A job outside the ten is AMBER at most,
  for 7 days. A run its gate or a holiday stopped is no fault; a critical job
  the scheduler does not hold at all is AMBER.
- **Unreadable is never GREEN.** A part that cannot be read is named, at AMBER.
  A balance nobody could read is unknown, never 0.
- **It writes nothing and starts nothing.** `telemetry.db` is opened read-only
  on a connection of its own, and no folder is made. It never loads the past
  kinds of warning, which is a write: until the watchdog has, new kinds are
  "unknown".
- **Nothing private leaves.** Every value is a number, a time, a colour or a
  name that fits a strict pattern. A run's note, a warning's message and an
  alert's text and stocks are not in it.
- **Who may read.** The exact `OPS_READ_TOKEN`, in the header `X-Ops-Token`, or
  an owner's session. It is closed by default: with the variable unset, blank,
  under 16 characters or equal to `SCHEDULER_KEY`, no token opens it; the
  machine key never does; and an anonymous caller gets 401 also while
  `AUTH_REQUIRED` is off. The token opens no other route.
- **Cheap.** One report serves every call for 10 seconds, and each worker
  answers 30 calls a minute (then 429). An outsider's calls use none of them.
- **One set of limits.** Those the watchdog has too are read from
  `watchdog.degradation`, the rest from `ops.status`. The alerts in
  `ops.status.standing_alerts`, left open by the owner's choice, are listed and
  set no colour unless they turn critical or cannot be answered.
- **The 06:30 ping.** When the watchdog's run ends it works the report out and
  pings the witness's `ops_status_green` check unless the verdict is RED.
  Silence is the alarm, so a verdict that cannot be worked out is silent too.
- **The command** exits 0 for GREEN, 1 for AMBER, 2 for RED and 3 for no answer,
  which says nothing about production. It sends the token to the configured
  address only, follows no redirect and never prints it.

Example: the weekly review is due on Sunday at 18:00 and leaves no run. At
18:30 the report is AMBER, at 21:00 RED ("was due 13 Dec 18:00 IST and left no
run"), on Monday at 18:30 AMBER again, and GREEN once it has been run.

### Operations backlog

`app_logs` keeps every WARNING+ record, tens of thousands of rows, and logging
a warning again does not close the defect behind it. The backlog
(`core/ops/error_backlog.py`) groups those rows into issues, one per cause,
that the owner can assign and close.

- **Grouping.** Each message becomes a template. The old `<IST time> LEVEL
  [logger]` prefix, timestamps, run, row and user ids, numbers, file paths,
  URL paths and queries, quoted values, secrets and symbols (`MARUTI.NS`,
  `^NSEI`, a bare upper-case ticker) become placeholders. Secrets include
  bearer and Basic credentials, any `Authorization:` value and `key=`
  values; an address is masked also when percent-encoded (`%40`). The
  row's own ticker is masked as any ticker is, so a cause logged inside an
  analysis run and outside one is one issue. A number after
  `HTTP`, `status_code` or `Errno` stays, because it is the cause, and so
  does a URL's host. A traceback is reduced to its exception type and
  message; frames and line numbers are dropped. The fingerprint hashes the
  source, the logger and the template. No model is involved. For example,
  `$MARUTI.NS: possibly delisted; no price data found (period=1d)` and the
  same line for `$INFY.BO` with `period=5d` are one issue, `<sym>: possibly
  delisted; no price data found (period=<n>d)`, while HTTP 401 and HTTP 429
  from one provider are two. Only templates are stored; the raw rows stay in
  `app_logs`, unchanged.
- **Severity** is the record's own level from `app_logs.level`. Railway
  prints every stderr line, INFO included, under an `error` envelope; that
  envelope is never an input.
- **Dead letters.** The outbox logs one WARNING per dead-lettered row with
  its channel, kind and redacted reason, so dead letters form one issue per
  channel, kind and reason: every `email/brief` row refused for SMTP
  authentication, say, with a count.
- **Lifecycle.** An issue is *new* for 2 days after it first appears,
  *ongoing* while seen within 7 days, then *quiet*. It is also *spiking*
  when today's or yesterday's IST count exceeds its own trailing 14-day mean
  by 3 standard deviations and is at least 10. The owner triages it as
  `acknowledged`, `fixed` (with the time the fix took effect) or `wontfix`,
  with an assignee, a task and a note. A fixed issue that recurs after its
  fix reopens as *regressed*. An open issue that returns after 7 quiet days
  is *regressed*; an acknowledged one only after 35, so the known warning of
  a weekly or monthly job stays with its owner, and it still needs attention
  if it spikes. A fix time carries its UTC offset:
  `2026-10-05T08:00+05:30` for 08:00 IST, or `2026-10-05T02:30Z`. One
  without, or a date alone, is refused with the form to give. The app shows
  IST and a caller may mean UTC; an IST time read as UTC would file the fix
  5.5 hours late, after any recurrence in that gap. A fix time later than
  now (beyond 5 minutes of clock difference), or earlier than an occurrence
  the registry already holds, is refused with the issue's last-seen time in
  IST: that fix did not hold. Times are kept as precisely as they were
  logged, so the same rows give the same outcome whether they were read
  before the mark or after it, even within one second. A fix is *verified*
  only after 7 days with no recurrence and once the archive holds rows from
  after that window; silence from a stopped archive leaves it *unobserved*.
- **Retention.** An issue keeps 30 days of daily counts and its last 20 run
  ids and tickers. An issue unseen for 90 days is pruned unless it is
  acknowledged, awaiting fix verification or needing attention. A cap of
  2,000 issues removes the stalest quiet ones and never an active one.
- **Nothing is lost.** Before a row is pruned, or before its triage is
  replaced (by the owner, or by a recurrence that reopens it), the row as it
  was is copied into `error_issues_archive` in the same transaction; if the
  copy fails, the change fails with it. Nothing prunes the archive. Example:
  a warning marked `fixed` comes back; the issue reopens, and the archive
  keeps the fix's time and note.
- **Access.** `GET /ops/errors` (ranked; `include=attention|active|all`),
  `GET /ops/errors/digest` (plain text with times in IST, the same bytes for
  the same registry and time) and `POST /ops/errors/{fingerprint}` (triage)
  take an owner session or the machine key; a member gets 403. Each read
  first folds new `app_logs` rows into the registry, 2,000 per transaction
  and at most 20,000 per read; `refresh.caught_up` says whether it reached
  the end.
  `scripts/prod_errors.py` prints the digest with app credentials only, or
  builds one offline from a copy of `telemetry.db` or a `railway logs --json`
  export, by the app's own level.
- **Watchdog.** The `error_backlog` check is pending while a new, regressed
  or spiking issue is untriaged. The `error_backlog_triaged` invariant in
  `milestones.yaml` uses it. While anything needs triage, the owner gets one
  warning a day with the steps: read `GET /ops/errors` or
  `python scripts/prod_errors.py --base <app URL>`, then mark each issue
  acknowledged, fixed or wontfix. When nothing does, one "resolved" notice
  follows, then silence. The detail names counts, loggers and fingerprints,
  never a template, so a log line's text stays behind the owner-only
  endpoint.

**Record archives: retention moves, it does not delete (LOG-2).** Each rule
keeps its limit, so every reader sees what it saw when the records were
deleted; what it removes goes to an archive those readers do not open (the
watchdog reads only the last delivery time from `outbox_archive`, FIX-057)
(`services/data/stores/record_archive.py`; the inventory is
[docs/modules/DELETIONS.md](modules/DELETIONS.md)).

- **Rows** go to `<table>_archive` in the same SQLite file, copied in the same
  transaction as their delete, with `archived_at` and `archive_reason`: a
  chat session's turns beyond its newest and turns older than 7 days
  (`chat_turns_archive`); a stock's analyses beyond its newest 90
  (`score_history_archive`); shared verdict rows past 400 days
  (`ticker_verdicts_archive`); delivered messages past 30 days, dead letters
  past 180, and a dead letter's text before it is cleared at 30
  (`outbox_archive`). If the copy fails, nothing is removed: the rule tries
  again on its next run, and a new analysis or chat turn is still saved.
- **Files** move into `data/archive/` on the same volume: a day's news feed
  past 90 days (`macro_news/`), and a removed ticker's prediction folder
  (`removed_tickers/<sector>/<TICKER>-<UTC time>/`). A file is never moved
  over one already there. One that cannot be moved stays where it was.
- **Account deletion** erases the account's rows in `chat_turns_archive` and
  `outbox_archive` too. The other archives hold no account data.
- **The lesson cold store.** When Monday's cleanup finds a ticker's cold store
  unreadable, it renames it to `<name>.unreadable-<UTC time>` beside it and
  starts a new one, instead of writing over it; if the rename fails, nothing
  is archived that week.
- **Free space.** The archives only grow, so the watchdog's
  `volume_free_space_enough` invariant warns the owner each morning while the
  data volume has less than `watchdog.volume_free_warn_mb` (500 MB) free.
  It never deletes. From the nightly `store_sizes` of the last 30 days the
  same check says how fast the volume grows, which stores grow most and the
  day that line is reached (DATA-1). It warns `watchdog.volume_warn_days_ahead`
  (60) days before that day, weekly, and names a store that doubled in a night
  by 5 MB or more. A store that shrank counts as no growth, so the day is early
  rather than late; with under 7 days of history it names none. For example, at
  14 MB a day with 1,900 MB free the line is 100 days off, and nothing is sent.
  On 30 Nov 2026 the volume had 4,100 MB free and the
  archives were estimated at about 17 MB a month (about 20 MB with step C1's
  trims; an estimate).

**Daily figures from the logs (DATA-2).** A question such as "how long did the
news agent take in March" should not need March's raw log. Each morning the
06:30 watchdog job first counts the day that closed into `data/metrics.db`
(`core/ops/metrics_bridge.py`), then runs its checks. Each store has one short
card (`services/data/stores/metrics_cards.py`): its kind, where its rows are,
which field dates a row, and which fields become labels and which figures. No
card names a user or a stock.

- A day is an IST day; today is never counted. The first run counts every day
  the raw rows still reach.
- A day closes once it is counted, and a closed day is never counted again, so
  a run twice changes nothing. An advice result may arrive months after its
  question, so a result day stays open 450 days, longer than any grading
  horizon; a ledger day stays open 7, for a review run again for a past day. A
  trade is dated by when it was recorded.
- A row with no readable date counts against every day it may belong to: the
  latest dated day before it in its file, each day up to the next dated row
  and, with none, each day since. So a log that renames its date field holds
  its later days open, and never closes them at zero. (A result file is in
  grading order, so there the day charged can be the wrong one.)
- A day with under 95% of its rows understood stays open. It, and a day with
  under half the rows that weekday usually has (an NSE holiday excepted),
  reads "not known", never zero. A value that is not a number (NaN, infinity)
  makes its row not understood.
- A source that cannot be read is counted the next morning; the others go on.
  The `metrics_bridge_current` invariant names it, a night that did not run, a
  source a night never reached and a day of the last 30 read too little.
- Each figure is a count, a sum and counts in bands 10% wide, so the median and
  the 95th percentile of any number of days can be worked out. A stored 95th
  percentile could not be added up.
- `page_times` is the app's own record of each request for a page's data
  (`services/api/page_timing.py`), grouped by screen. A worker holds its rows
  until 25 wait or a minute has passed.

Ask it with `python scripts/ops/metrics.py llm_calls.latency_ms 30 --by caller`.
Nothing is deleted on the strength of these figures. A run log's closed month
is read with its live file as the one file they were; once every month of a log
has left the volume and no new row came, that is a quiet log, not a missing one.
Rollback: `metrics.enabled: false`, or `metrics.page_times_enabled: false` for
the request times alone.

**Run logs by month (DATA-3).** The search shadow's log alone grew by about
36 MB a month, and no screen or decision reads it back. So 90 days of the run
logs stay on the volume, and older months live in the backup's bucket
(`services/data/stores/history.py`). Each night, after the 23:30 backup:

1. **Archive.** A closed month that is not in the bucket yet becomes one
   Parquet file (zstd) that keeps every line as it was written. It is encrypted
   as the backup is, uploaded, fetched back, and compared with the volume's
   files by rows, size and hash. Only then is it in the index,
   `data/archive/history/`, whose entry is in the bucket too. An object that is
   there is never written over.
2. **Roll.** In a new month `search_shadow.jsonl` is renamed to
   `search_shadow.2026-12.jsonl`, and the next row starts a new file. Nothing is
   cut out of a file, so a row written at that moment is not lost. A month's
   file holds the rows up to the night it was closed.
3. **Leave.** A month goes from the volume when its last row is older than
   `history.volume_days` (90; under 30 is taken for 30), tonight's backup is
   confirmed off-site, each of its days is closed in `data/metrics.db` (for the
   logs counted there), and the bucket's copy, fetched again, still equals the
   files byte for byte. Any doubt removes nothing.

For example, December's searches are renamed on the first night of January, are
in the bucket the night after, and leave the volume at the end of March.

**A table** moves the same way: `telemetry.db`'s `request_attempts`, which grows
by about 20 MB a month. It has no file to rename. Once every day of a month is
older than `history.volume_days`, its rows are written out one line a row,
archived as above, and deleted under the same three conditions: all of them in
one transaction, or none when one differs by then. December 2026 leaves on the
night of 1 April 2027. A row that arrives later for such a month gets an object
of its own, and a row with no readable time stays. The space is used again by
new rows, so the file stops growing and does not shrink. The rows are compared
before the write lock is taken, because a writer waits 5 seconds at most and
then loses its row: 140,220 rows held the lock for 0.4 s. The
other tables stay: none adds more than 2.5 MB a month.

A month's index entry also names the runs with rows in it, and each run's first
row. A run's id is used again weeks later: the reason judge asks about a dive of
20 December in February, under that dive's id. So every month that names the run
is read, and no other is fetched; and in the list of the latest runs that dive
stays a run of December, which needs no answer from the bucket. If an older `telemetry.db` is put back that ends inside a
month that had left, the readers take the missing rows from the bucket and give
each row once. That month no longer equals its copy, so its rows stay in the
table and the check below names it every morning until they are removed by hand.

- **Reading.** `history("search_shadow", start, end)` gives the rows of any days
  from both places, in the order written. `scripts/ops/run_cost.py <run>` and the
  walk back from a trade (`provenance.walk_back`) find an old run's requests in
  both places as well, and say so when the bucket does not answer. When a month must come from the bucket
  and the bucket does not answer, it raises: a shorter history is never passed
  off as the whole. `python scripts/ops/readable_analysis.py MARUTI --from
  2026-09-01 --to 2026-09-30` prints analyses as plain text, made from
  `analysis_rich` on request; the separate plain-text log is written no more.
- **Accounts.** No log that names an account is moved, and a row with an
  account's field is refused. When no stock can be found for what a user typed,
  the run's stock is the text itself, and that can name a person. So a row of
  `request_attempts` keeps its stock only when NSE's cached list has it
  (`log_store._listed_ticker`); for example, "RAMESH" is left empty, and the run
  id still finds the run. **Planned:** the same for the run logs, which keep the
  text as typed ([FIX-106](planning/PI-2026-09/stories/FIX-106.md)). Nothing
  deletes from the bucket.
- **Classes.** `services/data/stores/store_classes.py` names every store under
  `data/`, its class and the least it is kept: decisions 5 years (SEBI's
  Research Analysts Regulations 2014, regulation 25(2)), learning inputs 3,
  operations 1. Nothing is deleted by class. A store in no class fails a test,
  and the check below names one found on the volume.
- **Told.** The `history_archive_current` invariant names, at 06:30, a night that
  did not run, a month that failed, one that should have left and waits, and a
  store in no class.

With no bucket set, nothing moves. Rollback: `history.enabled: false`; what has
left stays readable.

**Expiry calendar (EXPIRY-1).** A sign-in, a key or a pack of credits that
runs out stops something without an error until it has.
`config/expiries.yaml` is the one list of them: an id, a title, the date, what
to do, and optionally how the date is known. The watchdog's
`nothing_lapses_soon` invariant (`expiries_ahead`, 06:30) warns each morning
from `warn_days` (7) before a date, and after it, until the date is changed.
The OpenRouter key's end date is not listed: the check reads it from `GET /key`
(`expires_at`). A key OpenRouter refuses (401 or 403) is warned about as
refused. A calendar that cannot be read, or a key date that cannot be read for
any other reason with nothing else due, leaves the check `unknown`, never
satisfied. The
code-server's autopilot shows the same list in its status, reading each Claude
sign-in's date from the sign-in itself.

**Trims keep what they drop (LOG-2 step C1).** A trim rewrites a record file
with less in it. Before it does, what the new version no longer holds is
appended to a JSON-lines archive file; when that append fails, the file is not
rewritten (the save raises, as a failed write does, or the trim waits for its
next run). Readers still read only the live file, so what each sees is
unchanged.

- **Lines kept as they were:** an account's value-history points beyond 400
  (deposit points stay live), and lines that cannot be read, go to
  `portfolio/<user>/archive/value_history.jsonl`, which account deletion
  removes with the folder; IPO demand snapshots past 400 days and IPO verdicts
  past 1,200 to `data/archive/ipo/`; the sent-alerts log's lines beyond its
  newest 2,000 to `data/archive/delivery/alerts_sent.jsonl`. The sent-alerts
  lines name accounts: account deletion removes an account's lines from the
  log and from its archive.
- **What a save leaves out:** before a dossier, a learning ledger (ticker,
  sector or market) or the weight observations are written, the file on disk
  is compared with the new version, and what the new one lacks is appended as
  one line `{archived_at, what, reason, dropped}` to
  `data/archive/predictions/<same path>/<name>.dropped.jsonl`. For a dossier
  that is observations beyond 30 or folded by Monday's distillation, a
  replaced thesis, flow note or business summary, guidance and questions
  beyond their caps, dropped signatures, and the earlier version of any entry
  that changed. Its save stamp, version, signature counter and event
  watermark are left out. For a ledger, each factor's miss events beyond 12
  and each lesson's evidence lines beyond the cap (from step C2, below,
  everything else a save changes too). For the weight observations, those beyond 260 and a re-run's replaced
  one. A shareholding file keeps its quarters beyond the newest 8 the same way.
  A file that cannot be read is moved into that folder as
  `<name>.unreadable-<UTC time>`, never written over.
- **The monthly search counters:** before they restart for a new month, the
  month that ends is appended to `data/archive/logs/api_usage_months.jsonl`.
  If that fails, they restart anyway (an error is logged): carrying last
  month's count over would read as this month's calls.
- **Not kept, by design:** working memory (the narration cache, the dive memo,
  the event feed's seen list, a dossier's event watermark, a backlog issue's
  recent days) and what a model proposed that a cap refused before it was
  ever stored (catalysts beyond 10, observations beyond the day's 3).
  [DELETIONS.md](modules/DELETIONS.md) lists them with their reasons.

Example: TCS's dossier holds 30 observations. The 16:30 review adds one, so the
oldest, from 1 Oct, leaves the dossier the next forecast reads, exactly as
before. It is now the `dropped.observations` of a line in
`data/archive/predictions/<sector>/TCS/TCS_dossier.dropped.jsonl`.

Example: on 1 Mar 2027 the first feed update that adds news finds 1 Dec
2026's feed past 90 days. Before LOG-2 it was deleted; now it moves to
`data/archive/macro_news/2026-12-01_macro_feed.json`, and the daily review,
which reads `data/macro_news/` only, sees the same 90 days as before.

**Records written over keep their old version (LOG-2 step C2).** A save that
writes over a record file first compares the file on disk with the new version
and appends what the old one held that the new one lacks, as one line
`{archived_at, what, reason, dropped}`, to the same path under `data/archive/`
with `.dropped.jsonl` (for an account's files, its own
`portfolio/<user>/archive/`). When that append fails, the file is not written
(the save raises or logs, as a failed write does). A file that cannot be read is
moved into that folder as `<name>.unreadable-<UTC time>`, never written over.
Readers still read only the live file. Save stamps and run markers are left out,
so a save that changes nothing else writes no line.

- **Where:** `portfolio.json` (so a holding removed without a cash figure is
  kept), digests, briefs and weekly reviews; a forecast envelope (its rows
  compared by date, so a daily revision keeps each row's replaced confidence,
  agent scores, assumptions and counts, not whole rows), a feedback log's
  replaced entry, control logs, the weight memory, off-market signals; whole
  learning ledgers (lessons compared by lesson id: a lesson's earlier
  confidence and counters, a lesson moved out) and the lesson cold store (a
  resurrected lesson); prompt enhancements, the market regime state, seasonal
  validation, a month's scorecard and learning evidence made again, the day's
  screen run again, the shelf (ideas by symbol), the weekly watch report, the
  owner's settings (agent weights, task flags, watchlist, category tickers,
  managed tickers) and the news feed's day file.
- **Rows:** the IPO history keeps a replaced row (or an earlier duplicate the
  rewrite folds) in `data/archive/ipo/ipo_history.dropped.jsonl`; a second
  publish of a stock's verdict for the same day copies the row it changes into
  `ticker_verdicts_archive` (reason `replaced_same_day`) in the same
  transaction, and writes nothing when that copy fails.
- **Not kept, by design:** push subscriptions removed by the person or by the
  push service (channel credentials, not records), and bookkeeping of what was
  already sent or checked (the watchdog's, the watch report's and the ops
  alerts' state, the event feed's watermark). Caches of public data are fetched
  again. [DELETIONS.md](modules/DELETIONS.md) lists each with its reason.

Example: on 6 Jan the 16:30 review revises TCS's remaining forecast rows from
confidence 0.60 to 0.55. The envelope the next decision reads holds 0.55, as
before; `data/archive/predictions/<sector>/TCS/TCS_2026-01_prediction_envelope.dropped.jsonl`
gains one line holding each revised row's earlier confidence, agent scores and
revision count, keyed by its date.

Local backup files and healthy HTTP responses do not prove recovery or
successful jobs. The nightly drill proves that an archive restores; only a
recorded off-site `fetch` proves recovery without the volume.

## 11. Planned redesign

Nothing in this section is implemented. Story cards define scope and
acceptance, and [STATE.json](planning/PI-2026-09/STATE.json) holds status.
Accepting code needs tests and a review; a change to what is bought, sold,
sized or graded needs a fresh-session review
([REVIEW.md](planning/PI-2026-09/REVIEW.md)). Claiming a benefit needs matured
production observations as well.

### One engine with sector lenses

**Paused.** None of this is built unless the owner promotes it. The owner
decides from the results read after idle-cash deployment is switched on
(section 12).

All five graphs already run one bundle and one reasoning-model call, with no
second method behind it. They differ mainly in five scoring schemes
(37 dimension slots under 24 names), and the LLM re-scores numbers the code
has already computed. Missing data is scored 0.5. The
[one-engine design](superpowers/specs/2026-09-26-one-engine-sector-lenses-design.md),
adopted on 2026-09-26, replaces the per-sector graphs in four parts:

- sector knowledge becomes a lens YAML (peers, benchmark, KPIs, news terms and
  macro drivers), resolved from the stock's industry (Yahoo's classification,
  the one industry source; section 8);
- code computes five factors (Value, Quality, Growth, Momentum and Risk) as
  percentiles against real peers and the stock's own history;
- one LLM reader returns dated, sourced events, and code turns them into a
  sixth factor, Catalyst;
- code combines the six at equal weights and maps the result to the existing
  bands. With fewer than 4 of 6 factors it gives no directional verdict. The
  LLM explains the verdict but cannot change it.

Peers already follow the stock's industry (section 4). The design's first
slice exists: industry lenses word the general path's searches and tell its
analyst the industry, on since the owner's word of 24 Dec 2026 (section 4,
"Industry lenses"). SA-026, SA-045 and
SA-046 run in shadow. SA-047
switches only when the engine is right on at least 50% of disagreements with
today's analyst, and SA-027 then deletes the sector packages. Each lens also
names its sector's benchmark, which is where automobile and renewable energy
get an index with data.

### Learning on a corrected target

**Off the plan.** None of this is built unless the owner promotes it, and
learning stays in `observe` (section 5). It remains the design to return to.

SA-012 specifies and tests the learning target before anything changes it
(the grading defect in section 5). SA-013 persists immutable, prospective
forecast identities, and SA-014 grades frozen decisions with the information
available at issue. SA-015 makes adaptive updates idempotent and keeps final
weight bounds. SA-016 replaces blame-based shared credit with identifiable
outcomes. SA-017 attaches lineage and quarantines incomparable feedback.
SA-018 to SA-021 build complete matched cohorts, effective samples from
session overlap, and calibration and weight-recovery checks.

**Returning to `adapt`.** SA-043 runs a shadow learner while production stays
in `observe`. It learns six factor weights pooled across all stocks, starting
from the defaults and learning on the corrected target. For each issued
decision it records the default verdict and the shadow verdict from the same
factor scores. SA-022 then scores only the decisions where the two disagree.
Learning may return only when all of these hold:

- at least 100 effective disagreements, over at least 3 months and 3 lenses;
- the shadow is right on at least 60% of them;
- its wins are consistent month to month and robust to dropping its best lens;
- no factor's weight has collapsed to its bound, or below half its default, for
  4 weeks.

The pass must hold at two consecutive monthly looks, and the owner still
decides. `adapt` would then resume from the shadow's weights, never from the
stored pre-fix weights. A reverse tally in the first month (below 45%) returns
learning to `observe`. SA-023 puts learned lessons on measurable probation.

### Portfolio economics

- Idle-cash deployment (section 6, Cash deployment) is on for the primary
  portfolio. **Planned:** PR-014 reads what it does. Each run's `deployment`
  record says what was bought and why the rest was not. After ten review
  sessions the refusal reasons are read; if
  more than a third of the BUY ideas offered were refused "above entry band",
  the band gets its own fix. At four and eight weeks the owner reads the
  results: the share invested, the holdings, the book against the Nifty
  (section 7), closed trades by exit reason and the refusal counts.
- ₹1 crore of paper capital in 20 to 30 holdings, each bought from its own
  deep dive (the owner's request of 17 November 2026). The settings are in the
  repository (section 6): a position is 3.2% of equity, 25 aimed for, 30 at
  most, 5 new a day. **Planned:** the ₹90 L deposit, after they are deployed
  (section 1). PR-035 read why the first run was offered 2 of the shelf's 20
  active ideas. The wider supply of analysed ideas is in the repository too
  (section 8): a shelf of 45, 6 a sector, 45 deep dives a week with 15 kept
  for new companies, and the 0.55 floor where it was. **Planned:** its
  deploy, then one discovery run at the owner's word so the shelf fills that
  week. PR-038 tested whether an idea that has risen past its
  band should still be bought and found no benefit (25 Dec): the band's
  top stays at 2%. PR-039's report (section 8) says where the
  funnel lost the stocks that rose, and where it kept the book out of those
  that fell. Whether the screen's cut chooses is graded forward by
  `scripts/screen_cut.py` (section 8). **Planned:** its first run on
  production data.

### Product results

The [product results review](audit/2026-10-11-product-results-review.md)
traced the owner's concerns to their mechanisms: losing sales, code-like
reasons, a 2-stock portfolio, a repetitive brief and a jargon-heavy interface.
The planned changes connect the research to the money:

- **Measure weekly.** The Sunday results scorecard (section 7) is the yardstick
  for every change below: closed trades, expectancy, the share of sales whose
  stock beat the Nifty afterwards, exit reasons, breadth and the money-weighted
  Nifty comparison, with predeclared red flags.
- **Know each company daily.** The company-event feed (section 4) records what
  happened to each held, watched and shelf stock, and the changes below read
  it, including insider trades, deals, pledges and shareholding changes.
- **Own a stock for a reason.** Each holding bought gets a written investment
  case: pillars with evidence, the analysis's target, an invalidation price
  and business triggers, and the next check. Every number in it is checked
  against its inputs (section 6).
- **Sell on evidence.** Both exit rules run: the evidence rule acts (PR-015)
  and the price-path rule's verdict is recorded beside it each day (section
  6), so the same comparison runs with the roles swapped. The owner keeps the
  rule or rolls it back at the eight-week results, without waiting for the
  switch gate to fill.
- **Explain like an investor (built).** Trades, holding rows and the review's
  buying are told as "what we did, why, what would change our mind, what next",
  grounded and free of internal words (section 6, "Plain explanations"). The
  brief opens with your stocks (PR-008).
- **Show only what is real.** On top of section 10's real-figures rule,
  members see four screens (Today, Portfolio, Ideas, Ask) and the owner an
  Operator menu (done, PR-040 and PR-010).
- **Choose models on evidence (built).** The models that explain a purchase,
  type company events and word the brief come from a bench on our own stored
  inputs (PR-012).

### Operations and observability

The [observability design](superpowers/specs/2026-09-24-production-observability-design.md)
makes failures visible without reading raw logs:

- SA-025 counts actual provider calls and fallback cost.

Its other parts are built (section 10): the job-run ledger (SA-036), the balance
reads (SA-035), readiness and the recovery of the background work (SA-029,
section 3), the catch-up of missed jobs (SA-037, section 9), per-source health
and new kinds of warning (SA-040), the watchdog's checks for silent degradation
(SA-034), the status report (SA-041) and the outside witness (SA-042).

### Interface and data policy

SA-024 (verifiable learning evidence and honest unavailable states) is off
the plan with the learning rebuild. The stretch stories SA-028 (packaging and
a compiled browser client), SA-030 (stale Atlas projections) and SA-032 (the
public-read and demo-data policy) need explicit promotion. SA-031 is the final
cross-document consistency check; it depends on SA-024 and SA-027, so it
waits for the owner's decision on them.

### Owner decisions and setup

These need the owner, not code:

- whether to enforce the decision gate, judged on rows issued since the bank
  and resolution fixes (section 4);
- an off-site backup bucket and key, then a recorded `fetch` drill
  (section 10);
- a verified-domain sender, if per-account email goes over Resend;
- whether the factor engine is promoted and whether the learning rebuild
  returns, decided from the results at four and eight weeks;
- whether learning returns to `adapt`, under the conditions above.

Historical [specifications](superpowers/specs/) retain what was intended at
the time. The September audit supersedes unsupported August claims about
correct learning, automatic security succession or unused fallback cost.
Legacy code should only be retired with measured replacement coverage.

## 12. PI-2026-09 roadmap

Each story card defines its scope, acceptance and dependencies, and
[STATE.json](planning/PI-2026-09/STATE.json) holds its status. Evidence
receipts under [evidence/](planning/PI-2026-09/evidence/README.md) record the
tests, the reviewed revision and the production checks. The table maps each
story to the sections of this document it changes. An implemented story's
behaviour is described in those sections as current design. Its production
verification is tracked separately (section 1).

Since 14 November 2026 the order follows the product's profit path: invest,
hold, sell and measure
([profit-path review](audit/2026-11-14-profit-path-architecture-review.md)).
Idle-cash deployment is on for the primary portfolio, and reading what it does
(PR-014) comes first, then the fixes that protect a deployed book and the
evidence exit rule, which acts from PR-015's deploy. Two groups are
not built unless the owner promotes them. The learning rebuild (SA-012 to
SA-024 and SA-043) is off the plan ("Off plan" in the table), and learning
stays in `observe`. The factor engine (SA-026 and SA-045 to SA-047, with
SA-027, which depends on it) is paused ("On hold"). The owner reads the
results four and eight weeks after the switch-on and decides from them
whether either returns. SA-031 depends on a story in each group and waits
for that decision.

Nine fixes outside the SA numbering are also part of the current design:
listing-day closes (FIX-001, sections 5 and 7), ticker resolution (FIX-002,
section 4), bank income statements (FIX-003, section 4), dossier dates
(FIX-004, section 5), the chat brief's user scope (FIX-005, section 10),
owner-only server logs (FIX-007, section 10), owner-only operator notices
(FIX-008, section 10), index-change notices about the account's own stocks
(FIX-009, section 10) and a score history that every analysis writes, listed
only to the viewers who may see each stock (FIX-010, sections 3 and 10).
DOC-001 produced this document's current-code edition. The PR stories are the
product results track (section 11), ordered in STATE.json directly after
SA-011. Of them, real figures and owner-only operator tools (PR-001,
section 10) are part of the current design.

| Story | Change | Status | KT sections | Dependencies |
|---|---|---|---|---|
| [SA-001](planning/PI-2026-09/stories/SA-001.md) | Sanitize every chat Markdown rendering boundary | Done | 10 Interface | None |
| [SA-002](planning/PI-2026-09/stories/SA-002.md) | Make data-health records describe usable evidence | Done | 4 Research | None |
| [SA-003](planning/PI-2026-09/stories/SA-003.md) | Gate recommendations and learning on essential data | Done | 4 Research; 5 Learning; 6 Portfolio | SA-002 |
| [SA-004](planning/PI-2026-09/stories/SA-004.md) | Count daily-review outcomes truthfully | Done | 9 Jobs | None |
| [SA-005](planning/PI-2026-09/stories/SA-005.md) | Establish a clean, isolated test and CI baseline | Done | 13 Validation | None |
| [SA-006](planning/PI-2026-09/stories/SA-006.md) | Repair delivery transport and expose dead letters | Done | 10 Delivery | None |
| [SA-007](planning/PI-2026-09/stories/SA-007.md) | Make backups independently recoverable | Done | 3 Storage; 10 Recovery | None |
| [SA-008](planning/PI-2026-09/stories/SA-008.md) | Quarantine unresolved securities with explicit lifecycle records | Done | 3 Configuration; 4 Identity; 5 Learning; 6 Portfolio; 8 Discovery | SA-003 |
| [SA-009](planning/PI-2026-09/stories/SA-009.md) | Inventory and reconcile prediction-store ownership | Done | 3 Storage | None |
| [SA-010](planning/PI-2026-09/stories/SA-010.md) | Pass sector benchmarks through technical-data calls | Done | 4 Research | None |
| [SA-011](planning/PI-2026-09/stories/SA-011.md) | Turn durable errors into a deterministic operations backlog | Done | 9 Jobs; 10 Operations | SA-002, SA-004 |
| [SA-012](planning/PI-2026-09/stories/SA-012.md) | Specify and test the learning target before changing it | Off plan | 5 Learning; 7 Marksheets | SA-005 |
| [SA-013](planning/PI-2026-09/stories/SA-013.md) | Persist immutable, genuinely prospective forecast identities | Off plan | 3 Storage; 5 Learning | SA-012 |
| [SA-014](planning/PI-2026-09/stories/SA-014.md) | Grade frozen decisions and issue controls before their outcomes | Off plan | 5 Learning; 7 Marksheets | SA-003, SA-013 |
| [SA-015](planning/PI-2026-09/stories/SA-015.md) | Make adaptive updates idempotent and preserve final weight bounds | Off plan | 5 Learning | SA-014 |
| [SA-016](planning/PI-2026-09/stories/SA-016.md) | Replace blame-based shared credit with identifiable outcomes | Off plan | 5 Learning | SA-015 |
| [SA-017](planning/PI-2026-09/stories/SA-017.md) | Attach historical lineage and quarantine incomparable feedback | Off plan | 3 Storage; 5 Learning | SA-009, SA-013 |
| [SA-018](planning/PI-2026-09/stories/SA-018.md) | Build complete, matched monthly evaluation cohorts | Off plan | 7 Marksheets | SA-014, SA-017 |
| [SA-019](planning/PI-2026-09/stories/SA-019.md) | Evaluate suggestions across weekly and fortnightly cohorts | Off plan | 7 Marksheets | SA-018 |
| [SA-020](planning/PI-2026-09/stories/SA-020.md) | Compute effective samples from trading-session overlap | Off plan | 5 Learning; 7 Marksheets | SA-013 |
| [SA-021](planning/PI-2026-09/stories/SA-021.md) | Validate calibration and weight recovery with minimum evidence | Off plan | 5 Learning; 7 Marksheets | SA-016, SA-018, SA-020 |
| [SA-022](planning/PI-2026-09/stories/SA-022.md) | Run prospective adapted and frozen-policy experiments | Off plan | 5 Learning; 7 Marksheets | SA-016, SA-018, SA-020, SA-043, SA-047 |
| [SA-023](planning/PI-2026-09/stories/SA-023.md) | Put learned lessons on measurable probation | Off plan | 5 Learning | SA-022 |
| [SA-024](planning/PI-2026-09/stories/SA-024.md) | Show verifiable learning evidence and honest unavailable states | Off plan | 7 Marksheets; 10 Interface | SA-019, SA-020, SA-022 |
| [SA-025](planning/PI-2026-09/stories/SA-025.md) | Count actual provider calls and fallback cost | Open | 4 Research; 10 Cost | SA-011 |
| [SA-026](planning/PI-2026-09/stories/SA-026.md) | Consolidate sector definitions into sector lenses | On hold | 2 Repository; 4 Research | SA-003, SA-009, SA-010 |
| [SA-027](planning/PI-2026-09/stories/SA-027.md) | Retire redundant fallback only when measured replacements work | On hold | 4 Research; 11 Planned redesign | SA-025, SA-026, SA-047 |
| [SA-028 (stretch)](planning/PI-2026-09/stories/SA-028.md) | Repair packaging and compile the browser client | Step 1 (the client) done; step 2 open | 3 Runtime; 10 Interface | SA-001, SA-005 |
| [SA-029](planning/PI-2026-09/stories/SA-029.md) | Verify readiness and recover background ownership | Done | 3 Runtime; 9 Jobs | SA-004, SA-007 |
| [SA-030 (stretch)](planning/PI-2026-09/stories/SA-030.md) | Reconcile or retire stale Atlas projections | Open | 3 Storage | SA-009, SA-013 |
| [SA-031](planning/PI-2026-09/stories/SA-031.md) | Verify final architecture and operator-documentation consistency | Open | All: final consistency check | SA-024, SA-027, SA-029 |
| [SA-032 (stretch)](planning/PI-2026-09/stories/SA-032.md) | Define and enforce the public-read and demo-data policy | Open | 10 Interface | SA-001, SA-024 |
| [SA-033](planning/PI-2026-09/stories/SA-033.md) | Lock reproducible runtime dependencies | Done | 3 Runtime; 13 Validation | None |
| [SA-034](planning/PI-2026-09/stories/SA-034.md) | Detect silent degradation in the watchdog | Done | 9 Jobs; 10 Operations | SA-036, SA-040 |
| [SA-035](planning/PI-2026-09/stories/SA-035.md) | Surface LLM and search provider credit exhaustion | Step A done; B and C open | 10 Operations; 10 Cost | None |
| [SA-036](planning/PI-2026-09/stories/SA-036.md) | Record durable outcomes for every critical job | Open | 9 Jobs | None |
| [SA-037](planning/PI-2026-09/stories/SA-037.md) | Keep deploys from dropping scheduled jobs | Done | 3 Runtime; 9 Jobs | SA-036 |
| [SA-038](planning/PI-2026-09/stories/SA-038.md) | Judge and retire lapsed production-verification milestones | Done | 9 Jobs; 10 Operations | None |
| [SA-039](planning/PI-2026-09/stories/SA-039.md) | Contain adaptive learning: observe-only, live weights back to defaults | Done | 5 Learning | None |
| [SA-040](planning/PI-2026-09/stories/SA-040.md) | Record per-source fetch health and detect new error types | Open | 9 Jobs; 10 Operations | None |
| [SA-041](planning/PI-2026-09/stories/SA-041.md) | Provide a read-only production status fetcher | Open | 10 Operations; 13 Validation | SA-036, SA-040 |
| [SA-042](planning/PI-2026-09/stories/SA-042.md) | Add an outside witness for missed jobs (Healthchecks.io → Telegram) | Open | 9 Jobs; 10 Operations | SA-036 |
| [SA-043](planning/PI-2026-09/stories/SA-043.md) | Run a shadow learner and record paired decisions in observe mode | Off plan | 5 Learning | SA-015, SA-039, SA-045 |
| [SA-044](planning/PI-2026-09/stories/SA-044.md) | Compare valuations only with same-industry peers | Done | 4 Research | None |
| [SA-045](planning/PI-2026-09/stories/SA-045.md) | Compute the five universal factors deterministically | On hold | 4 Research | SA-026 |
| [SA-046](planning/PI-2026-09/stories/SA-046.md) | Read text into dated events and a Catalyst factor | On hold | 4 Research | SA-026 |
| [SA-047](planning/PI-2026-09/stories/SA-047.md) | Decide with the factor engine; switch when it is not worse | On hold | 4 Research; 5 Learning | SA-045, SA-046, SA-014, SA-020 |
| [SA-048](planning/PI-2026-09/stories/SA-048.md) | Charge realistic trading costs and tax in paper P&L | Done | 6 Portfolio; 7 Marksheets | None |
| [SA-049](planning/PI-2026-09/stories/SA-049.md) | Put idle cash to work in normal markets | Done | 6 Portfolio; 8 Discovery | SA-050, SA-051 |
| [FIX-023](planning/PI-2026-09/stories/FIX-023.md) | Deployment buys only on a regime read from live inputs, as of the review session | Done | 6 Portfolio; 5 Learning | SA-049 |
| [FIX-024](planning/PI-2026-09/stories/FIX-024.md) | A buy waits for an analysis made before its close; an unknown regime adds nothing | Done | 6 Portfolio; 8 Discovery | FIX-023 |
| [FIX-025](planning/PI-2026-09/stories/FIX-025.md) | Deployment follows the money and the ideas; a top-up checks NSE's report too | Done | 6 Portfolio; 8 Discovery | FIX-024 |
| [FIX-026](planning/PI-2026-09/stories/FIX-026.md) | The analysis names a new stock's sector from our list; an empty or unknown sector is flagged | Done | 8 Discovery; 4 Research | FIX-024 |
| [FIX-027](planning/PI-2026-09/stories/FIX-027.md) | A decision booked at a session's close reads nothing from after that close | Done | 6 Portfolio | FIX-024 |
| [FIX-028](planning/PI-2026-09/stories/FIX-028.md) | A sold stock leaves the daily review | Done | 6 Portfolio; 8 Discovery | FIX-025 |
| [FIX-029](planning/PI-2026-09/stories/FIX-029.md) | Every door to a buy reads the same facts: the day's regime, the sale and the verdict | Done | 6 Portfolio; 8 Discovery | FIX-025 |
| [FIX-030](planning/PI-2026-09/stories/FIX-030.md) | A generic-graph analysis sees no automobile evidence; a key the old Yahoo table set is re-examined; an unnamed idea stops taking a weekly re-dive | Done | 4 Research; 8 Discovery | FIX-026 |
| [FIX-031](planning/PI-2026-09/stories/FIX-031.md) | Every input a decision at a session's close reads is from before that close | Done | 6 Portfolio; 5 Learning | FIX-027 |
| [FIX-032](planning/PI-2026-09/stories/FIX-032.md) | A home-page watchlist save keeps what it does not show, and a removal there leaves the daily review | Done | 6 Portfolio; 10 Interface | FIX-028 |
| [SA-050](planning/PI-2026-09/stories/SA-050.md) | Apply one sizing rule to every autopilot buy | Done | 6 Portfolio | None |
| [SA-051](planning/PI-2026-09/stories/SA-051.md) | Show the portfolio against the Nifty, with honest labels | Done | 7 Marksheets; 10 Interface | None |
| [FIX-006](planning/PI-2026-09/stories/FIX-006.md) | An anonymous watchlist read never falls back to the owner | Open | 10 Interface | None |
| [FIX-007](planning/PI-2026-09/stories/FIX-007.md) | Server logs are readable only by the owner | Done | 10 Interface | None |
| [FIX-008](planning/PI-2026-09/stories/FIX-008.md) | Operator notices reach only the owner; register the backlog's watchdog entry | Done | 10 Delivery; 10 Operations | SA-011 |
| [FIX-009](planning/PI-2026-09/stories/FIX-009.md) | Index-change notices name only the account's own stocks | Done | 10 Delivery | None |
| [PR-001](planning/PI-2026-09/stories/PR-001.md) | Remove invented figures and fixed demo values; hide operator tools from members | Done | 10 Interface | None |
| [FIX-010](planning/PI-2026-09/stories/FIX-010.md) | Every analysis writes the score history again; screens name only the viewer's stocks | Done | 3 Storage; 10 Interface | None |
| [PR-002](planning/PI-2026-09/stories/PR-002.md) | A weekly results scorecard with a "sold too early" check | Done | 7 Marksheets; 10 Delivery | None |
| [PR-003](planning/PI-2026-09/stories/PR-003.md) | Fresh overnight news: no repeats, published-date freshness, global cues | Done | 10 Delivery | None |
| [PR-004](planning/PI-2026-09/stories/PR-004.md) | Enough researched ideas to fill 10+ positions | Done | 8 Discovery | None |
| [PR-005](planning/PI-2026-09/stories/PR-005.md) | An investment case for every position | Done | 6 Portfolio | PR-006 |
| [PR-006](planning/PI-2026-09/stories/PR-006.md) | A daily company-event feed for held, watched and shelf stocks | Done | 4 Research; 9 Jobs | None |
| [PR-007](planning/PI-2026-09/stories/PR-007.md) | Plain, fact-grounded buy and sell explanations | Done | 6 Portfolio | PR-005, PR-006 |
| [PR-008](planning/PI-2026-09/stories/PR-008.md) | "Your stocks overnight" at the top of the morning brief | Open | 10 Delivery | PR-003, PR-006 |
| [PR-009](planning/PI-2026-09/stories/PR-009.md) | Exit on evidence, not on a price-path miss (shadow, then switch) | Done | 6 Portfolio | PR-002, PR-006 |
| [PR-010](planning/PI-2026-09/stories/PR-010.md) | Four screens for members; an Operator menu for the owner | Done | 10 Interface | PR-001, PR-040 |
| [PR-011](planning/PI-2026-09/stories/PR-011.md) | New data: promoter and insider trades, pledges, shareholding changes | Done | 4 Research; 8 Discovery | PR-006 |
| [PR-012](planning/PI-2026-09/stories/PR-012.md) | Choose models by role, benched on our own data; refresh cost rates | Done | 3 Configuration | PR-007 |
| [FIX-011](planning/PI-2026-09/stories/FIX-011.md) | NSE's per-symbol meta API is gone: restore the surveillance and suspension guards and an industry source | Done | 4 Research; 8 Discovery | None |
| [FIX-012](planning/PI-2026-09/stories/FIX-012.md) | CI is red since 13 Oct: make FIX-007's log-route guard work on any FastAPI | Done | 13 Validation | None |
| [FIX-013](planning/PI-2026-09/stories/FIX-013.md) | Move the fast and reasoning LLM tiers to cheaper current models | Done | 3 Configuration | None |
| [FIX-014](planning/PI-2026-09/stories/FIX-014.md) | Above the 75% cap, a promoter wash must not score as insider buying | Done | 8 Discovery | PR-011 |
| [FIX-015](planning/PI-2026-09/stories/FIX-015.md) | The shock exit reads the re-forecast's trigger, not its sentence | Done | 6 Portfolio | PR-009 |
| [FIX-016](planning/PI-2026-09/stories/FIX-016.md) | Fix the evidence exit's inputs and its switch gate before the shadow starts | Done | 6 Portfolio; 7 Marksheets | PR-009 |
| [PR-013](planning/PI-2026-09/stories/PR-013.md) | Show where losses come from and what waiting costs | Done | 7 Marksheets | PR-002, PR-009 |
| [PR-014](planning/PI-2026-09/stories/PR-014.md) | Switch idle-cash deployment on, then read what it does | Done | 1 Production state; 6 Portfolio | FIX-030, FIX-031 |
| [PR-015](planning/PI-2026-09/stories/PR-015.md) | The evidence exit rule acts | Open | 1 Production state; 6 Portfolio | FIX-015, PR-014 |
| [PR-035](planning/PI-2026-09/stories/PR-035.md) | Read why the buy list offered 2 of 20 ideas, and what 25 to 30 holdings need | Done | 6 Portfolio; 8 Discovery | None |
| [PR-036](planning/PI-2026-09/stories/PR-036.md) | ₹1 crore of paper capital, 25 positions aimed for, 30 at most | Done | 1 Production state; 6 Portfolio | PR-035 |
| [PR-037](planning/PI-2026-09/stories/PR-037.md) | Enough analysed ideas to hold 25 to 30 stocks | Open | 8 Discovery | PR-035, PR-036 |
| [PR-038](planning/PI-2026-09/stories/PR-038.md) | A stock is not refused for having risen since its analysis | Done | 6 Portfolio | PR-035 |
| [PR-039](planning/PI-2026-09/stories/PR-039.md) | Where the funnel lost the stocks that rose | Done | 7 Marksheets; 8 Discovery | None |
| [PR-040](planning/PI-2026-09/stories/PR-040.md) | Members see three screens and load no operator code | Done | 10 Interface | PR-001 |
| [PR-041](planning/PI-2026-09/stories/PR-041.md) | Grade the screen's cut forward before it is widened | Done | 8 Discovery | None |
| [PR-045](planning/PI-2026-09/stories/PR-045.md) | The trades on the portfolio screen: price, result and reason, and why a BUY was not bought | Done | 7 Marksheets; 10 Interface | SA-049, SA-051 |
| [PR-046](planning/PI-2026-09/stories/PR-046.md) | "Ask why" asks the card's own question; text cut short says so | Done | 10 Interface | PR-045 |
| [PR-047](planning/PI-2026-09/stories/PR-047.md) | Buy what the analysis itself would buy, at the price it names | Done | 6 Portfolio; 8 Discovery | FIX-033 |
| [CLEAN-007](planning/PI-2026-09/stories/CLEAN-007.md) | The nightly backup stops emailing the archive | Done | 1 Production state; 10 Operations | None |
| [FIX-017](planning/PI-2026-09/stories/FIX-017.md) | The holding sync reads every NSE corporate-action row it is given, under NSE's code | Open | 6 Portfolio | None |
| [FIX-018](planning/PI-2026-09/stories/FIX-018.md) | The switch gate sets aside a decision whose result can never be known: named, and within a cap | Done | 6 Portfolio; 7 Marksheets | FIX-016 |
| [FIX-019](planning/PI-2026-09/stories/FIX-019.md) | Find out why NSE lists no corporate action for 14 configured codes, and map the stale ones | Done | 4 Research; 6 Portfolio | None |
| [FIX-020](planning/PI-2026-09/stories/FIX-020.md) | Correct the configured codes NSE does not list, and AAVAS's sector | Done | 4 Research | None |
| [FIX-021](planning/PI-2026-09/stories/FIX-021.md) | A Google redirect link is not an article's identity | Done | 4 Research | None |
| [FIX-022](planning/PI-2026-09/stories/FIX-022.md) | The tax estimate at each lot's own cost, and SA-048's loose ends | Done | 7 Marksheets | None |
| [FIX-033](planning/PI-2026-09/stories/FIX-033.md) | A deep dive's idea is the company it was asked about | Open | 4 Research; 8 Discovery | None |
| [FIX-034](planning/PI-2026-09/stories/FIX-034.md) | The screen and the dive read each share's own price history | Built, awaiting its fresh review | 8 Discovery | None |

### Maintain documentation with each story

Each implementation updates the affected sections so that they describe the
new behaviour as current design. It does not add a change note. It also sets
the story's status in the table above and adjusts the relevant human test cases.
The PDF is built from this Markdown only when the owner asks for it or at the
PI's end, so between builds it can be older than this page. Commits, reviews and deploys
belong in STATE.json and the evidence receipts, not in this document. Measured
production state belongs in section 1's table. SA-031 is the final
cross-document consistency check, not a reason to postpone normal
documentation.

## 13. Validation and KT sequence

The DOC-001 [receipt](planning/PI-2026-09/evidence/DOC-001-implementation.md)
and [review](planning/PI-2026-09/evidence/DOC-001-review.md) record how this
document's first current-code edition was checked; each story's receipt
records its own tests. Local validation uses Python 3.13 (the laptop on
Windows, the build box on Linux); production Docker and CI use Python 3.11 on
Linux. All of them install the package versions in `requirements.lock`, so the
interpreter and the operating system are what still differ. Focused checks do
not imply full-suite or platform-parity acceptance.

### The test suite's hermetic boundary

Every `pytest` run passes through [tests/hermetic.py](../tests/hermetic.py),
which [tests/conftest.py](../tests/conftest.py) imports before any application
code. The same four rules hold on a laptop with a `.env` and on a fresh CI
checkout:

| Rule | What it does | Example |
|---|---|---|
| No `.env`, no shell settings | dotenv is off, and every variable the application reads is removed, so settings come from `config.yaml` and the code fallbacks. One is set by the boundary itself: the console archive is off (`CONSOLE_ARCHIVE_ENABLED=false`), or every test's log lines would be written into its sandbox. | A developer's `.env` says `RL_LEARNING_MODE=adapt`; the suite still runs the shipped `observe`. |
| No outbound network | Non-loopback sockets, DNS and `curl_cffi` (yfinance's transport, which bypasses Python sockets) raise `OutboundNetworkBlocked`. A test that triggers one fails, even if the application swallowed the error. | An unmocked thesis review would call OpenRouter; the test fails, naming `thesis_reviewer.py` and `openrouter.ai:443`. |
| An empty working directory | The application keeps runtime state under `data/` and `outputs/` relative to the working directory, as under `/app` on Railway. Each test runs in its own empty temporary directory, seeded only with the three tracked files the application reads by relative path. | A test that toggles a managed ticker changes its sandbox copy, not the checkout's `data/managed_tickers.json`. |
| The checkout is off limits | An audit hook refuses any access to the checkout's `data/`, `logs/` and `outputs/`, and any write elsewhere in it. | A test reading local MARUTI predictions fails; the discovery test builds its own predictions tree. |

A run deletes its temporary folder when it ends. A run that is killed cannot, so each run also
starts by deleting the folders of killed runs that have not changed for a day, its own kind and
pytest's (`clear_leftovers`).

Why it is this strict: on 2026-09-27 a socket guard alone saw 74 blocked
attempts, while yfinance's `curl_cffi` requests were invisible to it. The full
boundary then found 286 Yahoo requests, 178 OpenRouter attempts and 124 NSE
session attempts. The tests had also been writing 149 paths in the checkout
(35 targets once temp files are grouped) and reading 24 untracked runtime
files. Most network traffic came from tests that booted the full app, whose
startup ran the RL self-heal thread; those tests boot the app as an API-only
worker.

The boundary does not reach child processes (the eval CLI smoke test and the
browser suite); they inherit only the cleaned environment. It sees Python's own
socket, DNS and file calls, and `curl_cffi`. It does not refuse a directory
listing or existence check, a native library's own file access (pyarrow, or
SQLite given a `file:` URI), a Windows short-name spelling of the checkout, or
a numeric-IP connection on the Windows asyncio loop. The application builds one
absolute checkout path, in the startup calendar check, and the test fixture
stubs it. A Windows-only retry in
[core/utils/atomic_io.py](../core/utils/atomic_io.py) absorbs the transient
`PermissionError` of a rename on Windows; Linux renames never retry.

### Replaying the fixed rules over past years

`scripts/rule_replay.py` (a read-only report run by hand) answers "would this rule have done
better?" from stored history instead of months of live trades. The weekly screen, the entry band,
the sizing and its caps, the stops, the index sleeve and the charges are fixed rules, so it calls
the live functions for each and copies none. The AI's verdict is not replayed: a model asked today
about March 2025 knows what happened next. The screen's best stocks stand in for its ideas, and
every result says "rules only; the analysis is not replayed".

- **Nothing later is read.** `History` holds the daily price files behind a clock that only moves
  forward, in two steps a day: at the open only that session's opens are known, at the close the
  whole day. A read of a later session, corporate action or deal raises `LookAhead`. Every decision
  is made on a session's close and filled at the next session's open.
- **The history is as it was.** A stock delisted since is in it on the days it traded, and one that
  stops trading on the way ends at its last close. Splits and bonuses are converted by the price
  view (section 8) as of the day being replayed. NSE's archive answers a holiday with the session
  before it; such a file is left out and counted.
- **Two versions side by side.** A version is a small JSON file (`RuleSet`: signal weights, band
  width, stop multiple, new positions a day, holdings, sector cap, ideas a week); what it leaves out
  is the live rule, and an unknown key is refused. Without a file it asks the question it was built
  for: the live signal weights against more on momentum. Its pass rule was written before any run
  and sits in the script as constants: only weeks whose 30-session result ended before 10 Jul 2026
  count, because the idea came from the screens after that. Versions given by file get figures and
  no verdict.
- **What it cannot show:** TRIM, ADD, SWITCH and the filing exits (they read forecasts and news),
  insider buying, surveillance, pledges and free float (no history), and dividends. The output
  lists them.

`scripts/rule_replay_live.py` is the check on the replay itself. It starts from the live book as the
ledger left it on a day, offers what the live shelf held each day, and sets three replays beside the
live book: its own trades, the rules with live's top-ups and switches given, and the rules alone. It
prints percentages and counts, never a stock or an amount. Example: if the first of the three is 0.4
points from live, that is the price of filling a session later, and the rest of a gap is rules.

Older history than the store holds comes from a folder (`--older`) of files fetched from NSE for the
purpose; the script itself asks the network for nothing and writes nothing.

### The build box's test guard

The build box has little memory and shares it with the editor and other
sessions, so there the full suite runs through
`scripts/ci/guarded_suite.py`, as does the test run before a push. A runaway run ends the tests, not the box. It runs two
steps, every test but the browser files and then the browser files, and both
must pass. It stops a run when the container's anonymous memory is over
2,400 MB (page cache is not counted: it fills the cap in a healthy run), or when
a test or an idle stretch passes its time limit. Processes a test leaves behind,
such as a browser whose test timed out, are found by lineage and ended: after
each browser test and at session end. One guarded run at a time on the box: a
second start, from any checkout, is refused at once (exit 6), so two full suites
never share the memory. CI and other machines run pytest itself.
Limits, exit codes and the log:
[tests/TEST_DOCUMENTATION.md](../tests/TEST_DOCUMENTATION.md).

### Continuous integration

The CI workflow, [.github/workflows/ci.yml](../.github/workflows/ci.yml), runs
its jobs side by side on Linux with Python 3.11 and no secrets, on a push to
`main` or to `ci-trial/**`:

- the whole `tests/` tree, in four processes (pytest-xdist). A process's network
  calls and checkout writes outside any test are handed to the main process, so
  they still fail the run, and one notice gives the run's counts. In GitHub Actions each failed test, each errored setup or
  teardown and each network call or checkout write outside any test is also written
  as an annotation (`tests/ci_annotations.py`), so a red run names what failed;
- the dependency-lock guard (`scripts/ci/check_lock.py`, §3), the broad-exception guard
  ([scripts/ci/check_broad_except.py](../scripts/ci/check_broad_except.py)),
  `check_kt_docs.py`, the architecture map's guard
  (`tools/architecture_map/model/check.py`), the production-watch guard
  (`scripts/ci/check_watches.py`), the deletions guard
  (`scripts/ci/check_deletions.py`: a new delete of a file or table fails
  until it is listed with its reason; `docs/modules/DELETIONS.md` is the
  inventory, and says what the guard cannot see), the handoff-size guard
  (`scripts/ci/check_handoff_size.py`: the planning handoff's current section
  stays within 8 KB) and the reviewed-code guard
  (`scripts/ci/check_reviewed_code.py`: a decision-path story's merge on main
  holds the code its fresh review accepted; it only reports until 16 Jan 2027);
- the browser suites in Chromium (`npm run test:frontend`): chat rendering, the
  member screens, no invented figures, the Atlas and every main screen. Each of
  five groups (`screens`, `member`, `figures`, `atlas`, `ui`) is a job of its
  own, which runs one test file at a time, so no runner runs several browsers at
  once, and a failed group does not stop the others. In GitHub Actions each failed test is also written as an annotation
  (`scripts/ci/gha_test_annotations.mjs`), which can be read without a token on a
  public repository; the job's log needs repository admin.

`python scripts/ci/check_github_ci.py` says what CI concluded for a commit, by
default the one at `origin/main`: green, red with the failed jobs, steps and
annotations, no verdict yet, or unreadable. Only green exits 0. Every push to
`main` is checked with it (AGENTS.md).

**Trial (CI-1): GitHub before the push.** The push gate also gives the commit it is
about to test to `ci-trial/<sha>` and notes the box suite's verdict
(`scripts/ci/ci_trial.py`; records in `analysis_data/ci-trial/`, which git
ignores). Neither step can hold a push. It stops after ten compared pushes;
`ci_trial.py report` sets the two side by side. The box's suite stays the gate.

The architecture map's guard fails when `docs/architecture-map/model.json` or
`TREES.md` differs from a fresh run of its generator, when the map names a
path, function or setting that does not exist, when a job, route or Python
file belongs to no module, when a job does not say what it
reaches, or when a step of its stock trace or guided tour names something
the map lacks. After a code change,
`python tools/architecture_map/model/generate.py` rewrites both files. The map's
page, the Atlas (`docs/architecture-map/atlas.html`), is one self-contained file
built from the model by `tools/architecture_map/atlas/` (its own npm project,
`npm run build`); a test fails when the page was not built from the committed
source, or shows other modules, logic, flows, stores, jobs, settings, production
values, trace or tour than `model.json`. A change that adds or moves a job, route, module, store or flow
updates the map's curated model (AGENTS.md). The map is developer
documentation: nothing of it ships in the image.

The broad-exception guard fails when new code catches every exception without logging,
re-raising or using it. The 154 handlers that already did so are grandfathered
in a burn-down list; they were not reviewed one by one. The list counts
handlers per function, so a change that fixes one grandfathered handler and
adds another in the same function passes. Test-only tools are pinned in
[requirements-test.txt](../requirements-test.txt); the runtime packages come
from `requirements.txt` at the versions in `requirements.lock` (§3).

### KT documentation tools

Maintainer commands, with the required local dependencies installed:

```text
python scripts/docs/run_kt_checks.py
python scripts/docs/build_kt_pdf.py
python scripts/docs/check_kt_docs.py
python tools/architecture_map/model/generate.py
python tools/architecture_map/model/check.py
```

The last two keep the architecture map current: the generator rewrites
`docs/architecture-map/model.json` and `TREES.md` from the code and the curated
model, and the guard fails, naming what is missing, when they disagree.

The test runner copies tracked source to ignored `analysis_data/`, excludes
`.env`/runtime stores, disables dotenv, and blocks external transports and test
subprocesses. It exercises a fixed selection of existing tests, not all
independent financial invariants. The PDF builder needs Python `markdown2` and
local Playwright/Chromium; it does not start the application. The checker
validates links, the roadmap rows against STATE.json, the job table against
the scheduler, selected repository config values, the header revision and the
PDF's freshness.

### KT sessions

| KT session | Walkthrough |
|---|---|
| Product/data | Sections 1–4: production state, a symbol, its identity, source dates and statuses, dimensions, the decision gate and the research verdict. |
| Predictions/learning | Section 5: envelope row to review checks, feedback, weights or proposals, lessons and dossier dates; explain the grading gaps and the learning mode. |
| Portfolio/marksheets | Sections 6–7: advice to transaction, the data and identity holds, the P/L example and different evaluation rules. |
| IPO/discovery | Section 8: calendar to captured facts, history, post-listing candidates, and the dark P3 path from deep dive to a stored, narrated and graded verdict. |
| Operations/roadmap | Sections 9–12: scheduled work to persisted output and per-ticker outcomes, outbox states and the dead-letter view, the backup drill and restore runbook, the watchdog and the operations backlog, and the planned redesign. |

Practical, non-code-intensive duties are in the separate
[Team Human Testing Guide](TEAM_TESTING_GUIDE.md). Testers should be able to
explain outputs and compare evidence without reading prompts or reviewing code.
