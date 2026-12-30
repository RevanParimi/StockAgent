# EXAM-1 resume (light; private folder `/home/coder/project/exam`, its own git, never pushed)

## Done

- All keys written. Second reading recorded for **65 of 149** texts. Bank: 534 questions, **259 ready**, 263 second reading, 12 proofs to rerun.
- 30 Dec (1230-2155-p11): 51 texts read by a batched Opus `checker` (`exam` 15ce1ff, ee6a381, 2d2e0d0). No check is owed.
  Seven calls, about 1.40M Opus tokens (15 texts read twice), 27K a text against about 200K for one large check before.
  Control: SA-011 as it stood before its earlier Opus check, hidden in a batch: it found every point that check fixed that a hidden test
  asserts, and a few more. One control, on one text: not proof for the largest changes.

## Next

1. 78 key texts left (the larger ones). One round: `mine/packet.py DIR ID ...`, about 100-200K characters a folder, 2-3 `checker`s at once
   (Opus, xhigh) with `mine/READER.md`, then `mine/apply.py`, `mine/asks.py --read`, `mine/build.py`, commit.
   From packet sizes, about 4-5 phases (estimate). PR-040 and CLEAN-005 are the largest: one folder each.
   Own tests already at the start: PR-044, LOG-2, SA-035, SA-036, CLEAN-005, PR-005 (READER.md rule 5 covers them).
2. FIX-033 (not recorded): its starting commit holds most of the fix, so its diagnosis and planning questions are unfair. Move its parent to
   `2cf3eee4` with both commits' tests, or drop the two.
3. Smaller points the readers left open: PR-036's `blocking`/`also` miss its two extra limits; PR-012 and FIX-084 lack `blocking` or
   `cause`; FIX-061, FIX-088, PR-020 also change browser tests (not marked: confirm in `mine/build.py`).
4. `mine/verify.py` keeps only 400 `must_pass` tests (4 questions cut): lift and rerun. Review and test-writing questions (89) need their own
   reading (patch, `keys/review.json`).
5. More real review faults; diagnosis 52 and test writing 20 of 179: new source or lower target.
6. Proof runs (12), 100 and 0 on all eight papers, fingerprints. Never beside a suite.
