# FIX-092 resume (autopilot 1226-1704-p12, 26 Dec 2026)

**State:** built, its checks passed at `fe517257` on `story/FIX-092` (from `story/FIX-082`, `7eeb8688`), not pushed, nothing uncommitted. The
[receipt](FIX-092.md), "Session 2" and "Session 3", says what was built, corrected and checked.

**Next, in order:**
1. After FIX-082's suite, on `main`: `autopilot.sh suite start fe517257`; its `waits_for_run` goes in the STATE row. If a review changed FIX-075 to 082 first,
   merge the new `story/FIX-082` and run `analysis_data/fix092/after.sh` again (`BASE=<its commit>`; pause the planting, HANDOFF).
2. On a pass: status `review_required`; a **fresh** session reviews `git diff 7eeb8688..story/FIX-092` from `REVIEW.md`. It goes live with FIX-082.
   1226-1614-p10, 1226-1624-p11 and 1226-1704-p12 built it and do not review it.

**Files:** `core/events/sale_kinds.py` (new: the words); `core/portfolio/exit_shadow.py` (`what_sells`, `share_count_changed`, `EvidenceReader._share_count`);
`services/data/fetchers/surveillance.py` (`shares_outstanding_read`); `core/events/classify.py` and `src/backend/shared/schemas/events.py` (`text`);
`tests/unit/test_announcement_kinds_fix092.py`. NSE's filings, eight months: `ann.jsonl`, `hold.jsonl` in `analysis_data/fix092`.

**On acceptance:** a watch `FIX-092-W1`: the first announcement stored high and negative after the deploy keeps NSE's `text`, and its id is under the right list in
`exit_shadow.jsonl`.

**Failing tests:** none known.
