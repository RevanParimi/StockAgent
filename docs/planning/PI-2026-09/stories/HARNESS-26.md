# HARNESS-26 — One event-stream contract for the runner (design only)

Priority: **P2** · Scope: **planned** · Estimate: **2 points** (provisional) · Lane: **light**
(a harness feature in the separate autopilot repository; no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 19 Dec 2026 (ideas from the Opensky review,
"rest till 4 are good for us to take"), filed by the evening triage of 20 Dec (autopilot 1220-1830-p1, records only; nothing built).
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only.

**When:** after the queued harness work (HARNESS-9); before the harness package (HARNESS-10 to 14).

## The owner's words, as filed

(19 Dec 2026) "harness feature: one event-stream contract for the runner (one event per line, exactly one done/error per task, fixed exit codes), the base for a future MCP server and VS Code extension; design only, no build yet"

## What to build

A design document in the autopilot repository: the event types, one event per line, exactly one done or error per task, and the fixed exit codes; how today's status files and logs map onto it; what a later MCP server and VS Code extension would read.

**Design only, no build** (the owner's words). A build is a new task at the owner's word.

## Done when

- The document is in the repository, covers each point above, and names what today's runner does differently. No code changes.
