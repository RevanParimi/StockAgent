# HARNESS-16 — Unfinished work never blocks a push: the runner pushes from its own clean copy

Priority: **P1** · Scope: **planned**, after HARNESS-15 · Estimate: **3 points** (provisional) · Lane: **decision path**
(this code pushes `main`, and a push is a production deploy: Opus and a fresh review).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 14 Dec 2026, on the reviewed harness design ("Ya let's finalize"). Design: `/home/coder/project/devops-product/docs/harness-package-design-v2.md`, "AH-20a". Where that file and this card differ, this card wins. The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only, never a row, a secret or a log line from the harness.

## Why

11 Dec 2026: SA-041's unfinished files held the push of six finished stories until a manual session parked them (SESSION_LOG, 11 Dec 23:40 IST).

## What is true (read 14 Dec)

- `maybe_push` in `autopilot.sh` holds on any uncommitted or untracked file (lines 210-212), because the suite would run on files the push does not carry.
- **The design missed this:** line 202 also returns, with no log line, when the checkout is on any branch but `main`. A phase that ends on
  `story/<ID>` stops the push silently, clean or not.
- A fresh worktree has no `.stockai` and no `node_modules` (git ignores them), and `prepush-suite.sh` calls `.stockai/bin/python` by a relative path.
  `proof.py` already solves this for its own scratch worktree: read it first.
- `guarded_suite.py`'s lock is the box's, not the checkout's, so one suite at a time still holds. Its log path is relative to the checkout.

## What to build

1. The runner keeps one worktree outside `/home/coder/project`, set to the exact commit of `main`, and runs the proof, the suite and the push from it.
2. Neither uncommitted files nor the branch in the main checkout matter to the push any more. Every hold that remains writes a log line.
3. Everything else stays as it is: the window, the box gate, `HOLD_STORY`, fast-forward only, the suite on the exact commit, exit 6 and 7.
4. `status` names what was pushed and what stayed behind (files, branch).
5. Build it in a worktree of the autopilot repository: the folder is the live code, and `prepush-suite.sh` is read afresh at each push.

## Done when

- Tests: with an uncommitted file, an untracked file, and a checkout on `story/X`, the finished commits of `main` are pushed and the unfinished files are
  neither pushed nor changed.
- The suite's counts in the worktree equal those in the checkout on the same commit.
- A red suite, a closed window and a box event still hold the push (tests).
- One switch goes back to the old path, and it is tested. A fresh review accepts; then one real night pushes this way.
