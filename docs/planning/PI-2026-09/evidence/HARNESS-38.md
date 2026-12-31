# HARNESS-38 receipt — a push that waits is next in line for the box

31 Dec 2026 · lane: **light** (the runner's scripts in agent-harness; no product code) · built in autopilot 1231-1228-p19, finished in
1231-1241-p20 (Sonnet) · **not yet accepted**: the merge and the run in the live folder are owed.

## What changed (agent-harness, base `f8c66ff`, branch `harness-38` at `cdf900e`, diff sha256 `a4547b2fc80501dd`)

- `autopilot.sh`: the push marks itself next in line behind any guarded run, not only a story's suite (`mark_next`). `pushing next` exits 0
  while a push waits and could still go (a runner, waiting commits, 45 minutes of open window, a mark under 90 minutes old), from any tmux
  server. `suite start` refuses on that. `status` has one line: who holds the box, who waits.
- `harness-ui/run/box.sh` (outside any repository; sha256 `6464d866c75d` ─► `f79b0a8829e8`): a browser check steps back while a push waits,
  for 90 minutes in all (`BACK_S`).
- `docs/OPERATING.md`, `tests/test_harness38.py` (11 tests), `tests/test_harness34.py`, `tests/test_decide.py`.

## Tests

- `test_harness38.py`: 11 of 11 pass with the new `box.sh`; the first 8 passed three times in a row. `test_harness34.py` and
  `test_decide.py`: 55 pass.
- Without the fix: main's `autopilot.sh` fails all of the first 8; the new one with the old `box.sh` fails 4; the 90-minute limit's test fails
  without the limit (exit 75, no turn).
- Whole harness suite on `cdf900e`, 31 Dec 14:15 to 14:37, from a worktree under `/tmp`: 1,867 tests, **68 failures, 9 errors**, 22 skipped.
  **Cause, location:** `test_behaviour` reads `CLAUDE.md` above the repository; `test_pretool_secretscan` treats protected files under `/tmp`
  as scratch; `test_token2` wants `settings.json`'s own path, the live folder. Plain `main` in the same kind of worktree fails the same 77
  names, none more, none fewer. It comes back on any harness suite run from a copy. **Not yet seen green in the live folder.**
- `push_window.py --for 45` takes 1.98 s; a waiting check asks it every 20 s or so.

## Opus check (xhigh, read only, two rounds)

- Round 1 (on `3884345`): no deadlock, no mark that holds the box without a bound. Medium: a check that only stepped back could be starved for
  a whole window, because PAPER-3's driver reads no mark: **fixed** by the 90-minute limit. Low: three gaps in the documents and three in the
  tests: fixed. `stop now` during a push also ends queued checks (older): **B-420**.
- Round 2 (the fix): fit to merge once the suite passes, the new `box.sh` fit to go live after it; no new fault.
- An earlier round, in 1231-1228-p19, gave 8 findings on the first version, fixed before these.

## Limits

- The push still looks only between phases, so the box can stand free until a phase ends.
- PAPER-3's driver, a phase's own guarded run and any script that locks the file itself do not read the mark.
- The card's measure ("no open window of 45 minutes or more passes with commits waiting and a story suite or browser check started after the
  push first waited", 10 windows) is left as written. A push that has waited over 90 minutes can now be passed by a browser check: that window
  then counts against the measure.
- The measure counts from the runner's next start: a runner that started before the merge still marks a push only behind a story's suite.

## Seen on the way

B-419: a story suite that waits for the push's can lose the box to a waiting browser check and never run (DATA-4's, 31 Dec 12:22 to 12:55).

## Merge and go-live

Merged and live 1 Jan 2027, 02:28 IST (agent-harness `a20c6d8`; `box.sh` is `f79b0a8829e8`), accepted without a fresh-session review of its own.
Its 11 tests pass in the live folder.

**With it, the push runner** (owner, 1 Jan 2027: "you should not ask any users on these things"). Cause: only an autopilot runner pushed, and it
ended after a held push (31 Dec 21:51), so nine tested commits waited for a person.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| Push runner (done) | tested commits go out in the next window by themselves | after a held push somebody had to start it again; 9 failed push tests, 26 Nov to 31 Dec | a held push goes out after its repair with nobody asked | live, being measured until 31 Jan |

- `pusher.sh` (tmux `pusher`) looks every 5 minutes, opens no session, and uses the same gate. New code on a held main is tried at once, the same
  code in the next window, then once a day. The second hold, or a wait of 36 hours, is one inbox line. `autopilot.sh push off|on` is the owner's switch.
- The proof before a push holds the box, and a failed proof names its test.
- Fresh review, three rounds: 6 findings, then 5, all repaired, then "fit to merge". 27 tests; 8 and 5 of them fail on the versions reviewed.
- Whole harness suite, 1,894 tests: one stand-in repaired, nine failed only by the copy's place and pass in the live folder.
