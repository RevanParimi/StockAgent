# SERP-1 — Use the lapsing Serper credits on read-only research datasets

Priority: **P1** · Scope: **planned** (owner's word, 9 Dec 2026) · Estimate: **2 points** · Lane:
**light, research** (read-only on production; no model calls; nothing the app runs or ships).
Profit-path step: none directly; it collects labels and evidence for later cards.

Status lives in [STATE.json](../STATE.json), not this card. Origin: the owner, 9 Dec 2026 (CLAUDE.md
section 9): "go ahead on SERP-1", first in the queue, before 12 Dec 23:59 IST.

## The question

Serper's 50,000-credit pack (13 Jun 2026, "valid 6 months") lapses about 12 Dec 2026 (B-88). The
credits are paid for. Can they buy two datasets nobody has: week-by-week news for every stock the
agent held, sold or shelved (labels for the events role and the attribution study), and GMP and
subscription snippets for past IPOs (evidence for B-168's missing issues, before the 31 Dec gate)?

## What to do (owner's rules)

1. (a) For every stock held, sold or shelved since 1 Sep 2026, news searches per calendar week from
   1 Jun 2026; (b) for every past IPO in the signal ledger, GMP and subscription searches in a
   window around its issue dates.
2. At most **5,000 searches**; **no model calls**; stop when the balance reaches **6,000** (production's
   own searches keep priority).
3. Raw answers go to `analysis_data/serp1/` (ignored by git); the repository holds the script, its
   tests and a sanitized receipt (counts and coverage only, no article text).
4. SERP-2 (live news coverage, the IPO GMP key, more searches per BUY) waits for the owner's word.

## Pass rule

The run finishes inside its budget; the receipt gives the counts and the coverage of each dataset
(share of stock-weeks with at least one dated result; share of issues with a GMP or subscription
snippet) and says what each is good for. No code the app runs changes.
