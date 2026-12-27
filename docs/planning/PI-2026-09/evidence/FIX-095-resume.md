# FIX-095 resume (autopilot 1227-1922-p24, 27 Dec 2026)

**State:** code and tests done, `e2065ad8` on `story/FIX-095` (on top of `a18deb17`; local, nothing uncommitted). Not reviewed, no receipt yet.

**Done** (`core/events/sale_kinds.py`, `core/events/classify.py`; tests `tests/unit/test_announcement_words_fix095.py`, 87 cases, 51 seen failing first):
- All six cases of the card. A filing's text is kept and shown to the model whole (4,000 characters; news stays 600), so both read the same words.
- AIAENG stays watched (a sentence right after a full stop is its own); PUNJLLOYD's two still sell ("a subsidiary of CD" is the debtor's).
- 181,786 filings, before (600) against after (4,000): 6 differ, all right. No longer named: BSOFT, PRICOLLTD, EUROPRATIK, BCONCEPTS. Now named: SKYGOLD (auditor), SITINET (a resolution professional runs it).
- Passed: 194 (this file and FIX-092's), 340 in 4 files around it, broad-except guard.

**Next, in order:**
1. Documents: TECHNICAL_DESIGN about lines 1182 ("at most 600 characters") and 1962 (section 6: the new readings, and "Cessation of ... Managing Director" is watched), M7-events.md, the docstring of `sale_kinds.py`.
2. Map (`generate.py`) and both pages; not beside a suite.
3. Planted faults, one for each new pattern; add the cases they show missing.
4. The files around it (exit rule, second book, brief, map), the eight guards, `autopilot.sh proof a18deb17..story/FIX-095`.
5. Receipt `evidence/FIX-095.md`, watch, `review_required`; a fresh session reviews.

**Scripts** (`analysis_data/fix095/`, this box): `scan.py PREFIX 600 4000` (17 s), `show.py A.json B.json`; before = `b600.json`, after = `n3_4000.json`.

**For the receipt:** a filing without NSE's set phrase names no filer, so a named company there counts as its own: seen before, none wrong in the year.

**Failing tests:** none known.
