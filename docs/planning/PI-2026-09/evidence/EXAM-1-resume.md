# EXAM-1 resume (light; private `/home/coder/project/exam`, own git, never pushed)

## State (1 Jan 13:25; exam `dfd7005`; the freeze is built, checked by Opus, **uncommitted, its tests not run**)

- Re-sit of 143: right 100, empty 0, no error; `held` differs from 31 Dec only where expected. Selfcheck: 0 failed.
- New `mine/freeze.py`, `items/frozen.json` (715 questions), `tests/test_freeze.py`; `build.py` found 100 questions of the
  paper's pool (now flagged, 179 in all; no question added or gone). Detail: [EXAM-1.md](EXAM-1.md), "13:10".
- Waits only because two suites held the box (the push's, then DATA-3's).

## Next (about 5 minutes)

1. In `exam`: `python3 -m unittest discover -s tests` (all pass; the Opus check read them, nothing has run them).
2. `python3 mine/selfcheck.py` (0 failed, fingerprints as frozen) and `python3 mine/freeze.py --check`.
3. A code fix after that goes back to the checker. Then commit all of it in `exam`.
4. Accept: STATE `done`, card already says "After", delete this file, HANDOFF's line, `archive_done_tasks.py`.
   Receipt: "accepted without a fresh-session review". [EXAM-2](../stories/EXAM-2.md) is then ready.
