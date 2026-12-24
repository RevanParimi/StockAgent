# HARNESS-11 receipt: `decide.py`, facts in, one action out

Built 23 Dec 2026 by the chain session on account a. Code: agent-harness branch `chain/harness`. **Not wired in**: `autopilot.sh` is
unchanged by this story and nothing imports `decide.py` but its tests.

## What was built
- `decide.py` (only `typing`): a phase's turn and its permission prompt, the retry wait, how a phase ends, the next phase, the end of a run,
  `start`, the push window, documents that wait, `maybe_push`, the run of the suite, the end-of-run waiter. What the runner remembers
  from turn to turn goes in and comes out as `Memory`. Where bash has to act before it knows the rest (end a stale wait loop, make the
  push copy), that is the action, and it is asked again with the result.
- `tests/test_decide.py`; one README bullet.

## "Done when", line by line
| Line | Proof |
|---|---|
| Each case returns what the bash runner does | `PastCases`: one test per kind (usage limit, API error, login error, box restart, permission prompt, idle turn, waiting on the bench, DONE / BLOCKED / NEEDS_OPUS, held push, closed window). `SameAsBash`: `run_phase`, `maybe_push`, `push_wait`, `in_window`, `docs_wait`, the `start)` and `_run)` arms are cut out of `autopilot.sh` word for word and run with stand-ins for tmux, git, clock, box check and Claude; `decide.py` gets the same facts and the two action lists must be equal. |
| A case where bash is judged wrong is listed, not silently changed | The list below. `decide.py` copies all of them, each with a test. |
| No tmux, git, clock or files inside it | `NoEffects`: imports are `typing` only, no `open`/`print`/`exec`. |
| Not wired in | `git diff` of the story: `autopilot.sh` not touched. |

## Where bash is judged wrong (copied as it is; fix in HARNESS-13 or a task of its own)
1. **The end-of-run waiter gives up after a push that could be tried again** (`push_wait`): it goes on only when the push says "later"
   (another guarded run, documents only). A window that closed during the suite, a failed fetch, a failed clean copy or a failed `git push`
   end the runner, though the log says "next window" or "next time"; the commits then wait for the next start. The window case has happened
   once, in early December. A fix: keep waiting after those; still end after a failed suite.
2. **After a phase once wrote NEEDS_OWNER, its idle turns are never looked at again** (`waiting=1` is never cleared): after the owner answers
   and it works on, a later idle turn without a status gets no rescue, no reminder and no stuck alert, so the runner can wait for ever.
   (The permission-prompt alert, retries and the last word still work.) Not seen to happen. A fix: clear it once the session works again.
3. **After a usage-limit or API-error wait, "continue" is typed without a look at the status file** (unless a box event holds): into a phase
   that has finished meanwhile (one more turn, tokens only), or one that wrote NEEDS_OWNER, at its open question. Not seen to happen.
   A fix: read the status file before typing.
4. **`stop` given while the suite runs between phases still starts one more whole phase**: the stop flag is read only before the push. A fix:
   read it again after the push.
5. **`stop` is not looked at during the end-of-run wait** (up to 48 h): the runner still pushes in the window. `stop now` does end it. Whether
   a plain `stop` should drop a waiting push is the owner's taste; it is listed as doubtful, not as a fault.
6. **Both retry flags at once give a second wait and a second "continue"**, which may be typed into a phase that is working. Needs two
   failures within one 20 s look; not seen to happen.
7. **A phase already on the strong model that writes NEEDS_OPUS is run on it once more** before the runner stops: one wasted phase.
   Not seen to happen.

## Decisions (by the card's recommendation; owner away)
- The side-by-side tests are part of the story: hand-written expectations would only show what the builder believed bash does.
- `start` is in, though the card does not name it: after a box restart the runner's own part is that `start` refuses until the event is seen.
  Marking the cut-off phase INTERRUPTED is `box_events.py`'s, not the runner's, and is not copied.
- A login error has never happened in the runner's log: that case comes from the code.

## Tests
- **Tests first:** before `decide.py` existed the file did not import (`ModuleNotFoundError: No module named 'decide'`, 1 error). That
  shows little by itself, so mistakes were planted in copies of `decide.py`: one reminder too many, `waiting` forgotten, the grace
  ignored, the box hold not kept, the window's end inclusive, the box asked before the window, the waiter going on after a hold, the third
  missing status instead of the second, login asked before the box. All 9 were caught.
- **The story's file:** 32 tests, OK.
- **Whole set, 36 files, 1,176 tests** (`592975a`, 23 Dec 22:50 to 24 Dec 01:43 IST), in a scratch clone laid out like the live folder,
  one file at a time, each file started only while no StockAgent suite was running. As cloned: 34 files OK (22 tests skipped, 15 of them
  the browser tests); `test_pretool_secretscan` (69 failures, 1 error) and `test_token2` (1 failure) failed, because they name
  `/home/coder/project/autopilot`. With the clone's copies naming the clone (and, in the one secret-scan test file, the clone's own
  product folder, so that `../autopilot` leads into the clone) both are OK: 23 and 29 tests. So all pass; the browser tests were not run
  (this story touches no page). The set has not been run in the live folder itself: the merge phase does that.

## Check
The `checker` agent (Opus, xhigh), three looks. First: no branch found where `decide.py` differs from bash on the same facts, but **not
accepted**: a caller's duties (what to remove, what to read again) were not written down, and planted changes to `autopilot.sh` passed all
tests. All taken: flags and the last turn's time now persist in the scenarios until removed, every combination of the push facts is run, the
waiter has its 48 h end and its takeover, `start` its budget refusal and takeover result. Second: accepted, four small points, all fixed.
Third: accepted, one sentence too wide in a docstring (a log-only effect), corrected after it without a further look.
Replanted one at a time, 18 changes (all but one the reviewer's) to what is covered each failed a test.

## Limits
- Not copied, because they are not decisions the card names: which model and effort a phase gets, the P0 count (`p0_next`), how the push
  copy is made, argument and budget checks in `start`, the health, guard and page starts.
- The facts are only as good as what HARNESS-12 reads: the stand-ins here replace `prompt_on_screen`, `rescue.py`, `worked_lately` and
  the box check, which are not compared.
- A later change to what `autopilot.sh` decides (or to a log message the tests read) makes `SameAsBash` fail until `decide.py` follows.
- The new test file takes 1 to 4 minutes on a loaded box, most of it starting bash and its small processes.

## Merge (HARNESS-32, 24 Dec 2026)

Brought into the live autopilot folder by HARNESS-32 ([receipt](HARNESS-32.md)); the statements above about the branch not being merged or switched on were true when written.
