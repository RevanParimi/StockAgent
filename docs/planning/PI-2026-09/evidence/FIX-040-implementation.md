# FIX-040 — implementation receipt: the analyst is told a repo rate only from RBI's own word, with its date, and no rubber figure

**Story:** [FIX-040](../stories/FIX-040.md), P1, found by [MOD-2](MOD-2.md) (1 Dec 2026).
Profit-path step: **invest** (a fact in the input of every verdict, whose score decides what is
bought).

**Lane: decision path** (the card's: facts in the input of every verdict). **Status after this
phase: `review_required`.** The next fresh conversation performs the hard review from
`REVIEW.md`; this phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1203-1349-p6`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026
  from 13:49 IST). Baseline **`8556240`** (`main`). **Revision for review: `005452f`** on
  `story/FIX-040` (local only, one commit). Only a fresh review's acceptance merges it.
  The phase was cut at the usage limit after the commit (about 14:00 IST), before its records and
  before the full suite's result was read.
- **Records** (autopilot `1203-2028-p1`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026 from
  20:28 IST), finishing the same phase: re-verified the diff digest and the manifest against
  `005452f` (both as below), re-ran the full suite on it through the memory guard, and wrote this
  receipt, the manifest, STATE, HANDOFF and BACKLOG B-205 on `main`. No code changed.
- **Production:** not read, nothing written, pushed, deployed, run or sent. No paid call. Step 1
  read RBI's public pages (two web searches limited to rbi.org.in, one page read); nothing from
  production or the repository was sent.
- Box check "nothing new" at the start of both sessions; the daily health line for 2 Dec was
  already written.

## Step 1: a source that states the rate with its date [RBI's own pages, 3 Dec]

The card allows RBI's pages or "a reviewed setting updated after each policy meeting". Reading
RBI's site from production is untested (its reachability from Railway was not probed), so the
figure is a **reviewed setting**, copied from RBI's own press releases:

| Fact | RBI's words | Where |
|---|---|---|
| Rate | "the MPC voted unanimously to increase the policy repo rate under the liquidity adjustment facility (LAF) by 25 bps to 5.50 per cent" | Minutes of the MPC meeting of 5 to 7 Oct 2026, press release 2026-2027/1361, 21 Oct 2026 (rbi.org.in, `prid=63839`) |
| Stance | "The MPC also decided to change the stance to calibrated tightening." | the same |
| Decision day | the 63rd meeting, 5 to 7 October 2026: decided 7 Oct | the same |
| Calendar 2026-27 | 6 to 8 Apr, 3 to 5 Jun, 3 to 5 Aug, 5 to 7 Oct, **2 to 4 Dec 2026**, 3 to 5 Feb 2027 | RBI press release of 23 Mar 2026 (Section 45ZI); RBI's MPC page |

**What production was told [measured by MOD-2, compared here]:** since 7 Oct the rate is 5.50%.
Of the 27 live fetches of 31 Oct to 30 Nov, the 20 that said 5.5% had the right number (their
stance came from keywords); 5.25% (4, "accommodative"), 6% (2) and 5.75% (1) were wrong, and so
was the constant (5.25%, "neutral") the 96 analyses since 1 Nov got.

**The December decision is due Fri 4 Dec 2026**, the day after this phase. From that day the
shipped figure is old by the rule below and the analyst would read "unavailable" until the
figure is updated (see "Before merging").

## Step 2 to 4: what was built

| Where | Change |
|---|---|
| `settings/base.py` | `RBI_REPO_RATE_PCT` "5.50", `RBI_REPO_RATE_STANCE` "calibrated tightening", `RBI_REPO_RATE_DATE` "2026-10-07" (was 5.25, neutral, 7 Feb 2026), new `RBI_REPO_RATE_SOURCE` (the press release), `RBI_MPC_DECISION_DATES` (RBI's 2026-27 decision days), `RBI_REPO_RATE_MAX_AGE_DAYS` 70. The dead `RUBBER_TICKER` and `RUBBER_TICKER_FALLBACKS` are removed (nothing read them) |
| `macro._rbi_setting_problem` | Pure rule: the figure is **current** from its decision day until the next scheduled decision day, which already counts as **old** (RBI announces in the morning); with no later decision in the calendar, it is current for at most 70 days. A rate that is not a finite number between 0 and 20, an empty stance, an unreadable date or calendar, or a date after today is **unreadable** |
| `macro.get_rbi_repo_rate` | Returns the reviewed figure with `as_of` and `source`, or `status` old/unreadable with the reason; then logs `[macro] RBI repo rate not told: <reason>` (WARNING, so the error backlog groups it). **No search, no cache, no stance from keywords** |
| `macro._format_macro` | The line reads `RBI Repo Rate: 5.50% \| Stance: calibrated tightening \| as of the MPC decision of 2026-10-07`, or `RBI Repo Rate: unavailable (no current reviewed figure)` with no number. **The rubber line is removed** |
| `macro.get_commodity_prices` | No rubber entry; `_fetch_rubber_price_via_news` and its 4-hour cache (with its `.seconds` age bug) are removed |
| `macro.get_macro_result` | `ok` with no reason when the rate is told; **`stale`** (old) or **`fallback`** (unreadable) with `RBI repo rate unavailable: <reason>`; a missing core indicator is still `empty` |
| `bundle_builder._fetch_macro_context` | A `stale` or `fallback` macro result keeps its text (INR, crude, steel, aluminium) and the news search, and the section takes that status; only a core indicator missing still makes the section `unavailable` |

**What it does to a verdict's gate [code inspection, tested]:** macro context is not an essential
section, so a `stale` or `fallback` macro makes the health row `degraded` and the decision gate
`degraded`, which `is_actionable` treats as actionable: an out-of-date rate never stops a buy.
The rate's text is what changes in the analyst's input. **Searches:** two fewer Serper searches a
cache window (the rate's and rubber's).

## Before merging (for the review)

The shipped figure is RBI's 7 Oct decision. If the review runs after RBI announces the 4 Dec
decision, copy that decision (rate, stance, day, press release) into `RBI_REPO_RATE_*` and
`RBI_REPO_RATE_SOURCE` on the branch first; otherwise every analysis after the deploy reads
"unavailable", the macro section `stale`. `test_shipped_setting_is_consistent` checks that the
day is in the calendar and the figure is current on it.

**Records phase, 3 Dec 20:28 IST:** RBI had not yet announced. A review that accepts before the
announcement can merge the 7 Oct figure as it is: the figure is right until then, and a deploy
after it reads "unavailable" (never a wrong number), with the decision gate still actionable,
until the 4 Dec decision is copied in and deployed (B-205). The tests pin every date relative to
the day they run (none reads the shipped figure against today), so the suite does not turn red
on 4 Dec.

## Tests [local reproduction]

- **New:** `tests/unit/test_macro_rate_fix040.py`, **28 tests**, written from the card and RBI's
  calendar with the expected lines and dates spelled out. The card's acceptance: every search
  returns three snippets (an old rate, 6.00% in 2025; an unrelated 12.5% and 4.1%; a dated
  current 5.50%); only the reviewed figure with its date, or "unavailable" with no number,
  reaches the text, with a reviewed figure that differs from the snippet's 5.50% too; no search
  is made; no rubber entry or line. The calendar rule (its own decision day, the day before and
  the day of the next decision, later days naming the latest decision passed, a figure dated
  ahead, 70 against 71 days when the calendar ends, an off-calendar decision); eight unusable
  settings and a missing one; the shipped setting's consistency. The section: `stale` keeps the
  text and the news; `ok` when current; a missing core indicator still drops it; the health row
  names `section macro_context=stale` (and `fallback`) and the gate stays actionable.
- **On the baseline `8556240`** (a detached worktree of it, the same file): **25 of 28 fail**. On
  the substance: the old code tells **`RBI Repo Rate: 6.00% | Stance: accommodative`**, the 2025
  snippet's rate with a guessed stance, and its text holds the rubber line; the calendar tests
  fail on the missing `today` argument. The 3 that pass check behaviour kept on purpose (a
  missing core indicator drops the section; the gate is actionable on a degraded macro).
- **Changed:** `tests/unit/shared/test_data_health_contract.py` (its market fixture pins a
  reviewed rate current on the day the suite runs, instead of the rubber stub and the rate
  cache); `tests/integration/test_data_fetchers.py` (the shipped figure is told on its own
  decision day, whatever day the suite runs).
- **Near the change:** the new file, the data-health contract and record tests, the fetcher
  integration tests and the lens tests: **467 passed**. The Atlas's logic tests (node): **65
  passed**.
- **Guards:** broad-except OK (129 grandfathered; three entries of removed code dropped from
  the baseline), deletions OK (44 listed), watches OK (56 open), docs check no errors;
  architecture map regenerated (`model.json`: `macro.py` no longer imports `news.py`; line
  counts; `TREES.md`: the stamp), the Atlas rebuilt (`atlas.html`).
- **Full suite** (`scripts/ci/guarded_suite.py`) on `005452f`, run in the records session
  (3 Dec, 20:29 to 20:55 IST): **PASS**, main step 9,214 passed, 5 skipped, 1 xfailed (486 s,
  peak anon 1,366 MB); browser step 62 passed (1,039 s, peak anon 1,918 MB); no process left
  behind. The implementing session's run on the same commit was not read before the cut.

## Documents

`docs/TECHNICAL_DESIGN.md` (section 1's gap (3): fixed in the code, not deployed; Data health:
what `stale` and `fallback` mean for the rate, and how it is told), `docs/modules/M2-data.md`
(the card row, the in-memory list, the searches, the settings and the failure table, each marked
not deployed), the Atlas's M2 answers on the repo rate (where it comes from; what the analyst
reads after a decision day), and BACKLOG **B-205** (new, written on `main` with these records;
the branch does not touch BACKLOG, so its merge stays clean). The PDF is not rebuilt (AGENTS.md).

## Self-review [code inspection; not the fresh review]

- **Nothing from a search reaches the rate's line.** `macro.py` no longer imports the search
  module (the map's import edge is gone); the line is built from the setting or the fixed
  "unavailable" text.
- **The macro news block still carries news text** (one search, `qdr` bounded, dated
  `[Date: ...]` per article, under its own heading): an article can quote an old rate as news.
  The card's figures are the section's stated values; the news block is not changed here.
- **The decision day counts as old all day**, though RBI announces at about 10:00 IST: before
  that the old figure would still be right. Production's date is UTC; RBI's announcement falls
  on the same UTC date.
- **An off-cycle decision is not seen** (it is not in the calendar); the 70-day bound covers only
  a calendar that runs out. B-205.
- **The update is by hand** after each decision (next 4 Dec 2026, then 5 Feb 2027; RBI's 2027-28
  calendar is not yet in the setting). Until it deploys, the analyst reads "unavailable" and a
  warning is logged per analysis, which the error backlog groups into one issue. B-205.
- **Health changes from `ok` to `degraded`** on rows whose rate is not told. Every reader of the
  gate uses `is_actionable` (degraded passes): the shelf, the advisor, forecasts, exits, the
  daily review. No open watch counts `ok` rows.
- **`get_macro_context`** (no caller, B-8) keeps its signature and raises as before on a missing
  core indicator.

## Review input

- Baseline `8556240`, revision `005452f` (`story/FIX-040`, local only, one commit).
- `git diff 8556240 005452f | sha256sum` = `464b15fb425b766ac5632e62a74fac635ccfbf39ebadae3b0f1faa7bae189801` (13 files, +453 −213).
- Manifest [FIX-040-manifest.json](FIX-040-manifest.json) (per file, git blob and SHA-256):
  review-input SHA-256 `d5d81dd9b5e4aad797c462d97dae78346e1e61852306da6028c4f9889c77d539`;
  `kt_manifest.py verify … --rev 005452f`: mismatches [].

## Production watch (proposed, added with acceptance)

`FIX-040-W1`, read-only, from the first weekday 16:30 IST review run after the deploy, for 2
such days: counts only. From `telemetry.db` (`mode=ro`), the `data_health` rows since the deploy:
`macro_context` statuses counted, and the reasons that name `RBI repo rate` (counted by text).
From `data/logs/console/<day>.log.gz` (M2 deep dive, probe 5): `[macro] RBI rate fetched live`
lines (pass: none) and `[macro] RBI repo rate not told` lines (counted). Pass: no live fetch and
no "settings fallback" reason; each `macro_context` row `ok`, or `stale` naming the decision day
that has passed (then the figure is updated, B-205). Fail: a rate from a search, or a section
`ok` whose rate is past a decision day.
