# EXPIRY-1 — One expiry calendar, warning 7 days ahead

Priority: **P2** · Scope: **planned** · Estimate: **1 point** · Lane: **light** (operations: a daily
warning and a status line; no buy, sell, size, grade, ledger or access change).

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 9 Dec 2026
(CLAUDE.md section 9): "one expiry calendar, checked daily, warning 7 days ahead: Serper credits,
Claude logins a and b, OpenRouter keys, any dated key or domain; shown in `autopilot.sh status` and
the app's watchdog".

## What to build

1. `config/expiries.yaml`: the one list of what lapses, each with its end date, what to do, and how
   the date is known when it was not read from the thing itself.
2. A watchdog invariant (06:30 IST): pending while anything in the list ends within `warn_days` (7)
   or has ended. The OpenRouter key's date is read live (`GET /key`, `expires_at`), so a new key
   with an end date needs no entry.
3. A line in `autopilot.sh status`: the same list, with each Claude sign-in's end date read from its
   sign-in file (that one date, never a token), naming a calendar entry that no longer matches.

## Done when

Tests show a warning at 7 days, silence at 8, an ended item still named, an unreadable calendar or
key told and never passed; `autopilot.sh status` prints the line on this box.
