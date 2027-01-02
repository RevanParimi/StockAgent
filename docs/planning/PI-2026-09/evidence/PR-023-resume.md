# PR-023: resume (2 Jan 2027, autopilot 0102-1350-p15)

**State:** in progress. Measured and designed; **no product code, no branch, nothing uncommitted.** The design, the figures and the tests to write are in
[the receipt](PR-023-implementation.md), "Build sheet": follow it, do not measure rules 1, 2 and 4 again.

**Next step, in order**
1. `analysis_data/pr023/fetch.done` there? Else run `fetch.py` beside it again (disk only). Then read from `docs/`: how many of the 79 rule 3 and rule 5
   raise, and whether loans given tell TVSMOTOR from the rest. Parsing waits until no suite runs (the memory guard counts the whole box).
2. Make `story/PR-023` from main. Step 1 of the sheet, tests first, B-409 before the rest. Then steps 2 and 3.

**Read before coding:** `services/data/financials/filings.py:64` (FIELDS) and `:290-392` (figures, `parse_filing`); `store.py:111-138`
(`as_known_on`), `:199-211` (`add_document`); `shadow.py:129-142` (`to_read`), `:202-224` (`fill`); `core/discovery/__init__.py:340-347` (where the challenge
runs: the model for step 2); `core/audit/ideas.py:677-760` (the model for the grades).

**Decided:** the dive's prompt stays as it is (the promotion note: no flag lowers a conviction); thresholds 60% and 15 points stay; rule 4 is over two years
added up; four answers a rule, "not checked" never reads as "clear".

**Ruled out:** reading flags from `reported_financials.jsonl` (a measuring log nothing in the product reads); working profit before tax out from the stored
figures (not possible from them); the company-event store for auditors (it holds only followed stocks, since Oct 2026).
