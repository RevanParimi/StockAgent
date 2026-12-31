# DATA-1 — A copy off the disk, and the disk tracked per store

Priority: **P1** · Scope: **planned** · Estimate: **3 points** (provisional) · Lane: **light; the restore drill is part of it**. Status lives in
[STATE.json](../STATE.json). Origin: the owner, 29 Dec 2026, in a manual chat. Measured facts and sources: [the research](../evidence/DATA-RESEARCH-2026-12-29.md).

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-1 (done 31 Dec 2026) | tests restoring the off-site backup; warns before the disk fills | restore never tested | the newest copy restores with every database readable | restored 31 Dec, 7 of 7 readable: helped; the disk part is measured from its deploy |

**Goal.** Losing the volume loses at most one day; and any morning says what grows, how fast, and when the disk is full.
**Cost.** One phase, then cents a month for the bucket. The volume's growth falls by about a third to a half (estimate).
**Worth it.** Yes. All seven backups are on the disk they protect; 43% of the used space is those copies.

## What to build

1. **Done 29 Dec 2026** (the owner's yes that evening): a private Railway bucket, `stockagent-backups`, in the US East region (the volume is
   in the West). The real code was tried against it with made-up files: encrypt, upload, list, delete the oldest, download, decrypt; a 60 MB
   file came back identical. The `BACKUP_*` variables are set without a deploy, so they work from the next one. The key is also in
   `~/.stockagent_backup_key` on the box; the owner keeps a third copy in a password manager. Never print it.
   `BACKUP_S3_REGION` must be `auto`: the bucket's own reference gives `iad`, which was not tried.
   **The first real copy is there** (listed 29 Dec 2026, 23:32 IST): the 23:30 job's encrypted file, 61.8 MB, with its manifest. Part 2's drill can start.
2. A recorded `fetch` drill from the bucket on a real copy. Only after it passes: 3 local copies in place of 7 (`BACKUP_KEEP`).
   **Which copies stay in the bucket:** the last 7 nights, one a week for 4 weeks, one a month for 12 months: 23 in all, never 365. Each copy
   is whole, so one is enough to restore. Today `prune_remote` keeps the newest 30. The rota needs a small change there, with a test that
   walks through 400 nights. Size after a year at today's growth: about 7 GB, against 13 for 30 nights and 88 for every night (estimates).
3. A nightly row per store: size, files, rows. The 06:30 check adds the month's growth and the day the disk reaches 500 MB free, and warns
   60 days ahead. This closes B-198's question and gives B-92 its brake: the console archive stops, with one marker line, under 300 MB free.

## Done when

- The drill restores the newest copy from the bucket with every database readable. Until then nothing local is removed.
- A test volume that fills at a known pace gives the right date; a store that doubles in a day is named.
- Part 2's drill waits for the first real copy in the bucket. Part 3 does not, and may go first.
