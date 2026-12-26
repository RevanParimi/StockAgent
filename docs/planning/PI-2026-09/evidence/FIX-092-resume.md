# FIX-092 resume (autopilot 1226-1624-p11, 26 Dec 2026)

**State:** built on `story/FIX-092` at `cd7cc2b5` (from `story/FIX-082`, `7eeb8688`), not pushed, nothing uncommitted. Its own tests and the nearest files pass; the
[receipt](FIX-092.md), "Session 2", says what was built, what changed from the build sheet, and why.

**Next, in order:**
1. On the branch, pause the planting (HANDOFF), then `bash analysis_data/fix092/after.sh` in the background: 33 planted faults, the map and both pages, about 200 test files in four
   parts, the commit of the map, the eight guards, `proof 7eeb8688..`. It waits for the box itself, and stops at the first red step (output: `analysis_data/fix092/out`).
   Remove `planting.pause` after. A fault reported MISSED needs a test, or a reason in the receipt.
2. Read the whole diff once more: `git diff 7eeb8688..story/FIX-092` (a story built across sessions is self-reviewed whole).
3. After FIX-082's suite, checkout on `main`: `autopilot.sh suite start <the branch's last commit>`; put the `waits_for_run` it prints in the STATE row.
4. On a pass: status `review_required`; a **fresh** session reviews the same diff from `REVIEW.md`. It goes live with FIX-082.

**Files:** `core/events/sale_kinds.py` (new: the words); `core/portfolio/exit_shadow.py` (`what_sells`, `share_count_changed`, `EvidenceReader._share_count`);
`services/data/fetchers/surveillance.py` (`shares_outstanding_read`); `core/events/classify.py` and `src/backend/shared/schemas/events.py` (`text`);
`tests/unit/test_announcement_kinds_fix092.py`. A quick rescan of NSE's filings: in `analysis_data/fix092`, `python3 scan2.py ../../core/events chief` (2 seconds).

**Failing tests:** the map's, until step 1 has built it.
