# HARNESS-25 — Answer routine requests with a script before any model is called

Lane: **light** (the autopilot's own repository; no app code, no buy, sell, size, grade, ledger or access change). 24 Dec 2026,
autopilot `1224-1802-p15`, Sonnet 5.6. **Accepted without a fresh-session review**, after two Opus checks. Built and
tested; **switched off** until the owner has seen an answer in the Claude app.

## What it does

`autopilot/answer.py` is a `UserPromptSubmit` hook. A prompt that is, as a whole, one of these is blocked and the
script's output shown, so no model is asked: `autopilot status`; `status` (only before a session's first reply); `push
window`; `is the push window open`. Anything else, a prompt with a file or picture, a chat outside the workspace, a
subagent and every failure go to the model. `python3 -I answer.py on|off|show` adds, removes or shows the hook.

**Closing old sessions is not answered:** only a session has the `archive_session` tool, and `claude rm` removes local
background sessions, not the app's. That request goes to the model as before.

## Seen on the box

- Probe with `claude -p` 2.1.358: a blocked prompt made no model request (0 input and output tokens, `num_turns` 0).
- A real Remote Control session in a terminal, the hook given by `--settings`: `autopilot status` and `push window` were
  answered. The session was on another tmux server and the status still said `RUNNING: runner p15`.
- **Not seen: what the Claude app shows.** This box cannot read a Remote Control session's events (`list_events` answers
  "not found") and the bridge's debug log does not list the messages it sends. An answer not shown would be a request
  lost, so the hook is not installed: **do not run `answer.py on` before the owner's trial.**

**The trial (owner, about a minute, in the Claude app):** say "switch on the script answers" in any chat; then type `push
window`. An answer appears: done. Nothing appears: say "switch them off".

## Tests and checks

- `autopilot/tests/test_harness25.py`: 12 tests, passing. `autopilot.sh proof` covers only StockAgent's folders, so by
  hand: with the five pre-check behaviours put back in a scratch copy, 5 of them fail (4 failures, 1 error); without
  `answer.py` all 12 fail.
- All the autopilot's tests: 1,415 ran, all passed, 6 skipped (21 min, with the suite lock held).
- Opus check (xhigh), first pass: (1) the installer would have replaced account b's `settings.json` link with a copy;
  (2) from another tmux server `autopilot status` answered "NOT RUNNING" and could mark the live phase cut off;
  (3) a picture sent with a matching prompt was lost; and small ones (only our hook removed on `off`; only the bench's
  dollar part cut; wording; test gaps). All fixed. Second pass on the fixed diff: nothing new.
- No test for the 25 s script timeout (it would need a 25 s hang); Claude Code's 30 s hook timeout sends the prompt on.
- Not this story: `autopilot.sh status` itself still reads another tmux server's runner as missing (B-351).

Commit (agent-harness `main`, base `decbbf3`): `5daabcd`, pushed. Files: `answer.py`, `tests/test_harness25.py`, `README.md`.

**Tried and switched off (owner, 24 Dec 2026):** both answers appeared in the Claude app, framed as "Claude Code stopped a message" and cut
after some 550 characters. A shorter status was built (`a250dac`), then the owner chose Claude's own table: "Lets remove this, put it our
way". Off in both accounts; do not switch it on again unless the owner asks.
