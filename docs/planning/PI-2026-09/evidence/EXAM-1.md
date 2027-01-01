# EXAM-1 receipt (light; private `/home/coder/project/exam`, its own git, never pushed)

Accepted without a fresh-session review (light). **Accepted 1 January** (last section).
Nothing of it is app code; no buy, sell, size, grade, ledger or access change. No model sat the exam, nothing was paid.

## 1 January 2027 (autopilot 0101-0722-p2, Sonnet 5.6; checked by Opus 5.6, read only)

Base `2ecbf2f`, now `35fadb3`: the second round's code left uncommitted on 31 December, plus today's fixes.
Files: `mine/` `sit.py`, `clock/examclock.py`, `build.py`, `by_hand.py`, `logic.py`, `made_calls.py`, `selfcheck.py`,
`out/logic.json`; `items/bank.json`; `tests/` `test_sit.py`, `test_logic.py`; README, BLUEPRINT, `.gitignore`.

**Cause traced (FIX-025 right answer 0, FIX-029 held 593 of 595):** an old test helper counts from `date.today()` and
fails on a month's last day; the sitting ran on 31 December. It can recur for any date-reading test, so each change now
sits on its commit's own clock (`time-machine`, installed in `.clock/`, not in git).

**Opus, first read (nothing run):** three highs, all fixed.
- The clock stops at child processes: HARNESS-34, PR-025 and SA-037 would have turned wrong ─► they sit on the box's clock.
- PR-028 had a test that fails by chance (about 1 run in 10) ─► not asked; SA-037 held a racing one ─► not held.
- PR-020 could not be marked: its fixture test fails on the old code with the change's fixture ─► named in `must_pass`.
- Mediums fixed: twin logic questions compared as values, not text (one real pair replaced); a call proven twice is
  asked once; `sit.py` reads the latest row, as `selfcheck.py` does; `main()`'s clock wiring has a test.
- Left: `to_sit` ignores an unknown id; FIX-036 holds 109 tests against a proof of 107, so losing two would not show.

**Opus, read of the fixes:** no fault that could give a wrong mark or question.

**Tests:** the exam's 103 pass. Six reversions in a scratch copy (no clock in `main`, any good row counts, chance tests
held, twins compared as text, calls merged by id only, gzip allowed) each fail a test. HARNESS-34, PR-025, SA-037,
PR-020, PR-028, FIX-025 and FIX-029 each sat right 1, empty 0. Bank: 715 questions, all ready; logic 102.

## 1 January 2027, 13:10 (autopilot 0101-1310-p17, Sonnet 5.6; checked by Opus 5.6 in three reads, read only)

**The re-sit** (all 143, ended 13:06): right 100, empty 0, no error. Against 31 December no held test disappeared but
SA-037's chance test, which is excluded on purpose; FIX-029 and PR-020 had none before. Selfcheck: 3 papers run, 2 hold by
rule, 3 wait for EXAM-2's judges, 0 failed. Leak check: no leak in 149 files. Exam `dfd7005` holds the rows.

**Fingerprints** (the one "Done when" item with nothing built): `mine/freeze.py` writes `items/frozen.json`, one fingerprint
a question (what is shown, its key, its patch, its marking data; notes about a question left out) and one of the marking
code; `--check` and the selfcheck name what moved; an unfit question is not frozen.

**Found by the Opus check, older than this work:** `build.py` looked for 8-character hashes in the paper's pool list, which
holds 40-character ones, so 100 questions of that pool were marked as outside it. Fixed and rebuilt: only that field moved.
179 of 715 questions (44 changes) are in the pool; without them planning has 98 and review 78 until PAPER-3's runs end.
A test on the built bank covers it (`test_freeze.PaperOverlap`).

**The check's other findings, fixed:** `verify.py` was outside the marker; key sections and notes moved fingerprints they
should not; two kinds of question were missing from the test bank; a missing patch crashed `--check`; two wording slips.
**Not fixed, why:** a text edited without a new build can be frozen (the README says to build first); the selfcheck's exit 1
was tried by hand only (a test would edit the real `frozen.json`); installed packages are not in the marker (the blueprint
says to show 100 and 0 again after an upgrade).

**Closing decisions:** five papers stay under 100 questions (the handoff asked; silence keeps them). The 100 and 0 check for
diagnosis, planning and finding gaps moves to EXAM-2, whose judges are the only way to mark them.

**Not done:** the exam's tests, including `tests/test_freeze.py`, have **not run**: two suites held the box. Until they
pass, the code is uncommitted and the story is not accepted.

## 1 January 2027, 23:50 (autopilot 0101-2344-p2, Sonnet 5.6): accepted

No code changed since the Opus check. The exam's **114 tests pass** (the "Not done" above is closed). `selfcheck.py`: 3
papers run, 2 by rule, 3 not checked, 0 failed; every question and the marking code as frozen. `freeze.py --check`: all as
frozen. The one fix in the diff (`build.py`, the paper's pool) is proven: `test_freeze.PaperOverlap` fails on the bank as
committed at `dfd7005` (scratch copy) and passes now. Committed in the exam: `262d310`. Nothing of StockAgent's code changed.
