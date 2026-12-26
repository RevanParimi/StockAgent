# FIX-079 resume (autopilot 1225-1630-p16, 25 Dec 2026)

**Done:** built, self-reviewed, documented; map and both pages rebuilt. Two commits on `story/FIX-079`, not pushed: `cd01ea61` (code),
`460cf3ce` (documents, six more tests; no product code). On top of FIX-075's `c22b7ec6`. Nothing uncommitted.
What was built, what the self-review found and three points for the reviewer: [FIX-079.md](FIX-079.md).

**Decided:** shares are counted on the day of the close in use. The screen gets a copy; the sale books under the lock. No list from
NSE: the screen shows the stored count, the sale is refused (503).

**Files (on the branch):** `corporate_action_list.py` (`known_actions`); `core/portfolio/corp_actions.py` (`book_actions` to
`counted_at`); `portfolio_api.py` (`_marks`, `_counted`, `_marked_holdings`, `delete_holding`, `get_performance`, `get_buys`);
`core/delivery/weekly.py`; `portfolio.jsx` (`remove`); `tests/unit/test_ex_date_count_fix079.py`; `no_invented_figures.test.mjs`.

**Failing tests:** none known. The map's browser suite has not been run on `460cf3ce`.

**Next, after FIX-078's checks (pause the planting first, HANDOFF):**
1. When FIX-075 is on `main`, merge `main` in; run `generate.py` and both page builds again. Until then compare with `c22b7ec6`.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**With FIX-077 in:** `_bought_on` in `corp_actions.py` must use `holding.first_bought`; add a test with an older lot.

**FIX-075 changed (`9ad2a98c`):** its list answers only for a stock it names (no fund, no SME stock). Decide what "no row" means in
`known_rows` and `pending_actions`: the index units are never named.

**On acceptance:** a watch `FIX-079-W1`: on the first ex-date of a held bonus or split, the screen after 15:30 shows the new count.
