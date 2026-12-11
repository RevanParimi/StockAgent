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

## Slice 3 — filters, hours, search, earlier nights, session detail (autopilot `1211-0317-p4`, Sonnet 5.5, 11 Dec 2026)

**Built** (in `/home/coder/project/autopilot`), in the locked design:

- Work, Result and Model filters with live counts, a task search, a one-tap Clear; on a phone one sticky
  Filter button with removable chips.
- An hours slider (at least one hour). A session the hours cut counts its share of cost and tool calls by time,
  and its card reads "$4.00 of $8.00". "Needs you" and "Failed" show whatever the filter.
- Arrows to earlier and later nights (the date is in the address; the browser's Back works).
- One session in detail (side panel; bottom sheet on a phone): result, who and when, time, cost, highest
  context, tool calls, its open question, what it did; arrows and keys step through; "show all sessions of
  this task". The mock-up's step strip stays out: the log does not hold it.

**On real data:** on the nights of 8, 9 and 10 Dec, the Opus and Sonnet filters (sessions, cost, number over
budget) and the hours 00:00 to 04:00 (sessions, cost) match SQL written separately (cost within a cent). The
live page, restarted on the new code, opens a session and steps a night at 1440 and 390 px with no errors and
no sideways scroll. A browser walk-through on an invented log: no outside request, stored markup shown as text.

**Opus check** (subagent, `opus` at xhigh, thread and process cap 100 in its brief): "accept after fixes", five
real faults and four nits. Fixed, with tests that failed first (nine, six of them in the new browser test
`tests/test_ui_browser.py`, which borrows this project's Playwright and is skipped without it):

1. An empty night with a filter left on asked to loosen a filter that was not shown (every evening before the
   first session).
2. A night that failed to load kept the old date, with dead arrows.
3. A card showed a cut session's share of the cost as if it were the whole.
4. A page left open carried a single chosen task into the next night.
5. The slider knobs were 22 px to grab, not 40.
6. Nits: Alt+Back was swallowed; "Clear" dropped the keyboard focus; a phone needed one tap per filter.

Not changed: its nit that the filtered headline should also name failures and questions. The locked mock-up's
does not, and both panels stay on screen. Also left: after closing a panel opened from a chart bar the focus
is not returned (a bar is not a focusable control). The fixes were not sent back to the reviewer.

### Slice 3, checks
Commit `f00890b` in `agent-harness`, pushed. All 566 harness tests pass on it (357 s). No file of this product
changed. Accepted without a fresh-session review (light lane).

## Slice 4 — design review, port, start at boot (autopilot `1211-0416-p5`, Sonnet 5.5, 11 Dec 2026)

**Not finished: handed over at the context budget. The code is uncommitted** in `/home/coder/project/autopilot`
(branch `main`): `README.md`, `autopilot.sh`, `protocol.md`, `tests/test_ui_browser.py`, `tests/test_ui_night.py`,
`tests/test_ui_page.py`, new `tests/test_ui_boot.py`, `ui/RULES.md`, `ui/night.py`, `ui/web/` (`index.html`,
`logic.js`, `page.css`, `page.js`). `tools/` is untracked from before and not part of this.

**Done:**

- The page starts with `autopilot.sh page` (which the box start runs), `start` and each phase; tmux `tonight-ui`.
- It took port **8767** from the mock-up and is live there on the uncommitted code (8768 is gone).
- Fresh design review (subagent, `opus` at xhigh, `DESIGN-REVIEWER.md`): first "change", eight findings (an
  answered question still asked; a loud empty "Needs you"; colliding chart labels; tasks never named; dead ends;
  the tablet layout; no "now" on a running night; contrast). All fixed, tests failing first. Second pass:
  **"accept"**, 8 of 10 on all seven points.
- Speed: the night is drawn in 0.26 s (computer) and 0.13 s (phone); the glass is drawn after it. `night.json`
  answers in under 0.1 s.
- New: a summary line `**Settles** <ID>` closes another task's question (`protocol.md`, `ui/RULES.md`).

**Tests so far:** the UI modules passed on the diff the code check read (it ran them too). **Not run:** the whole
harness suite; `test_token1` and `test_token2` since the `protocol.md` line.

**Opus code check** (subagent, `opus` at xhigh, thread cap 100): "accept after fixes". The runner survives a page
that cannot start; stored text reaches the page only as text; nothing private in the public files.
**None of these is fixed yet.** Six real faults:

1. "N sessions have run since" counts from the summary's heading time, which is often minutes late (a real
   question reads 6 where 8 ran). `ui/night.py:277`: count phases started after the **asking phase's start**;
   test with a heading later than the next phase's start.
2. `**Settles**` misses ids with one capital (`B-103-W1`) and tasks named by several ids ("two watches (PR-42,
   FIX-47)"), keyed by the whole name. `ui/night.py:262`: a wider id pattern for that line; settle such a task
   when the line names its ids.
3. The badge beside "Tonight" updates only while tonight is on screen (hidden if the page opens on an earlier
   night), against `ui/RULES.md:86`. `ui/web/page.js:767`: let `night.json` carry tonight's open count; the
   browser test must expect that number, not just 0.
4. Before the night's first log reading, "Log read" is clamped to 18:00 and greys the whole chart.
   `ui/web/logic.js:235`: no line when `collected_at` is before the night; add the test.
5. `tests/test_ui_boot.py:51` passes without the runner loop's `ensure_tonight`. Add: kill `tonight-ui` in
   `phase1.sh`, expect two "Tonight page started"; with the port taken, expect both phases to run.
6. A newer question in a manual summary (or one with no run id) marks the old one "asked again" though the new
   one is listed nowhere. `ui/night.py:273`: treat it as settled.

Nits: `ORDER BY ts, rowid`; `ui/RULES.md:61` still says a newer question "settles"; the `page` usage text
(`autopilot.sh:20`, `README.md:20`) names only the status page; the Budget label should be placed by the peak's
label, not the hovered one; `logs/tonight-ui.log` never rotates; a push count can clip at the right edge. A run
with two questions gets one label.

Design polish the reviewer left (not blocking; optional): the running bar passes the "Log read" line; a running
session reads "Task not recorded"; a settled session still counts as yellow "needs you"; at 360 px a mark
overlaps; at 1024 the calm Failed panel is tall (`#bad.calm{align-self:start}`).

## Slice 4, finished (autopilot `1211-0518-p6`, Sonnet 5.5, 11 Dec 2026)

Two sessions built slice 4: `1211-0416-p5` (above) and this one, which finished it. **Done.**

**The six faults, fixed.** Each test was seen failing before its fix:

1. "Sessions since" is counted from the asking session's start.
2. `**Settles**` reaches an id with one capital, and a task named by several ids when the line names all.
3. `night.json` carries `tonight_asks`, so the badge is right also on an earlier night (browser test: "2").
4. No "Log read" line before the night's first reading.
5. The new boot test fails with the runner loop's `ensure_tonight` taken out (run that way: 1 != 2).
6. A newer question that no night lists settles the old one instead of "asked again".

Nits taken: `ORDER BY ts, rowid`; the wording in `RULES.md`; the `page` usage text. Not taken: the log rotation
(the server writes only its start line and errors), the Budget label while hovering, a push count that can clip
at the right edge, one label for a run with two questions, and the design reviewer's optional polish.

**Checks, all on the committed diff:** whole harness suite 600 of 600 (346 s). A new Opus check (subagent,
`opus` at xhigh, thread and process cap 100 in its brief): **"accept"**, no real fault; it put each fault back
in a scratch copy and the matching test failed (number 5 by reading). Its nits, left as they are: every id on
a `Settles` line counts, also one named in passing; one-capital ids are recognised only on that line; `page`
now exits 1 when only the Tonight page fails, which `boot.sh` words as the status page; the one-second start
check can be fooled on a slow box; a running bar passes the "Log read" line; "have run since" counts a running
session. `autopilot.sh proof` reads this product's repository, not the harness's, so it does not apply here.

**Seen live** after a restart of the page on this code: port 8767 at 390 and 1440 px shows the night of 10 Dec
with no console error, no outside request and no sideways scroll; its 16 sessions and $57.50 match SQL.

Commit `688e2d9` in `agent-harness`, pushed. No file of this product changed. Accepted without a fresh-session
review (light lane); the fresh design review of the brief said "accept" (above).

**A slip while writing the records:** a search for the tests that read these records matched no file, so
`pytest` got no argument and ran this product's whole suite bare, without the memory guard, for about five
minutes (about 05:35 to 05:40 IST). Stopped. Peak anon about 1.9 GB, 1,065 MB after; no process left, no OOM
kill, box check clear, no file changed. Never pass pytest a file list that was not seen to be non-empty.
