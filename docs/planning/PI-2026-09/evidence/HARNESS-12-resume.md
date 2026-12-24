# HARNESS-12 resume (25 Dec, autopilot 1225-0308-p6, handed over at the budget)

**Uncommitted in `/home/coder/project/autopilot` (main):** `.gitignore`, `README.md`, `autopilot.sh`, `decide.py`,
`shadow.py` (new), `tests/test_decide.py`, `test_harness12.py` (new), `test_harness34.py`. Leave `analysis/`, `tools/`.

**Done:** the first check's findings fixed. A second Opus check found no change to what the runner does; its findings
1 (`fact idle`), 2 (replay when a box event ends the run) and 4 (`TZ` in README) fixed after it. Every fix, taken out
of a scratch copy, fails a test. decide 33, harness12 22, harness34 19 pass. Whole suite: not run to the end.

**Next:**
1. Packet (`bench_packet.py HEAD <card> OUT --keep-html`; `git add -N` the two new files, then `git reset -q --` them).
2. Suite (`python3 -B -m unittest discover -s /home/coder/project/autopilot/tests`, ~30 min, background) beside a new
   Opus check (**owed**: fixes came after the last one).
3. Commit and push agent-harness (proof skips root files: the mutations are the evidence).
4. Receipt `evidence/HARNESS-12.md`, then `waits_for_run` done_file `/home/coder/project/autopilot/shadow/done`,
   `look_at` 5 nights after the runner's next start (the running one holds the old script).

**Limits for the receipt:** a hold lifted mid-turn is unrecorded and can repeat as differences; push lines name only
the guard bash stopped at; a wrong `age_min` value is not seen; `stop now` leaves traces to the next runner; a takeover
can race the last replay (line in `replay.err`); `done` comes with the fifth night's first phase; a daytime phase
counts as that date's night; no test of "no new process per turn" inside `run_phase` itself.
