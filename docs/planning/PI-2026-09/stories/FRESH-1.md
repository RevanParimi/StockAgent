# FRESH-1 — A second paper book of 1 crore on the member account, today's rules from a clean start

Priority: **P1** · Scope: **planned**, **first in the queue** (the owner, 14 Dec 2026) · Estimate: **5 points** (provisional) ·
Lane: **decision path** (it opens a book, switches the buying rules on for it, and shares code with the main book).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner's inbox, 14 Dec 2026: "add one more account ... start with
1 crore money and start buying ... Because it was confusing to understand of the new stocks on latest code changes are actually better than
nifty 50 and sensex". The account's email and password are NOT written here, on purpose: never put them in a file, a commit or a log.

## Why

One book of old picks mixes rules from many dates. A clean book on today's rules shows whether the newer picks beat the Nifty 50 and the
Sensex. It is a second paper book, no real money.

## What is true (read 14 Dec by signing in once)

- **The account already exists:** role member, created 11 Oct 2026, no holdings, no transactions, no cash accounting. It is the only member
  account. Do not create or re-create it. Its password is in no file; the operator script takes the account by email from the environment or
  a prompt, never from the repository.
- **What is missing.** (1) `portfolio.overrides` in `config.yaml` switches `deploy_idle_cash` and `park_idle_cash_in_index` on for `primary`
  only. (2) Its cash is unset, and `POST /portfolio/deposit` is owner-only and pays into the caller's own book. `scripts/seed_autopilot.py`
  is not the tool: it buys the managed list in equal parts.

## What to build

1. A guarded operator script (dry run first; refuses a book that has any row) that opens the named account's book: one DEPOSIT row of
   1,00,00,000, `capital_in`, `cash_deployable`, `autopilot` on.
2. The switches for that book, kept off the public repository as an account id if that is simple (a role or a per-portfolio field, else the
   config override).
3. **Checks before funding, with tests on two books: the second book must not change what the main book buys or sells.** Shared today:
   `shelf.autopilot_sales()` and `no_longer_held()` read every book; the managed list and its cap (`promotion.py`) follow every book's holdings;
   `portfolio.py` corporate-action and case files are per book. Already separate: audit outcomes, idea lanes, the conviction check and the
   shadow shelf (default user only).
4. **Cost:** estimate the extra model calls (one case per opening buy, narration per holding per day) before switching on; a paid run stops at
   3x its estimate (HARNESS-4).
5. **How it will buy:** 5 new stocks a day to 80% invested (config), the rest parked in the Nifty 50 fund. A full book takes a week or more and
   depends on the ideas on the shelf.
6. **Baseline:** record the day, the Nifty 50 close and the Sensex close. Rule fixed before any data: read at **30 and 60 sessions; no
   verdict earlier.** One book of about 25 stocks can drift several points from the index by luck alone, so a small gap after 3 months proves
   nothing; the picks' own record (PORT-UI-4) carries more evidence.

## Needs

A push window for the config and the script, and `railway ssh` or the Railway connector for the dry run and the funding (the CLI was logged out
on 14 Dec; a login is the owner's: HANDOFF "Waits for you"). Funding is a production write: at the owner's beta grant (CLAUDE.md section 9), by the
dry run's output, recorded in the receipt.

## Done when

The script's tests pass on two books; the two-book test shows the main book's buys and sells unchanged; the fresh review accepts; after the
push the book is funded and a day's buys are seen in production; the baseline is recorded and a watch `FRESH-1-W1` reads at 30 and 60 sessions.
