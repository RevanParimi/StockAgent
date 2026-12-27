# FIX-095 resume (autopilot 1227-1934-p25, 27 Dec 2026)

**State:** built and checked, `3e9a1009` on `story/FIX-095` (on top of `a18deb17`; local, nothing uncommitted). `review_required`: a fresh session reviews. What it does, the measurements and every check: [the receipt](FIX-095.md).

**Next, in order:**
1. **From 20:30 IST, before anything that needs the box:** the one suite on `a18deb17` ([steps](FIX-087-resume.md)). It does not hold FIX-095.
2. The fresh review (`REVIEW.md`): `git diff a18deb17..story/FIX-095`. Beside a suite, read only; tests, planted faults and proof after it.
3. If it is accepted: a full suite on a commit that holds it (`git merge main` into the branch first if main's code moved, then the map and both pages again), the merge, the records, watch `FIX-095-W1` (its text is in the receipt).

**Scripts** (`analysis_data/fix095/`, this box): `scan.py PREFIX 600 4000` (14 s) and `show.py A.json B.json` (before = `b600.json`, after = `n4_4000.json`); `mut.py 4` (62 faults, about 2 minutes; `ONLY="name;name"` for some); `go.sh NAME` (66 test files and the guards, in its turn under the box's lock).

**Failing tests:** none known.
