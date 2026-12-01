# SHADOW-1 — Two alternative shelves graded beside the live one: size mix and the dive as a veto

Priority: **P1** · Scope: **owner decision** of 2026-12-01 ("act on ATTR-1") · Estimate: **3 points** · Lane: **decision path** (it defines alternative selections and their grading; nothing live changes; Opus, fresh-session review)

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: YARD-1. Evidence: [ATTR-1](../evidence/ATTR-1.md) and [its review](../evidence/ATTR-1-review.md) (F1: funds excluded; F3: one stock carries the dive's mean).

## Why

ATTR-1 found the screen earns money (+2.2 to +3.0 points over its universe), the deep dive shows no
measured edge (thin: one stock carries its mean) and the universe is a default small-cap bet. It
recommends testing changes in shadow, with rules fixed before the data, not changing the live path
(R6, R7).

## What it does

Each Saturday, beside the live shelf, record two shadow shelves (nothing is bought from them):

1. **Dive as a veto (R7):** the cut's top N by screen rank, N = the live shelf's additions that
   week, unless the dive rates it below the floor or abstains.
2. **Size-balanced (R6):** the live process with micro companies capped at a fixed share of the cut
   (value fixed in the receipt before any data), or ranking within size buckets; the receipt picks
   one and says why.

Graded forward with PR-017's lanes and YARD-1's yardsticks. **The rule, fixed now:** a shadow
shelf may replace the live choice only after at least 8 matured screens at 30 sessions, with mean
and median lead above +1 point and ahead in at least 60% of screens, against both the live shelf
and the NIFTY 50. Switching needs the owner's word.

## Acceptance

Tests on made-up markets; the shadow rows written weekly; a monthly read in the scorecard; the
first read is dated in STATE's production checks.
