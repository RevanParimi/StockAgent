# FIX-093: fresh-session review (not finished: no verdict)

**No verdict yet.** Autopilot `1227-0333-p32` (Opus 5.6 at xhigh, 27 Dec 2026, 03:33 to 03:37 IST), a fresh session that built none of it, read the whole change and
reached its context budget. FIX-080's full suite held the box, so **no test, proof, guard or planted fault was run**. The next reviewer, also a session that did not build it
(not p27, p28 or p29), reads the diff again and runs the checks; what follows are leads, not results. The story stays `review_required`.

## Input verified

- `git diff main...story/FIX-093 | sha256sum` = `517a6904…`: 21 files, +1010 −82, the branch at `393156f6`.
- The full suite passed on exactly that commit (`autopilot.sh suite result 393156f6`, exit 0: 11,927 and 62 passed). Since then `main` moved in records only, no code file.

## Read

- In full: the diff of the product code, settings, documents and the map's curated text; the story's tests; `guards.py`; `nse_disclosures.py`; `run_screen`; the watchdog's
  `evaluate` and `evaluate_after_job`, `after_job.py`; `witness.status_word`.
- In part: the weekly cycle (its start and its result), `disclosures.py` (the readers of numbers, days, pledge rows and filings), the watchdog runner, `catch_up.py`, the weekly job.
- The builder's NSE data: the key lines of four filings (A2ZINFRA, GOKEX, INDUSINDBK, MARUTI) and the comparison of 50 stocks.
- Not read: `model.json`, `TREES.md` beyond its text, the generated pages.

By reading, each point of the card's "Done when" is met and nothing blocks. `pledge_table: …` passes the cycle's filter into `dark_checks`, so the job and its note see it.
`discovery_weekly` is not a job of `ops.witness.checks`, so a table empty for weeks sends no weekly page from outside; the job reads `partial` each week, as the card asks.

## Leads to try (none confirmed by a run)

| # | Lead | Expected weight |
|---|---|---|
| 1 | The proof's failing half is an import error (`core/discovery/pledges.py` is not on `main`), so it does not show the behaviour. Run one case against `main`'s own guard: an empty table, IndusInd's filing at 42.78%. It should pass there and be rejected on the branch | needed for the verdict |
| 2 | `judge` has no upper limit on a read's day. A filing or a table row dated in the future by mistake is kept and wins over every later read until its day is 200 days past. Before, such a row counted only in its own week | low |
| 3 | `_from_filing` looks only at the latest filing. When that one has no document or gives no figure, an earlier quarter's filing inside the 200 days (say 60% pledged) is not read, and with no kept read the stock passes as unknown | low |
| 4 | The reason a document was not fetched is dropped. If NSE moves its archive to a new host again (FIX-036: 341 documents refused), the log says "NSE did not answer for 5 stocks in a row" and never names the host | low |
| 5 | `push_window.py` allows the job 140 minutes: 113 measured, about 20 for PR-025's repeats and 4 for the first run's filings make 137. Its note says "back to 120 after" PR-025; then 113 and 4 leave 3 | low, note only |
| 6 | "Pledged" or "encumbered": in the 50 stocks the two differ only for ASTERDM and THELEELA, both out either way, so the sample does not show which one NSE's table gives | note only |

## Still to run

1. Lead 1, then one case from a fake NSE through `run_screen`, the stored screen file, the weekly job's status and note, and the notice after the job.
2. Random weeks of the three sources (table, filing, kept read; days old, missing, failed) against a separate statement of the rule.
3. Planted faults. The builder's lists are `analysis_data/fix093/mut.py` and `mut2.py`; choose others too.
4. The story's tests, the related ones, the eight guards and the proof. `analysis_data/fix080/rev/go.sh` does this in one run for FIX-080.
5. The verdict. Accepted: merge, a watch for the screen of Sat 2 Jan 2027 (STATE and `config/milestones.yaml`). If FIX-080 was merged first: main in, the map and both pages again, a new suite.
