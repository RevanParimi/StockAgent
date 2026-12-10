# HARNESS-UI-1 — receipt

Lane: **light** (the harness's own page: no buy, sell, size, grade, ledger or product access change).
The code is in the autopilot's repository (`agent-harness`, public); this repository changes only in its records.

## Slice 1 — the night's data as JSON (autopilot `1211-0106-p2`, Sonnet 5.5, 11 Dec 2026)

**Built** (in `/home/coder/project/autopilot`):

- `ui/night.py`: one night (18:00 to 08:00 IST) from `logs/harness.db`, opened read-only: sessions (task, kind of
  work, result, model, cost, peak context, context over time), "needs you", pushes, usage-limit pauses, totals,
  the nights before and after. `python3 ui/night.py --night 2026-12-10`.
- `ui/RULES.md`: how a row becomes work, result and "needs you".
- `tests/test_ui_night.py`: 32 tests on an invented database built with the collector's own schema.

Commit `5b6b989` in `agent-harness`, pushed. All 489 harness tests pass on it. No file of this product changed.

**On real data:** the nights of 5, 8, 9 and 10 Dec match SQL written separately (sessions, cost, tool calls, peak
context). Ten phases checked by hand against their summary titles; one rule was wrong (a "handed over" in the
middle of a title read as completed), fixed with a failing case first. The page's source texts stay on the box: no
real summary line is in the three public files (compared by script).

**Opus check** (subagent, `opus` at xhigh, thread and process cap 100 in its brief): "accept after fixes". It
matched counts and cost on all 26 nights from 16 Nov. Found and fixed, each with a case that failed first:

1. A question asked by a daytime phase showed on no night, hiding four open ones.
2. A phase that died without a status word would read "running" for ever.
3. `NOTHING_LEFT` read as completed; it now needs the owner.
4. "waits for your word" and similar titles read as completed.
5. A watch id (`X-1-W1`) was cut to its story, so the story's entries could close its question.
6. "fix after the fresh review" read as a review; "done (review_required)" as finished.
7. A failed suite stretched a later push's bar.
8. One test copied a real title into the public repository (before any commit); reworded.

**Known limits** (in `RULES.md`): phases before 5 Dec have no task (their summaries carry no run id); a session
that starts before 18:00 is on no night; the log has no plain-words task title, so slice 2 shows the task id, the
step and the first line of what was done; the page must clip a session that runs past 08:00.

## Next

Slice 2: the page on real data (headline, needs you, failed, cost, context, rings, night bars, sessions), in the
locked design (`/home/coder/project/harness-ui/`), a small standard-library server bound to 127.0.0.1.
