# FIX-087 resume (autopilot 1225-2109-p27, 25 Dec 2026)

**Done:** built, self-reviewed by reading, documented; the map's model regenerated. On `story/FIX-087` (from `story/FIX-079`, `460cf3ce`),
not pushed, tip `96504f4b`. Nothing uncommitted. The rule, evidence, decisions and points for the reviewer: [FIX-087.md](FIX-087.md).

**NOT done: its tests have never run,** on the old code or the new (FIX-073's suite held the box).

**Files (on the branch):** `core/portfolio/corp_actions.py` (`apply_actions_to_holding`: `listed`, `credited`);
`tests/unit/test_reworded_dividend_fix087.py`; `docs/TECHNICAL_DESIGN.md`, `CODEBASE.md`, `docs/AUTOPILOT_GUIDE.md`,
`docs/TEAM_TESTING_GUIDE.md` (case 07-AR); the map's `model.json` and `TREES.md`.

**Next:**
1. As soon as no suite runs, on the branch: put `corp_actions.py` back to `460cf3ce`, run the new test file and see the reworded cases,
   the new ticker, the hand sale and the log fail; put the fix back and see all pass. Then run the files that use the sync:
   `test_portfolio_corp_actions.py`, `test_corp_sync_fix017.py`, `test_corp_actions_unread_fix075.py`, `test_ex_date_count_fix079.py`,
   `test_tax_lots_fix022.py`, `test_identity_portfolio_sa008.py`. Plant a few faults (drop `credited[paid] += 1`, count by kind of
   dividend, drop the distinct key). Write what was seen into the receipt.
2. In the queue's turn, after FIX-086: merge `main` in (FIX-079 accepted first). `corp_actions.py` conflicts with FIX-077 and FIX-080 in the
   header text only: keep all. The testing guide: keep both rows. Run `generate.py`, build both pages (`npm ci && npm run build` in
   `viewer` and in `atlas`); commit.
3. Proof, guards, full suite. 4. A fresh review (decision path).

**On acceptance:** no watch: a rewording may not come for years. Close on the tests and the deploy.
