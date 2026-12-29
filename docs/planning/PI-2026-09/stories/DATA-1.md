# DATA-1 — A copy off the disk, and the disk tracked per store

Priority: **P1** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light; the restore drill is part of it**. Status lives in
[STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Measured facts and sources: [the research](../evidence/DATA-RESEARCH-2026-12-29.md).

**Goal.** Losing the volume loses at most one day; and any morning says what grows, how fast, and when the disk is full.
**Cost.** One phase, then cents a month for the bucket. The volume's growth falls by about a third to a half (estimate).
**Worth it.** Yes. All seven backups are on the disk they protect; 43% of the used space is those copies.

## What to build

1. **Needs the owner's yes:** a private Railway bucket for the encrypted nightly copy. The code is there (`services/data/offsite.py`); its
   key goes in Railway's variables and is also kept outside Railway, or the copy cannot be opened when it is needed.
2. A recorded `fetch` drill from the bucket. Only after it passes: 3 local copies in place of 7 (`BACKUP_KEEP`); the bucket keeps 30.
3. A nightly row per store: size, files, rows. The 06:30 check adds the month's growth and the day the disk reaches 500 MB free, and warns
   60 days ahead. This closes B-198's question and gives B-92 its brake: the console archive stops, with one marker line, under 300 MB free.

## Done when

- The drill restores the newest copy from the bucket with every database readable. Until then nothing local is removed.
- A test volume that fills at a known pace gives the right date; a store that doubles in a day is named.
- Parts 2 (the 3 copies) waits for part 1. Part 3 does not, and may go first.
