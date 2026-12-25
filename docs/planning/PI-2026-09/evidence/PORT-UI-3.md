# PORT-UI-3: the Portfolio screen answers "are we beating the Nifty?" first

Story: [PORT-UI-3](../stories/PORT-UI-3.md), P1. Origin: the owner's inbox, 14 Dec 2026 ("lets focus here more"; brief
`/home/coder/project/portfolio-ui/BRIEF.md` part B). Profit-path step: **measure**. Lane: **light** (a read-only screen and
read-only endpoint fields: no buy, sell, size, grade, ledger or access change). Built in autopilot `1216-0122-p5` (Sonnet 5.5,
high, handed over at the context budget); fixes, the second Opus check, the suite and the records in `1216-0203-p6` (Sonnet 5.5,
high), 16 Dec 2026. Base revision `64043d7`. **Accepted without a fresh-session review**, after two Opus checks of the diff
(below).

## Change (as shipped)

- `core/portfolio/compare_view.py` (new, read only): `build` returns the sentence's figures, the lines (you, Nifty 50, Sensex,
  same-size companies) each from 0% at the period's start, the gap in points, and the matrix (rows x 1W, 1M, 3M, start). Each
  point is the chip's own money-weighted figure to that day, so **the last point equals the chip and the matrix cell** (a test).
  A line that cannot be worked says why ("unavailable" with the last gap's reason), never a guess; an unvalued deposit makes the
  size line unavailable, never a number from the other deposits.
- `core/portfolio/period_view.py`: the yardstick's pieces the comparison shares (same deposits, same formula).
- `services/api/routes/portfolio_api.py`: `/portfolio/performance` carries `compare`; Sensex through the same class as the Nifty
  (`BenchmarkSeries`, ^BSESN). **B-285 (the 9 to 12 s first open after a deploy):** `settled_closes.json`, a store of the
  closes of finished sessions, saved under a thread lock and a file lock (two workers), so a deploy no longer refetches them.
  Saturdays and holidays use that day's previous session (the "NIFTY MIDCAP 150 close for 2026-07-11" case).
- `portfolio.jsx`, `portfolio-compare.jsx` (new), `styles.css`, `index.html`, `sw.js`: the plain sentence first ("N points
  behind/ahead of the Nifty 50 <period>", value and price date), the chart with axis, dates, touch read-out, switch-on-and-off
  lines and the gap view; the side-by-side matrix with reasons under it; "Where the money is" and the folded rows (profit,
  costs and tax; trades; holdings), nothing removed; numbered dots with plain words in place of story ids. With `compare` null
  the old hero shows.
- Docs: `TECHNICAL_DESIGN`, `UI_SPEC`, guide row 11-V, map M5.7, `stores.yaml` S.settled_closes, atlas line 14; map regenerated,
  viewer and Atlas rebuilt.

## Opus checks (fresh subagents, xhigh), read only

1. First (on the first build, 1216-0122-p5): nothing blocking, 7 findings. Fixed, each with a test seen failing first: the size line
   unavailable when any deposit is unvalued; the reason is the last gap; a file lock for two workers; the old hero when `compare`
   is null; no "level" when the gap is null; reasons written under the matrix. The rest is B-292 to B-294.
2. Second (this phase, on those fixes only): **ACCEPT**, all six verified; a scratch race of two processes saving 25 closes each
   lost closes in 4 of 4 runs without the file lock (32, 39, 29, 44 of 50 kept) and kept 50 of 50 with it. Findings applied: a
   docstring that said "first gap", a docstring on the lock's failure case, a timed-out child process in the lock test now killed.
   The rest is B-295 (the lock has no timeout, unlike the house `FileLock`; a browser test's pattern misses the screen's wording;
   a whole-period reason is repeated per line on a brand-new book; the matrix's generic deposit reason).

## Tests

- `tests/unit/test_compare_view_portui3.py` and `tests/unit/test_settled_closes_b285.py`: 24 in all, every figure worked by hand
  in its docstring; the last-point-equals-chip test; the two-process test of the file lock.
- `tests/frontend/no_invented_figures.test.mjs`: 59 of 59 (sentence, chart, matrix, reasons, old hero, no sideways scroll at 390 px).
- `tests/frontend/member_screens.test.mjs`: the guarded suite's browser step failed on two tests ("the new index.html renders over
  the scripts of the base of PR-040 / PR-010": the old revisions have no `portfolio-compare.jsx`, as they had no `ideas.jsx`). The
  test now takes it from the checkout like `ideas.jsx`, the server sending both. 17 of 17 after.
- Guards: map `check.py`, `check_kt_docs`, broad-except, `check_resume.py` (below).

## Screenshots (demo data; not committed)

Phone and PC, light and dark, seen by the builder: the sentence and the chart first, the matrix without sideways scroll at 390 px,
the folded rows under it. A fresh design reader was not used (light lane).

## Proof of the fixes

`autopilot.sh proof`: see the end of this file.

## Not proven on production

The first open after the deploy (B-285's speed, read by `FIX-061-W1`, p50 under 2 s) and the screen on a phone-size browser
(`PORT-UI-3-W1`). The matrix needs YARD-1's stored closes: a missing one reads "unavailable" with its reason. Contrast and touch
points: B-292.

## Guarded full suite

First run on the tree before the one test change: main step **PASS** (10,606 passed, 5 skipped, 1 xfailed, 614 s, peak anon 998 MB);
browser step 61 passed, 1 failed (the member-screens test above). After the test's fix: see the end of this file.

After the member-screens test was fixed: `guarded_suite.py --only browser` **PASS** (62 passed, 1,263 s, peak anon 1,522 MB); the
main step's tree differs from the final one only by that test file, which ran green alone (17 of 17). The records (receipt, STATE,
HANDOFF, BACKLOG, milestones) follow the suite; the document guards (`check_resume`, `check_watches`, `check_kt_docs`, map `check.py`,
broad-except) were re-run on them: OK.

## Proof

`autopilot.sh proof HEAD~1..HEAD` (commit `fix B-285 and PORT-UI-3`, subject starting "fix" so the proof reads it): "proven 8f51e8668:
fails without the fix (1 error in 4.85 s), passes with it (430 passed)". The B-285 tests were also seen failing one by one on the old
code before the fix (7 tests), and the lock test lost closes in 4 of 4 runs without the file lock (second Opus check's scratch race).

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`PORT-UI-3-W1`, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. Not read: the live screen needs a sign-in no session holds. The next batch replays it in a phone-size browser over a copy of the primary book's files. Extended to 31 Dec.

## Production read, 25 Dec 2026, replay (B-307; read-only, CLAUDE.md section 9)

`PORT-UI-3-W1`, about 10:30 IST, autopilot 1225-1030-p16. The app ran on this box at HEAD `a233a5b` (no Portfolio code differs from the deployed `faf433b`), with no background work, over a read-only copy of the primary book's folder and the two size-list files from production, in Chromium at 390 px; market closes were fetched live. The live page itself was not opened (it needs a sign-in no session holds). The copy was deleted after.

Pass. First on the screen: "2.9 points behind the Nifty 50 since the start", with the value and the prices' date (23 Dec); the chart draws from 0% with an axis; the matrix has you, Nifty 50, Sensex and same size by 1W, 1M, 3M, start, each with its points; each line's last point equals its cell; no story id; no sideways scroll (390 of 390). The same-size row is a number for 1W, 1M and start; 3M says the Nifty Microcap 250 close for 16 Sep is not stored.

Found, not failing the watch on today's data: B-358 (the table is 429 px wide when the whole same-size row is unavailable) and B-359 ("today" on the previous session's change).
