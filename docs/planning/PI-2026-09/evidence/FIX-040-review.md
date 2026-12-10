# FIX-040 — fresh-session review: the analyst is told a repo rate only from RBI's own word, with its date, and no rubber figure

**Verdict: accepted** at `005452f`, merged to `main` as `5dc6eeb`. No critical, high or medium
finding.

**Story:** [FIX-040](../stories/FIX-040.md), P1, decision path (facts in the input of every
verdict). **Implementation receipt:** [FIX-040-implementation.md](FIX-040-implementation.md).

## Review context

- **Fresh session** (autopilot `1203-2056-p2`, code-server, Opus 5.5 at xhigh, Thu 3 Dec 2026
  from 20:56 IST). It did not write the code or the implementation receipt; it read the card, the
  receipt, the diff, REVIEW.md and the code the change touches, nothing of the implementing chats.
- **Input verified:** baseline `8556240`, revision `005452f` (`story/FIX-040`, one commit);
  `git diff 8556240 005452f | sha256sum` = `464b15fb…9801` as the receipt states;
  `kt_manifest.py verify FIX-040-manifest.json --rev 005452f`: mismatches [], review-input
  SHA-256 `d5d81dd9…c539` as stated.
- **The merge** `5dc6eeb` differs from `005452f` only under `docs/planning/` (the implementing
  records commit `141f63f`: receipt, manifest, STATE, HANDOFF, BACKLOG B-205). No conflict.
- **Production:** not read, nothing written, pushed, deployed, run or sent. No paid call. Three
  web searches checked RBI's figure and calendar (nothing from the repository or production was
  sent).
- Box check "nothing new" at the start; the daily health line for 2 Dec was already written.

## The figure, checked against RBI [independent web reads, 3 Dec 21:00 IST]

| Fact | Setting | What RBI's pages say |
|---|---|---|
| Rate | `RBI_REPO_RATE_PCT` "5.50" | MPC minutes, rbi.org.in `prid=63839`: "increase the policy repo rate … by 25 bps to 5.50 per cent" (SDF 5.25, MSF 5.75); two news reports agree (9 Oct 2026) |
| Stance | "calibrated tightening" | the same: stance changed from neutral to calibrated tightening |
| Decision day | "2026-10-07" | the 5 to 7 Oct 2026 meeting (7 Oct a Wednesday) |
| Calendar | 8 Apr, 5 Jun, 5 Aug, 7 Oct, 4 Dec 2026, 5 Feb 2027 | RBI's 2026-27 schedule (`prid=62422`, Section 45ZI): 6-8 Apr, 3-5 Jun, 3-5 Aug, 5-7 Oct, 2-4 Dec, 3-5 Feb |

The December decision had not been announced at the time of this review (it is due Fri 4 Dec).
The shipped figure is right until then.

## Contract checked

1. **Nothing from a search reaches the stated rate.** `get_rbi_repo_rate` reads only the
   settings and `today`; `macro.py` no longer imports the search module. The line is the
   reviewed figure with its decision date or "RBI Repo Rate: unavailable (no current reviewed
   figure)", no number. The stance is the setting's text.
2. **Freshness.** Current from its decision day until the next scheduled decision day, which is
   old all day; with no later decision in the calendar, at most 70 days. A figure dated ahead of
   today, an unreadable date, calendar, rate or age, a rate outside (0, 20) or not finite, or an
   empty stance is unreadable. The settings are plain constants: no environment variable or
   `config.yaml` key can override them (`loader.cfg` is not used for them).
3. **No rubber figure.** `get_commodity_prices` has four keys; `_fetch_rubber_price_via_news`,
   its cache with the `.seconds` age bug, and the dead `RUBBER_TICKER*` settings are gone.
   Nothing else read them (searched: the only other "rubber" mentions are sector prompt wording
   and the prompt enhancer's query template, which are not figures).
4. **Status and its consumers.** A rate not told makes the macro result `stale` (old) or
   `fallback` (unreadable) with the reason; the bundle keeps the text and the news search and
   takes that status. `to_prompt_text` renders the text whatever the status. The health row:
   `section macro_context=stale`, health `degraded`. **The gate:** hollow needs fewer than one
   live section and the three essential sections decide abstention, so a stale macro can only
   move a run from `ok` to `degraded`, which `is_actionable` passes. Readers of `health`
   directly: the gate and a log line only; no open watch counts `ok` rows (STATE searched).
   `has_real_data` counts text and is unchanged. The only caller of `get_macro_result` is the
   bundle; the chat's macro context and the lens bench do not read the rate.
5. **Search spend.** Two fewer Serper searches per process window (the rate's and rubber's).

## Independent adversarial examples [local reproduction, scratch, not committed]

`tests/unit/shared/test_zz_fix040_review_scratch.py` in a detached worktree at `005452f`, using
the data-health contract's fixtures (every provider patched, no network): **9 passed**.

- **A decision-day run, end to end** (orchestrator → bundle → prompt → health row → telemetry
  row → gate). The figure is the previous decision's, today is a scheduled decision day, and every
  search answers with a 2025 "repo rate cut to 6.00%" and a "rubber rose 12.5%". The
  `## MACRO_CONTEXT` block's stated lines read "RBI Repo Rate: unavailable (no current reviewed
  figure)", hold no 6.00, 5.50 or 12.5 and no rubber line, and keep INR/USD; no search names the
  repo rate or rubber; `macro_context` is `stale` with today's date in its reason; health
  `degraded`, `essential_unusable` empty; the gate `degraded` and actionable; the telemetry row
  says `stale`.
- **The day before a decision:** the line reads "RBI Repo Rate: 5.50% | Stance: calibrated
  tightening | as of the MPC decision of <day>", the section `ok`, the run `ok`.
- **What an operator could get wrong:** the new rate copied but the date left: old ("unavailable",
  fails safe); the calendar as `date` objects: current; one date string instead of a tuple:
  unreadable; "5.50%" typed as the rate: unreadable; an empty calendar: current to 70 days, old
  on day 71.
- **The shipped setting against the real calendar:** current on 3 Dec 2026, old on 4 Dec naming
  2026-12-04.

## Tests checked

- **The story's 28 tests** spell out the expected lines and dates by hand; the search is patched
  at `news.search_serper` (counted: no call), yfinance at `macro._fetch_latest`; no real
  transport. **Against the baseline** (`8556240` with the story's file): **25 failed, 3 passed**,
  as the receipt says; on the substance the old code tells "RBI Repo Rate: 6.00% | Stance:
  accommodative" (the 2025 snippet's rate, a guessed stance). The 3 that pass check kept
  behaviour (a missing core indicator drops the section; the gate acts on a degraded macro).
- No test reads the shipped figure against today's date, so the suite does not turn red on
  4 Dec.

## Findings

| Id | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| N1 | nit | `tests/unit/test_macro_rate_fix040.py::test_shipped_setting_is_consistent` | A half-done update, the decision day moved to the new decision but the rate or stance not copied, would tell the old figure under the new date; nothing cross-checks the figure against `RBI_REPO_RATE_SOURCE` (a forgotten date fails safe: "unavailable") | Folded into [FIX-050](../stories/FIX-050.md), the 4 Dec update: the test also checks that the source quotes the rate and the stance |
| N2 | nit | `macro._rbi_setting_problem` | A decision day counts as old from midnight of the container's date (UTC: 05:30 IST), about 4.5 hours before RBI's 10:00 IST announcement, while the old figure is still right | None: the receipt names it; "unavailable" is never a wrong number |
| O1 | observation | `bundle_builder._fetch_macro_context` (news block) | The macro section's one news search (recency-bounded, each article dated `[Date: …]`) can still quote a rate an article reports; in the end-to-end case above the 2025 article sits in the news block under its date | None: news with its date, not a stated figure; the card's two figures are the section's stated values (its "What is wrong"); the receipt's self-review names it |

No critical, high or medium finding. **B-205** (the update is by hand; an off-cycle decision is
not seen; no 2027-28 calendar) stands as written, with its trigger.

## Documentation

`TECHNICAL_DESIGN.md` (section 1's gap (3); Data health: what `stale` and `fallback` mean for the
rate, and the line the analyst reads), `modules/M2-data.md` (card row, memory list, searches,
settings, failure table) and the Atlas's M2 answers describe the reviewed behaviour. This review
changed the status words of FIX-039 and FIX-040 there from "waits for its review" to "accepted
3 Dec" (section 1's row is not in the Atlas's cut: its test still passes). **No human test case:**
the line is in the analyst's input, which no screen shows; `FIX-040-W1` reads it in production.
The PDF is not rebuilt (AGENTS.md).

## Commands and results

```
# a detached worktree at 005452f
pytest -q tests/unit/test_macro_rate_fix040.py tests/unit/shared/test_data_health_contract.py \
          tests/integration/test_data_fetchers.py                                  -> 208 passed (6.9 s)
pytest -q scratch tests/unit/shared/test_zz_fix040_review_scratch.py               -> 9 passed
node --test tests/frontend/atlas_logic.test.mjs                                    -> 65 passed
check_broad_except OK (129 grandfathered); check_deletions OK (44); check_watches OK (56 open);
check_kt_docs errors []; architecture map check.py: matches
kt_manifest.py verify FIX-040-manifest.json --rev 005452f                          -> mismatches []
# a detached worktree at 8556240 with the story's test file
pytest -q tests/unit/test_macro_rate_fix040.py                                     -> 25 failed, 3 passed
# main after the merge 5dc6eeb
pytest -q <the same 3 files>                                                       -> 208 passed (9.5 s)
check_broad_except OK; architecture map check.py: matches; check_watches OK
node --test tests/frontend/atlas_logic.test.mjs (after the status words)           -> 65 passed
```

Not exercised here: the full suite (the records session's on `005452f` through the memory guard:
PASS, main 9,214 passed, 5 skipped, 1 xfailed, browser 62; the merge changes no code; the runner
runs it on the exact commit before its push); production (nothing to read before the deploy).

## Acceptance

| Card acceptance | Verdict |
|---|---|
| Step 1: a source that states the current rate with its date | Met: a reviewed setting copied from RBI's minutes, checked here against RBI's pages (rate, stance, day, calendar) |
| Step 2: the rate with its as-of date, or "unavailable"; no stance from keywords | Met: the line carries the decision date; the stance is RBI's word; tested, and traced end to end |
| Step 3: rubber removed, or from a price series | Met: removed, with its search and cache |
| Step 4: the section's status and `data_health` say when the figure is missing or old | Met: `stale` / `fallback` with the reason; health row `section macro_context=stale` |
| Snippets with an old rate, an unrelated percentage and a dated current rate: only the dated current figure, or "unavailable", reaches the prompt | Met for the section's stated figures (the story's tests; the end-to-end case here). O1: the dated news block is news, not a stated figure |
| No search-snippet percentage is presented as a rubber price change | Met |
| Fresh-session review | This review |

## Production check

**`FIX-040-W1`**, read-only, at the owner's standing word (CLAUDE.md section 9): after the first
two weekday 16:30 IST review runs from the deploy carrying `5dc6eeb` (Fri 4 and Mon 7 Dec if the
runner deploys it on 4 Dec): from 18:00 IST Mon 7 Dec 2026, deadline Thu 10 Dec. Counts only.
From `telemetry.db` (`mode=ro`), the `data_health` rows since the deploy: `macro_context`
statuses counted, and the reasons that name `RBI repo rate` (counted by text). From the day's
console logs: `[macro] RBI rate fetched live` lines (pass: none) and `[macro] RBI repo rate not
told` lines (counted). **Pass:** no live fetch and no "settings fallback" reason; before
[FIX-050](../stories/FIX-050.md)'s deploy each `macro_context` row `ok` or `stale` naming
2026-12-04; after it, `ok`. **Fail:** a rate from a search, a row `ok` whose rate is past a
decision day, or `stale` after FIX-050's deploy. A fail becomes a FIX card. If the deploy is
later, the two runs count from it and the read moves with a dated reason.

## Decision

**Accepted** at `005452f`; merged into `main` as `5dc6eeb`. FIX-040 is `done`; production
verification `pending_deployment` (the runner's next push in a job-free window, the full suite
first). **From Fri 4 Dec the shipped figure is old:** once deployed, every analysis reads
"unavailable" until RBI's 4 Dec decision is copied in and deployed. That is
[FIX-050](../stories/FIX-050.md) (new, 1 point, decision path), first in the queue from 10:30 IST
Fri 4 Dec. Follow-ups: `FIX-040-W1`; FIX-050 (with N1); B-205 as written.

## Production

**`FIX-040-W1`: passed.** Read 9 Dec 2026 (autopilot 1209-0832-p1, read-only, at the owner's standing word, CLAUDE.md section 9): data_health macro_context rows since the 5 Dec deploy: 5 Dec stale 56 (before FIX-050's deploy; the 56 'RBI repo rate not told' lines name the setting's 7 Oct decision against 4 Dec), 7 Dec ok 48, 8 Dec ok 43; console logs of 5 to 8 Dec: 'RBI rate fetched live' 0, 'not told' 0 on 6 to 8 Dec; no 'settings fallback' in health_reasons. Probe output (counts only): `analysis_data/watches-1209/` (git-ignored). Production verification: **verified**.
