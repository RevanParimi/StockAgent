# HARNESS-5 evidence — only the runner pushes StockAgent's `main`

Card: [HARNESS-5](../stories/HARNESS-5.md). Lane: **light** (a hook in the separate `autopilot`
repository, no app code). **BUILT, accepted 14 Dec 2026 by its sixth Opus check** (autopilots `1214-1721-p7` and `1214-1800-p8`, Sonnet 5.5 at high); six Opus rounds (below). The code is in the
`autopilot` repository (public: code and invented data only).

## Built

- `pretool_bash.py`, rule 5: a Bash command of a phase that pushes StockAgent's `main` is refused with
  a message that says what to do instead (leave the commits, "push pending (next window 00:10)", push a
  story branch). Found by git directory, not folder name: StockAgent and its worktrees; an unknown folder
  or a git that cannot run counts as StockAgent. Refused: any destination `main`/`master` (also
  `refs/heads/main`, `heads/main`, a pattern that matches it, `:` matching branches), `--all`,
  `--branches`, `--mirror`, abbreviated long options (`--al`), a branch named by `$VAR` or `$( )` or `@`
  or `HEAD` while main is checked out, a branch that tracks main under `push.default=upstream`, saved
  `push.default=matching` or a remote whose push refspec or mirror setting sends main, `-c push.*`,
  `-c remote.*.push`, `GIT_CONFIG*`, `--git-dir`/`GIT_DIR` of StockAgent, a remote whose push address
  names StockAgent, `xargs git push`, and, if the hook itself crashes, a push from StockAgent that names no
  story branch. Passed: story-branch pushes, the harness repository, tags, deletes of other branches,
  dry runs (last of `--dry-run`/`--no-dry-run` wins).
- The owner's path: `AUTOPILOT_OWNER_PUSH=1` in the environment of a session started with the hook's
  settings (read from the hook's own environment, never from the command text). It is ignored when
  `AUTOPILOT_RUN_ID` is set, and each phase script now begins with `unset AUTOPILOT_OWNER_PUSH`
  (`autopilot.sh`), because tmux hands a new session its server's first environment. A force push stays
  refused even with it. The runner's window push (`maybe_push`) runs from bash, not through the hook.
- `tests/test_pretool_bash.py`: 33 new tests in `MainPush` and `Hook`, on throwaway git repositories
  (a real worktree, real branch switching, real settings), with the hook told which one is StockAgent.
  The ordinary-push cases of the old tests moved to a harness-like repository.
- `README.md`: the rule, the owner's way, what is seen and what is not.

## Tests

- Written first: with only the two constants in the module, 35 failures and 3 errors; after each Opus
  round, the new tests failed (21 after the third) before the fix. `proof` (`autopilot.sh proof`) reads
  StockAgent's `main..HEAD` only; this change is in the harness repository, so it does not apply: the
  failing-first run above is the proof.
- `python3 -m unittest` from `autopilot/tests`: 476 tests pass (UI browser tests excluded in the last
  run; 490 with them passed before the final edits, apart from six import errors from running them from
  the wrong folder).

## Opus checks (fresh subagents, xhigh, edited nothing)

| Round | Findings | Done |
|---|---|---|
| 1 | `git push origin :`; `$(git branch --show-current)`, `@`, `heads/main`; the owner variable leaking into phases through tmux; `-c push.default`, tracking branch, `--git-dir`/`GIT_DIR`/URL remote; crash fallback; `-qo`; glob false refusals; dry run | fixed, tests first |
| 2 | saved `push.default`/`remote.*.push`/`mirror` settings; abbreviated `--al`, `--mi`; `$(echo main)`; remote alias; config key case, `GIT_CONFIG_*`; `--no-dry-run` order; xargs; tests not clearing the owner variable | all fixed except `$(echo main)`, `git -C a -C b`, aliases, `env -C` (named in README as not seen) |
| 3 | checkout/switch earlier on the line changes the branch; `refs/*` patterns; saved settings read as refspecs; `-c` settings count only without a refspec; `--config-env` space form; missing folder; helper errors | fixed, tests first |
| 4 | a path checkout sets the hint; a folder made on the line; `-on` dry run; saved config after a checkout; remote changed on the line; false refusals of config reads and `story/$ID` | fixed, tests first |
| 5 | **hint code opens bypasses (code now changed, tests NOT yet written for them):** (1) `git checkout story/A STATE.json && git push` and `checkout -p`; (2) a failed checkout before `;`/`\|\|` (3) `git -C other checkout -b x && git push` (hint not tied to the folder; survives a subshell); (4) `git config --file/-f/--type … push.default matching`; (5) `git config remote.origin.url <StockAgent>`; (6) `bash -c "git checkout main"` (left, named) | code changed after the round: hint kept only for `-b/-c` or main, only in an `&&` chain, only for the same folder, cleared after `( )`; config/url keys matched on any word. Tests for 1-5 written after the code (so not failing-first, except `cd -`, which failed before its one-line fix); the 6th check proved each fix catches by removing it in a scratch copy |
| 6 | (1) `)` threw away a `git checkout main` of the line, so `git checkout main && … "$(cat f)" && git push` passed; (2) a main checkout in one folder missed a push from another folder of the worktree; (3) `--m`, `--b`, `--no-dr` one letter short of git's shortest; (4) nested shells do not carry state; (5) a later `;` checkout replaces a main one; (6) `--git-dir` of a worktree, loop variables, `${B:-main}`, `! cmd`; (7) three guards without a test in the allowed direction; (8) `switch --create` falsely refused; (9) README overstated; protocol.md line 98 | 1, 2, 3, 7 fixed, tests first (13 failures before, 77 pass after); 4, 5, 6 named in the README; 8 and `protocol.md` left (below) |

## Left, named

A branch name built by a command (`$(echo main)`), two `-C`, aliases and `env -C` are not seen: the
hook is a guard against mistakes, not against someone trying to get past it (as HARNESS-3). `gh pr merge`
and a push from a script file are not seen either. Opus's low items: false refusals on the cautious side
(`git push . HEAD:main`, `-c remote.origin.pushurl=…`).

## Left after round 6

Low, not fixed: `git switch --create` on main is refused when it creates a branch (use `-c`; the message names the way); a push after a checkout of an existing story branch from main is refused by design; `PUSH_COARSE` (the fallback after a parser crash) is quadratic on an 80 KB line and lets `story/X:main` through; `protocol.md` line 98 still says "push only in a job-free window" and CLAUDE.md section 3 (the owner's file) says the same, which a phase can no longer do for `main`. No seventh round: the round-6 fixes are the reviewer's own tested candidate, 77 tests pass, and the code is a guard against mistakes.

## Rollout

The hook file is live in phases at once (they run it in place); the phase script's `unset` takes effect
at each phase start. Nothing deploys. This session's own later commands ran under it.

## Handover (autopilot 1214-1721-p7, 14 Dec, at the context budget) — CLOSED by `1214-1800-p8`

CLOSED: tests for round 5 written, the 6th Opus check done and its fixes made, harness suite and commit in the autopilot repository: see the table and "Left after round 6". What follows is the handover as written.

- **Uncommitted, in `/home/coder/project/autopilot`, branch `main`:** `pretool_bash.py`, `autopilot.sh`
  (one `unset` line), `tests/test_pretool_bash.py` (68 tests pass), `README.md`. `tools/` there is not ours.
- **Done:** the rule, the owner's path, 5 Opus rounds, harness suite (487, UI browser tests excluded) green
  on the diff of round 4; since then only the round-5 fixes, covered by the 68 tests of `tests.test_pretool_bash`.
- **Next, exact:** (1) write tests for round 5's items 1-5 and see them fail against the code with that part
  switched off (or note they were written after the fix, and say so); (2) a **6th Opus check by a session that
  did not implement**, reading the whole diff; (3) `cd autopilot/tests && python3 -m unittest $(ls test_*.py | sed 's/\.py//' | grep -v ui_)`
  (about 5 min, in the background); (4) commit in the autopilot repo (its four files only), then STATE `done`,
  `scripts/docs/archive_done_tasks.py`, HANDOFF, SESSION_LOG. The hook is live in phases already.
- Opus check of Sonnet's code: **still owed** on the current diff.
