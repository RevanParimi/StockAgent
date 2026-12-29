# PR-024 — an independent challenge to every BUY (receipt; accepted and merged 29 Dec 2026 as `0165e3e5`: [review](PR-024-review.md))

Lane: **decision path** (the card: it can lower a conviction; built as shadow only). Autopilot 1228-0829-p29 (Opus 5.6, 28 Dec 2026)
read the code and wrote this design, then reached its context budget: **no code is written**. The building session checks it
against the code, builds on `story/PR-024`, adds its tests and results here, and stops at `review_required`.

## The card's first step: is there a second pass today?

No, as of `aeb4904e` [code]. One analyst call writes the scores and the risks (`unified_analyst.py`), the aggregator sums them up, and
nothing a risk says lowers the score. The bare judge (PR-017) is a plain BUY or SKIP; the second run (PR-025) asks the same question
again. Neither argues against the buy. PR-023's red flags do not exist yet, so a hard fact is a filing or a reported number.

## Design

**New module `core/discovery/challenge.py`**, shaped like `second_run.py` (cap, time limit, drawn by reference, never raises).

- **Which dives:** those the shelf would take: conviction at or above `settings.DISCOVERY_MIN_CONVICTION`, `shelf.verdict_wait` empty,
  the decision gate actionable; re-dives included. At most 20 in any 7 days (a failed one included), drawn by the hash of
  `challenge:<dive date>|<symbol>`; no new one after 10 minutes. A reference already in the file is never asked again.
- **What it reads:** `bundle.to_prompt_text()` as the dive's analysis read it. Nothing is fetched and nothing is backfilled, so it
  can hold nothing dated after the dive.
- **The call:** one JSON-mode call on `settings.LLM_MODEL_REASONING` (as `bare_judge._call`; caller `challenge`), brief "argue this
  purchase is a mistake, using only this evidence": at most 3 objections, strongest first, each with `objection`, `quote` (copied
  word for word), `figure` (the one number it rests on, "" for a filing without one) and `severity`.
- **The rule, in code, constants not settings.** An objection counts only if all three hold; its result is stored by name:
  1. `no_evidence` unless the quote (12 characters or more, spaces and case evened out) is in the evidence. The section is where the
     quote is found, never what the model says.
  2. `not_hard` unless it is a filing (a line under `[NSE ANNOUNCEMENTS`, `[NSE BOARD MEETINGS` or `[NSE CORPORATE ACTIONS`), or its
     `figure` is a number in the quote and the quote is in COMPANY_NEWS, FUNDAMENTALS, PEERS_VALUATION or the bulk-deal lines of
     FLOWS_SENTIMENT. Technicals, macro, sector, policy, commodities, FII/DII and the dossier are not the company's reported facts.
  3. `used` if the first pass already used it: the figure (commas and sign dropped; dates, years, FYnn and Qn are not figures) is in
     the first pass's text, compared at the decimals written there; for a filing with no figure, half or more of its words of 5+ letters are.
     The first pass's text is every dimension's summary, positives, risks, peers, bull, bear and changed lines in
     `report.agent_outputs`, plus the report's thesis, summary, drivers and top risks.
- **The effect:** one or more counting objections mark the idea `challenged`; its conviction falls by **0.10 once**, whatever the
  number or the severity (severity is the model's opinion, recorded only). Example: ABC at 0.62 with an unused "receivables up 48%"
  becomes 0.52, under the shelf's 0.55; the shelf still holds it at 0.62.
- **The record:** `data/discovery/challenges.jsonl`, append-only: `ref`, `dive_ref`, symbol, `dive_date`, model, `conviction`,
  `challenged` (null when the call failed or could not be read), `challenged_conviction`, whether the shelf would still take it, the
  objections with their results, the first pass's text (so the rule can be recomputed), tokens, seconds, error class, `at`.
- **Where it runs:** in `run_discovery_cycle` after the paper reviews and before the second runs; `challenge` in the summary.
  `evidence` is cleared after the bare judge, so `run_deep_dives` gets a new optional dict that keeps, per symbol, the evidence
  text and the first pass's text. The shelf, the memo and `dives.jsonl` never see the challenged conviction.
- **Settings:** `discovery.challenge_enabled` (true; false is the rollback), `challenge_max_per_week` 20, `challenge_max_minutes` 10.

**The grades (`core/audit/ideas.py`, `challenge_table` and its line in the audit report, as PR-044's).** The return of a dive is the
same at either conviction, so no new lane: the record joins the `dive` rows by `dive_ref`. Groups: challenged and stood, each with n,
stocks, mean excess, and both mean convictions; a null answer is in neither and is counted. **The rule, written before any answer,**
at 30 sessions, read at most twice, over the grades written by each day:

1. the first day both groups hold 30: "worse" when challenged is 2.00 points or more under stood; else recording goes on;
2. the first day challenged holds 100 (and stood 30): "worse", or "no difference", which closes the card with the step off.

"Worse" changes nothing by itself: acting on it is a separate decision-path change.

## The risk to look at first

Told to argue against a buy, a model may find an unused number for nearly every idea; then there is no group to compare with. This was
**not measured**: the box has no `.env`, and stored dives do not keep their evidence. So the summary carries the share challenged,
and the watch `PR-024-W1` (first run after the deploy) passes only if between 10% and 90% of the answers are challenged; otherwise the
rule goes back to a card. Look once whether MODEL-1's replay tool can try it on stored prompts (not checked).

## What to touch, and tests first

- `scripts/ci/push_window.py`: `discovery_weekly` 140 becomes 150, so Saturday opens at 15:00: its test, the M12 runbook and
  `/home/coder/project/CLAUDE.md` section 3.
- Documents: AGENTIC_DESIGN, KT section 8, TECHNICAL_DESIGN sections 7 and 8, M6, M11, CODEBASE, EDGE-ROADMAP section 7, a new testing
  guide case after the last 06- one. Map: `stores.yaml`, `M11-measurement.yaml`, `M01-platform.yaml`, `atlas/M11.yaml`; then `generate.py` and both pages.
- `git diff 8ae47ad9^1 8ae47ad9` shows the same set for PR-025. Test stubs of `run_deep_dives` must accept the new argument.
- Tests, from the card: no quote or a made-up quote has no effect; a quote from technicals has none; a used figure has none; two
  counting objections lower it once; the same dive twice gives one row and one call; the prompt is the dive's own text; a failed call is
  in neither group and leaves the run whole; the shelf, memo and dive record are byte-identical with the switch on and off; the rule at
  29/30 and 99/100 and at 1.99/2.00 points.

## Built so far (second session, autopilot 1228-0833-p30, Opus 5.6, 28 Dec 2026)

On `story/PR-024` at `8651a642`: `core/discovery/challenge.py` (the rule, the record, the weekly run) and
`tests/unit/test_challenge_pr024.py`. **No test has run**: FIX-096's suite held the box, so only the syntax is checked. Nothing calls
the module yet. Names: `brief_of(bundle, report)` at the dive, `challenge_buys(dives, briefs, on=...)` in the cycle, `summarise(load())`.

Where it differs from the design above, and why:

- **The valuation section counts only from "=== Fundamental Ratios ===" to "Seasonality:"**. Above that line it holds the RSI, moving
  averages, support and price changes, which are technicals; the design would have counted them as reported facts.
- **Two figures are compared at the fewer decimals of the two**, not only at the first pass's: 48 in the evidence and 48.2 in the first
  pass are one fact. It can only make an objection count less often.
- Curly quotes and long dashes are evened out with case and spaces, since models retype them.
- A filing with neither a figure nor a word of 5 letters (a bare date) is `not_hard`.

**A second reason to fear too many challenges.** The dive's evidence shows a filing by its label only, at most 100 characters, without
its text (`_SHOW_ATTACHMENT` in `nse_announcements.py` has neither `fundamentals` nor `valuation_catalyst`). So a routine "Trading
Window" label the analysis never mentions counts as an unused filing. The rule follows the card ("a filing"); before wiring, decide
whether routine labels are left out, or let the watch's 10% to 90% decide. Claude's leaning: leave the rule and let the watch decide,
since every objection is stored with its quote and can be judged again.

## Built so far (third session, autopilot 1228-0840-p31, Opus 5.6, 28 Dec 2026)

On `story/PR-024` at `b76a6714`. **Still no test has run**: FIX-096's suite held the box for the whole phase; only syntax is checked.

- **The dive** (`deep_dive.py`, `briefs`, `_keep_brief`): copies the evidence and the first pass's text, in a try of its own.
- **The cycle** (`core/discovery/__init__.py`): after the paper reviews, before the second runs; `challenge` in the summary. An error there
  is not in `errors`, so it does not change the job's status, as with the second runs.
- **The grades** (`core/audit/ideas.py`, `challenge_table`, `challenge_text`; one line in the audit report): the rule as designed. If the
  side that stood reaches 30 only when the challenged already hold 100, both looks fall on one day and read the same grades.
- **The push window**: `discovery_weekly` 150, so Saturday opens at 15:00. The test that moves a job now moves it to 16:45: at 16:30 the
  opening left would be 50 minutes, under the 60 the script asks.
- **Documents**: AGENTIC_DESIGN, TECHNICAL_DESIGN (sections 7 and 8 and the store list), M6, M11, M12's runbook, CODEBASE, EDGE-ROADMAP,
  testing case 06-AD, the map's curated entries. **Not done:** the generated map and both pages.
- **Tests added**: the brief and its failures; shelf, memo and dive record equal with the challenge on and off, less clock times; the
  order in the cycle; a challenge that breaks; both sides, the rule at 29/30, 99/100 and 1.99/2.00, its two looks; the report's line.
- **Decided**: a routine filing label counts, as the card says ("a filing"); `PR-024-W1`'s 10% to 90% decides, and each objection is
  stored with its quote, so the rule can be worked out again.

**At the merge**, beside the design's list: `PR-025-W1` (STATE) says to put `discovery_weekly` back to 120 minutes and allows no run over
140; with the challenge these become 130 and 150. `/home/coder/project/CLAUDE.md` section 3, Saturday: 14:50 becomes 15:00.

## Tested and self-reviewed (fourth session, autopilot 1228-0845-p32, Opus 5.6, 28 Dec 2026)

On `story/PR-024` at `470051cf`, which holds main (`126412ce`) and FIX-096's tested branch (`5ef9cab3`), so the map and the suite run on the
code main will have. This session read the whole story diff; four sessions wrote it (p29 the design, p30, p31, p32).

**Three gaps found by reading, each with a test that failed before the fix** (`cd91c8e7`):

1. The ratios block also held the peers' prices and P/Es, the fair value worked out from them and the "EPS-implied" prices. Each would have
   counted as a number the company reported. Now only its own ratios, EPS and market cap do.
2. The shelf refuses a dive whose analysis is of another company (FIX-033); the challenge asked about it. Now it does not.
3. The first pass's discount reason, recovery catalysts and settled conflicts were not read, so a number used only there counted as unused.

**Tests:** the first run of the story's tests: 129 passed, 12 failed (9 the gaps above, 3 a stub whose gate was a dict). After the fixes:
141 passed (`test_challenge_pr024.py`, `test_push_window_harness34.py`); 1,950 of the code it touches (the dives, the cycle, the audit report,
PR-017, PR-025, PR-044); 927 that read the watches, milestones or push windows; the map's guard and 148 logic tests.
**Proof** (`main..story/PR-024`): PR-024 fails without the change (1 error), passes with it (141); FIX-096 proven; 0 not proven.
**Guards:** broad except, watches (59), handoff size, resume, documents, map: pass. Map and both pages rebuilt; M11.4's three new lines hold no
money rule. **Full suite:** in the clean copy on `470051cf`; `autopilot.sh suite result 470051cf27fa045c2eb1fb3aa292a37c34db0f00` says.
**Opus check:** not owed (built on Opus); the fresh review is.

**Diff:** 21 files, +1,372 -20 without the generated map and planning files, before the watch. Code: `core/discovery/challenge.py` (new), `deep_dive.py`,
`__init__.py`, `core/audit/ideas.py`, `report.py`, `scripts/ci/push_window.py`, `config.yaml`. Digest (sha256) of `git diff story/FIX-096
806b8e20 -- ':(exclude)docs/architecture-map' ':(exclude)docs/planning'`: `655f5e07115c18452e22f7434df04e9c7f5e352c31acdd7686788e94b3cc773c`.
After it, `470051cf` adds only the watch `PR-024-W1` and `PR-025-W1`'s new minutes (150, and back to 130).

**Left as they are, for the reviewer to judge:**

- The same amount in another unit ("Rs 1,204 Cr" and "Rs 12.04 billion") reads as unused, and so counts. It can only raise the share challenged.
- When Yahoo has no ratios, the ratios block holds web-search text about them instead; its numbers count, as the company news' do.
- The share challenged is still not measured. `scripts/tier_replay.py` (`bundles`, `chain`) could try it on frozen evidence in a copy; not
  done, since the run of 2 Jan measures it on real dives and nothing acts on it before then.
- The card's "KT section 8" is now TECHNICAL_DESIGN sections 7 and 8 with M6 and M11.
