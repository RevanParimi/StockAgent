# FIX-098 resume (31 Dec 2026, session 4)

Branch `story/FIX-098`, head `7a80a019` (main merged in at `fe4325fc`). Nothing uncommitted. Not merged, not reviewed.
Findings and figures: [receipt](FIX-098-implementation.md).

**Done:** all three steps, the documents, the map and the Atlas. Session 4 read the whole diff and fixed one gap with a test (a buyback
NSE lists on an unreadable day counted as "none filed"). Guards and `proof main..story/FIX-098` pass.

**Next, in this order**
1. `autopilot.sh suite result 7a80a019` (the row's `waits_for_run`; remove it first). Anything but exit 0 is not a pass: read what it names.
2. If main's code moved since (`git diff --name-only 7a80a019...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file): merge
   main in, take main's three generated map files, make them again (`generate.py`, then the Atlas), `proof`, a new suite run.
3. A pass on the head: status `review_required`. The review is a fresh session's, by `REVIEW.md`.
4. Whoever lands it notes in the receipt, at the owner's word (31 Dec): minutes from bringing main in to landed, any clash, any repeated
   full suite. So far: main brought in three times; in session 4 only the map files clashed (receipt).

**Decisions:** a sentence that names another company's buyback is taken out, the line's others stay; an impossible amount reads
"[amount unclear]"; neither note gives a reason, because the analyst scored the reason; the limit is the larger of half the book value
and a tenth of the market value; no answer from NSE, or an unreadable day, takes nothing out.

Watch to add on acceptance: test case 02-Y's first Saturday read. Probes and the replay: `analysis_data/fix098/` (ignored).
