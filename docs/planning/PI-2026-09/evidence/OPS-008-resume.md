# OPS-008 resume (phase 2: 30 Dec, 1230-0149-p11)

**Done:** every waiting check run and recorded ([receipt](OPS-008.md)). Nothing to re-run. The data copy
`analysis_data/ops008/app/data` is still there (the safety rail refused its delete).
**Next, only this:** once a full suite has passed on a commit that holds these records (the runner's push of `main` runs one:
`autopilot.sh pushing` and origin/main say), set OPS-008 `done` ("accepted without a fresh-session review"), run
`scripts/docs/archive_done_tasks.py`, delete this file, move the HANDOFF bullet to the archive. Not a phase of its own: do it
with the next story's records.
