# FIX-075 resume (autopilot 1225-1258-p5, 25 Dec 2026)

**Done:** the code read, production read, the design. **No code, no branch, nothing uncommitted.** Failing tests: none written.
**Build sheet, evidence, test list:** [FIX-075.md](FIX-075.md); it stands for the reading below, open only what you edit.

**Decided:** a failed read of one stock is answered by NSE's whole-market list (same rows, measured), asked live, then by last evening's
cached copy (which must look 14 days ahead). Neither: HOLD, note `ACTIONS_UNREAD`, every verdict, either gate mode.

**Files (lines on main at `87528a04`):** `services/data/fetchers/corporate_action_list.py` 78-160; `core/portfolio/corp_actions.py`
376-467 (`sync_corp_actions`); `core/portfolio/pipeline.py` 232-250 (sync), 395-440 (signals, evidence, decide), 752-770 (result);
`core/portfolio/advisor.py` 51-114, 832-882 (`identity_hold` is the pattern); `core/portfolio/exit_shadow.py` 345-390, 410-463;
`core/portfolio/autopilot.py` 134-154 (`_Index`); `core/intelligence/rl/workflows/review_outcomes.py` 124-159;
`core/portfolio/plain_words.py` 402-490; `narrator.py` 38-50; `src/backend/shared/schemas/portfolio.py` 105-170.

**Next, in order:**
1. `git switch -c story/FIX-075` from main. FIX-073 and 074 change `advisor.py`, `plain_words.py` and `schemas/portfolio.py` too:
   whichever merges later merges main in.
2. Write the first test of the receipt's list, see it fail, then build 1 to 6 of the sheet.
3. Guides, M5, TECHNICAL_DESIGN, map (`generate.py`, both page builds); guide case 07-AH (073 has 07-AF, 074 has 07-AG).
4. Proof, guards and suite after FIX-074's, from 20:30 IST; then a fresh review.

**On acceptance:** a watch `FIX-075-W1`: the cached list ends 14 days ahead, and no holding is held on `ACTIONS_UNREAD` when a source answered.
