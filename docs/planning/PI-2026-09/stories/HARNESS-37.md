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

## Pass rule, set before the trial

- 90% of the cards count exactly right after at most one correction by the proof.
- **No wrong card is accepted** without either the proof or the plain question to the customer showing it.
- After the rename every number it touched says "not known"; none shows zero.
- If it fails, layer 1 (the same in every app) goes on alone, and the app's own cards are written by hand.
