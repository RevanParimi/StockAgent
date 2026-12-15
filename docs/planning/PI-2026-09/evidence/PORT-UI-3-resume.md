# PORT-UI-3 resume (autopilot 1216-0122-p5, Sonnet; handover at the context budget)

Branch main. **All code uncommitted** (staged; new: `core/portfolio/compare_view.py`,
`src/frontend/prototypes/portfolio-compare.jsx`, `tests/unit/test_compare_view_portui3.py`,
`tests/unit/test_settled_closes_b285.py`). Records: commit explicit paths only.

Done this phase: browser file runs, **57/57 pass** before the fixes below (fixed: test order, phone sideways
scroll of the matrix, crosshair line swallowing dot taps, wording); screenshots seen (phone/PC, light/dark, fine);
**B-285** (`settled_closes.json`, portfolio_api.py ~l.120-215, 7 tests seen failing first); docs (TECHNICAL_DESIGN,
UI_SPEC, guide 11-V, M5.7, stores.yaml S.settled_closes, atlas lines 14, BACKLOG B-292..B-294); map regenerated,
viewer and Atlas rebuilt; Opus check (xhigh) ran: nothing blocking, 7 findings.

Fixes after the Opus check (each with a test, seen failing first): size line unavailable when any deposit
unvalued; reason = last gap; file lock for two workers; old hero when `compare` is null; no "level" when
gap is null; reasons written under the matrix (`.pf-cmp-reasons`). Findings 8-10 are B-292..B-294.

Next, in order:
1. Opus re-check (Agent, model opus, xhigh) of **those fixes only** (compare_view.py `figure`/`_line_points`,
   `_settled_file_lock`, portfolio.jsx `useCompare`, portfolio-compare.jsx `CompareAnswer`/`CompareMatrix`, the 5 new tests).
2. Regenerate map after any .py change (`tools/architecture_map/model/generate.py`; rebuild viewer + atlas if curated changed).
3. Browser file once more (about 7 min, background, output to a file): expect 59 pass.
4. `.stockai/bin/python scripts/ci/guarded_suite.py` (background), then `autopilot.sh proof`.
5. Receipt `evidence/PORT-UI-3.md` (Opus checks, proof line, decisions), add watch `PORT-UI-3-W1` (STATE row + config/milestones.yaml:
   phone-size open after deploy; FIX-061-W1 reads the B-285 speed), delete this file, set status done, commit, push in window.
