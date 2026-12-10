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

## Slice 2 — the page on real data (autopilot `1211-0208-p3`, Sonnet 5.5, 11 Dec 2026)

**Built** (in `/home/coder/project/autopilot`):

- `ui/server.py`: standard library only, 127.0.0.1, one request at a time, fixed list of files, log read-only,
  nothing loaded from any other site. Running in tmux `tonight-ui` on port **8768** (8767 still serves the
  mock-up until slice 4). Nothing starts it at boot yet (slice 4).
- `ui/web/`: the locked design's page. Headline, needs you (opens in full), failed, cost, highest context, the
  three rings, the night's bars (context, cost, tool calls; coloured by work, result or model), the sessions.
  All stored text is put on the page as text.
- `ui/web/logic.js`: the page's sums, with no screen code, so tests run them in node. Rules in `ui/RULES.md`.
- The font stays outside the public repository (read from `harness-ui/fonts/`).

**On real data:** the nights of 8, 9 and 10 Dec match SQL written separately (sessions, cost, highest context,
number over budget). Browser at 1440 and 390 px: no console errors, no request to any other site, no sideways
scroll. An invented night with a failure, two questions, a running session and hostile text: shown as text.

**Found by looking at my own screenshots, fixed with a failing test first** (the housekeeping note and the
finished rule): "4 of 4 tasks finished" counted "slice 1 of 4 done" as the task done; three cards repeated
"Box check clear" as their note. And opening a question moved the whole grid (layout, seen fixed in the browser).

**Opus check** (subagent, `opus` at xhigh, thread cap 100 in its brief): "accept after fixes". Its own SQL matched
the totals. Six faults, each fixed with a test that failed first (number 5 and 6 below also seen in the browser):

1. "triage + X-1" and "X-1" counted as two tasks (9 Dec read 6 of 7; it is 6 of 6).
2. A session past 08:00 was shown cut at 08:00 (79 minutes read as 18).
3. "Nothing needs you" covered only that night's questions without saying so; six older ones were open. It now
   says "new". Older questions are not carried forward: many are answered without a later summary and would
   stay for ever.
4. The chart drew a small bar for a figure never recorded. It draws none now and says how many.
5. "No session running" came from a log up to 30 minutes old: it now says the time of the reading, on phone too.
6. `?night=20261210` was accepted and showed "Invalid Date". Only `YYYY-MM-DD` now.

Also taken from it: a part named by a letter ("step B") does not finish a task; the security header allows no
inline style; wording; `INBOX.md` (the owner's requests) is now ignored by the public repository.

**Left for slice 4** (its nits): the "Budget 200K" label can collide with a bar's label; push arrows can sit
under bars; the glass is redrawn on every width change.

### Slice 2, checks
Commit `2502d72` in `agent-harness`, pushed. All 532 harness tests pass on it (310 s). The browser checks ran
on the same code (the commit differs only by test wording). The fixes after the Opus check were not sent back to
it. No file of this product changed. Accepted without a fresh-session review (light lane).

## Next

Slice 3: filters, hours, search, earlier nights, session detail.
