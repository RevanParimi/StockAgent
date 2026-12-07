# TOKEN-5: replay pilot - does a lean start change the agent's work? (H3 of the token study)

Owner, 7 Dec 2026: "I am okay with replay"; on its place in the queue: "I also take your suggestion on
where to put it, so go as per recommendation". Lane: light (autopilot tooling and runs in a scratch
copy; no buy, sell, size, grade, ledger, access or production change). Queue: right after the reads due
8 Dec (FIX-051-W1, LOG-2-W1, PR-015-W1), before CLEAN-005-W1, FIX-033-W1 and PR-012. The first phase that
reads this copies it to docs/planning/PI-2026-09/stories/TOKEN-5.md and adds its STATE row. Every
decision below is agreed in advance: no step waits for the owner.

## Why

The study (/home/coder/project/paper/token-study/TOKEN-STUDY.md) shows the start part of the saving
directly: 12.2K or 25.1K tokens fewer per call (sections 6.1 and 7, H1 and H2). It cannot show H3: that a
lean start leaves the agent's task work W and its quality unchanged. Different stories cannot be
compared, so the replay builds the same story several times from the same commit, lean and full.
TOKEN-3's A/B by queue order needs 4 accepted stories per side and still mixes story kinds; the replay
gives TOKEN-3 a fair comparison of the task part.

## Steps

1. **Write the plan down before any run.** Hypotheses H3, the margin (log 1.20), the pass rule, the
   exclusion rules and the random order of runs (seed written down) go into the receipt, with a commit
   hash as timestamp. Nothing below changes after the first run.
2. **Replay harness** (autopilot/, with tests). One replay run = one fresh session, run by the runner in
   a phase slot (one at a time; never with a phase, a suite or a push):
   - a scratch clone outside /home/coder/project at the story's parent commit, its remote removed;
     the session also has `git push` and `railway` refused (--disallowedTools); no production access;
   - the tests the story's real commit added are held back from the clone, and added after the run;
   - the same model, effort and settings as an autopilot phase; only the start type differs
     (LEAN_ARGS and the lean settings, or the full start);
   - input: the story's card and "build this story in this copy; commit locally; do not push";
   - afterwards: split.py's measures (n, S, W, R, output; the level full-L or full-H), subagent tokens
     added to R, missing-tool errors, the held-back tests (pass or fail), the guards; then the clone is
     deleted.
   Check the harness once on the smallest story before the pilot; that run does not count.
3. **Pilot: 3 stories x 4 runs = 12 runs.** FIX-046, FIX-051, FIX-053 (accepted, single-session, with
   tests of their own); per story 2 lean and 2 full, in the drawn order. If one cannot be replayed
   (its parent commit no longer builds), take the next accepted single-session light story with tests
   and say why in the receipt.
4. **Measure σ and set N** (study section 8.4): σ = the pooled run-to-run standard deviation of log W
   within a story; N = 6.18 x σ² / 0.033, rounded up. The pilot's 3 stories count toward N.
   - N <= 3: decide now (step 5).
   - N > 3: the further N - 3 stories (chosen the same way) go into the queue as the next TOKEN-5 runs,
     at most 12 runs a night; decide when they are done. N above 23 (92 runs): stop, record that the
     agent varies too much to show it this way, and leave the decision to TOKEN-3's own A/B.
5. **Decide by the rule below, without waiting,** and pass the result to TOKEN-3's decision as its
   evidence on task work and quality.
6. **Write the results into the study:** section 8 (σ, N, d per story with its interval, the decision),
   section 6.4 if multi-session runs show hand-overs, and the change log.

## Pass rule (fixed in step 1)

- The upper bound of the one-sided 95% confidence interval of the mean d (log W lean - log W full, per
  story) is below log 1.20.
- The held-back tests pass as often for lean as for full; the guards pass in every run that passes for
  full.
- Zero missing-tool errors in the lean runs.
Pass: H3 holds; TOKEN-3 may keep LEAN_START on by its own rule. Fail: say so in the receipt and in the
study; TOKEN-3 switches it off.

## Acceptance

- Tests for the harness: the clone has no remote and starts at the parent commit; the held-back tests
  are absent during the run and present after; a run is measured with split.py's counting; the clone
  is removed.
- The full guarded suite and the guards pass; no quality rule changes.
- The receipt holds the plan of step 1 with its hash, the 12 pilot rows, σ, N and the decision or the
  queued runs.
