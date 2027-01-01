# HARNESS-39: a renewed Claude sign-in cannot land on the wrong account (1 Jan 2027)

**Lane: light** (harness tooling and two texts of the expiry calendar; nothing of a buy, sell, size or grade). Accepted without a
fresh-session review. Autopilot 0101-1100-p11, Opus 5.6, which also built it, so no separate Opus check is owed.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| HARNESS-39 (done) | keeps a renewed Claude sign-in on the right account | on 1 Jan account a's sign-in landed in b's folder and b's chats were refused | a sign-in cannot land on the wrong account | in tests with a made-up `claude`: another account changes nothing. First real renewal: b, by 28 Jan |

## Cause (1 Jan, 07:15 and 07:18 IST)
The sign-in link approves whoever is signed in to the browser. That was account a, and `claude auth login` ran straight in b's
folder, so the old sign-in was overwritten before anyone could compare.

## Change
In agent-harness (commit `2a7357f`):
- `login.py` (new), run by `autopilot.sh login a|b`: names the email to sign in with and fills it in on the page; signs in in an empty
  folder of its own; puts the sign-in in place only when email and organisation are those of the account's folder. Otherwise the old
  file stays byte for byte and the account that came is named. The connectors' own sign-ins in the same file stay.
- Nothing is started when the folder does not say whose it is. The side folder is removed also when the window is closed or the command killed.
- `autopilot.sh`: the command; its two "not logged in" messages name it. `docs/OPERATING.md`. `tests/test_login.py` (11 tests).

In StockAgent: the two sign-in entries of `config/expiries.yaml` say `autopilot.sh login a` and `login b`. Base `e34994d6`; digest of
`git diff -- config/expiries.yaml` (sha256, first 16): `9a6a2e682d4a76f4`.

## Checks
- The 11 tests were written first and failed (12 failures, 1 error), then passed. They hold both cases of the card, and: the same email in
  another organisation, account a renewed from a session on b, a sign-in given up, a signed-out folder, a folder changed meanwhile, and the
  command ended by a closed window, a kill or Ctrl-C. None prints a token.
- `proof` has nothing to judge: it counts no file at agent-harness's root, and the calendar is a dated register.
- Read only, with the real `claude` 2.1.358: the command's reader names both real accounts rightly and finds both end dates (31 and 28 Jan).
- Whole harness suite: 1,905 tests in 61 files, none red (11:33 to 11:42 IST, in the live folder, on exactly the committed files).
- Full StockAgent suite, through the memory guard, on this diff: 13,354 passed, 5 skipped, 1 xfailed, then 59 browser
  tests; exit 0 both (11:42 to 12:09 IST). Only this receipt changed after it.

## Not covered
- **No real sign-in was made**: it needs the owner at the link. The next one (b, by 28 Jan) is the first real use; a wrong account or an
  unknown answer of `claude` leaves the old sign-in in place.
- `claude auth login` typed by hand straight into a folder still overwrites it. The calendar, the runner's messages and the sessions' note
  all name the new command instead.
- The paper's run was paused for the two suites (11:08 to 12:09 IST); the small tests before that ran beside one of its reviews.
