# FIX-096 resume (light)

**Done:** built, checked by Opus (no blocking finding; its two low ones fixed), proof passed. On `story/FIX-096` at
`5ef9cab3`, with its receipt `evidence/FIX-096.md` and the watch `FIX-096-W1`. Full suite running in the clean copy since
28 Dec 08:24.

**Next step:** `autopilot.sh suite result 5ef9cab397cb033832421527df9a66456ab19f8c`. Exit 3: still running. Exit 0:

1. `git merge --no-ff story/FIX-096` on main (main's code has not moved since its base `4108b2cd`; check with
   `git diff --name-only 5ef9cab3...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'`).
2. Receipt: add the suite's counts, the checker's result, the diff digest and "accepted without a fresh-session review".
3. STATE: `done`, lane light, receipt link, `production_verification` `pending_deployment` (watch `FIX-096-W1`), remove
   `waits_for_run`; run `scripts/docs/archive_done_tasks.py`; delete this file.

Any other exit: read the output it names; a fix means a new commit and a new run.

**Opus check:** done for the whole diff (60ca2908 and 5ef9cab3); nothing owed. For the receipt: no blocking finding; two
low ones fixed (M2's doc named `_limits`; four comments still said 1,000 calls a month); noted, unchanged: a budget that is
not a number in `config.yaml` now fails at import.
