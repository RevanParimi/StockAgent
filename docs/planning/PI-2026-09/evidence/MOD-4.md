# MOD-4 — receipt: the deep dive into M4, the learning loop

Lane: **light** (documents and planning records only: `docs/modules/`, two new cards, the
backlog, two corrected KT sentences; no code, setting, job or data changed; no buy, sell,
size, grade, ledger arithmetic or account access). **Accepted without a fresh-session
review.** Card: [MOD-4](../stories/MOD-4.md). Profit-path step: none directly (an owner
request of 29 Nov 2026); what it found sits on **invest** and **sell**.

## Phase (1 Dec 2026)

Autopilot `1201-0946-p5`, code-server, from 09:46 IST; **Sonnet 5.5 built, an Opus
subagent checked the claims** (the card). Base **`1d4d517`**. `origin/main` was `a1fab4c`,
whose CI HANDOFF already recorded green. The box check read "nothing new" at the start and
before the suite; the health line for 30 Nov was already there. The week's Sunday watch
report was already recorded. The watches HANDOFF names as not yet read stay unread: they
are not this phase's.

## What was done

- [docs/modules/M4-learning.md](../../../modules/M4-learning.md), by the folder's
  template: all nine sections, each fact marked measured, read from code, reproduced or
  inferred. README's status row links it.
- **Two cards** (decision path): [FIX-044](../stories/FIX-044.md) (a review of an older
  day, run after a newer one, moves the market regime) and
  [FIX-045](../stories/FIX-045.md) (the analyst's dossier digest drops guidance and recent
  observations). Both queued after FIX-043, keeping the owner's 29 Nov order.
- **Why cards, not backlog entries:** both sit on the decision path and their triggers are
  ordinary events (a restart; any long dossier). Neither has been traced to a wrong
  decision. FIX-044 is rare. The Opus check found the card for it "defensible".
- **BACKLOG B-131 to B-140.** Met and already listed: B-49, B-101, B-104, B-121, B-130,
  audit AUD-068 (now B-139, with a measurement) and SA-015's routed input I1 (in B-138).
- `docs/modules/DELETIONS.md`: what the learning loop's models are shown is never written.
  Every M4 delete and write-over found was already listed there.
- `docs/TECHNICAL_DESIGN.md`: two sentences said a stock without a month-start forecast
  gets no reviews; its reviews use last month's rows while they last
  (`daily_review.py:109-138`). Its ADDs do stay blocked (`advisor.py`, the envelope read).

## Local reproductions (build box)

Real classes, `PREDICTION_DATA_DIR` in the session's scratch folder, no model or network
call. `git status` showed no new change after them.

- **Regime:** three older calm days lift RISK_OFF; one older crisis day enters
  MACRO_CRISIS; stock-by-stock re-reads of two days lift RISK_OFF two sessions early (the
  card's example, run end to end); one stock's whole-month walk ends on the true label.
- **Digest:** a dossier with eight long signatures gives 681 of 1,500 characters: business
  summary and thesis only.

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `e394416a` (commit `a1fab4c`), about 09:50 to
10:20 IST, then section 8's five commands as written. Fifteen scripts and their output:
`analysis_data/mod4-reads-1201/` (`m4_probe1.py` to `m4_probe15.py`, `out/`). Also counts
from Railway's saved logs of 30 Oct to 30 Nov, already on the box.

- They printed counts, sizes, dates, sector and section names, regime and verdict words,
  version numbers and the values of non-secret settings. **No ticker, price, record text
  or user id was printed** (the saved outputs were scanned for symbols).
- Each read files or opened SQLite `mode=ro`, imported no product module (B-41; probe 6
  imported the third-party `nse` package only) and ran under `python -B`. Nothing was
  written, deleted, sent to anyone or spent.
- **Corrected by later reads:** probe 5 filtered forecast history by NORMAL; probe 13
  showed the 1 Dec run read RISK_ON for 41 of 42, and probe 14 redid the comparison (below).

## The Opus check (subagent): accept after fixes

It had no production access and edited nothing under the project. Its brief carried the
box's 100-thread limit. It found no made-up figure. It tried to disprove both cards; both
faults held. Each finding was checked against the code, a saved output or a new run before
acting.

| # | Finding | Done |
|---|---|---|
| 1 | **FIX-044's worked example was wrong:** one stock's whole walk re-reads the severe days and ends on the true label; the harm needs an older day read after a newer one | reproduced; the card and deep dive rewritten around the real cases, with how rare it is |
| 2 | A month's first session is re-reviewed at any first start (its entry is filed in last month's log); B-138 repeats SA-015's I1 | confirmed in code; added to FIX-044 and B-138, which cites it |
| 3 | The dossier is the last of ten bundle sections and the bundle is cut at 18,000 characters, so a digest fix alone may change nothing; counts included dossiers never read | confirmed (`bundle_builder.py:204-224`; how often the cap binds is not measured); new step and acceptance on the final prompt; counts redone for the 34 readable dossiers (probe 15) |
| 4 | The dossier reaches selling through the case's invalidation price | **not taken as put:** code sets that price from the shelf idea (`cases.py`, `entry_levels`). The table now names the path that exists: the analyst's SELL verdict, which the sell rule reads |
| 5 | The 20 "regime input did not answer" warnings were self-heal reads of 2 and 3 Nov, not 26 and 27 Nov inputs | confirmed in the saved logs; corrected, and used as evidence that production wrote older days |
| 6 | The paper rows' date range was wrong (the probe printed only the last 8 dates) | probe 13: all 33 on Saturdays, **25 Jul** to 28 Nov |
| 7 | "14 negative" assumed the NORMAL filter | probes 13 and 14: under RISK_ON 10 negative, and **the BUY difference I had reported (+3.0% against +4.4%) disappears: both +3.0%**. Withdrawn everywhere |
| 8 | The calm label depends on which stock is reviewed first; a forecast filters history by the raw label | added to the deep dive and B-131 |
| 9 | A settings key, a missing deployment switch, and the withheld-forecast row | fixed, with the two KT sentences |
| 10 | FIX-044 missed the command-line callers and a stored future day | added to the card (step 2) |

The fixes were **not** sent back to Opus.

## Not verified

How a score or verdict would change with the whole dossier; how often the 18,000-character
cap cuts the dossier; whether an older-day review has ever moved a label in production
(the saved logs start 30 Oct and show calm labels only); why the pre-open reading in the
off-market files is empty; why 15 stocks had no forecast row on 27 Nov (inferred); what a
thesis review would have said had its answer not been cut. No test was written: nothing
runs.

## Tests and guards

`.stockai/bin/python scripts/ci/guarded_suite.py`, 10:29 to 10:50 IST, on the staged tree
`c1b6dc86` (this receipt's results were filled in afterwards): **PASS.** Main step 8,994
passed, 5 skipped, 1 xfailed; browser step 62 passed. Peak anon 1,893 MB (limit 2,400);
948 MB at the start, 882 MB just after; no process left behind; box check "nothing new"
before and after.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches
OK (47 open), architecture map matches the code, KT docs check no errors, nothing left for
`archive_done_tasks.py`.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/TECHNICAL_DESIGN.md` | 5 / 3 |
| `docs/modules/DELETIONS.md` | 6 / 0 |
| `docs/modules/M4-learning.md` | 426 / 0 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 10 / 0 |
| `docs/planning/PI-2026-09/HANDOFF-archive.md` | 8 / 0 |
| `docs/planning/PI-2026-09/HANDOFF.md` | 11 / 12 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 27 / 4 |
| `docs/planning/PI-2026-09/stories/FIX-044.md` | 93 / 0 |
| `docs/planning/PI-2026-09/stories/FIX-045.md` | 85 / 0 |

**Diff digest** (sha256 of `git diff --cached --binary 1d4d517` without this receipt):
`181a803ee57b2fad36bc59c041a405bd90f6bee2e87c2b4bc773c6bc7a90130d`

## Production

Not applicable: documents only. The commit deploys with the next window's push (2 Dec 00:10
IST at the earliest), with the other waiting commits.
