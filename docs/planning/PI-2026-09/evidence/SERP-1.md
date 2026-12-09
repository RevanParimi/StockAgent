# SERP-1 — receipt

Lane: **light, research** (read-only on production, no model calls, no code the app runs; accepted
without a fresh-session review). Phase: autopilot 1209-1754-p4, 9 Dec 2026, Sonnet 5.5. Base
revision `3390b2a`; the diff is one script, its tests, this receipt, the card and the records.

## What ran

`scripts/research/serp1.py`, piped to production over `railway ssh` at the owner's word of 9 Dec
(CLAUDE.md section 9: "go ahead on SERP-1"). It imports no product module, writes only its own
folder under `/tmp` (removed afterwards) and reads four production files, read-only:
`managed_tickers.json`, `company_names.json`, the ledger `transactions.jsonl` (symbols and dates only) and
`ipo/ipo_signals.jsonl`. Four threads (the box limit is 100).

| Item | Value |
|---|---|
| Searches sent | **3,010** (cap 5,000): 2,856 news, 154 web; all HTTP 200, no retry, no stop reason |
| Credits | 3,010 (1 per search). Balance 26,364 before, **23,359** after, a fall of 3,005 against 3,010 credits charged (the 5-credit gap is Serper's lag or production's own searches; unexplained). The 6-search trial (a separate folder) was sent again in the run, so 3,016 were sent in all. Floor 6,000 never near |
| Model calls | 0. Other spend: none |
| Time | 17:56 to 18:22 IST (searches' `fetched_at`), about 2 searches a second |
| Production written | none by the script (`/tmp` copy and trial folder removed); Serper's own counter only |

Dataset (a), **weekly news**: 51 stocks (the 51 managed tickers; every symbol the ledger traded from
1 Sep is among them; NIFTYBEES left out) × 28 weeks (Mon 1 Jun to 9 Dec) × 2 queries (name plus
code; name plus "results OR order OR stake OR rating OR target OR probe"), each limited to its
week by Google's custom date range. Dataset (b), **IPO snippets**: 77 issues of the signal ledger ×
2 web queries (GMP; subscription), each limited to 7 days before the open to 7 days after the close.

## Coverage (counted by script on the raw file)

- **News:** 16,461 items. **1,263 of 1,428 stock-weeks (88%) have at least one item**; by month
  Jun 84%, Jul 86%, Aug 89%, Sep 86%, Oct 88%, Nov 96%, Dec 90%. 510 of 2,856 searches came back empty.
- **Dates:** 9,486 items carry an absolute date, **6,534 only a relative one** ("2 weeks ago",
  "1 month ago"; Google shows these for older items) and 441 none. A relative date resolves against
  the row's `fetched_at` (to the week at best, to the month for "1 month ago"), so the weekly
  window is the sharper date for those items.
- **Precision is partial:** by a rough test (the stock's code or the first 12 letters of its name
  in the title or snippet) about **52% of items name the stock** (8,517 of 16,461). 29 of the 51
  stocks have no company name in `managed_tickers.json` (name equals code; the script takes
  `company_names.json` only for ledger-only symbols, line 102, not for these), so both queries for them
  were the code alone or with a fixed phrase (1,624 searches). Use the events feed's own company test (`core/events/sources.py`, FIX-002's
  rule) before treating an item as that stock's, and expect noise for short codes.
- **IPO:** snippets for all 77 issues (76 with a GMP search result, 77 with a subscription one);
  IPO windows: 12 of 77 are cut at 9 Dec and 5 issues had not closed yet. **76 of 77 GMP searches have a figure (₹ or %) next to "GMP"** in a title or snippet. 95 of the
  154 searches had at least one result that names the issue's code (771 of 1,472 items): the
  ledger holds codes, not names, so the rest are about other issues or the market. Good enough to
  find a figure per issue; a figure needs its source and date checked before it grades anything
  (B-168's rebuild would read the final book from the capture ledger first).

## Where it is

Raw answers: `analysis_data/serp1/serp1/results.jsonl` (47 MB, 3,010 lines: key, query, date window,
status, credits, `fetched_at`, the raw items), plus the 6-search trial in `serp1_trial/`. Ignored
by git. Nothing from them is committed: no article text.

What each is for: the news file labels the events role (does an item matter?) and the attribution
study (what was in the news the week of a trade); the IPO file is the evidence B-168 and the
31 Dec gate lack for the issues with no post-close row.

## Tests

`tests/unit/test_serp1_script.py`, 11 tests, hand-worked values: week windows (Monday to Sunday, cut
at the start and the end), the custom-range string, the plan's counts (8 news, 2 web for a toy
case) and unique keys, the issue window (7 days either side, cut at today), the stock list (the
cut-off day, index fund and non-trades left out), one entry per issue, the cap, the hard stop on
402, 10 failures in a row, the floor, and the resume (a failed search is sent again, a done one not).
The Opus check (fresh subagent, xhigh) ran mutants: 13 survived the first 11 tests (news window
widened to the whole range, balance read once, only 402 stopping, a failure streak never reset,
latest instead of earliest IPO dates, the after-close pad hidden by the cut at today, `main` untested).
7 tests were added that kill them (18 in all). Full suite through the memory guard: see "Acceptance".

## Opus check's other findings (script left as it ran; it is the record of the run)

- The mid-run floor check fails open when `/account` cannot be read (only the start fails closed).
- The cap is per run and per output folder, not "in all"; an `http.client` error (`IncompleteRead`)
  aborts a run (safe, resumable); a BUY/SELL row without a date passes the since-1-Sep filter; 401 is
  covered only by the 10-in-a-row rule; resume keys carry no window; two copies on one folder are not
  refused. None affected this run (all 3,010 searches HTTP 200, unique keys, inside the cap).
- "Shelved": the script reads managed tickers and the ledger, not the discovery shelf
  (`core/discovery/shelf.py`); an idea shelved and never promoted is not in the dataset. Not read on
  production this phase. BACKLOG B-245.
- Stock-weeks: 88.4% of stock-weeks with an item, 88.2% with a dated item, but
  only 58.5% with an absolute date; the relative ones resolve to the week against `fetched_at`.
- Fix the name fallback (line 88) before any rerun for the 29.

## Decisions I took

- Two news queries per stock-week and two web queries per issue (3,010 of the 5,000 allowed): the
  owner's rule is a cap, not a target, and a third variant would add noise, not labels.
- The stock list is the managed tickers plus the ledger's BUY/SELL symbols since 1 Sep (the same 51):
  "held, sold or shelved" is read as every stock the agent has had to decide on.
- The script lives in `scripts/research/` with tests (a one-off like PR-012's bench), not in the
  ignored folder, so the run can be repeated. SERP-2 stays with the owner.

## Not done / for later

- A name for the 29 stocks missing one in `managed_tickers.json`: a rerun of those weeks with the
  company's name would raise precision (29 stocks × 28 weeks = 812 searches, one variant); the
  credits lapse about 12 Dec, so it is only worth it before then. I did not run it: the owner's
  rule is the 5,000 cap, and a better-name rerun is a new decision.
- Whether the credits really lapse on 12/13 Dec is unread (B-88: no dashboard read); the balance
  after the run is 23,359.

## Acceptance

Accepted 9 Dec 2026, light lane, research, without a fresh-session review (Sonnet built it; one Opus
check, findings above). Base revision `3390b2a`; code diff digest (scripts/research, the test file, the
curated map line) `e0ad8779`. Full suite through the memory guard: see the commit's note below.
Full suite through the memory guard on the final diff: PASS (main 9,752 passed, 5 skipped, 1 xfailed, 530 s,
peak anon 1,439 MB; browser 62 passed, 1,270 s, peak 1,936 MB; no processes left). Guards (watches, handoff
size, broad-except, map check, STATE parses) OK. Production: not applicable (read-only research).
