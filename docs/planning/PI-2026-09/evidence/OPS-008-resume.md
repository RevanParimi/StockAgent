# OPS-008 resume (phase 2: 30 Dec, 1230-0149-p11)

**Done:** every waiting check run and recorded ([receipt](OPS-008.md)). Nothing to re-run. The data copy
`analysis_data/ops008/app/data` is still there (the safety rail refused its delete).
**Next, only this:** PR-021's suite on `35491096` holds these records (since 30 Dec 04:00, look at 05:45). Once `autopilot.sh suite result
35491096` exits 0, remove `waits_for_run`, set OPS-008 `done` ("accepted without a fresh-session review"), run
`scripts/docs/archive_done_tasks.py`, delete this file, move the HANDOFF bullet to the archive. Not a phase of its own: do it
with the next story's records.
