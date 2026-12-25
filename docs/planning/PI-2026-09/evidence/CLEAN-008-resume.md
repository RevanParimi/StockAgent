# CLEAN-008 resume (25 Dec 2026)

**Done:** step 1 (the list, accepted) and step 2 (the clean-up): [CLEAN-008.md](CLEAN-008.md).
**Next step:** step 3, the monthly check, in the harness repo (card `devops-product/docs/CLEANUP-REVIEW.md`, "Step 3"):
a script run by `autopilot/evening.py` on the month's first Sunday, `autopilot.sh tidy` by hand, its tests from the card.

**Decisions:** light lane; it moves and deletes nothing. It compares with `devops-product/docs/cleanup-known.json`, written
before step 2: what step 2 removed or moved (`/home/coder/project/archive/2026-12-25-clean-008/MOVED.txt`) counts as gone.
**Files:** `autopilot/evening.py`, `autopilot/autopilot.sh`, `cleanup-known.json`.
**Failing tests:** none. **Waits for the owner:** deleting the 35 old copies (Q9).
