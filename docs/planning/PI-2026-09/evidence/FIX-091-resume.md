# FIX-091 resume (autopilot 1227-1747-p21, 27 Dec 2026): built, its checks are left

**State:** `story/FIX-091` at `724fbfb9`, on `fe8ccd00` (FIX-083 to 090 and 094 in it). Local, not pushed, nothing uncommitted. `c9578d85` holds the tests, written before the fix. What it does, the numbers and the decisions: [receipt](FIX-091.md).

**Files:** `core/events/disclosures.py` (`_sides`, `_deal_size`, `sast_events`, `beside_other_promoters`, `_beside`), one line each in `core/events/store.py` (`read`), `core/portfolio/exit_shadow.py` (`recent_negative_events`), `core/portfolio/cases.py` (`build_bundle`, `review_pillars`), `core/delivery/brief.py` (`_your_stocks`); TECHNICAL_DESIGN section 4, CODEBASE, M7, guide 02-W.

**Next:**
1. On the branch: read the whole diff once, then in the background `bash analysis_data/checks/check_story.sh 091 fe8ccd00 tests/unit/test_promoter_filing_fix091.py` (its `mut.py`, `files.txt` and `msg_c.txt` are ready in `analysis_data/fix091/`). It waits for the box, plants 40 faults, runs 53 files, makes the map and both pages again and commits them, then the guards and the proof. The paper's checks may hold the box: touch `paper/experiment/planting.pause` for the turn and remove it after.
2. All pass: status `review_required`, the receipt's "Not run yet" filled in; then a fresh review by another session.
3. Tonight's one suite is for `fe8ccd00` from 20:30, as [FIX-087-resume.md](FIX-087-resume.md) says. Only if this story is accepted before that, run it on this story's commit instead.

**Failing tests:** none known.
