# PAPER-3 — The main run: 60 planted and 20 clean items, 320 reviews

Priority: **P1** · Scope: **planned** · Estimate: **5 points** (provisional) · Lane: **light** (research; scratch copies, no production)
Depends on PAPER-2. Status lives in [STATE.json](../STATE.json). Origin: owner's chat, 21 Dec 2026 (the paper first). Checkpoint C7.

**Amendment 2 is on OSF** (submitted and approved 23 Dec 2026 12:03 IST, update `6b2b6ab5d3094a74328184ef`; a manual session checked by script that
the filed text is `paper/prereg/AMENDMENT-2-PASTE.txt`, once, after the unchanged earlier text). Planting can start. **The main reviews wait for
amendment 3**, the key's hash. Until 24 Dec 06:30 IST planting only fills hours in which no heavy story needs the suite lock, one item at a time
in the background (`plant.py run --max 1`); the owner's estimate is about 92 hours of box time in all.

**From the pilot** (PAPER-2, 23 Dec 2026): [receipt](../evidence/PAPER-2.md) phase 9 lists five things to settle first; the
measured estimate (tokens, box hours) is amendment 2 section 6 (`paper/prereg/AMENDMENT-2-draft.md`).

## Done when

1. Planting until 10 survivors per class (attempts and the share the tests caught, per class, recorded); the key written and hashed
   before any review.
2. All 320 reviews run by PAPER-1's driver in the background (later phases watch it and restart it after a limit), or stopped at the
   registered end with the arms balanced by item and reported as incomplete.
3. Scores by the rule script and the blind judge; then the second scorer's blind 20% (`score.py second`, then `agreement`;
   PAPER-5, amendment 3 section 2b; it replaces the owner's spot-check). No hypothesis is read before the scoring is complete.
4. Spend against the estimate in the receipt; a run stops at 3x its estimate.

**28 Dec 2026:** the main reviews also wait for [PAPER-5](PAPER-5.md) (another provider scores the blind 20%, amendment 3 section 2b).
