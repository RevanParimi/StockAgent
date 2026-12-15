# HARNESS-16 review: ACCEPTED

Fresh session, autopilot `1215-2226-p1`, Opus 5.5 at xhigh, 15 Dec 2026, 22:26 to 23:25 IST; it built none of the story. An earlier fresh session
(`1215-1159-p10`) was cut off by the usage limit without a verdict; its notes served as leads only, and every check below was run again.

**Reviewed:** `git diff main...story/HARNESS-16` in the harness repository, `3f51e09..166fe2b`, sha256 `0f7f88ce271cd5f2eb290c2cd2640cd0369372163b085d933c35d8d02e16eac6`
(the receipt's digest), 9 files, +504 -38, read whole with `proof.py`, the git hooks, `scan_secrets.py`'s git calls and the readers of the runner's log.
**Verdict: accepted** for that revision. Merged by the next session: see "After the merge".

## Acceptance (the card's "Done when")

| Criterion | Result |
|---|---|
| Uncommitted, untracked, checkout on `story/X`: `main` goes out, the unfinished files are neither pushed nor changed | Met: story tests, and end to end with branch, index and files compared before and after |
| The suite's counts in the copy equal the checkout's on one commit | Met: the builder's pair at `a18bec3e` (both runs are in the guard's log; 10,560 passed, 1 failed, in both). My own run in a copy made by the branch's `push_copy` at `525b4088`: **PASS**, main 10,561 passed, 5 skipped, 1 xfailed (663 s); browser 62 passed (1,248 s). One more pass: the watch test that failed then is fixed. The checkout was not run again at `525b4088` |
| A red suite, a closed window, a box event still hold | Met: tests and end to end (the box event by the tests only) |
| One switch goes back, tested | Met: `pushcopy off` holds on a branch and on an untracked file, with a log line, and pushes a clean `main` from the checkout |
| One real night pushes this way | Open: the watch, after the merge |

## End to end (throwaway clones; the real runner, gate, proof, scan and hooks; stand-ins for the suite, the clock and tmux)

- An unproven fix: held, one inbox line. The same with a real test: proven, pushed. An invented key on `main`: held by the scan, its value in no log.
- Red suite, window shut during the suite: held. Exit 6 (another guarded run): tried again, then pushed.
- During the suite the checkout commits to `main` and switches branch: only the tested commit goes out.
- `index.lock` left in the checkout, and a rebase of `main` half done: the tip of `main` goes out, the checkout is not needed.
- The copy's parent read-only: held, with a note; next time pushed. A copy that cannot be removed: moved aside. No `.stockai`: held.
- The runner of today's `main` with the new `prepush-suite.sh`: pushes as before.
- The phase hook refuses seven spellings of pushing `main` from the copy, and lets a story branch through. The scan gives the copy the checkout's ignore label.

## Tests

- `test_push_copy` 29 OK, `test_proof` 9 OK, `test_box_events` 53 OK. `test_token2` and `test_pretool_secretscan` fail the same tests on `main` and on the branch in the review's
  clone (they need the live folder): no new failure. **The whole harness suite was not run by this review;** it is owed in the live folder after the merge.
- Twelve faults put into the code one at a time: ten turn the story's tests red. Two do not, and each is a second lock behind a tested one: the last look at the
  fresh copy, and the box check after the suite (`prepush-suite.sh` ends with the same check).

## Findings

| Severity | Where | What | Disposition |
|---|---|---|---|
| Low | `scan_secrets.py:434` | Still says a change left in the checkout "would hold every push"; untrue unless `pushcopy off`. Its advice (stash it) stays right | B-290; phases may not edit that file |
| Low, older than the story | `autopilot.sh`, `maybe_push` | `main` amended or rebased while the suite runs: the tested commit still goes out, so `origin/main` holds a commit `main` lacks. Reproduced with the old runner too. Nothing is forced or lost; the next push is held as "origin/main moved" | B-291 |

Not a finding: a phase can run `pushcopy off`. That only brings back the stricter holds, and `status` shows it.

## After the merge (autopilot `1215-2321-p2`, Opus 5.5 at xhigh, 15 Dec from 23:21 IST; it reviewed nothing again)

- The branch was still at `166fe2b` with the digest above; `merge --ff-only` into `main` (`3f51e09` before).
- The whole harness suite in the live folder: 762 tests OK in 402 s, no failure.
- Pushed to the harness repository. The watch `HARNESS-16-W1` is in STATE and `config/milestones.yaml`.
- The runner that was going then keeps the old push path for its night; `status` already says "from the runner's clean copy", which holds from the next `start`.

## What was left after the review (done, see above; no second review is needed while the branch stays at `166fe2b`)

1. `git -C /home/coder/project/autopilot merge --ff-only story/HARNESS-16` (`main` there is its parent).
2. The whole harness suite in the live folder, in the background, with no guarded suite running: `python3 -B -m unittest discover -s /home/coder/project/autopilot/tests`
   (762 tests). Red: revert both commits there, and the story goes back to `changes_requested`.
3. Push the harness repository (it deploys nothing), add the watch `HARNESS-16-W1` (STATE row and `config/milestones.yaml`), set the story `done` and archive it.
   The watch passes when `autopilot.log` has "in the clean copy" and then "pushed" for one night. A runner takes the new code from its next `start`.

Left on the box, for the owner to delete or keep: `~/h16-review` and `~/h16r` (clones and one suite log; a phase may not delete folders there).
`~/autopilot-push/StockAgent` is the runner's own copy: leave it.
