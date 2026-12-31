# DATA-1: a copy off the disk, and the disk tracked per store

31 Dec 2026, a manual chat on account a, at the owner's word ("Yes, start both on account a"). Lane: **light** (operations and storage;
no buy, sell, size, grade or ledger arithmetic changes). Accepted without a fresh-session review once the full suite passes. Built on `15bd8378`, suite on `e3853924`, then put on
top of `80c7b4c5` (documents and `.env.example` only in between).

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| DATA-1 | tests restoring the off-site backup; warns before the disk fills | restore never tested | the newest copy restores with every database readable | restored 31 Dec, 7 of 7 databases readable; the disk part is not live yet |

## Part 2: the restore, before anything local was touched

31 Dec 2026, 05:41 IST, on the build box (not on the server that holds the volume), with the product's own `offsite.fetch` and
`restore.verify_archive`, the bucket's settings and **the box's own copy of the key** (equal to production's).

- Bucket: 2 confirmed copies (29 and 30 Dec). Newest: `stockagent-backup-20261230-180000.zip`, 63.0 MB, fetched and decrypted in 2.3 s.
- Drill: ok and clean, 6,666 files, 8 ledgers, 0 errors, 0 warnings, 0 files left out of the archive. 381 MB restored.
- **Databases readable: 7 of 7** (`integrity_check` ok, every table read, row counts as in the manifest): `atlas.db`, `chat_sessions.db`,
  `guest/scores.db`, `scores.db`, `scores.db.bak-20261016T025359Z`, `telemetry.db`, `users.db`; 88,255 rows.
- The restored data was deleted from the box; only counts were printed. Production was not written to.

## What changed

- **Bucket:** `offsite.rota`: the last 7 nights, one a week for 4 weeks, one a month for 12 months, in place of the newest 30.
  `BACKUP_OFFSITE_KEEP` now means the nights (default 7; 0 or less still keeps all).
- **Volume:** 3 local copies in place of 7, **only on a night whose off-site copy is confirmed**; else 7. Rotation now runs after the push.
  The two protected archives (SA-036 step C) stay protected.
- **Sizes:** `services/data/stores/store_sizes.py` writes bytes, files and rows a store to `telemetry.db` `store_sizes` after the 23:30 job,
  also when the backup failed. No new job.
- **06:30 check** (`volume_free_space`): the month's growth, the fastest stores, the date the 500 MB line is reached; a warning 60 days ahead
  (weekly); a store that doubled in a night by 5 MB or more is named. Under 7 days of history it names no date.
- **Brake (B-92):** the console archive stops under 300 MB free with one marker line in each server process, and goes on at 350 MB with a
  second line that counts what was not kept. It deletes nothing. 0 switches it off.

## Decisions

- A shrinking store counts as no growth, so a one-off clean-up cannot hide what still grows: the date is early rather than late.
- The volume that cannot be read does not stop the archive: unknown is not full.
- A backup name without a real date is never dropped.

## Tests

- New: `tests/unit/ops/test_store_sizes_data1.py`: a walk through 430 nights (never over 23 copies, no gap over 35 days, 23 at the end, a year back); 14 MB a day
  gives the right date; a store that doubles is named; 3 or 7 local copies; the brake's stop and restart.
- Changed rules, so changed tests: two retention tests in `test_backup_offsite.py`, the shipped settings in `test_console_archive_log1.py`.
- Operations, backup, scheduler and map tests: 1,861 passed, 1 skipped, through the guard (peak 1,795 MB).
- Full suite on `e3853924`: 12,982 passed, 5 skipped, 1 xfailed, and 59 browser tests. `autopilot.sh proof`: fails without the change, passes with it.

## Left for production

- At the merge: `BACKUP_OFFSITE_KEEP` in production set to 7, without a deploy of its own.
- The first night after the deploy: 3 local archives, both kinds of row in `store_sizes`, the off-site copy confirmed. After 7 nights: a date.
- B-198 closes with the first month's figure; B-92 closes with the deploy.
