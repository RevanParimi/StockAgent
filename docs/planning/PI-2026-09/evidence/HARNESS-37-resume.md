# HARNESS-37 resume

- **Done 1 Jan:** part 1, passed ([receipt](HARNESS-37.md)).
- **Next, from 18 Jan 09:00 IST:** remove `waits_for_run` from the STATE row, then part 2: read the "after" number of the five tasks in the
  [card](../stories/HARNESS-37.md)'s table (pass rules fixed 29 Dec; do not change them). Write each as an engine card
  (`devops-product/docs/data-37/engine.py`), slip in one planted mistake that the checks must stop, and count each by hand on the raw rows.
  Use the reads the watches make (`DATA-4-W1`, `SA-028-W1`, `FIX-101-W1`, `FIX-099-W1`, `CI-1-W1`). Under 5 opens of `/portfolio`: "too few to say".
- Then the story is `done`. Nothing runs in the background and nothing is uncommitted.
