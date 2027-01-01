# EXAM-1 receipt (light; private `/home/coder/project/exam`, its own git, never pushed)

Accepted without a fresh-session review (light). **Not accepted yet:** the re-sit is running.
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
