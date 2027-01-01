# DATA-2 resume (1 Jan 10:10, phase 8 of autopilot 0101-0921, Sonnet; review_required)

**Done:** on `story/DATA-2` (base `3a65e2ab`, head `1ac0513a`), nothing uncommitted. All fixes committed, proof
`proven DATA-2` (48 tests), guards OK, Opus check: no changes needed.

**Next, in order:** 1. The suite runs in the clean copy: `autopilot.sh suite result 1ac0513a` must exit 0. A failure:
fix on the branch, test first, new proof, Opus check and suite. Check that `page_timing`'s waiting rows do not leak
between tests. 2. A fresh-session review (`REVIEW.md`) of `git diff 3a65e2ab 1ac0513a`. 3. Accepted: merge to main,
watch `DATA-2-W1` (7 days of figures against raw SQL counts in production) in STATE and `config/milestones.yaml`.

**Known and left:** BACKLOG B-429 (before DATA-3 removes anything), B-430. Detail: [DATA-2-implementation.md](DATA-2-implementation.md).
**Failing tests:** none known.
