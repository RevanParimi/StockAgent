# FIX-071 resume

**State:** built and committed on `story/FIX-071` (`a2e409c1`, one commit on `e8996a4a`), **review required**. Nothing uncommitted.
A fresh session (Opus) that did not implement reviews the diff and the code itself: `git diff main...story/FIX-071`.

**What it does:** the bulk and block deals are read for the four weeks that end on the run day; kept deals more than a week old leave the
signal dark; the report is asked once more after 300 s; a refresh that failed twice is in the run's `errors` (job `partial`).

**Where:** `services/data/fetchers/bulk_block.py` (`_fetch_window`, `refresh_bulk_block`, `usable_bulk_block`);
`services/data/fetchers/nse_client.py` (`RETRY_WAIT_S`); `core/discovery/{__init__,screen,ipo_tracker,insider}.py`.
Tests: `tests/unit/test_deal_cache_age_fix071.py`, `test_bulk_block_fix039.py`, `test_discovery_fetchers.py`.

**Failing tests:** none. On this commit: the suite's main step (10,918 passed, 5 skipped, 1 xfailed in 14 min; peak anon 1,106 MB, no process left behind), the fix proof and seven guards pass. **The suite's browser
step has not run** (27 min; the paper reviews hold the suite lock from 21:52 to 23:10, maybe 23:55).

**Next step:** the fresh review now (reading needs no suite). Then both steps, `guarded_suite.py`, once `q1` pauses (23:10 to 23:55) and
not beside the 00:10 push. Accepted: merge to main, push in the 00:10-06:20 window. Wanted live before **Sat 26 Dec 12:30**.

**To weigh:** a cache exactly 7 days old is read (22 of 29 days), so 12 Dec would still have ranked on it; 8 days is dark.

**On acceptance:** watch `FIX-071-W1` (STATE and `config/milestones.yaml`), the first Saturday run after the deploy: `tries`, `window`,
`refresh_error` in `data/market_cache/bulk_block.json`; the deals fresh, or the run and one notice name them. Guide 06-AA's last line. Delete this file.
