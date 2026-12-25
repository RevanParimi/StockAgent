# SA-040 — per-source fetch health and new kinds of warning

**Status: done**, accepted without a fresh-session review (light lane), 11 Dec 2026. Built by
autopilot `1211-1654-p6` (Sonnet 5.5), which handed over at its context budget (TOKEN-2);
finished by autopilot `1211-1811-p1` (Sonnet 5.5). One commit on `main`, base `86b75224`.
Diff digest of the code and tests (`git diff --cached -- config.yaml core services src scripts
tests tools | sha256sum`): `1c7b9bee99e86ac3…`. Not pushed yet.

**Lane: light** (operations). It records facts about fetches and warnings; no value that decides a
buy, sell, size or grade reads them, and every call site returns what it returned before.

## What is built

- `services/data/stores/source_health.py` (new): `record_source_result`, `observed_download`,
  `source_health(days)`, `record_signature`, `new_signatures(since)`, `signature_of`.
- Two tables in `telemetry.db`: `source_health_day`, `error_signatures`.
- `SQLiteLogHandler` records a signature before it writes the `app_logs` row.
- Call sites for the 11 sources: NSE ladder, IPO lists and bhavcopy; yfinance price downloads
  (daily review, analysis, benchmark, macro, regime, calendar); OpenRouter (the client observer);
  Tavily, Serper, NewsAPI; SMTP, Resend, web push.
- `config.yaml` `ops.source_health*`; rollback `ops.source_health_enabled: false`.
- Tests: `tests/unit/test_source_health_sa040.py`. Architecture map regenerated.

## Tests

- `tests/unit/test_source_health_sa040.py`: 66 passed.
- Full suite through the memory guard, on the committed code: main 10,107 passed, 5 skipped,
  1 xfailed (peak anon 745 MB); browser 62 passed (peak 1,283 MB); verdict PASS.
- Broad-except guard OK; watches guard OK; both architecture pages rebuilt.

## Changed files

New: `services/data/stores/source_health.py`, `tests/unit/test_source_health_sa040.py`.
Changed: `config.yaml`; `settings/base.py`; `log_store.py`; the call sites `channels.py`,
`llm_failures.py`, `tavily_fetcher.py`, `macro_news_fetcher.py`, `news.py`, `bhavcopy.py`,
`ipo.py`, `ipo_bids.py`, `macro.py`, `indicators/fetcher.py`, `regime/detector.py`,
`calendar_updater.py`, `daily_review.py`, `benchmark.py`; `broad_except_baseline.txt` (one
entry fewer); the architecture map and its curated files.

## Choices taken

- The 30 days of history are loaded when someone first reads the new signatures, not inside a log
  call (the card says "on first run"; the result is the same, without the stall).
- A quoted code name (`'_req'`) and index symbols (`^NSEI`) stay in a signature; stock symbols,
  URL paths, addresses, secrets and account ids are masked. A URL's host stays.
- An empty price table or an empty NSE ladder answer is a failure; an expired push subscription
  (404, 410) counts neither way. A holiday's missing bhavcopy counts as a failure (SA-034 should
  judge trading days).

## Opus check (xhigh) of the first build: not ready, 4 medium and 3 low

All edge cases, none changing a caller's result. Each fix has a test that failed first (15 failed
before the fixes; 64 of 65 passed after, the last being a wrong patch in the test itself, then 65).

| # | Finding | Fix |
|---|---|---|
| 1 | `yf.download` quotes the index, so a Nifty failure hid inside known noise; causes inside quotes (`[Errno N]`, SSL, a `%s` KeyError) merged | quoted indices kept; error codes appended; a trailing quoted name kept; noise needs no other index |
| 2 | The history load ran inside the log handler: 7 s at 50,000 rows, again on every warning if it failed | only a reader loads it, grouped in SQL, once (a marker row) |
| 3 | An empty NSE ladder answer counted as a success while yesterday's figures were shown | success only when a total was read |
| 4 | Some `.history()` price calls recorded nothing | regime, overnight bars and calendar wrapped. Not `symbol_resolver` (it probes symbols that may not exist) |
| 5 | A search query or a symbol made its own signature | masked |
| 6 | `username=…` and an all-letters `u_` id were stored | masked. A bare lowercase name in a `KeyError` can still be kept |
| 7 | A success recorded before code that could still raise | recorded just before the return (NewsAPI, macro Serper) |


## Self-review of the whole diff (the finishing session)

Read the new module and every call-site change: each returns or raises what it did before. Nothing
found beyond the second check's findings.

## Second Opus check (xhigh), of the whole diff after those fixes: ready

No high or medium finding; the seven fixes hold (reproduced); no caller behaves differently; no
deadlock or recursion with 9 threads on a temporary database. Seven low findings:

| # | Finding | What was done |
|---|---|---|
| 1 | Switched off, `new_signatures()` still loaded the history into the table | **Fixed**: it returns `[]` first. The new test failed before (2 rows written), passes after. The same reviewer re-read it: ready |
| 2 | The first read takes 64 s on 150,000 distinct rows | B-268 |
| 3 | Three message shapes escape masking; no current log line has them | B-267 |
| 4 | One odd 4 KB warning takes up to 0.5 s to mask, in the log handler | B-268 |
| 5 | Sources judge "empty" or "failed" differently | B-269 |
| 6 | The fixed list does not cover every NSE, OpenRouter or yfinance call (the card's third hard-review question: no) | B-266, widened |
| 7 | No test for SMTP failing at QUIT, or a locked database | B-269 |

## Production watch

`SA-040-W1`, from Tue 15 Dec (STATE `pending_production_checks`): a trading day has source rows,
and the list of new signatures is short and clean. Rollback: `ops.source_health_enabled: false`.

## Production: SA-040-W1 passed (2026-12-25 06:17 IST)

Read by autopilot 1225-0611-p9 (read-only, CLAUDE.md section 9), at the owner's standing word.

Source rows for 22 to 24 Dec: yfinance and openrouter ok in the hundreds, no source all-fail. New warning signatures: 20 on the deploy day, 1 to 7 a day after; no email address, URL path, token or id in any of the 271 stored.
