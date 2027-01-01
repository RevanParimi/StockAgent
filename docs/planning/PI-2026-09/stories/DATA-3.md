# DATA-3 — Keep by class: 90 days close by, years in the archive

Priority: **P2** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **decision path: it moves records the learning reads; fresh-session review**. Status lives in
[STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Measured facts and sources: [the research](../evidence/DATA-RESEARCH-2026-12-29.md).

**Goal.** Decisions and their reasons for 5 years or more, learning inputs for 3, operations for 1; the volume stays level as users grow.
**Cost.** Two phases (estimate), plus the bucket's cents.
**Worth it.** Yes, but not urgent: about 8 months of room at today's pace. Later is cheaper than wrong.

## What to build

- One table of classes (research, section 3), each store named in it. A store in no class fails a test.
- A raw row of a log may be dropped on the strength of `data/metrics.db` only for a day that is closed, known (`not_known` gives nothing) and
  fully understood (`understood` = `read`). Ledger and result files are never dropped on it: they are records, and leave the volume only through
  the verified archive below (DATA-2).
- A closed month goes to Parquet (zstd) in the bucket; rows and hash are compared there; only then it leaves the volume.
- One reader, `history(store, from, to)`, that joins the volume and the archive, so the learning sees one unbroken history.
- `analysis_readable.log` (20 MB) says what `analysis_rich.jsonl` says: write it no more, and make it on request.
- **Personal rows:** every advice, trade and case names a user. In the archive that is a random number; the list that says who it is stays on the volume and
  goes with the account. Free text that names a person is left out. Ask counsel whether the 5 years or the erasure wins.
- The learning's state files go as whole months with their `.dropped` versions, never as numbers alone.
- One analysis is stored four times. `analysis_rich.jsonl` becomes the archive's full record; nothing in the product reads it today.

## Steps (1 Jan 2027)

1. The run logs and the older versions of the learning's files: no product code reads them back. Design and decisions:
   [the build sheet](../evidence/DATA-3-implementation.md).
2. The large tables of `telemetry.db`, `score_history_archive` and the learning's dated files: a phase and a fresh review of its own.

## Done when

- Every reader of a moved store gives the same answer before and after, on a copy of production's data. One difference stops the story.
- A copy that is cut short, or a bucket that does not answer, removes nothing.
- The five-year rule for class A is confirmed against SEBI's current text before a rule is written. Confirmed 1 Jan (build sheet);
  the consolidated text on SEBI's own site could not be read from here.
