# LOG-2 — Nothing deletes logs or data

Priority: **P1** · Scope: **owner request** of 2026-11-29 ("lets make sure we are not deleting any
logs or data") · Estimate: **3 points** · Lane: **light** for the inventory and the guard; a
change to anything a buy, sell, size or grade reads goes **decision path** on `story/LOG-2` with
a fresh review

Status lives in [STATE.json](../STATE.json), not this card. Dependencies: none (after LOG-1 in
the queue).

## What it does

1. **Inventory, read-only:** every place that deletes, prunes, truncates, rotates or overwrites
   data or logs: code (`unlink`, `remove`, `rmtree`, `DELETE FROM`, `truncate`, write mode `"w"`
   over a record file, retention and TTL sweeps), scheduled jobs (e.g. the Monday 03:30 ledger
   cleanup), boot (expired chat and login sessions), the backup's rotation, scripts, the
   Dockerfile and Railway settings. For each: what goes, why, how often, how much. Write it as
   `docs/modules/DELETIONS.md`.
2. **Classify each:**
   - a log or a record ─► change it to **archive instead of delete** (moved, compressed, kept);
   - truly disposable (a cache, a temp file, an expired login token) ─► keep deleting only with
     a written reason; the list goes to the owner in the summary ("Needs you"), and the phase
     carries on;
   - an overwrite of a record in place ─► keep the old version.
3. **Measure space first** (read-only): how much the kept data adds a month, against the
   volume's free space, so keeping everything cannot fill the disk.
4. **A guard in CI:** a new delete under `data/` (file or table) fails unless it is on an
   allow-list with its reason.
5. Link the result from docs/modules/README.md; MOD-1 to MOD-12 check their findings against it.

## Acceptance

- DELETIONS.md lists every delete with its source line; an Opus subagent searches for missed ones.
- Every log or record delete is now an archive, with tests; the guard has a failing-case test.
- The owner's list of disposable deletes is in the summary. Full guarded suite passes.
