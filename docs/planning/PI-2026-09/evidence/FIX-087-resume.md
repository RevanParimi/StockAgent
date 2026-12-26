# FIX-087 resume (autopilot 1225-2109-p27, 25 Dec 2026)

**Done:** built, self-reviewed by reading, documented; the map's model regenerated. On `story/FIX-087` (from `story/FIX-079`, `460cf3ce`),
not pushed, tip `96504f4b`. Nothing uncommitted. The rule, evidence, decisions and points for the reviewer: [FIX-087.md](FIX-087.md).

**Tests run 25 Dec 22:20** (autopilot 1225-2215-p33): 19 of 24 fail on the old code, all pass with the fix; the sync's files pass; 3 planted
faults caught. Results: the receipt.

**Files (on the branch):** `core/portfolio/corp_actions.py` (`apply_actions_to_holding`: `listed`, `credited`);
`tests/unit/test_reworded_dividend_fix087.py`; `docs/TECHNICAL_DESIGN.md`, `CODEBASE.md`, `docs/AUTOPILOT_GUIDE.md`,
`docs/TEAM_TESTING_GUIDE.md` (case 07-AR); the map's `model.json` and `TREES.md`.

**Next:**
1. In the queue's turn, after FIX-086: merge `main` in (FIX-079 accepted first). `corp_actions.py` conflicts with FIX-077 and FIX-080 in the
   header text only: keep all. The testing guide: keep both rows. Run `generate.py`, build both pages (`npm ci && npm run build` in
   `viewer` and in `atlas`); commit.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**On acceptance:** no watch: a rewording may not come for years. Close on the tests and the deploy.

**FIX-079 changed (`8dde0da8`, 26 Dec):** `known_rows` returns (rows, {symbol: why unread}), and NSE's whole-market list never holds a fund or an SME
stock (`known_rows_of` asks for one).
