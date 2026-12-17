# HARNESS-19 evidence — waiting on real work is not "idle"

Card: [HARNESS-19](../stories/HARNESS-19.md). Lane: **light** (the separate `autopilot` repository; no app code, no buy,
sell, size, grade, ledger or access change). Built and accepted 17 Dec 2026 by autopilot `1217-2258-p2` (Sonnet 5.5 at
high), accepted without a fresh-session review, after an Opus check. The code is in the `autopilot` repository (public:
code and invented data only).

## The cause, read from phase `1217-1733-p9`

Its wait loop ran `tmux -L replay has-session -t =bench-driver` while a bench driver worked in its own tmux server,
**started by an earlier session**, so it was neither a child of the phase's pane nor marked as the phase's. The runner
looked only at the pane's children: three paid reminders, then the 19:20 "nothing running" alert.

## Built

- `rescue.py --waits`: exit 0 if a background shell of the phase names live work outside the pane: a bench or replay
  driver (`bench_run.py`, `replay.py`), a real process by its `pgrep -f` pattern, or a literal PID (`kill -0 N`,
  `--pid=N`). A tmux server's command line and a pattern that cannot be read do not count.
- `rescue.py --active PATH MIN`: the transcript's newest assistant or user entry, or a subagent's file, is younger than
  MIN. A phase that woke after its wait is not "idle" just because its last turn ended long ago.
- `autopilot.sh`: while `--waits` says yes, no reminder and no alert, for up to 6 h idle (`WAIT_MAX_MIN`); after the work
  goes, 5 min to wake by itself (`WAIT_GRACE_S`). A phase found busy at the 60 min alert is looked at again (before, it
  was never alerted for that idle stretch, even after its work ended). Past 6 h the alert says "still waiting on work
  outside it". `README.md` says the same.

**Takes effect** when a runner starts: the runner that ran this phase keeps the old loop until the next "start autopilot".
`rescue.py` is read on each call, and the three calls the old loop makes are unchanged.

## Not seen, and not changed

- A wait on a `$VAR` PID, on another tmux session that is not a bench or replay driver, or on a web job (`gh`, `railway`)
  is not recognised: it is reminded and alerted as before.
- Real work in the phase's own shells still only holds back the alert, not the three reminders. Holding those too would
  leave a server forgotten in a background shell with no reminder.

## Tests

- New: `tests/test_rescue.py` (`OutsideWork`, `Activity`) and `tests/test_box_events.py` (`Runner`, the real runner loop
  against a stand-in `rescue.py`), including the 17 Dec loop as it was and one test on real processes under `/proc`.
- **Without the fix** (the old `autopilot.sh` and `rescue.py` in a scratch copy): 9 of the rescue tests and 5 of the 6
  runner tests of the first set failed; the sixth guards the 6 h cap and holds on both. The tests for the Opus findings
  failed against the first build (6 rescue, 2 runner).
- `autopilot.sh proof` reads StockAgent's fixes only, so this proof was run by hand, as above.
- With the fix: `test_rescue.py` 27 OK, `test_box_events.py` 60 OK.
- Full harness suite: 904 OK on the first build; **910 OK** on the diff committed (`89465fe`, pushed), but for one
  `README.md` clause added after it.

## Opus check (Opus, xhigh)

First read: **accept with fixes**. Taken, each test first: a driver held any phase with a background shell (now only one
that names it); a tmux server's old command line or a bad pattern held a phase; literal PID waits were missed; a turn
longer than 1 MiB was not seen; the alert past 6 h said "nothing running"; a grace that is no number silenced the alert.
Not taken: holding reminders for work in the phase's own shells (above).
Second read, of the fixes: **accept**. Its two small points: a `pgrep` pattern as broad as `python3` matches the
box's daemons and is held up to 6 h (now said in `README.md`); reading back for a turn has no upper limit (not
capped: real phase transcripts hold turns, and it took 0.01 s on the three largest).
