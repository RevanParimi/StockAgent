# MOD-11 — receipt: the deep dive into M11, Measurement

Lane: **light** (documents and planning records only: `docs/modules/`, the backlog, one new card, the
module README's status row; no code, test, setting, job or data changed; no buy, sell, size, grade, ledger
arithmetic or account write). **Accepted without a fresh-session review.** Card:
[MOD-11](../stories/MOD-11.md). Profit-path step: **measure**.

## Phase (3 Dec 2026)

Autopilot `1203-0056-p5`, code-server, from about 00:56 IST; **Sonnet 5.5 built, an Opus subagent (xhigh)
checked the claims** (the card). Base **`92037b7`**, equal to `origin/main` at the start. The box check read
"nothing new" at the start and before the commit.

## What was done

- [docs/modules/M11-measurement.md](../../../modules/M11-measurement.md), by the folder's template: all nine
  sections plus a "Read this first" block, the eight grading lanes, what the report blends, the monthly
  scorecard's timing, what its direction label means, the weekly results and the shadows; each fact marked
  measured, read from code, reproduced or inferred. README's status row links it. Every delete or log loss
  was checked against [DELETIONS.md](../../../modules/DELETIONS.md); nothing of M11's was missing.
- BACKLOG B-188 to B-193; B-20 given its measured growth; **B-34's trigger seen, so a new card,
  [FIX-049](../stories/FIX-049.md)** (P2, planned, decision path, after FIX-048).

## Findings

| Entry | What | Reaches money? |
|---|---|---|
| B-188 | The audit report's headline, per-trigger table and breach alert mix switch pairs into the advisor's record (39.0% on 505 against 31.8% on 280 advice calls at 60 sessions); overlapping daily rows read as separate | no (a report) |
| B-189 | The monthly scorecard and learning evidence miss the month's last session, and a 1st-of-month session reaches none: 165 of 1,551 reviews, Aug to Nov | no |
| B-190 | The forecast-direction label (F02) and the price band, measured | **yes, a known path:** an ADD needs 0.60 on the label; PR-048 removes the read and waits for the owner (deferred 28 Nov, not asked again); SA-012 to SA-016 are removed from scope |
| B-191 | The switch rule's non-overlapping sample counts calendar days against sessions | no |
| B-192 | Two breach rules and two miss reasons can never fire | no |
| B-193 | A standing breach alerts nightly; the alert lane is never scored; two labels say more than they know; scorecards are outside the backup | no |
| FIX-049 | Stocks NSE lists no corporate action for get no idea grade: about 1 matured deep dive in 4 | grades (research evidence), no buy, sell or size today |
| B-20 | The search shadow's log: 8.6 and 8.8 million bytes in the weeks from 21 and 28 Nov, against about 6 MB estimated | no |

## Production reads (at the owner's standing word, CLAUDE.md section 9)

Fourteen read-only scripts through `railway ssh`, 00:59 to 01:28 IST (`m11_probe1.py` to
`m11_probe14.py`): files read, SQLite opened `mode=ro`, no product module imported, logging off; output is
counts, dates, pooled rates and setting names. One of them (`m11_probe12.py`) listed the symbols of 21
ungraded deep dives into the git-ignored scratch folder. Then **NSE's public corporate-action list was read
from the build box** for those 21 stocks and for RELIANCE, INFY and MARUTI (`m11_nse.py`, `m11_nse2.py`; no
sign-in; only exchange symbols sent). Nothing was written, deleted, sent or spent.

## The Opus check

One subagent, model Opus at xhigh, no production access and no network, the 100-thread rule in its brief.
Verdict: **accept after fixes**; it found the figures matching the probe outputs and B-34's trigger met.
Each point I checked against the code before changing anything.

| # | Finding | Done |
|---|---|---|
| 1 | B-190 and section 1.4 left out that the label gates ADD buys and starts thesis reviews | fixed in both, with PR-048 named; the month-start quirk it inferred added, marked inferred |
| 2 | The search shadow's growth was wrong (one row holds both engines) | fixed with a fourteenth read that measured it by week |
| 3 | "Who is told" for ungraded ideas named a weekly line that has no coverage count | fixed |
| 4 | FIX-049 proposed the bhavcopy's `prev_close`, which FIX-034 had measured as unadjusted: it would have failed open | the step rewritten |
| 5 | "Only the conviction check was written before its data" is false | fixed |
| 6 | The tree said no shadow is acted on; the verdict shadow is read by a buy door | fixed |
| 7 to 13 | A cause marked measured that is read from code; an overstated sentence on two designs; the per-trigger rows and its "(60td)" heading; "16:30 that day"; four line numbers and a setting's name; what `keep_previous` keeps; the idea lanes' order | fixed |
| 14 | B-34's row needed a separator; FIX-049 needed its STATE row; one open question had no entry | fixed |
| Missing | A stale Nifty close can stand in silently | row added (B-19) |

## Tests and guards

No test was written (nothing here runs). The local reproduction is `m11_repro.py` (the real report and
stride code on made-up rows, from a scratch folder, network off).

`.stockai/bin/python scripts/ci/guarded_suite.py`, once, 01:31 to 01:53 IST on the staged tree: **PASS.** Main step
9,155 passed, 5 skipped, 1 xfailed (456 s); browser step 62 passed (847 s). Peak anon 1,278 MB in the main
step and 1,895 MB in the browser step (limit 2,400); no process left behind. Box check "nothing new" at the
start, before the suite and before the commit.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (54 open,
each with its STATE row), KT docs OK (no errors), the architecture map matches the code. No code changed. After the suite only this receipt and one clock time in the deep dive's mark table
changed; the guards ran again before the commit.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M11-measurement.md` | 353 / 0 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 8 / 2 (B-188 to B-193; B-20, B-34) |
| `docs/planning/PI-2026-09/HANDOFF-archive.md` | 29 / 0 |
| `docs/planning/PI-2026-09/HANDOFF.md` | 26 / 27 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 33 / 12 |
| `docs/planning/PI-2026-09/stories/FIX-049.md` | 78 / 0 |
| `docs/planning/PI-2026-09/evidence/MOD-11.md` | this receipt |

**Base revision** `92037b7`. **Diff digest** (sha256 of `git diff --cached --binary 92037b7` without this
receipt): `fc4d99e0ca0ba15863f8b111d2cea6e27d86369b0198f95e398442289b505757`.

Scratch outside the repository (git-ignored): `analysis_data/mod11-reads-1203/` (14 production reads, the two
NSE reads, the reproduction, and their outputs).
**Nothing pushed by this phase**: push pending (the window is open, 00:10 to 06:20 IST; the runner pushes after
its own full suite).

## Production

Not applicable: documents and planning records. The commit deploys with the next push.
