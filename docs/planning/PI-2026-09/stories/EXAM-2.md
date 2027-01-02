# EXAM-2 — The machine that holds a sitting of the model exam

Priority: **P2** · Scope: **planned**, after [EXAM-1](EXAM-1.md), ahead of HARNESS-23 · Estimate: **5 points** · Lane: **light** (harness
tooling and the private `exam` folder; no app code, no buy, sell, size, grade, ledger or access change). Status lives in
[STATE.json](../STATE.json). Origin: the owner's inbox, 29 Dec 2026, the same words as EXAM-1.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| EXAM-2 (planned) | holds a sitting of the exam and marks it | no machine holds a sitting; no model has sat | a dry run with made-up answers gives the marks known beforehand | built and checked; the full dry run not run yet |

## Done when

- It does clean copies, the leak search, equal limits (time and tokens), the hidden tests, the judges' own test and the report.
- A dry run with made-up answers gives the marks we know beforehand. Only then is a first model proposed.
- The solver's copy holds none of a question's hidden test files. In 22 changes the starting commit already has an earlier version of them (the story
  wrote its tests first, or in steps): the copy deletes those files. EXAM-1's second reading judges each key as if they were not there (30 Dec).

- From EXAM-1 (1 Jan): the right answer scores 100 and an empty one 0 on diagnosis, planning and finding gaps. Only the judges
  built here can show it.
- Every mark records the question's fingerprint and the marker's (`exam/items/frozen.json`); marks of different fingerprints are
  never compared. `exam/mine/freeze.py --check` passes before a sitting.
  The code this story adds that decides a mark or lays a question out (judges' prompts included) joins that marker.
- A sitting before PAPER-3's runs end leaves out the questions marked `paper_overlap` (179 of 715 on 1 Jan).

## From the owner's inbox, 30 Dec 2026

**The first sitting** ("We can start with sonnet and opus 5.6 for starters but yeah, exam 1,2 is good to begin ... why not run in
parallel"): Opus 5.6 and Sonnet 5.6 only, after EXAM-1 and EXAM-2.

- The machine runs questions side by side: the reading papers (logic, diagnosis, planning, review, finding gaps) several at once;
  the ones that run tests (coding, bug fixing, test writing) few at once; all within the box's 1,000 processes and 2 processors,
  never beside a full suite.
- Both models' tries are mixed in the same hours.
- The dry run measures how many at once is safe, and that marks do not change with the number.

**A cloud trial, not a switch** ("if things are really good, we can test in cloud code from now on and push to railway. But
yeah, lets not hurry untill we test"): about 5 test-running questions in Claude Code cloud sessions and the same 5 on this box;
compare marks, time and tokens. A cloud session gets only a cleaned copy, never the real repository (its history holds the
answers, and GitHub stays reachable there with the network off). Nothing moves to the cloud before the owner has seen the result.
The full-suite half of the trial is done (30 Dec, SESSION_LOG.md, "Cloud trial, part 1"): do not repeat it.

## Links

It becomes the core of [HARNESS-23](HARNESS-23.md), and [MODEL-2](MODEL-2.md) can use this exam in place of its own small set.
It uses parts of `autopilot/bench*.py`. The exam folder stays private (EXAM-1, "Rules").
