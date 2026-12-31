# HARNESS-38 — A push that waits in an open window is next in line for the box

Priority: **P1** · Scope: **planned** · Estimate: **1 point** · Lane: **light** (the runner's scripts, in the agent-harness repo; no product code).
Status lives in [STATE.json](../STATE.json). Origin: the owner's inbox, 31 Dec 2026, a fault found in the chat "FIX-101" with the root-cause skill.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| HARNESS-38 (done) | gives a waiting push the box before any story suite or browser check | 31 Dec, 09:05 to 11:20: 10 looks, 0 pushes, 9 of them because the box was held | no open window of 45 minutes or more passes with commits waiting and a story suite or browser check started after the push first waited, 10 windows | live 1 Jan; read after 10 windows |

**Cause** (as the inbox line gives it; read the code before building):

- `maybe_push` looks for a moment only between phases.
- `flags/push_held`, which makes the next story suite wait, is set only where a story's suite holds the box (`story_busy`), not where a
  guarded run does (`box_busy`).
- `harness-ui/run/box.sh`, whose browser checks queue for the same lock, does not read the flag.

**What to build.** The flag is set in both cases; the story suite's start and `box.sh` both read it and wait while a push that can still go in
the open window is waiting. A flag nobody clears must not hold the box: it counts only while the window is open and commits wait.

**Done when**

- A test in which a guarded run holds the box, a push waits and a browser check asks next: the push goes first. It fails today.
- A test in which the window closes with the push still waiting: the box is free for the others at once.
- `autopilot.sh status` says who holds the box and who waits. The harness suite passes.

**Order.** Not in a push window itself: its own suite takes half an hour of the box.
