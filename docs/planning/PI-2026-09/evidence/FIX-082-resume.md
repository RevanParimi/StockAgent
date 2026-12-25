# FIX-082 resume (autopilot 1225-1800-p19, 25 Dec 2026)

**Done:** built, self-reviewed, documented; map regenerated. On `story/FIX-082`, not pushed: `8dea7525`. From `main` at `9576e0e5`; it
needs no other story. Nothing uncommitted. What was measured and built, and the points for the reviewer: [FIX-082.md](FIX-082.md).

**Decided:** an event published at or after the buy day's close counts through the 10-session wait, then for 5 closes from session 10
(not session 10 alone, so a missed review does not lose it).

**Files (on the branch):** `core/portfolio/exit_shadow.py` (`recent_negative_events`, `exit_evidence`), `core/portfolio/advisor.py`
(comments); `tests/unit/test_early_bad_news_fix082.py`; `docs/TECHNICAL_DESIGN.md`, `CODEBASE.md`, `docs/AUTOPILOT_GUIDE.md`, M5 and M7 in
`docs/modules/`, `docs/TEAM_TESTING_GUIDE.md` (case 07-AM); the map's curated `M05-portfolio.yaml`, `atlas/M5.yaml`, `atlas/M7.yaml`.

**Failing tests:** the map's page checks will fail until step 1 is done: the Atlas embeds the technical design. The full suite has not run.

**Next, in the queue's turn, after FIX-081 (pause the planting first, HANDOFF):**
1. Merge `main` in (07-AF to 07-AL of the testing guide come before 07-AM); run `generate.py`, then build both pages
   (`npm ci && npm run build` in `viewer` and in `atlas`); commit.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**On acceptance:** a watch `FIX-082-W1`: the first holding with a high negative NSE filing on sessions 1 to 5 keeps its `event_ids` in
`exit_shadow.jsonl` up to session 10, and that review says `case_broken`.
