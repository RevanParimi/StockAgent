# HARNESS-33 resume (handover, 24 Dec, 1224-1545-p10)

**Done:** built, Opus-checked, findings fixed. Harness half committed and pushed (`f93f8ae`), live. StockAgent half on
`story/HARNESS-33` (`4f068d40`, `39ef3d22`). Nothing uncommitted. The Opus check is not owed again.

**Next, in order:**
1. `autopilot.sh suite status`; pause PAPER-3's planting (`touch paper/experiment/planting.pause`), wait for the lock.
2. On `story/HARNESS-33`: `autopilot.sh proof main..story/HARNESS-33`; back to main.
3. `autopilot.sh suite start 39ef3d22`, remove the pause file, set `waits_for_run`, hand over.
4. On a pass (`suite result 39ef3d22`): merge to main (merge main into the branch first if main's code moved), row
   `done`, delete this file, run `archive_done_tasks.py`.

Receipt: `HARNESS-33.md`. No fresh review (light lane).
