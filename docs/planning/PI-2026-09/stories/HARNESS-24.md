# HARNESS-24 — After each test run, push or deploy, check it really happened and say so

Priority: **P2** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light**
(a harness feature in the separate autopilot repository; no app code, no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 19 Dec 2026 (ideas from the Opensky review,
"rest till 4 are good for us to take"), filed by the evening triage of 20 Dec (autopilot 1220-1830-p1, records only; nothing built).
The repository it changes is the autopilot's own (`/home/coder/project/autopilot`, public): code and invented data only.

**When:** after the queued harness work (HARNESS-9); before the harness package (HARNESS-10 to 14).

## The owner's words, as filed

(19 Dec 2026) "harness feature: after each agent action (test run, push, deploy), check it really happened and tell the agent 'no change: don't retry blindly, don't assume it worked', to stop retry loops and false 'done's"

## What to build

After a test run, a push or a deploy, a hook or the runner checks the effect itself (the suite wrote a result for this commit; `origin/main` moved; the deployment is the pushed commit) and answers in one line. When nothing changed it says: "no change: don't retry blindly, don't assume it worked".

First see what already does part of this (the push gate, `autopilot.sh proof`, `check_github_ci.py`, the deploy check) and add only what is missing. It goes with HARNESS-9 (stop after 3 failed tries): share how a failure is counted.

## Done when

- Tests on invented data show each case above, and every fix has a test that failed first (`autopilot.sh proof`).
