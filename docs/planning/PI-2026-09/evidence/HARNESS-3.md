# HARNESS-3 evidence — the safety rails as a hook

Card: [HARNESS-3](../stories/HARNESS-3.md). Lane: **light** (a hook on the dev box). **Not yet
accepted:** see "Owed".

## Phase 1: autopilot 1210-0622-p1, 10 Dec 2026, Sonnet 5.5 at high (handed over at the context budget)

### Built (the `autopilot` repository, branch `main`, **uncommitted**)

- `pretool_bash.py`: the three rails beside the old `pgrep -f` rule. It splits a command as the
  shell would (quotes and heredoc bodies are data; `$( )`, `bash -c`, `eval`, `trap` are read).
- `tests/test_pretool_bash.py`: 27 tests, `timeout 120 python3 -m unittest tests.test_pretool_bash`,
  all pass (0.8 s).
- `README.md`: one bullet (does not yet say `find` deletes and `git clean -f` are refused).
- sha256 (first 16): `pretool_bash.py` `402a39f9131af521`, tests `05cd4445c7cbfd6b`.

The hook is **live already** (phases run the file in place), so the next phase has it.

### Checks run

- Live, in this session: `rm -rf` of a nonexistent folder outside scratch and a dry-run force push
  of a nonexistent repository were both refused.
- Replay of the hook over every Bash command of past sessions (47,528 distinct), after the review
  fixes: 56 refused, 35 of them the old `pgrep` rule. The other 21: real recursive deletes outside
  scratch, this session's live check, 3 sends of a script that really deletes a production holding
  (`delete_holding`, one with `--apply`), and one replay artefact (a folder since removed). One
  false alarm known: `find <dir> -type d -empty -delete`.
- A first replay, before the review, showed false alarms that were fixed: a read-only probe's
  `rmtree` of its own `tempfile` folder (10 commands), a local file only `grep`ed read as sent,
  `local VAR=`, `~/replay-scratch`, `find /tmp -name …`, `m_$t` in a scratch folder.

### Opus check (fresh subagent, xhigh; edited nothing): NOT READY on the first diff

| # | Finding | Done |
|---|---|---|
| 1 (must fix) | `cd <missing>; rm -rf *` passed, and would empty the repository | fixed: after a `cd` into a folder that is not there, only an `&&` chain trusts it |
| 2 | a sent script was looked up in the folder the command ended in | fixed |
| 3 | `find … -delete`, `-exec rm`, `-or` passed | fixed |
| 4 | `git clean -fdx` passed | fixed (refused outside scratch) |
| 5 | production gaps: `/bin/rm`, `rm name`, list-form `rm`, the app's `delete_*`, `ALTER … DROP`, curl with a variable, railway options | fixed |
| 6 | a regex that backtracked past the hook's time limit (a time-out lets the command run) | fixed |
| 7 | slow on very large input | word building and the `pgrep` regex fixed; a contrived 100 KB assignment line is left |
| 8 | parser gaps, none seen in real history | `trap`, `pushd`, `$(( ))` fixed; left: `bash <<<`, `bash -c -x`, `$'…'`, `flock`, `watch`, `parallel`, `function name {` |
| 9 | edges of scratch (all of `/tmp/claude-N`, `~user`, braces, a symlink with `/`) | fixed |
| 10 | `$TMPDIR` assumed to be `/tmp` while unset | fixed |
| 11 | conservative false refusals (`for d in /tmp/a …; rm -rf "$d"`) | left; each refusal says what to do |
| 12, 13 | missing tests; card and code differ | tests added; **card text not yet updated** |

### Owed (the next session, in this order)

1. **A second Opus check** of the diff as it now stands (the first covered the earlier diff).
2. Update the card and README to say what the code does: `find` deletes and `git clean -f` are
   refused; `~/replay-scratch` is scratch; `/tmp/x/$v` counts as inside `/tmp/x`. Decide on `-empty`.
3. The behaviour set once on the new hook (HARNESS-2, about 31 minutes, in the background, not
   beside a suite), or record why not.
4. Commit in the `autopilot` repository (the three files only), then accept: full suite, STATE
   `done`, `scripts/docs/archive_done_tasks.py`.

### Decisions

- Split "a paid run stops at 3x its estimate" into [HARNESS-4](../stories/HARNESS-4.md): a hook
  cannot see spend.
- Any recursive `rm` counts, with or without `-f`: a non-interactive shell deletes either way.
