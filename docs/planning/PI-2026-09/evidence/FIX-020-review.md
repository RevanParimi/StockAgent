# FIX-020 — fresh review: **accepted**

- **Context:** fresh session, autopilot `1211-0739-p10`, Opus 5.5, 11 Dec 2026. It built none of the story
  (evidence, build and checks: `1211-0611-p7b`, `1211-0650-p8`, `1211-0701-p9`).
- **Reviewed:** baseline `fa80d105`, revision `f0b2c115` (`story/FIX-020`), 12 files, one product file plus a docstring. The diff
  digest (`798da8e9…06bfe76f`) and the [manifest](FIX-020-manifest.json) (`ad4c94d4…0734b10`) match.
- **Accepted as merged:** `c8af88f8` on `main`. The review changed no product code and no test; the records commit after the
  merge changes two status lines in the documents. The Atlas page was rebuilt and does not change.

## What was checked

1. **The two maps, parsed from both revisions.** 202 codes each. Eight are replaced inside their own sector, AAVAS moves from
   `chemicals` to `banking_bfsi`, and no other code changes its sector or its place in it.
2. **NSE's equity list, fetched again by this review** (2,648 rows). The names, ISINs and listing dates of all eight new codes and
   AAVAS are the receipt's. None of the seven old codes is listed. Every other code NSE does not list (11) has a record in
   `config/instruments.yaml`, and no two codes lead to one security.
3. **Followed to the decision** on the branch's code: a dive's key, its graph, the sector a buy is held under, and so the cap.
   AAVAS: banking graph, banking cap. NIITLTD: IT graph, IT cap. The other seven: generic graph, their own sector's cap. A managed
   record still wins over the map. The daily review and the forecast read the managed list only, so no stock joins them.
4. **Peers, calculated again without the chooser's code** from production's 310 saved profiles: 63 of 202 codes have no peers, from
   70 (59 too few, 4 without an identity). 31 stocks get other peers, the receipt's number: three cement makers from none to
   three, and 28 with one company changed, always in their own Yahoo industry.
5. **Ten deliberate faults, one at a time** (wrong sector, misspelt code, an old code kept beside the new one, Alembic in APL's place,
   AAVAS first among the banks, a code dropped, …): the tests catch **10 of 10**. On the old map all 21 new tests fail.
6. **Production, read-only, 11 Dec 07:45 IST** (the owner's standing word, CLAUDE.md section 9): the managed list, the shelf and the 23
   stored weekly screens, for the 17 codes.

## The card's questions

- *Is each new code the company the old one meant?* Yes, by NSE's name and ISIN. APL's reading (by sector) and the owner's delegated
  decision are in the receipt.
- *MAZDA to MAZDOCK?* Right on the evidence, still an inference, since no company name was ever configured. NSE's own index
  lists put Mazagon Dock in one industry with COCHINSHIP and GRSE, the codes beside it. Mazda Limited would be wrong under
  `defence` whatever was meant.
- *Which tickers does the daily run now analyse?* None. The card expected two; the receipt says why not.
- *Does anything key on an old code?* Nothing that decides. The old codes' empty profiles stay in `peer_profiles.json`, unread.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low, latent | `registry.py`, NIITLTD under `it_sector` | Yahoo files NIIT Limited under education. A dive of it now runs the IT graph; before, it ran the generic graph and the analysis named the sector | Kept: the owner decided the sector on 30 Oct. It was a candidate in none of the 23 stored screens and is outside NSE's 750-company index. [B-262](../BACKLOG.md), with this reading |
| 2 | info | the receipt, "What production holds" | "No code is a shelf idea's symbol" is true, but the shelf does name DEEPAKNTR once: the idea DEEPA, dropped on 14 Nov, whose analysis was of Deepak Nitrite | Nothing to do: that is the fault FIX-033 fixed |

## Commands and results

Python 3.13.5, this box. Network: NSE's equity and index lists, Yahoo's profiles of the new codes, the production read above.
Scripts: `analysis_data/fix020_review/` (ignored).

- Story file and eight related files on `f0b2c115` in a detached worktree: 308 passed.
- Guards on `f0b2c115`: watches (55 open), handoff size, broad except, architecture map, KT documents: pass.
- **Full suite on `main` with the merge and these records, through the memory guard:** PASS. Main step 9,979 passed, 5 skipped,
  1 xfailed (559 s, peak anon 1,399 MB); browser step 62 passed (1,231 s, peak 1,883 MB). After it only this file's result
  lines changed, and the tests that read the records ran again.
- `autopilot.sh proof` (`origin/main..HEAD`): `proven FIX-020: fails without the fix (1 failed), passes with it (21 passed)`, 0 of
  1 not proven. Before the records commit it said "not proven": a false alarm of the script's grouping ([B-263](../BACKLOG.md)).

**Not exercised:** a live dive of a corrected code. `FIX-020-W1` reads the new codes' profiles after the deploy.

## Verdict

| Acceptance | Result |
|---|---|
| Table of old and new codes with NSE's row, Yahoo's bars and NSE's action rows | met; NSE's rows read again here |
| Hermetic test of the corrected map | met; fails on the old map |
| KT sections 4 and 6, guide case | met (02-T is new; 02-M names none of the codes) |
| Story file, changed files, full suite | met |

**Accepted.** Production: `FIX-020-W1`, after the first run that follows the deploy; deadline Mon 21 Dec.

**When it is live:** add to `config/decision_changes.yaml` the line FIX-020, with the deploy's IST date, "Some stocks are compared
with closer companies". I agree with the builder: 31 stocks' valuations change, and a valuation reaches a verdict.
