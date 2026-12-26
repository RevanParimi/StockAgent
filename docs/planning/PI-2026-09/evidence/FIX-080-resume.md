# FIX-080 resume (autopilot 1225-1722-p17, 25 Dec 2026)

**Done:** built, self-reviewed, documented; map and both pages rebuilt. On `story/FIX-080`, not pushed: `74fa518d` (code and tests),
`74c917b3` (documents, map; no product code). On top of FIX-079's `460cf3ce`. Nothing uncommitted.
What was built, the measurement behind it and the points for the reviewer: [FIX-080.md](FIX-080.md).

**Decided:** NSE's own close of the session comes first (history, else its daily file), also within the 1% tolerance. Yahoo's alone
stands only when NSE lists no change of share basis after it; with one there is no close and nothing trades. No list: it stands
(FIX-037, the owner). Yahoo's own list of splits is not used: it was wrong for 2 of 14 stocks.

**Files (on the branch):** `daily_review.py` (`_fetch_session_close`, `_official_session_close`, `_restated_since`);
`core/portfolio/corp_actions.py` (`basis_changed`); `indicators/fetcher.py` (`auto_adjust`); comments in `exit_shadow.py`,
`close_verifier.py`, `schemas/portfolio.py`; `tests/unit/test_close_on_its_own_basis_fix080.py`; four older test files.

**Failing tests:** none known. The full suite, its browser step included, has not run.

**Next, after FIX-079's checks (pause the planting first, HANDOFF):**
1. When FIX-079 is on `main`, merge `main` in; run `generate.py` and both page builds again. Until then compare with `460cf3ce`.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**With FIX-078 in:** both change `daily_review.py`, in different functions; run both stories' test files after the merge.

**On acceptance:** a watch `FIX-080-W1`: on the first evening after an ex-date of a stock we review, its close is NSE's and its
`close_source` is not `yfinance`; and count the closes refused.

**FIX-079 changed (`8dde0da8`, 26 Dec):** `known_rows` returns (rows, {symbol: why unread}), and NSE's whole-market list never holds a fund or an SME
stock (`known_rows_of` asks for one). Decide what "not named" means in `basis_changed`.
