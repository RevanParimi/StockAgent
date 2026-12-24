# HARNESS-28 — gate 1: how much could one `look NAME` command have saved?

Autopilot `1224-1949-p18`, 24 Dec 2026, Sonnet 5.6; light lane: accepted without a fresh-session review, after an Opus
check (xhigh). No app code, no product change, no paid run. Base `830950f4`; this commit holds records only.

## Result: stop, `look` is not built

The card asks for the same gate as HARNESS-27: evidence on paper before design. The rule was written before the data
was read (`autopilot/analysis/lookup-gate-2026-12-24/RULES.md`, untracked like the other analyses): 36 story phases and
18 Opus checks since 8 Dec, seed 28; go on only if the removable cost is at least 5% (3% in each of four groups) and at
least half the sessions have 2 or more removable steps.

| Group | Removable cost | Sessions with 2+ removable steps | Bar |
|---|---|---|---|
| 36 phases sampled | 0.1% (groups 0.0–0.3%) | 0 of 36 | 5% and 18 |
| 18 checks sampled | 1.5% | 4 of 18 | 5% and 9 |
| all 209 phases / 118 checks | 0.2% / 1.3% | 3 / 21 | |

**Why so far under the 22 Dec ceiling of 18%:** phases already search and read in one step (of 562 searches for a known
name that could be sorted, 354 also read files), so there is no step left to remove. Checks do search in separate steps,
but mostly for a new name each time.

## The Opus check: what it changes

It reproduced all three outputs and labelled sessions by hand (one reader, after seeing the result). **Stop holds; the
script is low.** By hand: phases about 1% in whole steps, at most about 4% with shorter search results, at most 5 of 36
with 2+ steps; checks **2.5–5%**, with 2+ steps in about a third. The saving sits in a few long reviews (two of them
11–15%). No reading passes both the 5% test and the half test.

1. **Medium: the rule is narrower than the card** (functions and classes only; no constants; a step that also reads is
   out). A wider automatic bound: 3.4% of phases, 3.0% of checks. Not rerun by the builder.
2. **Medium: batching explains the phases, not the checks.** Corrected above.
3. **Medium: the script assumes 4 characters a token; 2.4 was measured.** With that and finding 5 repaired: 0.4% and 1.5%.
4. **Medium: the drawn sessions were not saved** and the log grows. `drawn.txt` holds a redraw (`redraw.txt`): phases
   0.1%, checks 2.6%, 4 of 18. The decision is the same.
5. Low: `git grep`, loops, `$(...)` and a leading `#` comment were read as "other".
6. Low: `wide.txt`'s figures (5–7%, added after the result) also cut file text that `look` cannot cut: **not ceilings**.
7. Low: a definition read's later cache cost is left out; the hand check's errors are now in `HANDCHECK.md`.

Not measured: searches in `.js`, `.jsx` and `.mjs` files (`look` reads Python only). The checker's scripts are kept in
`autopilot/analysis/lookup-gate-2026-12-24/check/`.

## Decision

**Stop.** Changing the rule now would fit it to the data. To reopen: a new rule first, on fresh sessions, probably for
the checker alone. EFF-50's arm A is therefore unchanged by fixes 1 and 2.
