# HARNESS-16 evidence: unfinished work never blocks a push

Card: [HARNESS-16](../stories/HARNESS-16.md). Lane: **decision path** (this code pushes `main`, and a push is a production deploy). Status:
**in progress, built and not reviewed** (autopilot `1215-1033-p8`, Opus 5.5 at xhigh, 15 Dec 2026, handed over at the context budget).
The code is commit `8b1d7f7` on the local branch `story/HARNESS-16` of the autopilot repository (`/home/coder/project/autopilot`), on
`3f51e09`; not merged, not pushed. The live folder still runs the old code. `git diff main...story/HARNESS-16 | sha256sum`: `f9d9ff4f…4257`.

## Next: finish the build, then a fresh review

1. `git -C /home/coder/project/autopilot worktree add <scratch> story/HARNESS-16`, and read the whole diff (7 files, about 350 lines of it tests).
2. **The suite's counts in a copy, at `a18bec3e`**, to set beside the baseline below. Make the copy with the story's own function:
   `REPO=/home/coder/project/StockAgent; PUSH_COPY=/home/coder/autopilot-push/StockAgent; eval "$(sed -n '/^push_copy()/,/^}/p' <scratch>/autopilot.sh)"; push_copy a18bec3e<full hash>`.
   Then, in the copy, `.stockai/bin/python scripts/ci/guarded_suite.py --log /home/coder/project/StockAgent/analysis_data/test-guard/guard.log`
   (about 30 minutes, in the background). Expect the same one failure. Afterwards `git -C StockAgent worktree remove --force` the copy: nothing is accepted yet.
3. The whole harness suite. In a worktree one test fails because it compares `settings.json` with the folder it runs in
   (`test_the_autopilots_settings_run_this_hook_after_every_tool`); it passes in the live folder.
4. Self-review, then `review_required`. The fresh session reviews, merges in the harness repository (git replaces the file, so a running runner
   keeps its old code), and adds the watch for the card's last line: one real night pushes this way. A runner uses the new code from its next `start`.

## Built

- `autopilot.sh`: `push_copy` makes `~/autopilot-push/StockAgent` a clean checkout (a git worktree, no branch) of `main`'s exact commit, **new for
  each push**; `.stockai` and every ignored `node_modules` are links to the checkout's. `maybe_push` runs `prepush-suite.sh` and the push there, and no longer looks at
  the checkout's branch or files. Window, box gate, `HOLD_STORY`, fast-forward only, exits 6, 7, 8 and 90: as they were.
- Every hold writes a log line; before, another branch in the checkout and an unreadable `main` returned silently.
- `left_behind`: the branch and the first five unfinished files, in the log, in `SESSION_LOG.md`, in `runs/last_push`, and in two new lines of `status`.
- **The switch:** `autopilot.sh pushcopy off` (a flag file, read at each push, no restart) pushes from the checkout under the old rules.
- `prepush-suite.sh`: the proof and the secret scan name the commit by its hash, not `main`; the guard's log stays in the repository's own
  `analysis_data/test-guard/guard.log`. It works for a runner started before this story too, which reads this file afresh.
- `README.md`; `tests/test_push_copy.py` (new, 26 tests); three older test files follow the change (TOKEN-2's "an untracked file holds the push" is now the
  switched-off case).

## Decisions

- **New for each push, not reset in place:** a checkout cut off by a restart or changed by somebody cannot leak into the next push. 1,944 files, 38 MB.
- **Never deletes what is not its own:** a folder in the copy's place is moved to `StockAgent.aside-<time>`; a repository of its own, or a folder that holds the
  checkout, holds the push with a log line and a note.
- **A link that cannot be made holds the push:** without `node_modules` the browser tests only skip, and the suite would pass without them.
- **No silent way back:** if the copy cannot be made, the push is held and says so; it does not fall back to the checkout by itself.

## Tests so far

- New file: 26 pass; on the old `autopilot.sh` and `prepush-suite.sh` 24 of them fail or error (some only on the new log words).
- `test_box_events` (with the runner's own push tests), `test_proof` and `test_scan_secrets` pass; `test_token2` passes but for the test named in step 3.
- **Not run: the whole harness suite, and StockAgent's suite in a copy.** `autopilot.sh proof` reads StockAgent's commits only, so the run on the old code stands for it.
- **Baseline, StockAgent's checkout, clean, at `a18bec3e` (15 Dec, guarded):** main step 1 failed, 10,560 passed, 5 skipped, 1 xfailed (616 s);
  browser step 62 passed (1,163 s). The failure, `test_production_watches_pr034.py::test_the_repository_passes_the_guard`, is not this story's: FRESH-1 was
  accepted on 15 Dec without its watch. Its two rows were added the same day, or the runner would have held the night's push.

## Known limits, for the reviewer

- The copy's tests use the packages installed in the checkout. With an unfinished dependency change there, `main` is tested on those packages; the
  files are named as left behind, and GitHub's CI installs its own.
- An unproven fix (exit 7) is still logged as "suite failed", as before this story.
- The evening scheduler still starts nothing while the checkout has uncommitted files: the owner's rule, not touched.
