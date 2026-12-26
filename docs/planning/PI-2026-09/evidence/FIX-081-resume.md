# FIX-081 resume (autopilot 1225-1749-p18, 25 Dec 2026)

**Done:** built, self-reviewed, documented; map regenerated. On `story/FIX-081`, not pushed: `a148c174` (code, tests, documents),
`4ac33ecf` (map). From `main` at `d50fcf9c`; it needs no other story. Nothing uncommitted.
What was measured and built, and the points for the reviewer: [FIX-081.md](FIX-081.md).

**Decided:** a promoter's "Inter-se transfer" is neutral on both sides; the size still sets the materiality; "Others" is read as before
(B-369); a filing with both sides is B-370.

**Files (on the branch):** `core/events/disclosures.py` (`_is_inter_se`, `sast_events`); `tests/unit/test_promoter_transfer_fix081.py`;
`docs/TECHNICAL_DESIGN.md`, `CODEBASE.md`, `docs/modules/M7-events.md`, `docs/TEAM_TESTING_GUIDE.md` (case 02-V).

**Failing tests:** the map's page checks will fail until step 1 is done: the Atlas embeds the technical design. The full suite has not run.

**Next, in the queue's turn (pause the planting first, HANDOFF):**
1. Merge `main` in; run `generate.py`, then build both pages (`npm ci && npm run build` in `viewer` and in `atlas`); commit.
2. Proof, guards, full suite. 3. A fresh review (decision path).

**On acceptance:** a watch `FIX-081-W1`: the first stored `nse_sast` event with `facts.mode` "Inter-se transfer" is neutral.
