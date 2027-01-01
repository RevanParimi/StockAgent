# DATA-3 resume (1 Jan 2027, autopilot 0101-1210-p12; step 1 half built)

**State:** drafted, compiled, **never run, no tests**. Nothing is committed but the records. `story/DATA-3` exists and equals main:
check it out (bring it up to main first), the two files come along.

**Uncommitted, new, in the checkout (leave them):**
- `services/data/stores/store_classes.py`: each store's class and why it stays; `class_of`, `unclassed`.
- `services/data/stores/history.py`: `MOVED`, `roll`, `_archive_month`, `_leave`, `run` (the night), `history` (the reader), `files_of`.

**Read:** the build sheet, [DATA-3-implementation.md](DATA-3-implementation.md): "Design" (8 decisions, settled) and "Left to do in step 1".
SEBI's five years are confirmed there; do not search again.

**Next step, exactly:** "Left to do" 1 and 2 (the draft does not run without them: `metrics_store.ist_day`, `settings.HISTORY_ENABLED`,
`settings.HISTORY_VOLUME_DAYS`), then the tests of 6, then 3 to 5.

**Patterns to copy:** DATA-2's wiring (`git show 71aaa784 --stat`: check, milestones, settings, map, Atlas); a folder as the bucket:
`BACKUP_OFFSITE_TARGET=dir` with `BACKUP_OFFSITE_DIR` and `BACKUP_ENCRYPTION_KEY` (`tests/unit/ops/test_store_sizes_data1.py`).

**Box:** the paper's run goes on. Before tests, a suite or a browser, make `/home/coder/project/paper/experiment/reviews.pause`; remove it after.

**Failing tests:** none written.
