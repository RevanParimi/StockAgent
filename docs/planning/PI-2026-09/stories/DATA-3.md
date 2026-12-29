# DATA-3 — Keep by class: 90 days close by, years in the archive

Priority: **P2** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **decision path: it moves records the learning reads; fresh-session review**. Status lives in
[STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Measured facts and sources: [the research](../evidence/DATA-RESEARCH-2026-12-29.md).

**Goal.** Decisions and their reasons for 5 years or more, learning inputs for 3, operations for 1; the volume stays level as users grow.
**Cost.** Two phases (estimate), plus the bucket's cents.
**Worth it.** Yes, but not urgent: about 8 months of room at today's pace. Later is cheaper than wrong.

## What to build

- One table of classes (research, section 3), each store named in it. A store in no class fails a test.
- A closed month goes to Parquet (zstd) in the bucket; rows and hash are compared there; only then it leaves the volume.
- One reader, `history(store, from, to)`, that joins the volume and the archive, so the learning sees one unbroken history.
- `analysis_readable.log` (20 MB) says what `analysis_rich.jsonl` says: write it no more, and make it on request.
- Account data never enters Parquet; deleting an account still erases it everywhere.

## Done when

- Every reader of a moved store gives the same answer before and after, on a copy of production's data. One difference stops the story.
- A copy that is cut short, or a bucket that does not answer, removes nothing.
- The five-year rule for class A is confirmed against SEBI's current text before a rule is written.
