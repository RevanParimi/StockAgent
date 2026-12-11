# EXPIRY-1 — One expiry calendar, warning 7 days ahead

10 Dec 2026. Built by autopilot `1210-1233-p9`, finished by `1210-1321-p10` (both Sonnet 5.5, high),
which self-reviewed the whole diff and ran the suite and guards. **Lane: light**: an operations warning
and a status line; no buy, sell, size, grade, ledger or access change. **Done, accepted without a
fresh-session review**, after two Opus 5.5 (xhigh) checks. Base `a0cd027`.

## What was built

- `config/expiries.yaml`: the one list (Serper credits, Claude sign-ins a and b; `warn_days: 7`).
- `core/ops/expiry.py`: reads it (a missing, empty or malformed list raises, never reads as nothing
  due), and reads the OpenRouter key's own `expires_at` (`GET /key`).
- Watchdog invariant `nothing_lapses_soon` (`expiries_ahead`, 06:30): warns each morning from 7 days
  before a date, and after it, until the date changes. A refused key (401, 403) is called refused; a
  key date that cannot be read leaves the check `unknown`.
- `autopilot.sh status`, one line (`autopilot/expiry.py`, harness repository): the same list, with
  each sign-in's end date read from its sign-in file (`refreshTokenExpiresAt`, nothing else), naming
  a calendar entry that no longer matches.
- Technical design, testing guide 12-Z, map part M12.1.

## What was read to fill it (read-only, 10 Dec, at the owner's standing word, CLAUDE.md section 9)

| Thing | Answer |
|---|---|
| OpenRouter key | `expires_at` present, null (no end date); still no spending limit (B-197) |
| Serper | balance 73,285 at about 12:45 IST; 23,324 at 06:25, so about 50,000 were added (inferred: the owner's top-up) |
| GitHub token (production) | no expiry header on its answer |
| Claude sign-ins (this box) | a ends 4 Jan 2027, b ends 7 Jan 2027 (the handoff still said 26 Dec for b) |
| Domain | `stockagent-ai.up.railway.app`, a Railway subdomain: nothing to renew |

The Serper date in the calendar, 10 Jun 2027, is an estimate (6 months from the top-up); Serper's
answer carries none (B-88).

## Tests

- `tests/unit/ops/test_expiry_calendar_expiry1.py`: 44 passed (7 days warns, 8 does not; today and
  ended; order; the key read live, refused, unreadable, absent; 13 broken calendars; an exception
  that quotes the key does not leak it; the shipped calendar and registry entry).
- `autopilot/tests/test_expiry.py`: 7 passed (a renewed sign-in, an earlier one, an unreadable one,
  a broken calendar, and the line as `status` runs it). `autopilot.sh status` printed on this box:
  `expiries: nothing within 7 days · next: Claude sign-in a (the autopilot) ends in 25 days, on 4 Jan 2027`.
- `tests/unit/ops/`: 974 passed. Map logic 82 passed; broad-except and deletions guards OK.
- Full suite (guarded, 12:51 to 13:20 IST): 9,855 passed, **1 failed**, 5 skipped, 1 xfailed; browser
  62 passed; peak anon 1,764 MB. The failure:
  `test_seeded_files_are_every_tracked_file_the_app_reads_by_relative_path`, because
  `config/expiries.yaml` was not in `tests/hermetic.py`'s `SEEDED` list. Added; that file and the new
  tests then passed (59). **The full suite has not run on the fixed tree.**
- One failure on the way: SA-035's guard (only the balance job and status route may import the
  balance reader). The key read was moved to `core/ops/expiry.py`; the guard is unchanged.

## The Opus check

Nothing had to be fixed. Six low findings, all fixed, the first three with tests seen failing first:
a refused key read as "could not be read"; an empty title or action printed "None"; `items` that was
not a list raised the wrong error; the registry's notice text did not fit an `unknown`, and its
title repeated the 7; no testing-guide case; the staged copy of two new files was old.

Left as it is: after a sign-in is renewed, production warns until the new date is deployed (the
notice says where to set it).

## Production watch

`EXPIRY-1-W1`: after the first 06:30 watchdog run following the deploy, `data/watchdog_state.json`
`entries.nothing_lapses_soon.last_state` is `satisfied`.

**Passed, 11 Dec 2026 06:51 IST** (autopilot `1211-0650-p8`, read-only): the 06:30:00 run left it
`satisfied`, no notice was ever raised, and the live deployment's log has no `expiries_ahead` line.

## The second Opus check (1210-1321-p10)

It checked what had changed after the first: **accept**. It removed each earlier fix in turn and a
test failed every time. It ran 129 targeted tests, and 170 watchdog tests also with the clock set to
1 Jan 2027, when both sign-ins are due. Two low findings and two nits, all fixed:

- With only the OpenRouter key due, the notice also said to set its date in the calendar, where it
  has no line. Now said only for a listed item (test seen failing first).
- The technical design did not say a refused key is warned about; it does now.
- The notice's next step now says a calendar that cannot be read stays so until it is put right.
- Guide 12-Z now sets every other date far ahead.
- `autopilot/tests/test_expiry.py` failed 5 of 7 under the box's own Python, which has no YAML, as the
  harness README runs the tests; it now borrows the app's (all 457 harness tests pass).

## Changed files

`config/expiries.yaml` (new), `config/milestones.yaml`, `core/ops/expiry.py` (new),
`core/ops/watchdog/checks.py`, `tests/unit/ops/test_expiry_calendar_expiry1.py` (new),
`docs/TECHNICAL_DESIGN.md`, `docs/TEAM_TESTING_GUIDE.md`, `docs/architecture-map/*`,
`tools/architecture_map/model/curated/{atlas/M12.yaml,modules/M12-operations.yaml}`,
`tests/hermetic.py`, records.
Code and test diff digest (`git diff a0cd027 -- config core tests tools | sha256sum`): `762e494d79f9c688`.

## The final run

Full suite (guarded, 10 Dec, 13:37 to about 14:06 IST, on the committed code): **9,857 passed**,
5 skipped, 1 xfailed; browser **62 passed**; peak anon 1,707 MB; verdict PASS. CI guards
(broad-except, KT documents, architecture map, watches, deletions, handoff size): all OK.
