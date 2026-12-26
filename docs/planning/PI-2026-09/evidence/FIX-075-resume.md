# FIX-075 resume (autopilot 1226-1237-p1, fresh review, 26 Dec 2026)

**State:** `story/FIX-075` at `7b3b2e73`, not merged, not pushed, nothing uncommitted. The fresh review asks for changes:
[FIX-075-review.md](FIX-075-review.md), "What to change". Status `changes_requested`. All else in it held.

**Why:** NSE's whole-market list holds no fund and no SME stock, and the code reads "no row" as "no action". So the index units
(NIFTYBEES) and a held fund can be sold at the old quantity after a split when their own list fails.

**Next, in order:**
1. `git switch story/FIX-075`. Copy the two cases of `analysis_data/fix075/test_review_fix075.py` (git-ignored, on this box; the review
   describes them) into `tests/unit/test_corp_actions_unread_fix075.py` and see both fail.
2. `core/portfolio/corp_actions.py`, `sync_corp_actions` (the loop over `failed`) and `_market_rows`;
   `services/data/fetchers/corporate_action_list.py`, `actions_between`: a stock with no row at all in a list of a year or more is unread.
   Ask from the earlier of the first such buy and a year before the session; the stored list by the same rule.
3. The review's two test gaps (`min` of the buys; `EvidenceReader(actions_unread=...)`), then its sentences in the guides and the map.
4. No suite or push test running: map, both pages, tests, `autopilot.sh proof main..story/FIX-075`, the eight guards; then the suite in the
   clean copy, status `review_required`, a **new** fresh review.
5. `story/FIX-076`, 079, 080, 084, 086 and 087 are built on this story: each takes the new commit in. FIX-076 reads the same stored list
   for its grades: ask there too what "no row" means.

**Failing tests:** the two reviewer's cases. **On acceptance:** a watch `FIX-075-W1`: no holding reads `ACTIONS_UNREAD` on a day a list
answered for it; the first day one does, the job reads `partial` and nothing of it was sold.
