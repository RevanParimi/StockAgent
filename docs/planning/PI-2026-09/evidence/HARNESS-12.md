# HARNESS-12: `decide.py` runs beside the runner and only logs (25 Dec 2026)

Light lane (a change in the autopilot's own repository: no app code, no buy, sell, size, grade, ledger or access
change). Built by autopilot sessions `1225-0238-p4`, `1225-0250-p5`, `1225-0308-p6` and finished by `1225-0332-p7`
(all Sonnet 5.6). **Accepted without a fresh-session review**, after Opus checks. **Not done yet:** the card asks for
five nights of records, which start with the runner's next start.

## The change

- `autopilot.sh` appends what it saw and did to `shadow/runner-<start>.trace` (between phases, the push, the wait) and
  `shadow/<run id>.trace` (each turn of a phase), with shell builtins only. No decision of the runner changed.
- `shadow.py` (new) asks `decide.py` with the same facts and writes `shadow/report.txt`, every difference with both
  answers; after five nights with phases, `shadow/done`. It runs detached, from the copy the runner made as it started.
- `decide.py` had missed HARNESS-34's push rules (one push a window, a held box, a check's "no", documents alone). It
  now copies them, and the side-by-side test fails if the runner calls something the test does not stand in for.
- At the end of a run the last replay ignores the hang-up of the runner's own `tmux kill-session`; the runner itself
  still dies by it.
- agent-harness commit `92520d1` (base `339ae56`), pushed.

## Tests

- Each fix was seen failing first or, for the earlier sessions' five, fails when taken out of a scratch copy.
- Whole harness suite on the committed diff: **1,445 passed, 6 skipped** (22 min).
- `autopilot.sh proof` counts no file of agent-harness's root as product, so it shows nothing here.

## Opus checks (opus, xhigh; read only)

Sessions p5 and p6 ran one each; their findings are fixed. This session's check and two follow-ups:

- No change to what the runner decides or returns.
- Fixed: a phase that ran over noon counted as two nights; the headline could say "0 difference(s)" while a file was
  not judged; no test ran the real runner with the record, the push and the replay together.
- That new whole-run test failed 1 run in 20: **the last replay was never started**, because the hang-up reached it
  before it had left the runner's process group. Fixed, with a slow `setsid` in the test to force the timing.
- The first form of that fix (`trap '' HUP` in the runner) let the runner outlive its session and read on in its own
  script. The check found it; the hang-up is now ignored in a subshell, and the test appends a line to the script
  during a run and asserts it never runs.
- Last follow-up on the final diff: **no open findings**.

## Reading the five nights

When `shadow/done` appears: read `shadow/report.txt`, explain every difference here, look for "not wholly judged" and
read the night dates. Known limits, each of which can explain a difference or hide one:

- A box hold lifted within one turn is not recorded and can repeat as differences.
- The rescue's 300 s clock starts a fraction of a second later in bash than in the record: a turn that lands exactly
  on it can show two differences, again every 5 minutes of that idle stretch.
- A push line names only the guard bash stopped at. A wrong idle-minutes value is not seen.
- `stop now` leaves its traces to the next runner. A takeover, or two replays at once, can leave one stale until the
  next replay (a line in `shadow/replay.err` if one failed).
- A phase counts for one night, noon to noon, by its first turn: a morning phase counts for the date before. `done`
  comes with the fifth night's first phase.
- No test counts the processes one turn of `run_phase` starts.

## The five nights (closed 30 Dec 2026, autopilot 1230-0054-p7, Sonnet 5.6)

Read from `autopilot/shadow/report.txt`; `shadow/done` was written 28 Dec; `replay.err` is empty; no file is "not wholly judged".

- **6 nights with phases** (24 to 29 Dec), 130 phase files with 9,688 turns and 7 runner files with 1,047 decisions: **0 differences**.
  Nothing to explain. The card's "done when" is met.
- **What those nights did exercise** (counted from the traces): a rescue (100 turns), a reminder, the retry wait and "continue", the
  waits for outside work and for spent reminders, one alert on a prompt, one restart on the strong model, the phase limit, the push
  (made, held, put off for a busy box, documents alone, a story's suite, the window) and the end-of-run waiter.
- **What they did not exercise** (no such turn happened): an interrupt (stuck or box), the "stuck" alert, a lost sign-in, a phase with no
  status, a phase the runner stopped, a box hold. These rest only on `test_decide.py`'s combinations: **HARNESS-13's fresh review
  should treat them as unseen in real runs.**
- No code changed in this phase. `autopilot.sh` and `decide.py` changed twice since `92520d1` (HARNESS-8, CLEAN-008), so later nights ran
  the newer copies.
