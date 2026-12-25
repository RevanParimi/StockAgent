# FIX-076 resume (autopilot 1225-1409-p9, 25 Dec 2026)

**Done:** the fix is built on `story/FIX-076` (`88d69aa6`, not pushed): `core/audit/price_basis.py` (new), the four lanes in
`core/audit/outcomes.py`, `WRONG_GRADES` in `core/audit/store.py`, the comments in `schemas/audit.py`. The first 4 tests pass, and
the 261 of `tests/unit/audit`, `test_size_yard_yard1.py` and `test_idea_lanes_pr017.py`. Nothing uncommitted.

**Read:** `git diff main...story/FIX-076` (the whole story), then the [receipt](FIX-076.md): "Session 3", and in "Build sheet" the
parts "Tests" and "Documents and map". No other code is needed for steps 1 to 3.

**Next, in order:**
1. `git switch story/FIX-076`. The build sheet's other tests, in `tests/unit/audit/test_price_basis_fix076.py` (list what is still
   missing in the receipt's "Session 3"). Figures by hand first.
2. The production count of refusals (receipt, "To check once built"), read only, with the new reader; also name the one graded stock
   absent from the last price file: NSE's list says nothing about a stock it does not trade.
3. Documents, then the map: `generate.py` and both pages (a new module: the map's logic test counts files).
4. Self-review of the whole story diff (three sessions wrote it); commit on the branch.
5. Proof, guards and full suite after FIX-075's, from 20:30 IST while the paper's planting runs. Then `review_required`.

**Decided:** the receipt's "Decisions" and "Settled in session 2". Both stocks of a switch pair are checked before a price is read.

**Overlap:** FIX-075 adds `_lists_rows_to` to `corporate_action_list.py` and changes the map. If it is on `main`, merge `main` first and
use it in `price_basis._behind`.

**Deadline:** live before 20 Jan 2027, when KMEW's 60-session grade falls due and would be wrong again.
