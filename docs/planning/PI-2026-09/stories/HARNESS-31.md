# HARNESS-31 — A story's full suite runs in a clean copy

Priority: **P2** · Scope: **planned**, not before 24 Dec 2026 06:30 IST · Estimate: **3 points** (provisional) · Lane: **light** (autopilot tooling)
Status lives in [STATE.json](../STATE.json). Origin: the owner's inbox, 23 Dec 2026 12:20 IST, part 4 of the order.

## Why

A story's full suite holds the checkout: nothing may change in it until the suite ends (43 minutes for PR-044 on 23 Dec: 876 s for the main
step, 1,700 s for the browser step). The push already runs its suite in a clean copy (`push_copy` in the autopilot), so the way exists.

## Done when

1. A phase can run the full suite on a named commit in a clean copy, through the memory guard, and the checkout stays free meanwhile.
2. The next phase can work in the checkout while it runs, and the story's row says it waits for the run (`waits_for_run`, HARNESS-30).
3. The result names the commit it ran on, and counts only for that commit.
4. The clean copy gives the same counts as the checkout, shown once on the same commit.

## Unchanged

One full suite at a time on the box, the memory limit, and every test, review and guard. Whatever else is heavy still waits for the suite.
