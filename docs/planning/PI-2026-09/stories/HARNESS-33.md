# HARNESS-33 — The status lists every Claude session at work on the box, however it was started

Priority: **P1** · Scope: **planned** · Lane: **light (autopilot tooling)**.

Status lives in [STATE.json](../STATE.json), not this card.

## The owner's line, word for word

24 Dec, 06:05 IST (owner: "Autopilot should also see any tasks or phases which are running in that account, it maybe triggered manually, not from Autopilot as well. It should analyse all tasks etc duting Autopilot status etc"): file it as the next free HARNESS id, P1, after HARNESS-32. (1) `autopilot.sh status`, and so the status page, lists every Claude session at work on the box, however it was started: its name, the task it works on, its model connection, who started it (autopilot, another track, by hand), its last activity, and working, waiting for a test run, idle or stuck; and one line when no model works although a run is on, with the reason. (2) The phase brief shows the same list, so a phase does not take a story, a branch or files another session works on. Seen 24 Dec: the process list alone misses a chat opened from the Claude app (it runs under the `remote-control` process), so read the session transcripts' last writes and titles too; a session's connection is in its process environment. Group by model connection, never by the names a and b. Titles and tasks only, no message text, on the status page.

## Done when

`autopilot.sh status`, the status page and the phase brief show the list from the line above, grouped by model connection, with no message text; a test covers a session started outside the autopilot.
