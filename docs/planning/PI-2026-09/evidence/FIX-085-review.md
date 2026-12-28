# FIX-085: fresh-session review

**Verdict: accepted at `bb134a73` (`story/FIX-085`), and the one condition was met: the full suite passed (bcfb59ce, 12,732 and 62 passed); merged as `50a79a05`**. No suite was started: by day the box is the paper's. One fresh session, not a builder:
autopilot `1227-0809-p4` (Opus 5.6 at xhigh, 27 Dec 2026) read the whole diff, its callers and every other place that files a sector, wrote its own cases and faults, and ran the checks. Lane: decision path (position size).

## Input

`git diff 72adcee1..40676850` (sha256 `50cd60066455314b`, first 16), 12 files. `story/FIX-084` (`d47f3c5b`, with FIX-083 and `main`) was then taken in as `c594fd8c`. Only the map's generated files conflicted, and the story's
product lines are the same before and after (sha256 `0f7ac06b33ac6dfb`). Added by the review: four test cases (`c9fb80b4`) and the map made again. No product code changed.

## Contract, and what was traced

- **One rule for a sector a person gives:** in lowercase, or the registry's for a blank (`SectorRegistry.key_for`); Add holding, the watchlist and the import all use it, and each refuses a text that cannot be a key.
- **One example from the file to the ledger**, by the real pipeline: ₹7,50,000 cash and 1,000 SUNPHARMA imported at ₹250 as "Pharma", then as a blank; the day's idle cash looks at one pharma idea at ₹100. It buys 500 shares, what the
  30% sector cap leaves. The control, the same row filed under `chemicals`, buys 666: a purchase's whole share of the 80% target, as the row "Pharma" would have before.
- **The review of an imported stock:** the managed entry gets the key the holding has, so its forecasts are written and read in one folder. A blank row's stock was refused there ("invalid_sector") and never reviewed; now it is, daily.
- **Files as people make them:** Windows line ends, quotes, a no-break space, columns in another order, a row whose last cell (the sector) is missing, an extra cell: all filed right. "Real Estate, Delhi" is that row's error and the rest goes in.
- **Nothing half saved:** a refused row costs no price request, adds no money put in, no managed entry and no folder; the rows after it are imported.
- **Other writers of a sector:** the seeding script and the managed list's add already give a key; the home page's watchlist stores none, and a buy from it asks the managed list, then the ticker map (`candidates.holding_sector`); the
  autopilot's buys and a successor's holding keep the key they were given. None files a typed text.

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low | A well-formed word that is not one of our 22 keys is taken by both doors and held as typed. Measured: "Banking" is held as `banking`, "IT" as `it`, "Auto" as `auto`, "Pharmaceuticals" as `pharmaceuticals`, "nan" as `nan`; the sector cap does not count such a holding with its real sector. The builder's decision, as Add holding always did; the watchdog's `sector_keys` line names it each week, and no such row exists | Added to [BACKLOG](../BACKLOG.md) B-372: one change in the same place closes both |
| Low | A stock already held keeps the sector it was first filed under: `generic`, then a second row "Pharma", stays `generic`. Older than this story, and the same by Add holding | The same entry |
| Test | Three of six extra planted faults were missed by the story's own file: a sector not sent at all, a file's row without that cell, and the watchlist's door. None is in the code | Cases added; all six are caught now |
| Test | No case ran a review after an import | Added, with a control row |

**The builder's two notes** hold: no other path stores a typed sector, and the registry, now imported when `store.py` loads, brings in only the standard library then. **Holdings already stored** need nothing (the builder's production read of 25 Dec:
44 holdings and 27 watchlist entries, all in lowercase, none blank; no imported row in either ledger). Not read again.

## Commands and results, 27 Dec 2026, planting paused

- `rev/go085.sh` on `c9fb80b4`, map and pages committed as `bb134a73`: the reviewer's own cases (9) and the story's file (16) pass; the reviewer's 6 planted faults and the story's 13 all caught; 170 test files, 6,529 tests (1 expected failure); 148 page
  tests; the eight guards; proof ("FIX-085: fails without the fix, passes with it", 0 not proven).
- The first run, on `e0a979d0`, had five of the reviewer's own cases red: four asked for a live price, and the control expected 1,000 shares where a purchase's share is 666. The cases were wrong and are corrected.
- **Not run:** the full suite. Nothing was read in production.

## Acceptance

The card's one point is met: "Pharma" gives `pharma`, and a blank the registry's key (SBIN: `banking_bfsi`). It also asks what stored holdings need: nothing. A test was seen failing first, and `proof` shows it again.

## Production verification

Not applicable once merged: no row was ever imported or added by hand, so there is nothing to read. BACKLOG B-372 is triggered by the first such row (`rev/acc085.py` writes the records).
