# HARNESS-41 — the resume file keeps what was ruled out (2 Jan 2027, autopilot 0102-0309-p11)

Lane: **light** (a rule's wording and a check's message; no app code). **Accepted without a fresh-session review.**
Built on Sonnet 5.6; checked by an Opus 5.6 checker (xhigh). Base revision `2fc6cb97`.

## Changed
- `AGENTS.md` step 5: the resume file also says what was ruled out and the evidence against it; after changes
  requested, which findings to fix and which accepted parts to leave alone (the next review reads the whole diff).
- `scripts/ci/check_resume.py`: its docstring and its missing-file message say the same. The 2,048-byte limit is unchanged.
- `tests/unit/test_resume_file_harness17.py`: one test (rule, message, limit).
- `docs/architecture-map/model.json`, `TREES.md`: regenerated (a line count).

Diff digest of `AGENTS.md scripts tests` against the base: `a4e88e3573a55ad897423e8cf413f5af7f9e715fddef0a6a3c464d8be9b9649b` (sha256).

## Tests
- Before the change: 1 failed (the new one), 20 passed. After: 21 passed.
- `autopilot.sh proof`: `proven  HARNESS-41: fails without the change (1 failed, 20 passed), passes with it (21 passed)`.
- Full suite through the guard: 13,522 passed, 5 skipped, 1 xfailed; browser step 59 passed; PASS (exit 0).

## Opus check
No blocking finding. Low: a review that replaces the builder's file can drop its ruled-out list, and a `blocked`
story (three tries) is outside the rule ─► B-440. The test's limit line also passes without the change: kept, harmless.
