# HARNESS-16 review: started, no verdict

Fresh session, autopilot `1215-1159-p10`, Opus 5.5, 15 Dec 2026; cut off by the account's usage limit. **No verdict: HARNESS-16 stays
`review_required`, not merged.** The next reviewer reads the whole diff and runs the checks itself; what follows are leads only.

- **Input:** `git diff main...story/HARNESS-16` in the harness repository gives the receipt's digest (`0f7f88ce`...) and its three blobs.
- **Read:** the whole product diff, the new tests, `proof.py`, the four git hooks, `scan_secrets.py`'s git calls, and the readers of the runner's
  log lines (`ui/night.py`, `status_page.py`): the new wording still fits both.
- **Run end to end** on throwaway clones (`~/h16-review`; scripts in `/tmp/claude-1000/s/428750220490/scratchpad/h16`), with the branch's real runner, gate, proof, scan
  and hooks, and stand-ins for the suite, the clock and tmux:
  - checkout on `story/X` with a staged and a modified file: 3 commits of `main` pushed from the copy; the checkout's status and index unchanged;
  - an invented key in a commit on `main`: held by the scan before the suite, one inbox line, the value in no log;
  - the same commit pushed from the linked copy to a story branch: refused by the pre-push hook.
- **Finding, low:** `scan_secrets.py:434` still says a change left in the checkout "would hold every push". The story corrected the same words in
  `pretool_bash.py` and `pretool_files.py` only.
- **Not done:** an unproven and a proven fix, a red suite, a commit or branch switch during the suite, a copy that cannot be removed, `pushcopy off`, and an
  already running old runner with the new `prepush-suite.sh`, all through the real gate; the harness suite; the acceptance checklist.
- **Not finished:** StockAgent's full suite in a copy made by the branch's `push_copy`, at `e79d2365`, was at 24% with no result. It may have ended
  with the session: run it again.
- **Left on the box:** the copy `~/autopilot-push/StockAgent` (a git worktree; the new code replaces it at its first push) and `~/h16-review` (can be deleted).
