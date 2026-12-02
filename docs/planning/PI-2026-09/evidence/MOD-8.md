# MOD-8 — receipt: the deep dive into M8, IPO

Lane: **light** (documents and planning records only: `docs/modules/`, the backlog, the module README's
status row; no code, setting, job or data changed; no buy, sell, size, grade, ledger arithmetic or account
write). **Accepted without a fresh-session review.** Card: [MOD-8](../stories/MOD-8.md). Profit-path step:
none directly (an owner request of 29 Nov 2026); what it found sits on the **dark research verdict** (the
IPO gate's input) and on **measure** (the feed's own record).

## Phase (2 Dec 2026)

Autopilot `1202-1447-p1`, code-server, from about 14:47 IST; **Sonnet 5.5 built, an Opus subagent checked the
claims** (the card). Base **`9d9f14f`**; `origin/main` was `040f217`, an ancestor of the base, so nothing to
rebase (14 commits unpushed with this one). The box check read "nothing new" at the start. It is outside the
push window, so **push pending (next window 00:10 IST)**.

## What was done

- [docs/modules/M8-ipo.md](../../../modules/M8-ipo.md), by the folder's template: all nine sections, each
  fact marked measured, read from code, reproduced or inferred. README's status row links it.
- **BACKLOG B-167 to B-171** (below). No card: every finding is latent or dark.
- `docs/modules/DELETIONS.md`: one sentence added to the caches row: the refresh never re-reads a closed
  issue's ladder, the ledger keeps the last reading. Nothing in M8 was missing from LOG-2's list. (I first
  changed two cites to today's lines; that table's numbers are those of step A, so they were put back.)
- HANDOFF.md's current section and STATE.json (MOD-8 done, `next_task` MOD-9, `next_phase`).

## What it found

| Entry | Finding | Evidence |
|---|---|---|
| **B-167** | A dead NSE feed, a failed sweep or a lost ladder raises no IPO alert (only the generic error-backlog notice and LLM alerts exist): `refresh_ipo_cache` stamps `fetched_at` now even when all three NSE calls failed, so `ipo_cache_fresh` stays satisfied (**reproduced**); neither IPO job calls an ops alert; `ipo_signals_accruing` passes on any old snapshot; a missed T-1 sweep cannot be made up | code `ipo.py:327-332`, `:379-383`, `checks.py:535-564`, `:652-654`, `scheduler.py:696-706`, `:838-905`; the build-box repro; 7 stale-cache warnings (18 Jul to 19 Sep, Saturdays) and 28 `_req` ladder failures (21 to 23 Sep) in `app_logs` |
| **B-168** | 10 of 31 issues never get a post-close verdict (the row the gate counts); **the last one was written 3 Nov and none of the 3 closes since got one**: the sweep reads only the cache, NSE's `past` list has no issue dates, and a closed issue that has left `current` is skipped as `no_close_date`; the final book is in the ledger and can be re-read per symbol, so the rows can be rebuilt [I] | the verdict store (21 keys evidenced, 10 T-1-only), the cache (0 of 73 `past` rows dated), the saved scheduler lines of 20 to 24 Nov and 30 Nov to 1 Dec, code `deep_dive.py:25-29`, `:127-178` |
| **B-169** | The audit lane cannot grade an IPO at 126 or 252 days on production: no spine on the volume, and the cache forgets a listing after 120 days (late January 2027, before the first 126-day grade, late March); the lane's own day-1 row already keeps the date and issue price | `data/ipo/` listing, the cache's listing ages (oldest 112 days), code `listing.py:109-121`, `outcomes.py:526-533` |
| **B-170** | Index legs production never fills: 0 of 207 ledger ladders carry a QIB sub-row multiple (NSE gives a bid quantity and a blank multiple, by construction), 0 of 267 a GMP or news-volume figure, `peer_pe_discount` 1 of 51, `revenue_growth` missing in 22; the Substance index and quadrant are empty in 22 of 51 rows | the ledger and the verdict store, code `ipo_bids.py:75-83`, `ipo_gmp.py:192` (no caller), `hype.py`, `substance.py` |
| **B-171** | The 180-day pre-IPO lock-in flag cannot fire: the tracker looks back 200 days, the cache holds 120 | code `ipo_tracker.py:151-185`, `ipo.py:29`, the cache |

Also measured and recorded in the deep dive: the ledger holds 267 readings of 68 issues since 18 Aug (0
unparseable); the verdict store 51 rows for 31 issues since 24 Sep (44 narrated by the model, 7 by the
template); 505 extraction and 51 narration calls, all on `deepseek/deepseek-v4-flash`, the 36 failures all on
22 Oct (the provider's "User not found.", the same incident as M7's); the audit's IPO lane holds 79 rows for
29 issues, with 9 right and 5 wrong at the listing-day horizon; no IPO warning since 22 Nov; `ipo_history.jsonl`
is not on the volume; one evidenced issue is on none of NSE's lists 33 days after its close; one file
(`manual_capture_2026-08-13.json`) is an orphan no code names.

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `b8643fd5` (commit `040f217`), 2 Dec 2026 about 14:55 to 15:15
IST: five probes and the nine section 8 checks, plus counts from the console archive and Railway's saved logs
of 30 Oct to 30 Nov. Scripts and outputs: `analysis_data/mod8-reads-1202/` (`m8_probe1.py` to
`m8_probe5.py`, `m8_checks.sh`, `out/`).

- They printed counts, sizes, dates, hours, status words and setting or variable **names**. No company
  name, price, money figure, user id or note text was printed. **One 3-letter symbol did appear** in the
  warning lines of probe 3 (my mask caught symbols of four or more characters): the Opus check found it. It
  was redacted from the saved output (git-ignored, on the build box) and is in no file of this story; the
  masks should be widened to two characters before the next run. The Railway variable list was filtered
  to the names `TAVILY`, `SERPER`, `IPO`, `LLM_MODEL` before printing (values never left the pipe).
- Each read files or opened SQLite `mode=ro`, imported no product module (B-41) and ran under `python -B`
  with logging off. Nothing was written, deleted, sent or spent: no NSE call, no search, no model call.
- Probe 3's first run stopped at a syntax error in the script (an f-string with a backslash) before reading
  anything; the corrected script was run at once.
- **Corrected on the way:** my first reading of the 10 T-1-only issues was "NSE keeps no row at all"; probe 5
  showed the newest one **is** on `past`, without issue dates or a listing date, which is why the sweep
  skips it (`no_close_date`).

## The Opus check (fresh subagent, general-purpose, model opus, effort xhigh; no production access; the 100-thread rule was in its brief)

Verdict: **accept after fixes**; 12 findings, all fixed in this commit; the fixes were not sent back to it.
It confirmed the mechanisms (a)(b)(d)(f)(g), re-ran the repro (passes), recomputed every [M] number and date,
found all five probe scripts read-only, and judged the T-1 and post-close count derivation sound.

| # | Finding | What I did |
|---|---|---|
| 1 | The gate figures were called "excess" and "a different measure" from `short_cohorts`: at day 1 the lane's benchmark leg is 0 (`outcomes.py:544`, `benchmark.py:178-183`), so it is the same measure (listing-day return on the issue price) | fixed in section 9 (strong 4 of 4 at or above the issue price; weak 5 of 10 below it, history 34% positive) and a note that the later horizons mix bases |
| 2 | B-168 understated: the last post-close row is 3 Nov, all 3 closes since missed; 20 and 23 Nov measured, not inferred | fixed, with the 30 Oct counter-case; the seven older cases are said to predate the logs |
| 3 | "Nothing alerts" is wrong: warnings reach the error-backlog notice, model failures the LLM alerts | fixed in point 4, section 7, B-167 ("no IPO-specific alert") |
| 4 | A missed T-1 sweep was "not seen": one issue has a post-close row and no T-1 row (23 Sep) | fixed [I] |
| 5 | "Final ladder cannot be fetched again" is wrong: `/api/ipo-detail` serves listed symbols (`ipo_backfill.py:213-217`) | fixed in point 2, section 4, B-168; the DELETIONS sentence kept (its wording was right) |
| 6 | "Reaches money: nothing" overstated: the `past` list feeds M6's IPO slots | fixed in Read this first, the table, HANDOFF |
| 7 | DELETIONS cites are step-A numbers; my "stale" correction was wrong | reverted to :181/:204, section 4 reworded |
| 8 | B-170 understated: sub-rows carry a bid quantity and a blank multiple, so `mutual_fund_x` is dark by construction; fii/dom_fi are not index legs; the leg count was wrong | fixed in point 5, section 9, B-170 (the open question becomes a choice, not a read) |
| 9 | Privacy: one 3-letter symbol in a saved probe output; the doc's line said none | redacted, the statement corrected here and in the doc, mask note added to section 8 |
| 10 | Stale cites and smaller facts (outcomes, discovery, scheduler ranges; over-cap list; `POST /discovery/run` starts a refresh; row size; MB vs KiB; 60 rows are probably empty opening books; the lane has no reader; lock-in flags are brief-only; post-close fires every evening; the diff list; "none replaced" unmeasured) | all fixed |
| 11 | Section 6 lacked the missing-key column (README asks for it) | added |
| 12 | B-169 fix: the lane's day-1 row already keeps the date and price | added as the cheaper option |

Not verified by it: the Railway variable names, the deploy id and live time, anything from a live NSE payload.

## Tests and guards

No test was written: nothing here runs; the findings are BACKLOG entries.

`.stockai/bin/python scripts/ci/guarded_suite.py`, about 15:25 to 15:50 IST, on the staged tree (this
receipt's results were filled in afterwards): **PASS.** Main step 9,155 passed, 5 skipped, 1 xfailed (397 s);
browser step 62 passed (889 s). Peak anon 1,219 MB in the main step and 1,882 MB in the browser step (limit
2,400); no process left behind. Box check "nothing new" at the start, before the suite and after it.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (54
open, each with its STATE row), KT docs OK (no broken link), the architecture map matches the code. Code
changed: none (`git diff --cached --stat` lists documents and planning records only). Besides the Opus
check, the claims were also checked by me against the code line by line where the Opus check disagreed
(findings 1, 5, 7, 8 and 10) before any fix.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M8-ipo.md` | 254 / 0 |
| `docs/modules/DELETIONS.md` | 1 / 1 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 5 / 0 |
| `docs/planning/PI-2026-09/HANDOFF.md` | 23 / 23 |
| `docs/planning/PI-2026-09/HANDOFF-archive.md` | 10 / 0 (FIX-046, FIX-038 and LOG-2's entries moved word for word) |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 10 / 11 |
| `docs/planning/PI-2026-09/evidence/MOD-8.md` | this receipt |

**Base revision** `9d9f14f`. **Diff digest** (sha256 of `git diff --cached --binary 9d9f14f` without this
receipt): `279e38563ebb61021b9a19c54540d797529bf1871685a017dbc31abdde5c056c`.

Scratch outside the repository (git-ignored): `analysis_data/mod8-reads-1202/` (5 probes, the nine checks,
their outputs). **Nothing pushed**: push pending (next window 00:10 IST, 3 Dec).

## Production

Not applicable: documents only. The commit deploys with the next window's push (3 Dec 00:10 IST at the
earliest), with the other waiting commits.
