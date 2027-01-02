# PR-023: resume (2 Jan 2027, autopilot 0102-1456-p20)

**State:** in progress. Steps 1 and 2 of 3 are built, tested and proven on `story/PR-023` (`b30bf987`; main of 2 Jan merged in). Nothing uncommitted.
Figures, choices and the sheet: [the receipt](PR-023-implementation.md), "Build sheet", "Step 2 as built" and step 3.

**Next step: step 3, shown and graded**, tests first, on the branch (merge main first):
1. Brief: `_enrich_discovery_adds` tells an added idea's `accounting_flags` as one plain line.
2. Case: `InvestmentCase` gets the idea's lines copied by code; its model is not told. The panel in `portfolio.jsx` shows them (`npm run ui:screens` before and after).
3. Audit: `red_flag_table` beside `challenge_table` (`core/audit/ideas.py:677-760`, `core/audit/report.py:110`), joined by `dive_ref` from `red_flags.load()`.
4. Documents: KT 8, testing guide, CODEBASE (settings and files), M2, M3, M6, M11, the watch (STATE and `milestones.yaml`), map and Atlas.
5. Self-review of the whole story diff, the full suite in the clean copy, then `review_required`.

**Each new reader of a flag** goes into the list in `test_only_the_record_and_the_shelf_name_the_flags`, on purpose: it is the guard that no prompt or buy reads one.

**Decided:** six rules (the auditor's two halves are two); rule 2 needs 45 days of sales; a shelf field named `accounting_flags`, since `red_flags` is the
IPO pages' and the results lines'; the dive's prompt stays as it is; every dive is checked, not only the shelved ones, or the grades have nothing to compare.

**Ruled out:** settings for the thresholds (a grade must say which rules it grades); reading flags from `reported_financials.jsonl`; the auditor inside `fill`.

**Know:** a change to the curated map needs the Atlas built again; its build stops until `atlas.yaml`'s count of lines for the part is right.
