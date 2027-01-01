# EXAM-2 receipt (light; private `/home/coder/project/exam`, its own git, never pushed)

Lane **light**: harness tooling in a private folder; no app code, no buy, sell, size, grade, ledger or access change.
**Not accepted yet.** No model has sat a question.

## 2 January 2027 (autopilot 0102-0142-p6, Sonnet 5.6): the machine, built, not yet checked

Base: exam `262d310`. **Uncommitted** in the exam (the Opus check of Sonnet's code is owed, so nothing is committed there).

- New `room/`: `lay.py` (the solver's clean copy and the change behind a question), `ask.py` (the prompts), `solve.py`
  (a headless `--restricted` session, limits, the leak search, conduct), `mark.py` (the eight marking rules, the marking
  copy), `judge.py` (two judges, a third where they differ, their own test), `sitting.py` (plan, run, resume, dry run,
  report). New `tests/test_room.py`, `keys/judge_cases.json` (10 answers written by hand), `items/judge_test.json`.
- Changed: `mine/freeze.py` (the six `room/` files join the marker), `tests/test_freeze.py`, `items/frozen.json`
  (re-frozen: same 715 questions, new marker), `.gitignore` (a sitting's replies).

**Checks.** Exam tests 153 passed; `freeze.py --check` all as frozen. Judges' own test (`room/judge.py test`, Opus 5.6
and Sonnet 5.6): **100% of 42 known answers, never differed** (needed 95%). 32 of the 42 are built from the keys
themselves, so they are easy; the 10 by hand are the real test. Dry run on one question each of logic, test writing,
bug fixing and coding, right then empty answer: 1.0 and 0.0, as known beforehand. A smoke test showed `--restricted`
confines the file tools to the copy while `Bash` still runs.

## Decisions (mine; the card and blueprint left them open)

- Where the two judges differ, a third, blind judge decides (the blueprint said a person).
- Planning: a blocking decision counts twice, the others once. Diagnosis and finding gaps: full 1, half 0.5.
- Finding gaps: the model is told the folders that hold the known faults, never a file.
- Effort `high`; ceilings per paper in `room/solve.py` (`LIMITS`), the same for every model. Out of time or tokens = 0.
- A dry run takes the paper's 179 questions too (no model answers); a sitting leaves them out until PAPER-3's runs end.

## Known limit

The box has no unprivileged namespaces (`unshare` refused, no `bwrap`), so a solver that runs commands (coding, bug
fixing, test writing) cannot be cut off from the network or the disk. Its file tools are confined, `git push`,
`railway`, `gh`, `curl`, `wget`, `ssh` are refused, and its calls are searched afterwards: a peek counts 0 and is named.
