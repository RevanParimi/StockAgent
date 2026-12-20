# HARNESS-25 — Answer routine requests with a script before any model is called

Priority: **P2** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light**
(a harness feature in the separate autopilot repository; no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 19 Dec 2026 (ideas from the Opensky review,
"rest till 4 are good for us to take"), filed by the evening triage of 20 Dec (autopilot 1220-1830-p1, records only; nothing built).
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only.

**When:** after the queued harness work (HARNESS-9); before the harness package (HARNESS-10 to 14).

## The owner's words, as filed

(19 Dec 2026) "harness feature: answer routine requests (status, push window, closing old sessions) with scripts before any model is called, at zero tokens"

## What to build

A request the harness knows (status, is the push window open, close old sessions) is matched by a script and answered at zero tokens; anything else goes to a model as today.

What exists: the status page (`/proxy/8766/`, TOKEN-1) and `scripts/ci/push_window.py`. Closing sessions is today the `archive_session` tool, which a session calls: check first whether a script can do it at all. A wrong match must never act: an unsure request goes to the model.

## Done when

- Tests on invented data show each case above, and every fix has a test that failed first (`autopilot.sh proof`).
