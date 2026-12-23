# SA-037 — fresh review: notes, no verdict yet

Card: [SA-037](../stories/SA-037.md). Implementation: [receipt](SA-037-implementation.md). Fresh session: autopilot `1223-2001-p17`, 23 Dec 2026, Opus 5.6,
which built none of it. **Cut off at its context budget before a verdict.** These notes are leads: the next reviewer, also a session that built none of it, reads the
whole diff, runs the checks itself and gives the verdict.

**Reviewed input:** `git diff 83020823 c83d039e`, digest `b6d076472182a50e326d3a2a6dbd51ccde0704e0ae2a356f206868d7d02611b6`, tree `5ed3ed076260`: both as in the receipt.

## Finding 1, confirmed: a brief sent by hand is planned again when the user list cannot be read

- **Where:** `services/scheduler/python/catch_up.py::_by_hand`, `active_user_ids() or [PORTFOLIO_DEFAULT_USER_ID]`. With Atlas on (production), `atlas_store.user_ids()`
  answers `[]` on any error, so only the default user's folder is looked at.
- **Trigger:** the scheduler is down while the web app answers, the owner sends the brief by hand, and `atlas.db` cannot be read when the next scheduler starts.
- **Expected:** not run, told ("could not be checked"). **Observed:** `run=True`, no reason. The weekly review takes the same path.
- **Reproduced** on `c83d039e`: one user with a stored brief of the day; list readable: not run; `_get_conn` raising: run. The case is `analysis_data/sa037/review_by_hand_users.py`
  (this device only; copy it into `tests/unit/` of a worktree).
- **Cost:** a second brief or weekly review by message; no trade. **Severity proposed: low**, since two rare things must meet. But it breaks the story's own rule (what cannot be
  read ends in "not run") and the card's "prove it cannot", and it is the same kind of fault as phase 6's first. The verdict decides: changes requested, or a BACKLOG entry.
- **A fix would be:** read the users with a call that raises, or take an empty list for "not known" when Atlas is on and sign-in is required.

## Read in the code, not tested

1. **A holiday:** a critical weekday job missed past its grace on an NSE holiday is told as critical, though it would have done nothing. Low.
2. **`started >= due` has no tolerance.** If the wall clock stepped back between the scheduler's wake and the wrapper's own reading, a start could be noted just before its due time, and a
   restart within about a minute would run that job again. Needs a clock step at that instant; `last_autopilot_run` still guards the main book.
3. **Runbook, "When to push":** the table has no line for a weekday from 09:30 to 16:00.

## Covered so far

- Read: all product code of the diff, its test files, and the changes to the KT, M1, M12, both runbooks, the guide, B-138 and the card.
- Traced without finding a second run: a stop, a kill, a takeover, a scheduler built again in a living worker, a queued run of the old pool, a failed write of a start, a damaged or
  older record, a stop signal just before a start, and the self-heal's own review rows. The times of runs by hand are stored with their zone.

## Owed before a verdict

1. An independent check of "no due time runs twice": random orders of due times, looks, starts, stops, kills and failed writes against the real `BackgroundOwner` and `catch_up.plan`.
2. Do the tests notice a broken copy? Change the key lines (`started >= due`, the minute's margin, the stop refusal, `_drop_record`, the day rule) and see them fail.
3. The story's tests and the ones it touches, and the guards, run by the reviewer: **only finding 1's case was run here.**
4. Not read: the curated map files, the allowlist line and the generated pages.
5. The verdict. If accepted: merge, the watch `SA-037-W1` (STATE and `config/milestones.yaml`), KT section 12's row.
