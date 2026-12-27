# FIX-092 resume (autopilot 1226-1704-p12, 26 Dec 2026)

**State:** built, its checks passed at `fe517257` on `story/FIX-092` (from `story/FIX-082`, `7eeb8688`), not pushed, nothing uncommitted. The
[receipt](FIX-092.md), "Session 2" and "Session 3", says what was built, corrected and checked.

**Next, in order:**
1. A **fresh** session reviews from `REVIEW.md`. It first merges `story/FIX-082` (`c07d12a1`, accepted, `main` in it) into this branch, makes the map and both pages again, and
   reviews `git diff c07d12a1..story/FIX-092`. `analysis_data/fix082/rev/go.sh` is a working pattern for the merge and the checks (2 minutes).
2. Then the full suite on the final commit: it covers FIX-082 too, which has none of its own. On a pass, merge the two as one ([FIX-082](FIX-082-resume.md), steps 2 and 3).
   1226-1614-p10, 1226-1624-p11 and 1226-1704-p12 built it and do not review it.

**Files:** `core/events/sale_kinds.py` (new: the words); `core/portfolio/exit_shadow.py` (`what_sells`, `share_count_changed`, `EvidenceReader._share_count`);
`services/data/fetchers/surveillance.py` (`shares_outstanding_read`); `core/events/classify.py` and `src/backend/shared/schemas/events.py` (`text`);
`tests/unit/test_announcement_kinds_fix092.py`. NSE's filings, eight months: `ann.jsonl`, `hold.jsonl` in `analysis_data/fix092`.

**On acceptance:** a watch `FIX-092-W1`: the first announcement stored high and negative after the deploy keeps NSE's `text`, and its id is under the right list in
`exit_shadow.jsonl`.

**Failing tests:** none known.
