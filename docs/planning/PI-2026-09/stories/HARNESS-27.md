# HARNESS-27 — A phase writes its records with one short note, filed by a script

Priority: **P2** · Scope: **planned**, after the paper, before EFF-50 · Lane: **light** (harness tooling).
Status lives in [STATE.json](../STATE.json). Origin: the owner's inbox, 22 Dec 2026, fix 1 of 3.

## The idea

A phase writes one short note; a script files it in STATE, HANDOFF, the receipt and SESSION_LOG. Evidence so far:
record-only writing is 11.4% of phase cost, median 7 steps a phase, over 370 phases (`autopilot/analysis/lookup-test-2026-12-22/RESULTS.md`).

## Gates, in this order

1. **Before any design**, on paper: from at least 30 past phases drawn across light, decision-path, small and large,
   show which record edits one note could have made and which need judgement. Stop if few.
2. Build with tests; compare its records with real ones. Today's document checks stay unchanged.
3. Any paid run: the estimate goes to the owner first.

The owner, 22 Dec 2026: "Just make sure, we are not assuming things. It needs to be validated and need evidence before
we design anything ... accuracy matters more than tokens ... Some tasks can be bigger, more token burning or lighter, so be careful".
