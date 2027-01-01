# HARNESS-37 receipt: cards written by an agent for three unseen apps (1 Jan 2027)

Light lane, Sonnet. A trial in scratch copies: no product code, nothing deploys, accepted without a fresh-session review. No checker: only
documents are committed. Card: [HARNESS-37](../stories/HARNESS-37.md). Trial files on the box: `devops-product/docs/data-37/`.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| HARNESS-37, part 1 (done) | an agent writes the cards of an app it has not seen | only we had written cards (16, two wrong at first) | 90% exact; no wrong card accepted; a rename reads "not known" | 31 of 31 exact on all 14 days; 32 renames, none reads zero |
| HARNESS-37, part 2 (planned) | "did it help?" on five of our own tasks | numbers of 29 Dec, in the card | each verdict agrees with a count by hand | not read yet (18 Jan) |

## How it was run

- Apps, all on GitHub: a shop (OpenCart, PHP, `edca0405`; its MySQL tables copied to SQLite), a booking app (Rallly, TypeScript, `da0d09b7`, PostgreSQL) and
  a feed reader whose work is jobs (Miniflux, Go, `562ae5fb`, PostgreSQL). Tables built from each app's own schema; the downloaded code was not run.
- `make_days.py` made 14 days. The ledger of what happened was written first (sha256 `6b89338c…`), the numbers from it before any card (`bb9ad574…`).
- The engine, its checks and the brief were written before the agents saw anything. One fresh `claude -p` per app (Sonnet 5.6, high), in the
  app's own folder, allowed to read, query read-only and write `cards.json`. Transcripts checked: no command or read reached the ledger or another app's folder; a few compound shell commands were refused.

## Results, against the card's pass rule

| Rule | Result | Verdict |
|---|---|---|
| 90% of cards exact after at most one correction | 31 of 31 (9, 11, 11), exact on the first go | pass |
| no wrong card accepted unseen | the agents wrote none. 10 planted mistakes: see below | pass as written, weak |
| after a rename, "not known", never zero | 32 column and key renames, one at a time: every touched number "not known", no other number moved | pass |
| part 2 | waits for the numbers after each task is live | open |

- **Checks on right cards:** 4 of 31 false alarms ("a column is often a day later: a result, not an event?", and one "newest row in the future",
  which was my data's doing). Each agent got its one correction round and rightly left all four unchanged.
- **Planted mistakes (10, all wrong):** checks flagged 6 (3 for the real fault; 3 by the same noisy "later column" warning), passed 4 (abandoned
  checkouts counted, cancelled orders in the total, UTC read as IST, mails dated by queueing). The owner's yes/no question showed another number for
  all 10, but off by one in two of them (37 for 38, 125 for 124): a person would not notice those.
- **Added after seeing the cards:** true numbers for three meanings the list lacked (cancelled or failed by day, new and still unread, reading
  minutes); the first two from the same ledger, the third by SQL of our own on the rows.

## Cost

Writing the cards: 0.47M, 0.53M and 0.60M tokens (mostly re-reads of cache; 10 to 12K written), 73 to 86 seconds each. With the correction round:
0.67M, 0.60M, 0.67M. About $1.25 in all, on the subscription.

## What this does not show

- **Easier than a real customer.** I made the data and the logs, so the traps are the ones I knew; logs are one line an entry and clean; no staff test
  orders, retries or old leftovers. The apps are well-known open source, so the model may know them.
- **Time zones were hardly tested:** every time was stored in UTC, and the engine assumes UTC when a card says nothing.
- **Not tried, seen in the engine's code:** a release that changes a message's wording or a status value (not a column's name) would count 0.
- One model, one run an app.

## For the design (when approved)

1. Narrow the "later column" check: it flags right cards and the agents learn to dismiss it.
2. Add a check for a filter value that stops appearing.
3. The question to the customer should say what is left out (the agents' questions already did) and show more than yesterday.

**Verdict:** the step the feature rests on works on these three. Layer 2 (cards drafted by an agent) is worth keeping in the design; the next proof it
needs is a real, messy app.
