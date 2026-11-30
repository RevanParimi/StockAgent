# MOD-2 — receipt: the deep dive into M2, the data layer

Lane: **light** (documents and planning records only: `docs/modules/`, three new cards, the
backlog, one KT table row; no code, setting, job or data changed; no buy, sell, size, grade,
ledger arithmetic or account access). **Accepted without a fresh-session review.** Card:
[MOD-2](../stories/MOD-2.md). Profit-path step: none directly (an owner request of 29 Nov
2026); what it found sits on **sell** and **invest**.

## Phase (1 Dec 2026)

Autopilot `1201-0154-p1`, code-server, from about 01:55 IST; **Sonnet 5.5 built, an Opus
subagent (xhigh) checked the claims** (the card). Base **`ba82bc8`**. `origin/main` was
`a1fab4c`, whose CI HANDOFF already recorded green. The box check read "nothing new". No watch
was due when the phase started (the next are ready after 06:30). `active_task` was not set
while working, a slip against AGENTS.md step 5.

## What was done

- [docs/modules/M2-data.md](../../../modules/M2-data.md), by the folder's template: all nine
  sections, each fact marked measured, read from code or inferred. README's status row links it.
- **Three cards** (medium or higher, on the decision path):
  [FIX-038](../stories/FIX-038.md) (P0, sell), [FIX-039](../stories/FIX-039.md),
  [FIX-040](../stories/FIX-040.md).
- **BACKLOG B-112 to B-118.** B-18's trigger is seen: its `AttributeError` part is in FIX-038.
- `docs/modules/DELETIONS.md`: two writes-over added (the search shadow's counters; the NSE
  field-name registry and company names). M2's three delete calls were already listed.
- `docs/TECHNICAL_DESIGN.md` section 1: one row saying what does not work as described.
- **The queue:** FIX-038 placed next, ahead of MOD-3 and the Atlas (the session's decision
  under CLAUDE.md section 2, "order"; the owner may reverse it). FIX-039 and FIX-040 after
  FIX-037, keeping the owner's 29 Nov order.

## How FIX-038 was found and checked

Reading the readers of price history showed an import of a module that does not exist
(`thesis_reviewer.py`). Fixing only that would not have worked: `compute_atr_pct` returned 0 on
yfinance's two-level columns. The advisor's `atr_pct` is nearly the same code.

1. **Local reproduction** (pandas 3.0.6, a hand-built frame of the real shape): `atr_pct` 0.0
   against 6.0 on one level; `peak_close_since` None against 100.0; `purchase_stop` (0, 0)
   against (6.0, 18.0); the volume ratio raises `TypeError`; `get_seasonal_pattern` raises on
   one row.
2. **Production versions:** pandas 3.1.1, yfinance 1.3.0, numpy 2.4.6. A pure-pandas copy of
   the advisor's steps raised `TypeError` there too.
3. **Production records** (the card's "Measured" list).
4. The four callers import the same function, and nothing flattens the columns. The Opus check
   searched again for any such path and found none.

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `e394416a` (commit `a1fab4c`), about 03:55 to 04:30
IST. Scripts and their saved output are local and git-ignored in
`analysis_data/mod2-reads-1201/` (`m2_probe.py`, `m2_probe2.py` to `m2_probe18.py`; `out/`),
plus a few one-line reads (console-archive lines for the repo rate; `railway status`;
`GET /health`, 200).

- They printed versions, setting values that are not secrets, whether named variables are set
  (never a value), file sizes, counts, dates, public market data and tickers of the managed
  list's forecasts. For holdings, advice rows and cases: counts and percentages. **One slip:**
  the first run of probe 14 printed eight of the cases' gap sentences, each with a price level
  (no stock, no account). Nothing of it is in a tracked file.
- Each script switches logging off first and imports no product module (B-41). SQLite was
  opened `mode=ro`. Nothing was written, deleted, sent or spent. The `/health` request wrote
  the usual access line.
- Estimates are marked where used: ATR figures from NSE's daily files, which are unadjusted.

Off production: the saved Railway logs on this box (`analysis_data/railway-logs/`) for the
repo-rate values.

## The Opus check (subagent, xhigh): accept after fixes

It had no production access and edited nothing in the repository (its scratch files are in the
session's scratch folder). Its brief carried the box's 100-thread limit. It tried to disprove
FIX-038 and could not: it reproduced the readers, found the reader table complete, showed why
"every stop 12.0" has no other explanation, and checked the cost example. Every measured figure
it compared matched the saved output; its recount of the repo rates matched. Findings, all
acted on after checking each against the code or a new read:

| # | Finding | Done |
|---|---|---|
| 1 | "No forecast was found made after 15:35" could not find one: an envelope stores only the date | claim removed (deep dive, B-113) |
| 2 | "2 would not have happened" had not checked other sell reasons on the rows | re-read: the stop was the only reason on both; worded as advice rows, sales not read |
| 3 | FIX-038 missed what a fix could set off: a false trailing sale around a bonus, lower forecast confidence from a real ATR, and the cap bucket always "mid" | new section and acceptance lines |
| 4 | "Most were wrong" did not follow for the repo rate; "two processes" was not shown | reworded: at least three of the four values if the rate did not move; one deploy, 16:30 to 16:35 |
| 5 | The split of the close disagreements matched later sessions too | re-read with sessions up to the log's day: 33 earlier closes (31 the one before), 50 none, 1 NSE value unmatched |
| 6 | A function name that does not exist; "up to 3 searches" is not a cap; two check commands | fixed |
| — | Could be clearer: the one-row crash is a separate fault; 125 "asked for" a cut; the shelf level still works for a holding with no case; the signal's weight was 17.6% that week and its net buyers were lifted; 45 deep dives, not 20; KT's section numbers | fixed |

The fixes were **not** sent back to Opus.

## Not verified

The pandas version production ran from July to October (rows with a wider designed stop appear
in each month, and no graded day ever carried a volume ratio, which fits pandas 3 throughout);
whether the six stop rows became sales; NSE's 70-row cap (inferred from the cache); RBI's real
rate; how often the rubber line was wrong; what the fixes would change in forecasts (FIX-038's
replay). No test was written: nothing runs.

## Tests and guards

`.stockai/bin/python scripts/ci/guarded_suite.py`, 04:31 to 04:54 IST, on the staged tree
`46faa8d6` (this receipt's results were filled in afterwards): **PASS.** Main step 8,967
passed, 5 skipped, 1 xfailed; browser step 62 passed. Peak anon 1,746 MB (limit 2,400);
838 MB at the start; no process left behind; box check "nothing new" before and after.

Guards on the staged tree: broad-except OK (134 grandfathered), deletions OK (44 listed),
watches OK (46 open), architecture map matches the code, KT docs check no errors, nothing
left for `archive_done_tasks.py`.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M2-data.md` (new) | 313 / 0 |
| `docs/planning/PI-2026-09/stories/FIX-038.md`, `FIX-039.md`, `FIX-040.md` (new) | 117, 59, 68 / 0 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 8 / 1 |
| `docs/modules/DELETIONS.md` | 2 / 0 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/TECHNICAL_DESIGN.md` | 1 / 0 |
| `HANDOFF.md`, `HANDOFF-archive.md` (the MOD-1 bullet moved) | 38 / 38, 6 / 0 |
| `STATE.json`, `STATE-tasks-archive.json` | 28 / 4, 7 / 0 |

**Diff digest** (sha256 of `git diff --cached --binary ba82bc8` without this receipt):
`bd2c721c3f1518d52d11f5f0f7311f1cd87f72ae3e334bee881eb927926e152f`

## Production

Not applicable: documents only. The commit deploys with the next window's push (2 Dec 00:10 IST
at the earliest), with the other waiting commits.
