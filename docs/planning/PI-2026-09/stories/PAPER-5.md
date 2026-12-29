# PAPER-5 — Another provider's model scores the blind 20%

Priority: **P1** · Scope: **planned** · Estimate: **2 points** (provisional) · Lane: **light** (research scripts under `paper/`; no
product code, no production). Status lives in [STATE.json](../STATE.json). Origin: the owner's inbox, 28 Dec 2026. PAPER-3's main
reviews need it.

## Done when

- The model is chosen: from another provider than the reviewers and the judge, the newest that passes a short check.
- Its ID and prompt fill the `[FILL]` of section 2b in `paper/prereg/AMENDMENT-3-draft.md`.
- `paper/experiment/score.py` runs it on the seeded 20%, from the same material the judge sees and never the arm, model or account,
  with tests. Its scores change no primary score; agreement is reported overall and by arm, every disagreement listed.
- The owner files the amendment (their step), before any main review.

**29 Dec 2026:** accepted ([receipt](../evidence/PAPER-5.md)). The filing goes with the key's hash in [PAPER-3](PAPER-3.md).
