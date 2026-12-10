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
   target is inside `/tmp` or `/var/tmp` (not `/tmp` itself or `/tmp/*`), or is a cache that
   rebuilds itself (`__pycache__`, `.pytest_cache`, `.ruff_cache`, `node_modules`). A target the
   hook cannot resolve (an unknown variable) is refused.
3. **Deleting production data without a backup receipt.** A command that reaches production
   (`railway ssh` or `run`, with the local scripts it sends) and deletes (`rm` outside `/tmp`, a
   file-removing call, `DELETE FROM`, `DROP`, `TRUNCATE TABLE`), or `railway delete`, `down`,
   `volume`/`environment`/`service delete`, or an HTTP DELETE to the app, is refused unless it
   carries `BACKUP_RECEIPT=<file>`: a non-empty file written in the last 24 hours.

Every refusal says why and what to do instead. The `pgrep -f` rule stays.

## What it is not

A guard against a mistake, not against someone trying to get past it: a command built at run time,
or a script that deletes when run locally, is not seen. It applies to autopilot sessions (their
`settings.json`), not to manual ones.

## Not in this card

"A paid run stops at 3x its estimate" cannot be seen from a command line: the spend happens inside
the run. It is HARNESS-4, to be done before the next paid run.

## Done when

- Tests cover each rail's refusals and the ordinary commands that must still run, including a
  commit message that quotes a forbidden command.
- A live check in the building session: a harmless forbidden command is refused.
- An Opus check of the diff; its findings fixed or recorded.
- The behaviour set (HARNESS-2) runs once on the new hook, or the receipt says why not.
