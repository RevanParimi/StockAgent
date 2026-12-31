# M2 Data layer: deep dive

Card [MOD-2](../planning/PI-2026-09/stories/MOD-2.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured in production by read-only reads on 1 Dec 2026, about 03:55 to 04:15 IST (deploy `e394416a`, commit `a1fab4c`), or counted in the saved Railway logs where named. Counts, sizes, dates, versions and public market data; nothing about a holding beyond counts and percentages |
| **[C]** | Read from the code, or from a library's code at the version production runs |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

Production runs pandas 3.1.1, yfinance 1.3.0 and numpy 2.4.6 **[M]**.

## Read this first: three faults that reach money decisions

| Card | In one line | Step |
|---|---|---|
| [**FIX-038**](../planning/PI-2026-09/stories/FIX-038.md) (fixed in the code, accepted 1 Dec; not deployed) | Readers of Yahoo's price history return nothing: every stop is the 12% floor, **the trailing stop cannot fire**, no investment case has a price level | sell |
| [FIX-039](../planning/PI-2026-09/stories/FIX-039.md) (fixed in the code, accepted 3 Dec; not deployed) | The bulk and block deal cache is cut at 70 rows a kind: 15% of the weekly screen's rank told its 60 candidates nothing apart | invest |
| [FIX-040](../planning/PI-2026-09/stories/FIX-040.md) (fixed in the code, accepted 3 Dec; not deployed) | The analyst's RBI repo rate (four different values in a month) and rubber figure come from search snippets | invest |

## 1. In one tree

```
M2 Data layer
├── 2.1 Prices and closes ..... which number is "the close"; NSE's daily files; Yahoo's history
├── 2.2 Sector data bundle .... one fetch pass per analysis: 10 sections, each with a status
├── 2.3 Identity .............. which company a ticker is, on a date
└── 2.4 Other feeds ........... news, filings, macro, surveillance, deals, fundamentals, peers
```

**What makes this module hard to see:** a source that fails, lags or changes shape rarely stops
anything. The reader returns empty, a default, an older value or a cut-off list, often with only
a DEBUG line, which no stored log keeps. FIX-038 hid that way.

### 1.1 Prices: three ways to ask for a close, and two traps

```
"What did X close at?"
├── get_verified_close(X) ............ "the latest": base close of a new forecast
├── cross_check_close(X, y, D) ....... session D: the daily review
└── pricing.session_close(X, D) ...... session D: the portfolio (same fetch as the review)

Each compares Yahoo with NSE (close_verifier._compare):
  within 1% ──────► Yahoo's value, "agree"      ◄── trap 1: values are compared, not dates
  further apart ──► NSE's value + a warning
  one missing ────► the other

Session D only (the review and the portfolio, FIX-065 and FIX-080), whatever Yahoo said:
  NSE answered with its row of D ──► that row ("agree" if Yahoo's D is within 1%, else "nse")
  else D's bhavcopy is on disk ────► its close, "nse" (close_verifier.bhavcopy_session_close)
  else Yahoo's, dividends not taken off, "yfinance". Did NSE list a bonus, split, rights issue
       or demerger ex after that close, by today? (corp_actions.basis_changed; a fund or an SME
       stock is asked for by itself)
         yes ──────────────────────► no close: Yahoo may have rewritten it; nothing trades
         no, or no list answers ───► it stands; from an older day, the stale-close gate stops it
```

- **Trap 1: "agree" can return an older close** (B-112). When Yahoo's newest bar is a session
  behind and within 1% of NSE's close for D, the result is Yahoo's old value, dated the old
  session, so it reads as stale **[C]**. For session D the review and the portfolio now take
  NSE's row of D, or D's bhavcopy (FIX-065) **[C]**; `get_verified_close` ("the latest") still
  returns the older value. Since 1 Nov, **18 paper-lane reviews** on 4 sessions hit
  it; NSE's daily file had the right close every time. 12 were skipped. 6, from before the gate
  was enforced, were graded on the previous day's close. The live review had no `stale_price`
  row in that time, and none of the portfolio's 148 advice rows had a data-gate note **[M]**.
- **Trap 2: `get_price_history` never holds today's bar** (B-113). It passes today as Yahoo's
  `end`, which yfinance treats as exclusive (`_price_history`, yfinance 1.3.0 `multi.py`)
  **[C]**. The scheduled 16:30 review grades the **previous** session, so it loses nothing
  there. After a close, anything that asks for "the latest" sees yesterday: technicals of an
  analysis run that evening, and `get_verified_close`, which then returns yesterday's close as
  "agree" when the day moved 1% or less **[C]**. How often a forecast was made after a close
  cannot be read: an envelope stores only the date it was made (`generate_forecast.py`)
  **[C]**. The portfolio's `session_close` asks through the day after, so it is not
  affected **[C]**.
- **Of 84 "disagree" warnings** since 6 Nov (26 stocks), 82 were 1 to 5% apart. Matched to NSE's
  daily files, using only sessions up to the day of the warning: in 33, Yahoo's value was an
  earlier session's close (31 of them the one before NSE's); in 50 it was no close up to that
  session; in 1, NSE's value matched none **[M]**. NSE's value wins in all of them **[C]**.
- **NSE's answer is remembered for the day, a failure is not** (FIX-037) **[C]**: it is asked
  again, twice at most a day for each stock and date, and each failed ask is a WARNING.
- **Yahoo rewrites its past closes; NSE does not** (FIX-080) **[M]**. Read on 25 Dec 2026, the close
  before the ex-date of a bonus or split in 14 stocks: all 14 restated, two of them wrong or missing in
  Yahoo's own list of splits (SBCL the day after its bonus, BOSCHLTD). 5 of 6 rights issues were
  restated by 0.2 to 19% and none listed; 3 of 3 demergers were not restated.

**The shape of Yahoo's history (FIX-038).** yfinance returns **two-level columns** (field,
ticker) even for one ticker. Since FIX-038 `get_price_history` returns one level (Close, High,
...), and the readers below use complete sessions only: Yahoo sends the newest session as a row
without prices for hours (28 of 28 held symbols at 06:33 IST on 1 Dec) **[C] [M]**. Before it,
the frame was passed on as it came:

```
get_price_history(X)  ─►  frame["Close"] is a one-column TABLE, not a list
├── takes the first column ─► works: technicals, the close checks, the results line
└── treats it as a list ────► returns nothing, silently
    ├── advisor.atr_pct ............ 0 ─► every stop = the floor
    ├── advisor.peak_close_since ... none ─► no trailing stop
    ├── cases.purchase_stop ........ (0, 0) ─► no price level on a case
    ├── the review's volume ratio .. none
    └── compute_atr_pct ............ 0 ─► forecast path shape; thesis trigger
                                     (which also imports a module that does not exist)
```

Measured effects are on the card: all 536 advice rows since July have a 12.0% stop, 17 of 17
cases have no price level, and 0 of 2,024 graded days have a volume ratio **[M]**.

**NSE's daily files** (the "bhavcopy"): one parquet a trading day, every series as sent. 550
files from 10 Sep 2024 to 30 Nov 2026, 110 MB; the newest has 3,601 rows **[M]**. They restate
no split, bonus or demerger; discovery reads them through the price view (FIX-034) **[C]**.

### 1.2 The bundle: what arrived in November

770 analyses from 1 Nov to 1 Dec 04:00: **762 `ok`, 7 `degraded`, 1 `hollow`** **[M]**.

| Section | Source | Not `ok` in those 770 **[M]** |
|---|---|---|
| company_news | Serper (NewsAPI behind it, not configured) | 1 empty |
| sector_policy_news | Serper | 1 empty |
| macro_context | Yahoo + Serper | none, **but see below** |
| policy_deep_dive | one Tavily page, cached by month | none (592 from the cache) |
| fundamentals (essential) | Yahoo statements | 2 empty |
| technicals (essential) | Yahoo history | 3 failed, 1 empty |
| commodities | Yahoo | 640 not applicable (not automobile) |
| flows_sentiment | NSE deals, FII/DII, fund prices | none; 150 had no fund list for their graph |
| peers_valuation (essential) | Yahoo | 3 failed, 1 fallback; 146 said "peers unavailable" |
| dossier | the learning loop | 310 not applicable |

- **`ok` does not mean right.** All 770 macro sections read `ok`; 96 of them carried the
  built-in repo rate (FIX-040), and the section's `reason` says so **[M]**.
- **The 3 failures** were newly listed stocks with one day of prices (JPL, SMT, TONBO, three
  Saturdays): `get_seasonal_pattern` raises on one row, which fails technicals and
  peers_valuation together (reproduced locally). It is a separate fault, not the column shape:
  any one-row frame does it. It is in FIX-038 **[M, C]**.
- **The 2 empty fundamentals** were `TVSMOTORS`, asked of Yahoo as `TVSMOTORS.NS` although the
  registry says `TVSMOTOR.NS` (B-114) **[M, C]**.
- **Industry lenses** are on (`lenses.enabled: true`, switched in the code 24 Dec 2026); the counts above were
  read with them off **[C]**.

### 1.3 Identity

- The registry, `config/instruments.yaml`, holds **11 records**: 5 renames, 2 aliases, 2
  unresolved (TATAMOTORS, HEXAWARE) and 2 delisted **[C]**. It is in the image, not on the
  volume.
- The learned cache `data/yf_symbol_cache.json` has **1** entry, the same code on another
  exchange; no mapping to another company's code **[M]**. A bad entry for a known Indian
  ticker is removed from the file when it is next read **[C]**.
- **One reader skips the registry:** `fundamentals.py::_nse_ticker` builds `{TICKER}.NS` itself
  for statements, shareholding and company info (B-114) **[C]**.
- A registry file that cannot be read makes **every** identity unresolved: research abstains,
  the review does not grade, and holdings are held **[C]**.

## 2. Data it keeps

Everything under `data/` is on the volume and survives a redeploy. **The nightly backup leaves
out** the top-level folders `market_cache/`, `tavily_cache/`, `nse/`, `macro_news/` and `eval/`
(`backup.py::EXCLUDE_DIRS`; `data/archive/` is kept) **[C]**.

| Path | One record | Now **[M]** | Written by / read by | Backed up |
|---|---|---|---|---|
| `data/market_cache/bhavcopy/<day>.parquet` | one security's day | 550 files, 110 MB | 19:00 job, Saturday run / discovery, weekly review, executable-price check | no |
| `data/discovery/corporate_actions.json` | one NSE action row | 5,034 rows, 10 Sep 2024 to 30 Nov | 19:00 job, Saturday / price view | yes |
| `data/discovery/listing.json` | a symbol's series and ISIN | 3,752, as of 27 Nov | Saturday / "is it a company" | yes |
| `data/discovery/surveillance.json` | a security's ASM/GSM stage | 3,599, as of 27 Nov | when read / screen guards, buy sizing | yes |
| `data/market_cache/bulk_block.json` | one deal | **140 (70 + 70)**, fetched 28 Nov | Saturday / screen, IPO tracker | no |
| `data/market_cache/corporate_events.json` | a stock's board meetings | 46 stocks, 871 rows | the 16:30 portfolio run / results dates | no |
| `data/tavily_cache/<month>/<hash>.txt` + `.meta.json` | one query's page text | 1,310 files, May to Nov, 0.8 MB | bundle, learning agents | no |
| `data/macro_news/<day>_macro_feed.json` | one headline, rated | 65 days from 1 Sep, 2.2 MB; 1,347 entries in the last 30 | the two macro jobs / brief, daily review, chat | **no** (B-118) |
| `data/archive/macro_news/` | days past 90 | not there yet | the cache's retention / nothing | yes |
| `data/peer_profiles.json` | a listing's industry and cap | 279, looked up 12 to 28 Nov; 7 without an industry | bundle / peers, lenses | yes |
| `data/company_names.json` | ticker to name | 77 | orchestrator / news queries | yes |
| `data/nse/key_registry.json` | NSE field names for a ticker | 226 tickers | NSE prefetch | no |
| `data/yf_symbol_cache.json` | a learned Yahoo symbol | 1 | self-heal / every price | yes |
| `data/logs/data_health.jsonl` + `telemetry.db.data_health` | one analysis | 2,173 lines | orchestrator / gate, reports | yes |
| `data/logs/search_shadow.jsonl` | one analysis's searches | 347 rows, 13.7 MB | search shadow / nothing in the product | yes |
| `data/logs/search_shadow_budget.json` | this week's calls | 96 per engine from 28 Nov | search shadow | yes |
| `data/financials/<NSE CODE>.json` | one company: its reported figures by period, source and publication time, NSE's list of its filings, which were read (PR-021) | none yet | the financials shadow / itself | yes |
| `data/logs/reported_financials.jsonl` | one analysis: the block the store would have given, beside the fundamentals text it read | none yet | the financials shadow / nothing in the product | yes |
| `data/logs/api_usage.json`, `api_usage_events.jsonl` | month's search calls; one run's | Nov: Serper 4,434, Tavily 254; 2,547 events | every search / usage view | yes |
| `data/market_cache/symbol_meta.json` | (a leftover: no code names it) | 1,394 entries, last written 31 Oct | nothing **[C]** | no |

`ipo.json` and `index_constituents.json` in `market_cache/` belong to M8 and M6; `data/events/`
to M7.

**Kept in memory only, so gone at a restart [C]:** NSE closes for the day (a failed ask is not kept: it is asked again, twice at most a day for each ticker and date, FIX-037),
NSE market flows for the day (an empty answer included), fund momentum for the week, commodity
prices for the day, the repo rate for up to 60 days and the rubber figure for 4 hours (FIX-040, not
deployed: neither is kept; the rate is a reviewed setting and there is no rubber figure).

## 3. Logs it writes

| Log | M2's part | Survives a redeploy |
|---|---|---|
| Console archive (`data/logs/console/`) | every M2 line at INFO and above | yes |
| `telemetry.db.app_logs` | its WARNING and ERROR lines | yes |
| `data_health` (file and table) | each section's status, source, date and reason | yes |
| `decision_gate.jsonl` (M3) | `stale_price` and identity reasons | yes |
| `llm_calls` | the macro news reviewer's calls (`macro_reviewer`) | yes |
| **DEBUG lines** | NSE FII/DII, bulk and event fetch failed; ATR, peak-close and volume-ratio failures (a failed NSE close is a WARNING since FIX-037) | **never written** (B-116) |

**Line prefixes:** `[close_verifier]`, `[yfinance]`, `[bundle_builder]`, `[serper]`, `[tavily]`,
`[NseIndiaApi]`, `[NseKeyRegistry]`, `[bhavcopy]`, `[corporate_action_list]`,
`[surveillance]`, `[corporate_events]`, `[bulk_block]`, `[nse_market]`, `[macro]`,
`[MacroFetcher]`, `[MacroNewsCache]`, `[peers]`, `[symbol_resolver]`, `[instruments]`,
`[api_usage]`, `[search_shadow]`, `[financials]` **[C]**.

**`app_logs` since 1 Nov [M]:** 96 `RBI settings fallback`, 84 close disagreements, 6 bundle
sections raised, 2 `No quarterly income data`. No line for a Serper, NewsAPI, Tavily, NSE
filing, price-file, listing, action-list, surveillance, bulk/block, macro-price or reviewer
failure.

**The usage counter's limits are not the account's.** "Serper 4,434 of 2,500" compares with a
default in the code (`api_usage.py::_LIMITS`) **[C, M]**. What is left on the account is M12's
06:25 read. Tavily's limit is the watchdog's own setting (`watchdog.degradation.monthly_budget.tavily`,
500 searches: 1,000 credits at 2 a search) unless `TAVILY_MONTHLY_LIMIT` is set **[C]**.

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md) and `scripts/ci/check_deletions.py --list`. **M2's
delete calls are all listed:** old price files (`eod_store.py::EodStore.prune`), a half-written
news file (`macro_news_cache.py::_save_file`) and an NSE client's temporary folder
(`nse_client.py::close_nse`).

| What | When | Where it goes |
|---|---|---|
| Price files past 550 sessions | each sync | deleted (a cache of NSE's files; B-96) |
| A news day older than 90 days | when an update adds news | `data/archive/macro_news/`. The first was due at 1 Dec's 07:30 job at the earliest, after these reads |
| The month's search counters | the first call of a month | appended to `data/archive/logs/api_usage_months.jsonl` |
| A learned symbol that names another company | when read | removed from the cache |
| Caches written over | each fetch | not kept: bulk/block, board meetings, listing, surveillance, action list, peer profiles, symbol and name caches |
| NSE field-name registry and company names, merged and written over | on discovery | not kept (added to DELETIONS.md by this card) |
| The search shadow's weekly counters | each call; reset on Saturday | not kept (added too); each row of the shadow log carries the count |

Until the waiting push, production runs `a1fab4c`: step C2's kept copy of a news day file is
not deployed **[M: the deployed commit]**. A day file that a failed write would damage is
left as it was **[C]**.

## 5. When it runs

| Trigger | What M2 does |
|---|---|
| Mon-Fri 07:30 `macro_daily_news` | two policy searches (and NewsAPI headlines, if a key were set); one model call rates them |
| Mon-Fri 09:00, 12:00, 15:00 `macro_market_news` | the same for two market searches |
| Mon-Fri 19:00 `bhavcopy_daily_sync` | price files for the last 7 days, prune, then NSE's action list. `partial` if a day or the list failed |
| Sat 12:30 `discovery_weekly` (M6) | the same sync and action list, bulk/block deals, the listing; surveillance when the guards read it |
| 16:30 review and portfolio run (M4, M5) | the session close of each stock, `/news` per reviewed stock, board meetings for held stocks |
| Every analysis (M3) | NSE prefetch, then the bundle: 3 news searches and 1 Tavily page, up to 25 peer lookups; after it, the search shadow, and the financials shadow (NSE's results lists at most daily, at most 40 filings, Yahoo's statements at most weekly). More searches when the repo-rate or rubber lookup is not cached (a miss is never cached, so each one searches again; FIX-040, not deployed: neither searches), and 3 when a stock has under 30 days of prices |
| Every price | identity (registry, learned cache) |

On 29 Nov to 1 Dec 04:00 each of M2's three jobs' recorded runs was `ok` (5 runs) **[M]**.

## 6. Settings

**Production [M]:** of the data variables checked by name, only `SERPER_API_KEY` and
`TAVILY_API_KEY` are set. So every other value is `config.yaml`'s or the code's, and
**`NEWSAPI_KEY` is not set: the NewsAPI fallback and the daily headlines never run [C]**.

| Setting | Value | Changes |
|---|---|---|
| `rl.close_verify_enabled` | true | off: Yahoo alone, NSE never asked |
| `rl.close_verify_tolerance_pct` | 1.0 | how far apart still "agrees" |
| `data_fetch.price_history_years` | 10 | history behind technicals |
| `data_fetch.news_search_recency` / `news_context_recency` | `qdr:m` / `qdr:w` | recency of bundle searches / the review's. **The repo-rate and rubber searches set none [C]** (FIX-040, not deployed: both removed) |
| `data_fetch.news_context_fallback_search` | true | one extra search when `/news` has nothing recent |
| `unified_analyst.section_max_chars` / `bundle_max_chars` | 2,500 / 18,000 | where text is cut (the 18,000: the nine sections before the dossier, which follows) |
| `observability.data_health_essential_sections` | fundamentals, technicals, peers_valuation | what the gate needs |
| `observability.data_health_price_max_age_days` / `…fundamentals…` | 7 / 200 | when a section is `stale` |
| `peers.count` / `minimum` / `cache_days` / `max_lookups` | 5 / 3 / 30 / 25 | the peer choice |
| `lenses.enabled` | true | industry wording on the general path |
| `macro_news.enabled` / `retain_days` | true / 90 | the macro feed |
| `search_shadow.enabled` / `weekly_budget` | true / 200 | the search shadow (recorded, never read) |
| `reported_financials.enabled` / `max_documents_per_run` | true / 40 | the dated store of reported figures and its block (recorded, never read; PR-021) |
| `discovery.second_search.enabled` / `control_share` | true / 0.5 | half the deep dives read Exa's dated excerpts beside Serper's (PR-044) |
| `discovery.history_days` | 550 | price files kept (0 deletes all: B-96) |
| `RBI_REPO_RATE_PCT` (a code constant, no setting) | "5.25", dated 7 Feb 2026 | the repo rate's fallback (FIX-040, deployed 5 Dec: `RBI_REPO_RATE_*` hold RBI's 4 Dec 2026 decision, 6.00%, calibrated tightening, the only rate told (FIX-050, not deployed; before it 7 Oct, 5.50%); `RBI_MPC_DECISION_DATES` is RBI's 2026-27 calendar; update both from RBI's press release) |

## 7. How it fails

| Failure | What happens | What alerts | What does not |
|---|---|---|---|
| **Yahoo's column shape** | the readers in 1.1 return nothing | nothing | FIX-038 |
| Yahoo has no prices | 3 tries, one symbol self-heal, then empty; technicals unusable, the gate abstains | the gate's rows | |
| Yahoo a session behind | trap 1 | the gate's `stale_price` row | no alert |
| NSE's close fetch fails | asked once more by the next caller; then the day's bhavcopy, then Yahoo alone, unless a bonus, split or rights issue went ex since | a WARNING; the advice row's `close_source` | FIX-037, FIX-080 |
| NSE's deal list is cut at 70 | saved as whole, `degraded: false` (FIX-039, not deployed: read from the CSV download; a kind not shown whole keeps its whole days and the screen names it) | nothing | FIX-039 |
| NSE's deal report cannot be read (12 and 19 Dec **[M]**) | asked once more after 5 minutes (FIX-071), then the last deals are kept; the screen reads only those of the four weeks to the run day, and none once they are more than a week old | the job is `partial` and names it; a dark signal is told once (`discovery_signals_lit`) | before FIX-071: nothing in the job, and the old deals ranked as current |
| A price day or the action list fails | retried by the next sync; the old list stands | the job is `partial` | no message to the owner |
| No surveillance report from the last 7 days | the screen's ASM/GSM and suspension guards pass everything; **buying refuses every new position** (`sizing.surveillance_issue`) | the watchdog, after 7 days of dark screens | the first week |
| NSE market flows fail | an empty answer is kept for the day | nothing stored | B-116 |
| Serper fails | a `[serper]` line with its class; sections read empty | the 06:25 balance read warns on low credits | the macro jobs still record `ok` (B-115) |
| A search result names another company's buyback, or misprints its size (FIX-098) | the sentence, or the impossible amount, is taken out | the section's reason and one `[buyback_check]` log line | NSE did not answer: the sentence stays; a misprint under the limit and any other wrong figure passes (B-414) |
| The macro reviewer fails | every headline saved as LOW: the brief and the chat's automatic context read HIGH only, the review's fallback HIGH and MEDIUM; only the chat's news tool lists them (corrected 1 Dec, ATLAS-4) | a warning line | the job records `ok` (B-115) |
| NSE's results lists or filings fail (the financials shadow, PR-021) | the analysis is untouched; the row's `fill.errors` says why; three failures in a row end the reading and the company's next analysis goes on; a filing that failed is asked for last | a `[financials]` WARNING when NSE or Yahoo is away altogether | no alert: the counts are in the rows |
| Tavily returns nothing | the empty answer is cached for the month; read as `empty` | the health row | B-117; 0 such entries since October **[M]** |
| The repo-rate parse misses or hits an old article | a constant, or a wrong rate, told as fact (FIX-040, not deployed: from the next MPC decision day until the figure is updated, "unavailable" and the section `stale`) | a warning only on the constant (FIX-040: a warning on every analysis) | FIX-040 |
| A one-day price history | technicals and peers raise | a warning; the gate abstains | FIX-038 |
| The instrument registry cannot be read | every identity unresolved | one ERROR line | |
| A lens file is broken | today's wording | an ERROR at start | |

## 8. Check it in production

Read-only. Run from StockAgent. Open databases with `mode=ro`, and import nothing from the
product (B-41). These print counts, dates and versions only.

```bash
# 1. The price files: how many, and the newest
railway ssh "ls /app/data/market_cache/bhavcopy | wc -l; ls /app/data/market_cache/bhavcopy | tail -1"

# 2. The deal cache by kind and date (FIX-039: 70 rows of one day is the fault)
railway ssh "cd /app && python -B -c \"import json,collections; d=json.load(open('data/market_cache/bulk_block.json')); c=collections.defaultdict(list); [c[x['kind']].append(x['date']) for x in d['deals']]; print(d['fetched_at'], d['degraded'], {k:(len(v),min(v),max(v)) for k,v in c.items()})\""

# 3. The last day's analyses by health
railway ssh "cd /app && python -B -c \"import sqlite3; db=sqlite3.connect('file:data/telemetry.db?mode=ro', uri=True); print(db.execute('SELECT health, COUNT(*) FROM data_health WHERE ts >= strftime(\\\"%Y-%m-%dT%H:%M:%S\\\",\\\"now\\\",\\\"-1 day\\\") GROUP BY 1').fetchall())\""

# 4. The stops the advice carries (FIX-038: only 12.0 is the fault)
railway ssh "cd /app && python -B -c \"import glob,json,collections; print(collections.Counter(json.loads(l).get('stop_pct') for f in glob.glob('data/portfolio/*/advice_ledger.jsonl') for l in open(f)))\""

# 5. The repo rates told in one finished day (FIX-040). Replace <day> with an IST date
railway ssh "cd /app && zgrep -h -o '\[macro\] RBI .*' data/logs/console/<day>.log.gz | sort | uniq -c"
```

## 9. Open questions

Cards, on the money path: **FIX-038**, **FIX-039**, **FIX-040** (above).
[FIX-037](../planning/PI-2026-09/stories/FIX-037.md) (a failed NSE close kept for the day)
is done: a failure is asked again.

Each other question is a [BACKLOG](../planning/PI-2026-09/BACKLOG.md) entry:

| Entry | Question |
|---|---|
| **B-112** | Should "agree" require the two closes to be of the same session? |
| **B-113** | Should "the latest close" include today's after the close? |
| **B-114** | Should fundamentals use the instrument registry's symbol? |
| **B-115** | Should the macro news jobs record `partial` when every search or the rating fails? |
| **B-116** | Should a failed NSE read leave a line that is stored, and not be kept for the day? |
| **B-117** | Should an empty Tavily answer be cached for a whole month? |
| **B-118** | Should the news feed, which cannot be fetched again, be in the nightly backup? |

Already listed: B-18 (abstains' upstream causes; its one-row part is now in FIX-038), B-19
(what Yahoo still feeds), B-88 (Serper's credits), B-96 (price files), B-111 (the search shadow's calls).
