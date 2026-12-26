# FIX-092 resume (autopilot 1226-1614-p10, 26 Dec 2026)

**State:** measured and designed, **no product code and no test yet**; no branch yet, nothing uncommitted. The numbers, the 23 filings and the build sheet are in the
[receipt](FIX-092.md): read its "Build sheet" and build that. The measuring is not to be done again.

**Next, in order:**
1. `git checkout -b story/FIX-092 story/FIX-082` (`7eeb8688`), so both go live together.
2. Tests first, `tests/unit/test_announcement_kinds_fix092.py`, through the real review (`xs.exit_evidence` + `decide`, as `test_early_bad_news_fix082.py` does), with NSE's real
   sentences from `analysis_data/fix092/ann.jsonl`: 30 Nov (0.20%) does not sell a holding of 10 sessions; THYROCARE's 9.9%, a statutory auditor and a managing director do; an unknown share
   count sells nothing and names the gap; a subsidiary's auditor, a deputy managing director, an unnamed resignation and a rating "revision" do not. See them fail.
3. Build, then the documents: TECHNICAL_DESIGN sections 4 and 9 (line 1898 on), M5, M7 (the "label is wrong" row), the Atlas's M5 and M7, KT if it states the rule, the testing guide.
4. The checks as `analysis_data/fix082/after.sh` (copy it; `BASE=7eeb8688`; a new module goes in the map; pause the planting first, HANDOFF).
5. Then the full suite and a fresh review, after FIX-082's.

**Files:** `core/portfolio/exit_shadow.py:397-465` (the split) and `EvidenceReader` below it; `core/portfolio/advisor.py:835-900`; `core/events/classify.py` (`classify_items`);
`src/backend/shared/schemas/events.py`; `services/data/fetchers/surveillance.py:207`.
