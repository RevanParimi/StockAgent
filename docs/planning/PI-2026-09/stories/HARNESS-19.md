# HARNESS-19 — Waiting on real work is not "idle"

Priority: **P1** · Scope: **planned**, after EFF-50 · Estimate: **2 points** (provisional) · Lane: **light** (the autopilot's own repository;
no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 17 Dec 2026 ("Ya sure"): a false
"idle 60 min, nothing running" alert reached their phone at 19:20 IST.

## What happened

Phase `1217-1733-p9` was waiting (a sleep loop) on EFF-50's bench driver, which was live in its own tmux server
(`tmux -L replay`, `bench_run.py`, with the Claude sessions it starts; one committed at 19:22). The busy check
(`autopilot.sh` about lines 522-545, `rescue.py --busy` over the pane's process tree) sees only the pane's children.
The phase also got the three "idle without a status" reminders, each a paid turn, while it waited.

## What to build

The busy check counts work the phase waits on that is not a child of its pane (the bench driver and its sessions),
for the alert and for the reminders.

## Done when

- A test that fails today: a phase waiting on live work outside its pane gets no alert.
- A really stuck phase (nothing running anywhere) still alerts, also by test.
- The test fails without the fix (`autopilot.sh proof`). Opus check of the diff.
