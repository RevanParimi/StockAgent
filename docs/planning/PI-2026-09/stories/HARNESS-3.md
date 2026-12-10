# HARNESS-3 — The safety rails become code: a hook refuses three kinds of command

Priority: **P1** · Scope: **planned** · Estimate: **2 points** · Lane: **light** (a harness hook on
the dev box; no app code, no buy, sell, size, grade, ledger or access change). Profit-path step:
none directly; it protects the repository and the paper book while no one watches.

Status lives in [STATE.json](../STATE.json), not this card. No dependency. Origin: the owner's beta
grant, 9 Dec 2026 (CLAUDE.md section 9): phases run in `bypassPermissions`, "so the safety rails
become code in HARNESS-1: a PreToolUse hook that denies `git push --force`, `rm -rf` outside
scratch folders, and deleting production data without a backup receipt; a paid run stops at 3x its
estimate". HARNESS-1 was already closed when this was recorded, so it is a card of its own.

**New conversation? Read first:** `/home/coder/project/autopilot/pretool_bash.py` (the existing
hook, its `pgrep -f` rule), `autopilot/settings.json`, `autopilot/tests/test_pretool_bash.py`.

## What to build (in `pretool_bash.py`, the `autopilot` repository)

The hook reads each Bash command a phase (or its subagent) is about to run, as the shell would
split it: quoted text and heredoc bodies are data, not commands.

1. **Force push.** Refuse `git push` with `--force`, `--force-with-lease`, `--force-if-includes`,
   `--mirror`, `-f` (also in a cluster like `-uf`) or a `+refspec`.
2. **Recursive delete outside scratch.** Refuse `rm` with `-r`/`-R`/`--recursive` unless every
   target is inside `/tmp`, `/var/tmp` or `~/replay-scratch` (not the folder itself, `/tmp/*` or
   `/tmp/claude-N`), or is a folder named like a cache that rebuilds itself (`__pycache__`,
   `.pytest_cache`, `.ruff_cache`, `node_modules`), wherever it is. A path with an unknown
   variable counts as the folder written before it (`/tmp/x/$v` as `/tmp/x`, `m_$t` as the
   current folder); with nothing before it, it is refused. After `popd` a relative target is
   refused; so it is after a `cd` into a folder that is not there, once the line goes on past an
   `&&` or `|` chain and the folder before the `cd` was not scratch. Also
   refused outside scratch: `find` with `-delete` or `-exec rm` (any `rm`), except when it
   matches only caches or `*.pyc` by name, or only empty folders (`-type d -empty` before
   `-delete`); and `git clean -f` without `-n`.
3. **Deleting production data without a backup receipt.** A command that reaches production
   (`railway ssh`, `run` or `connect`) and deletes there is refused unless it carries
   `BACKUP_RECEIPT=<file>`: a non-empty file written in the last 24 hours. "Deletes": `rm`
   outside its `/tmp` (also through `find -exec`; any `xargs rm`, even into `/tmp`; and in a
   heredoc on the `railway ssh` command itself when that runs a shell),
   `find -delete`, `shred`, `truncate -`, `DELETE FROM`, `DROP`, `TRUNCATE TABLE`, `ALTER … DROP`,
   a Python call that removes a file that is not the script's own temporary one, or the app's
   `delete_*`, `purge_*`, `wipe_*`, `remove_holding`, `remove_user`, `remove_stock`,
   `drop_idea`. It reads the command line, its heredocs, and the local `.py`, `.sh` and `.sql`
   files it sends (`base64`, `cat`, `gzip`, `tar`, `<`). Also refused: `railway delete`, `down`,
   `volume`/`environment`/`service` `delete`, `detach` or `remove`, and a `curl` DELETE to a
   `railway.app` address.

Every refusal says why and what to do instead. The `pgrep -f` rule stays.

## What it is not

A guard against a mistake, not against someone trying to get past it. Not seen, among others: a
command built at run time; a script that deletes when run locally (`python3 -c "shutil.rmtree"`),
including by `railway run`; a production overwrite or `mv` (`echo '{}' > file`, a script that
rewrites a file without a key); `git push --delete` or `:branch`, `git reset --hard`,
`rsync --delete`; `find … | xargs rm` or `-exec sh -c 'rm …'` on this box; `$( )` inside an
unquoted heredoc; a bare `rm name` piped into a remote shell (`cat <<EOF | railway ssh bash`,
`railway ssh bash < file.sh`) or run by `xargs -d … rm` or `xargs -I % rm %`;
`find / -type d -empty -delete`, or `-fprint` beside `-empty -delete`. Known false refusal: a
Python heredoc after `bash -lc '… python -'` is read as shell. A receipt can be any fresh non-empty file. A dry run of a script that deletes
needs one too, since the text cannot show which mode runs. It applies to autopilot sessions
(their `settings.json`), not to manual ones.

## Not in this card

"A paid run stops at 3x its estimate" cannot be seen from a command line: the spend happens inside
the run. It is HARNESS-4, to be done before the next paid run.

## Done when

- Tests cover each rail's refusals and the ordinary commands that must still run, including a
  commit message that quotes a forbidden command.
- A live check in the building session: a harmless forbidden command is refused.
- An Opus check of the diff; its findings fixed or recorded.
- The behaviour set (HARNESS-2) runs once on the new hook, or the receipt says why not.
