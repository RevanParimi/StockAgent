# HARNESS-12 resume (25 Dec 02:55 IST, autopilot 1225-0238-p4, handed over at the budget)

**Uncommitted in `/home/coder/project/autopilot` (main):** `decide.py`, `shadow.py` (new), `tests/test_decide.py`,
`tests/test_harness12.py` (new). `autopilot.sh` untouched. **Opus check owed.**

**Done:** `decide.py` caught up with HARNESS-31/34 (box busy, push check, one push a window); 33 tests passed before the
replay checks were added. Now both test files fail until `autopilot.sh` records.

**Next:** edit `autopilot.sh` (not during a push). `shadow.py` defines the line format.
1. `shadow()`: `printf '%s\n' "$*" 2>/dev/null >>"$SHADOW_FILE"; return 0`. Default `shadow/runner.trace`; mkdir apart.
   `shadow_marks ID`: `auth=1 limit=1 retry=1 exited=1` as present, `stopped=<mtime>`. `shadow_report()`: if `shadow.py`
   is there, detached `timeout 120 python3 -I`, TZ, output to null; called once in `_run` after a phase.
2. `run_phase`: local `SHADOW_FILE=shadow/$id.trace`; `phase n= grace=`; `turn now=` after `sleep 20`; `fact prompt=1`,
   `pane=`, `worked=1` (`! { worked_lately "$id" && shadow ...; }`), `freed=1`, `waits=1`, `busy=1`;
   `look box=$((1-held)) status=$s $(shadow_marks "$id")`; `turned` where `held_now` sets held=1; `after box=0 status=`,
   `late status=`, `closed box=0`; `act did=` as the tests' trace words (`ret_N`, `interrupt:usage_limit|API_error|exited`).
3. `runner.trace`: `between stop= n= max= kind= p0left= did=`; `after rc= box= strong= fails= kind= did=action/fails`;
   `waiter ahead= box= story= window= round= check= did=` and `waiter result= did=`; `push` + only what did not pass
   (keys in `shadow.push`) `did=hold:x_y|later:x_y|push`; no line when nothing waits.
4. `.gitignore` `shadow/`, README bullet, tests (test_decide, harness12, 30, 31, 34, push_beside, push_copy), Opus check,
   commit (show fail-then-pass by hand: proof skips root files), receipt.
5. Then `waits_for_run` done_file `/home/coder/project/autopilot/shadow/done` (5 nights; from the runner's next start).
