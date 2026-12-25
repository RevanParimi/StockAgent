# FIX-084 resume (autopilot 1225-1842-p21, 25 Dec 2026)

**Done:** the code read, production measured, the design written: [FIX-084.md](FIX-084.md), "Build sheet" and "Tests to write".
**No code, no branch, nothing uncommitted.**

**Decided:**
- Built on `story/FIX-075` (`c22b7ec6`), which has NSE's list for the whole market (`corp_actions._market_rows`).
- The three prices are converted at the check, by `cases.level_at_buy`; the idea is never changed (the case writer converts it again).
- An unknown price basis, or no list from NSE, means no new position that day (outcome `gate`).
- The card's "10.0% above" reads 7.8% in the rule's own measure (from the top of the band); the refusal is the same.

**Files to open (on the branch):** `core/portfolio/sizing.py` (`entry_check`); `autopilot.py` (`_execute_buys`, `_deploy_check`,
`execute_advice`); `exit_shadow.py` (`level_in_basis`, `switch_buy_lands`); `cases.py` (`level_at_buy`, `level_after_buy`);
`explain.py` (`trade_template`, from "value = words.money"); `pipeline.py` (`surveillance`, `switch_lands`, step 3.5);
`plain_words.py` (`_SKIP_PLAIN`); `corp_actions.py` (`_market_rows`, `action_record`); `tests/conftest.py` (`_surveillance_all_clear`).

**Failing tests:** none written.

**Next:**
1. `git switch -c story/FIX-084 story/FIX-075`; the first two tests, seen failing; then the build sheet's steps 1 to 7.
2. The documents, `generate.py`, self-review, commit on the branch; back to `main` for the records.
3. In the queue's turn, after FIX-083: `main` merged in, pages, proof, guards, full suite; then a fresh review.

**Watch for:** FIX-083 also changes `switch_buy_lands`, `_execute_buys` and `switch_lands` (a crisis check): keep both when they meet.
