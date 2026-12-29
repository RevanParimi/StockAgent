# HARNESS-37 — The data layer for any product: cards written by an agent, tried on three apps

Priority: **P2** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light** (a trial and documents; no product code before the owner's
"approved"). Status lives in [STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Design: `devops-product/docs/DATA-LAYER.md`
on the box; what led to it: [module by module](../evidence/DATA-MODULES-2026-12-29.md).

**Goal.** Know whether an agent can read an app it has never seen and write cards that count right, before anything is built on that.
**Cost.** One phase, in scratch copies. No service, nothing installed for good.
**Worth it.** Yes: the whole feature rests on this one step, and only we have written cards so far.

## What to do

1. Three open-source apps unlike StockAgent and unlike each other: a shop, a booking or office app, one that is mostly jobs. Different languages; one on PostgreSQL.
   Fill each with made-up days of use whose true numbers are written down first and hidden from the agent.
2. A fresh agent gets the code and the tables, and writes the cards: the common ones and five of the app's own. Count its tokens.
3. The engine runs them; the proof checks them. Then rename one column in each app, as a release would.

## Part 2: "did it help?", tried on our own next tasks (the owner's idea, 29 Dec 2026)

It needs no waiting and costs nearly nothing: each task below goes on as planned, and its card's number is read before and after it is live.

| Task | The number | Before (measured by 29 Dec) | It helped if |
|---|---|---|---|
| DATA-4 | advice rows that name their analysis | 1 of 1,115 | every new row, over 10 trading days |
| SA-028 step 1 | first view on the imitated phone | 21.1 s | half or less |
| FIX-101 | server time of `/portfolio` and `/ui/bootstrap` | 9.8 s; 0.6 to 1.9 s | both under 500 ms |
| FIX-099 | thesis reviews cut off at the limit | 2 of 21 and 6 of 20 a day | none in 5 trading days |
| CI-1 | CI's p90 | 16.2 min | under 6 min |

- The cards are written **before** the task is built, and not changed after. The answer is one of: helped, did not, too few to say.
- `/portfolio` was opened once in that week, so "too few to say" is a likely and right answer there: under 5 opens, no verdict.
- One card with a planted mistake goes in among them; the checks must stop it.
- This tries the engine and the question on data we know. It does not replace part 1: whether an agent can write cards for an unknown app.

## Pass rule, set before the trial

- 90% of the cards count exactly right after at most one correction by the proof.
- **No wrong card is accepted** without either the proof or the plain question to the customer showing it.
- After the rename every number it touched says "not known"; none shows zero.
- Part 2: each verdict agrees with a count made by hand on the raw rows.
- If it fails, layer 1 (the same in every app) goes on alone, and the app's own cards are written by hand.
