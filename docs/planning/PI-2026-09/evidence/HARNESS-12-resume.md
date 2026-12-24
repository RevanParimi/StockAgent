# HARNESS-12 resume (25 Dec, autopilot 1225-0250-p5, handed over at the budget)

**Uncommitted in `/home/coder/project/autopilot` (main):** `autopilot.sh` (records now), `decide.py`, `shadow.py`,
`.gitignore`, `README.md`, `tests/test_decide.py`, `test_harness12.py`, `test_harness34.py`. Leave `analysis/`, `tools/`.
Passed: decide 33, harness12 13, harness34 19. Whole suite **not run** (stopped for the fixes). Opus check: run-time
behaviour unchanged; findings below. **Owed again** after the fixes.

**Next (Opus findings 2-5, 6):**
1. `shadow.py`: a `.log` header (`judged lines=N turns= differ= cut= nights=`); reuse it while the trace has not grown.
2. A runner pins its own replay: `shadow_start` in `_run` (file `runner-<time>.trace`, copy of `shadow.py` and
   `decide.py` to `shadow/code/`, run from there, stderr to `shadow/replay.err`); `shadow_report` again after
   `push_wait`, started with `setsid`; the loop test counts its calls.
3. No `act did=ret_` line: drop the last turn in `one_file` ("cut off").
4. `shadow_now` (`printf '%(%s)T'`, test stub uses `$NOW`): `turn now=`, and `fact idleat=` just before `age_min`;
   `stopped` recorded from `stop_t`, not by a `stat` in `shadow_marks`, which sets a variable (no new processes).
5. Count and print runner lines not judged. Second `--waits` look: its own key `alertwaits`.
6. Tests for 1-5 and one real chain (`run_phase` trace → `write_report`).

Then suite in background with checker beside it, commit (fail-then-pass by hand: proof skips root files), receipt
`evidence/HARNESS-12.md` (push lines are not live evidence; a hold lifted mid-turn is unrecorded), then
`waits_for_run` done_file `/home/coder/project/autopilot/shadow/done` (5 nights, from the runner's next start).
