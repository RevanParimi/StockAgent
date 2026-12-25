# HARNESS-16 evidence: unfinished work never blocks a push

Card: [HARNESS-16](../stories/HARNESS-16.md). Lane: **decision path** (this code pushes `main`, and a push is a production deploy). Status:
**done: accepted by its fresh review, merged and pushed in the harness repository 15 Dec** ([review](HARNESS-16-review.md), 15 Dec 2026; built by autopilot `1215-1033-p8`, finished by `1215-1113-p9`, both Opus 5.5 at xhigh).
The code is commits `8b1d7f7` and `166fe2b` on the local branch `story/HARNESS-16` of the autopilot repository (`/home/coder/project/autopilot`), on
`3f51e09`, since 15 Dec also its `main`. A runner takes the new code from its next `start`.

## Review input

- `git -C /home/coder/project/autopilot diff main...story/HARNESS-16 | sha256sum`: `0f7f88ce271cd5f2eb290c2cd2640cd0369372163b085d933c35d8d02e16eac6` (9 files, +504 -38).
  Blobs: `autopilot.sh` `08486d08`, `prepush-suite.sh` `075ec42b`, `tests/test_push_copy.py` `6f11c25c`.
- **Where to run the harness suite.** Some tests hold only in the live folder, so no scratch place passes them all. Under `/tmp` 79 entries fail: 78 of them on `main` too
  (the rails exempt `/tmp`, and `../CLAUDE.md` is missing), and `test_token2`'s comparison of `settings.json` with its folder. A worktree under the home folder, with its own path rewritten in the files and
  `CLAUDE.md`, `StockAgent` and `harness-ui` linked beside it, fails 6 entries. Do not check the branch out in the live folder: the runner and the hooks read it.
- **After acceptance:** merge in the harness repository (git replaces the file, so a running runner keeps its old code; `prepush-suite.sh` is read afresh and works
  with it) and push there (it deploys nothing); run the suite once in the live folder; add the watch for the card's last line: one real night pushes this way.
  A runner uses the new code from its next `start`.

## Phase 2 (`1215-1113-p9`): the runs owed, and the self-review

- **StockAgent's suite in the copy, at `a18bec3e`** (15 Dec 11:13 to 11:42 IST, guarded): main step 1 failed, 10,560 passed, 5 skipped, 1 xfailed (577 s); browser step 62
  passed (1,121 s). The counts and the failing test are the baseline's. The copy had no changed file afterwards, and the checkout none. `166fe2b` changed the function that makes
  the copy after this run began; it makes the same tree (index digest) and the same four links.
- **Whole harness suite on `166fe2b`: 762 tests.** Under `/tmp` 79 entries fail, outside it 6; three are in both, one test's relative path (`../autopilot/…` for Edit, Write
  and MultiEdit) that means the live folder. The story's `pretool_files.py`, told it lives there, refuses all three. So each test passed in one place or was shown by hand; a run in the live folder is still to come, after the merge.
- **The whole diff read. Three faults found, each with a test that failed first:**
  1. The links followed the checkout's ignore rules. An unfinished edit of `.gitignore` left `node_modules` out, the browser tests would skip, and the push would go out without them.
     Now: `.stockai`, and the `node_modules` beside each `package.json` of the commit.
  2. `status` ran a plain `git status` in the checkout, which rewrites the index under `index.lock`. The phone's status page runs it while a phase works, so the phase's commit could fail. Now `--no-optional-locks`.
  3. A link in the copy's place was followed: git removed the worktree it named, unfinished files too. Now the link is moved aside.
- **Wording:** the secret scan's two refusals said a file left in the checkout "holds every push", untrue since this story. They now give the reason that holds (the next commit meets
  the scan again). The text changed, no rule.
- **Asked of the hook, without pushing:** a phase's push of `main` from the copy's folder is refused (HARNESS-5 covers it), in four spellings; a story branch is not.

## Built

- `autopilot.sh`: `push_copy` makes `~/autopilot-push/StockAgent` a clean checkout (a git worktree, no branch) of `main`'s exact commit, **new for
  each push**; `.stockai` and the `node_modules` beside each `package.json` are links to the checkout's. `maybe_push` runs `prepush-suite.sh` and the push there, and no longer looks at
  the checkout's branch or files. Window, box gate, `HOLD_STORY`, fast-forward only, exits 6, 7, 8 and 90: as they were.
- Every hold writes a log line; before, another branch in the checkout and an unreadable `main` returned silently.
- `left_behind`: the branch and the first five unfinished files, in the log, in `SESSION_LOG.md`, in `runs/last_push`, and in two new lines of `status`.
- **The switch:** `autopilot.sh pushcopy off` (a flag file, read at each push, no restart) pushes from the checkout under the old rules.
- `prepush-suite.sh`: the proof and the secret scan name the commit by its hash, not `main`; the guard's log stays in the repository's own
  `analysis_data/test-guard/guard.log`. It works for a runner started before this story too, which reads this file afresh.
- `README.md`; `tests/test_push_copy.py` (new, 29 tests); three older test files follow the change (TOKEN-2's "an untracked file holds the push" is now the
  switched-off case).

## Decisions

- **New for each push, not reset in place:** a checkout cut off by a restart or changed by somebody cannot leak into the next push. 1,944 files, 38 MB.
- **Never deletes what is not its own:** a folder in the copy's place is moved to `StockAgent.aside-<time>`; a repository of its own, or a folder that holds the
  checkout, holds the push with a log line and a note.
- **A link that cannot be made holds the push:** without `node_modules` the browser tests only skip, and the suite would pass without them.
- **No silent way back:** if the copy cannot be made, the push is held and says so; it does not fall back to the checkout by itself.

## Tests in phase 1

- New file: 26 pass; on the old `autopilot.sh` and `prepush-suite.sh` 24 of them fail or error (some only on the new log words).
- `test_box_events` (with the runner's own push tests), `test_proof` and `test_scan_secrets` pass; `test_token2` passes but for the one that compares `settings.json` with the folder it runs in.
- `autopilot.sh proof` reads StockAgent's commits only, so the run on the old code stands for it.
- **Baseline, StockAgent's checkout, clean, at `a18bec3e` (15 Dec, guarded):** main step 1 failed, 10,560 passed, 5 skipped, 1 xfailed (616 s);
  browser step 62 passed (1,163 s). The failure, `test_production_watches_pr034.py::test_the_repository_passes_the_guard`, is not this story's: FRESH-1 was
  accepted on 15 Dec without its watch. Its two rows were added the same day, or the runner would have held the night's push.

## Known limits, for the reviewer

- The copy's tests use the packages installed in the checkout. With an unfinished dependency change there, `main` is tested on those packages; the
  files are named as left behind, and GitHub's CI installs its own.
- An unproven fix (exit 7) is still logged as "suite failed", as before this story.
- The evening scheduler still starts nothing while the checkout has uncommitted files: the owner's rule, not touched.

## Production read, 25 Dec 11:00 IST (autopilot 1225-1058-p17; read-only, CLAUDE.md section 9)

`HARNESS-16-W1` **passed**. 25 Dec: 'full suite on faf433b before pushing 37 commit(s), in the clean copy' (01:16) then 'pushed 37 commit(s) to main (faf433b); stayed behind: nothing' (02:03); origin/main held it. Nothing stayed behind that night, so the left-behind case is seen only in the tests.
