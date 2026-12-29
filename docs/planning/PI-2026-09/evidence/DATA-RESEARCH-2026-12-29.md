# Data, page speed and CI: what was measured on 29 Dec 2026, and the plan

The owner asked for research before any task. Each figure is marked **[M]** measured, **[E]** estimate, **[S]** from a source (end of page).
Production was read only (counts, sizes, dates). Cards: [FIX-101](../stories/FIX-101.md), [SA-028](../stories/SA-028.md),
[DATA-1](../stories/DATA-1.md), [DATA-2](../stories/DATA-2.md), [DATA-3](../stories/DATA-3.md), [CI-1](../stories/CI-1.md).

## 1. Why pages are slow

| Part | What was seen | Cause |
|---|---|---|
| `GET /portfolio` | 9.8 s, the week's only open (28 Dec 17:39 IST) [M] | One download per holding (25). The disk copy of settled closes was written once in its life (18 Dec) [M]: only a page opened after 18:00 fills it, no job does |
| `GET /ui/bootstrap` (Today) | 0.6 to 1.9 s, 7 of 7 opens [M] | Every open asks Yahoo for every price again. Nothing is shared between opens or users, so ten users mean ten times the calls |
| The screens' code | a first open downloads 1,214 KB of code; compiled ahead, the same screens are 112 KB [M, sizes]. On an imitated phone the first view takes 21.1 s, compiled ahead 1.1 s [M] | React's development build, and Babel compiles all screens on the phone at each open. `.jsx` files leave the server uncompressed [M] |

**Python is not the cause.** The two workers used 415 s of processor time in 28.8 hours [M], under 1% of one core. Rust would speed up a part
that is idle. Next.js would add a second, Node server (more memory) and a rewrite of about 500 KB of screens, and the price downloads would
still take 9.8 s. The cure is stored prices plus screens compiled before the deploy; both lower the server's load.

## 2. The data: where it stands

- Volume 4,838 MB, used 939 (583 on 3 Dec): about 14 MB a day [M]. At that pace the 500 MB warning comes in about 8 months [E].
- **Backups are 405 MB, 43% of what is used:** seven full copies, each about 1 MB larger than the night before [M], so about half the growth [E].
- **All seven are on the disk they protect.** If the volume is lost, so is every copy. The off-site code exists and has never run: no bucket.
- Largest others [M]: market prices 112, run logs 111 (`search_shadow` 48, `analysis_rich` 30, its readable twin 20), predictions 101
  (3,907 files), `scores.db` 42, learning 36, `telemetry.db` 22.
- Disk **is** watched (06:30: free space, the log archive's size). Missing: size per store, its history, and a forecast.
- The harness: 2.2 GB of raw transcripts in about three weeks, 27 GB free [M]. Its `harness.db` already turns them into metrics.

## 3. The design

```text
events (as today: SQLite rows, JSONL)            raw, 90 days, on the volume
 ├─ nightly bridge ─► metrics.db                 one row a day per source and name: count, sum, p50, p95, max; kept for good
 └─ month closed   ─► Parquet, zstd ─► bucket    kept by class (below); dropped here only after rows and hash match there
                       └─ DuckDB or pyarrow      opened only when a question or the learning needs it
```

**One rule for order:** count first, archive second, check the archive, then remove. The known silent fault of such designs is a summary
rebuilt after its raw rows are gone, which empties it [S1]; the bridge therefore never rewrites a closed day.

| Class | Examples | Raw on the volume | Kept in all |
|---|---|---|---|
| A. Decisions | recommendations, reasons, forecasts, trades, their results, the prices known then | as today | **at least 5 years**: the research-analyst rules ask for it once registered [S2]; the learning needs it too |
| B. Learning inputs | search results seen, full analyses, predictions | 90 days, or longer where a reader needs it | 3 years |
| C. Operations | model calls, requests, jobs, warnings | 90 days | raw 1 year, daily metrics for good |
| D. Errors | grouped issues with an example | 90 days after last seen | 1 year |
| E. Console text | every printed line | 30 days | 90 days |
| F. Personal | accounts, chat | the account's life | erased with the account, in archives too: never put in Parquet |

**Accuracy:** no reader of a live decision changes its source in DATA-1 or DATA-2. A longer, clean history can help the learning; that is not
shown yet, and nothing here claims it. **Tokens:** a phase asks a metrics row instead of reading logs.

## 4. The database

Tried on our own log (`harness.db`, 61,571 model calls), one question, "calls and tokens a day by model" [M]:

| | Today | 50 times the rows | Memory |
|---|---|---|---|
| Metrics table in SQLite | 0.2 ms | 0.3 ms | none of note |
| Raw rows in SQLite | 0.07 s | 4.55 s | 15 MB |
| Raw rows in Parquet, read by DuckDB | 0.03 s | 0.06 s | about 130 MB, only while asked |

The whole log: 71.9 MB in SQLite, 12.6 MB in Parquet, 5.7 times smaller. (The 50-fold rows are copies, so their size on disk proves nothing.)

| Choice | Verdict | Why |
|---|---|---|
| **SQLite for metrics, Parquet for history, DuckDB to read it** | **now** | no new server, no idle memory; SQLite's own advice fits one server with few writers [S3] |
| Postgres | when a trigger is met (B-403) | right for users, portfolios and chat; for logs it adds a server that is always on |
| pgvector | with Postgres, when a search needs it | under a million rows plain search is enough [S4]; none of our logs needs search by meaning today |
| TimescaleDB | not now | daily summaries of a few thousand rows need no extension |
| ClickHouse, Loki, VictoriaLogs | no | made for far more; in one company's test (500 GB of logs) VictoriaLogs took about 1.3 GB of memory and Loki 4 GB [S5]; our whole app takes 1.5 |
| DuckLake | watch | 1.0 since April 2026 [S6]; useful once many writers share the archive |

**Cost** [S7]: the volume is $0.15 per GB a month, a bucket $0.015, memory $10. Everything here is cents a month; a database server that is
always on would be a few dollars [E].

## 5. CI under 5 minutes

- Last 7 days: median 14.8 min, p90 16.2 (13 runs) [M]. Four Python parts and a split browser job: about 5 to 6 min [E].
- **Free:** standard runners cost nothing on a public repository, up to 20 jobs at once on the Free plan [S8]. If the repository becomes
  private, the minutes count against an allowance. GitHub's machines do the work: no load on production or this box.
- **The larger gain:** nobody waits for CI. What waits is the suite on this box before each push, 35 to 47 minutes [M], which also blocks the
  paper's checks and browser work. If a pushed candidate branch passes the same tests on GitHub first, that wait goes. CI-1 tries it.

## 6. Order

The paper keeps its place and its deadlines; so do OPS-008 (due 31 Dec) and PR-021's build. Then: DATA-4, SA-028 step 1, FIX-101, DATA-1, CI-1, DATA-2, DATA-3.
DATA-4 is first because a link not written today is lost. SA-028 step 1 moved before FIX-101 once it was timed: it is the longest wait a user has.

## Not known

- A user's own travel time to the server. It runs in the US (`us-west2`); the log's times leave the journey out. B-404.
- Whether a longer history makes forecasts better.

## Sources

S1 [Tiger Data](https://www.tigerdata.com/blog/how-retention-policies-silently-break-continuous-aggregates) ·
S2 [SEBI Research Analysts Regulations](https://thc.nic.in/Central%20Governmental%20Regulations/Securities%20&%20Exchange%20Board%20of%20India%20(%20Research%20Analysts)%20Regulations,2014.pdf) (confirm the wording with counsel) ·
S3 [SQLite](https://www.sqlite.org/whentouse.html) · S4 [EDB on pgvector](https://www.enterprisedb.com/docs/pg_extensions/pgvector/using/) ·
S5 [TrueFoundry's test](https://www.truefoundry.com/blog/victorialogs-vs-loki) ·
S6 [DuckLake 1.0](https://ducklake.select/2026/04/13/ducklake-10/) · S7 [Railway pricing](https://docs.railway.com/pricing) ·
S8 [GitHub billing](https://docs.github.com/en/actions/concepts/billing-and-usage), [limits](https://docs.github.com/en/actions/reference/limits)
