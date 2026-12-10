# PR-012 — implementation receipt, stage 1: the bench

Autopilot `1207-1723-p7` (Opus 5.5, xhigh), 7 Dec 2026. Card: [PR-012](../stories/PR-012.md).

**Lane: decision path.** Role (b)'s model decides the labels company items get, and a "high"
plus "negative" NSE filing can sell a holding through PR-009's evidence rule; the card asks
for a fresh review. **Profit path:** sell (role (b)'s labels) and measure (what each role
costs). Code on `story/PR-012` (`64517c5`, base `a517cff`); diff digest `b177e987432506fc`
(`git diff a517cff 64517c5 | sha256sum`, first 16).

## Stages

The card's work needs the owner three times: to approve the run (it spends), to read
production for the inputs, and to score 10 explanations blind. So it is built in two stages,
each with its own fresh review:

1. **The bench (this phase, `review_required`).** Built and tested; nothing called, spent or
   read in production. Reviewed before it spends, so the review can still change what is
   measured.
2. **The run and its result**, at the owner's word ("run the PR-012 bench"): collect the
   inputs, a session that did not build the bench labels the event items **before any model
   output exists**, run, the owner scores the blind sheet, `decide`; then config per the
   report, cost rates refreshed with as-of dates, KT section 3, fresh review, merge.

## What was built

- `scripts/role_bench.py`: three roles, each with the **product's own prompt and checks**:
  - explain: `SYSTEM_TRADE` and `trade_prompt`, parsed by `_answer`, checked by
    `check_company_sentence`;
  - events: the classifier prompt, replayed through `classify_items` itself;
  - brief: `_PROMPT`, read as `_narrate_brief` reads it, checked by `_check_narration`.

  Measures per model and role: valid JSON (one object as returned), shown (production
  accepts it), grounding violations, banned-word rate, facts cited per answer, characters per
  answer, latency, cost at OpenRouter's prices read when the run starts (`meta.json`
  records them and the time). Events also: false, missed and routine "high negative" labels
  and agreement with the labelled set. `run` (spends; `--max-usd` required; refuses to start
  when a model has no OpenRouter price), `sheet` (the blind sheet and its key), `decide` (the
  sanitized report: measures only, no model or input text; refuses a labelled set short of
  the card's 40 items and 10 routine ones, and inputs whose digest differs from the run's).
- `scripts/role_bench_collect.py`: the inputs, read-only, where the records live: the newest
  20 purchases' company facts (`company_facts`, one per holding opened), the newest 20 stored
  briefs' facts (`_narration_facts`), and 20 event sets built as the feed builds them (NSE
  filings of 30 days; with `--news N`, the feed's own news search for the first N stocks).
  It calls no model and writes no store; its one write is the Serper quota counter, which each
  `--news` search bumps as every search does (`record_call("serper")`).
- FIX-021's routed **T1**: `test_an_article_without_its_link_then_with_it_twice_is_listed_once`.
  Under the reviewer's mutant (no `key_of_link.setdefault(link, key)`) the article is listed
  twice; under the code, once (checked by exec of the mutated function).
- Map: both scripts in M1.5 (LLM access); `model.json`, `TREES.md` and both pages rebuilt.

## Decisions taken (routine, listed for the owner)

- **Candidates:** the bulk, reasoning and fast tiers and DeepSeek V4 Pro (slug
  `deepseek/deepseek-v4-pro`, confirmed by the run's price read: no price, no run). GLM-5.3 is
  out: its reasoning cannot be switched off (config, 22 Oct), and every call site turns it off.
  A frontier ceiling only if the owner asks.
- **Quality per role.** The card fixes a blind score for explanations only. Events: agreement
  with the labelled set (after the card's zero-routine gate). Brief: the share of answers
  production would show. An explanation production would not show scores 1 (the lowest)
  without going on the sheet.
- **"Within 10% of the best"** is measured against the best model that passed the gates, so a
  model that invents numbers cannot set the bar. No model qualifies: the current one stays.
- **One answer per input per model**, with production's temperature, tokens and timeout; each
  input goes to every model before the next input (same input, same hour). One try per call.
- **Grounding for events** counts what production drops (an item not given, a figure of two or
  more digits the item lacks) and, in stored sentences, one-digit figures and number words the
  item lacks, which the classifier lets through.
- **Inputs and outputs stay under `analysis_data/pr012/`** (ignored); the report carries their
  digests, never their text.

## Tests

`tests/unit/test_role_bench_pr012.py`, 54 tests, no network: invented figures, number and
ratio words, banned words, fences, a missing warning sign; **"shown" equals production's own
acceptance** for 7 explanation answers (`draft_company`) and 6 brief answers (`_narrate_brief`);
the prompts equal the ones production sends (captured from `draft_company`, `classify_items`
and `_narrate_brief`); label counts (routine, false, missed, unrelated, a broken answer); the
rule (margin edge, failed calls, the routine gate, no qualifier, the blind score); the blind
sheet hides models and is fixed by its seed; scores off the scale raise; the labelled-set
check; the collector's selection; `sheet` then `decide` on a recorded run prints no text.
FIX-021's file: 16 pass. Full suite (guarded) on `64517c5`: PASS, 9,502 passed, 5 skipped, 1 xfailed (532 s, peak anon 1,506 MB); browser step 62 passed (1,151 s, peak 2,064 MB). Guards: broad-except, deletions, handoff
size, watches, KT docs, map check: pass.

## For the fresh review

The card's hard review: same input for every model (one inputs file, its digest checked by
`decide`); prices on the bench date (`meta.json`); a model winning by verbosity (characters and
facts per answer in the report). Also: does any score differ from what production shows or
stores; can `run` spend past its cap by more than one call (it checks before each call); does
the collector write anything beyond the Serper counter.

**Self-review notes for the reviewer.** `run` makes one try per call (`max_retries=0`), as the
explanation and brief calls do; production's event call keeps the client's retries, so a
transient error costs the bench model an answer that production might have retried (it shows
as an error in the report, not as a wrong label). A collector read that fails stops the
collection with a traceback; it is run once, by hand, and run again.

## Stage 2 at the owner's word (estimate)

240 calls (60 inputs, 4 models): about $0.50 at 7 Dec list prices, capped at $3; up to 20
Serper searches for news. Commands (production first, then here):

    railway ssh "cd /app && python scripts/role_bench_collect.py --user primary --news 20" > analysis_data/pr012/inputs.json
    python scripts/role_bench.py run --inputs analysis_data/pr012/inputs.json --max-usd 3
    python scripts/role_bench.py sheet --run analysis_data/pr012/run-<stamp>
    python scripts/role_bench.py decide --run ... --labels analysis_data/pr012/labels.json --scores ...

Not accepted: stage 1 awaits its fresh-session review (AGENTS.md step 4, decision path).

## The owner's word (8 Dec 2026)

**"run the PR-012 bench"** (CLAUDE.md section 9, given 8 Dec; about $0.50, capped at $3), by the
card's rules: stage 2 starts with R1 to R5 on `story/PR-012`, then the collection, labels by a
session that did not build the bench, and the run. The owner's blind scoring of the 10
explanations stays the owner's step. Recorded by autopilot `1208-0908-p1`; PR-012 is `todo`.

## Stage 2, phase 1: R1 to R5 (handed over at the context budget)

Autopilot `1208-2322-p7` (Opus 5.5, xhigh), 8 Dec 2026, 23:22 to 23:35 IST. Base `68a7ad8`.
**Handed over** at the context budget (TOKEN-2) before the code's checks passed, so **nothing
of the code is committed**. Nothing was called, spent or read in production.

**Uncommitted, in main's checkout** (`story/PR-012` was fast-forwarded to `68a7ad8` and holds
no commit of its own): `scripts/role_bench.py`, `scripts/role_bench_collect.py`,
`tests/unit/test_role_bench_pr012.py`. The next phase first runs
`git checkout story/PR-012 && git merge --ff-only main` (the changes come along), and reads the
whole diff before adding to it.

**Built (code inspection and the focused tests):**

- **R1** (`decide`): an events model with more false "high negative" labels than today's model
  (`llm.model_bulk`) is gated; today's model not on the bench gates every events model, so it
  stays. Reading of "the current model then stays": the gate is one more qualifier, then the
  card's rule applies, so in RV1 V4 Pro (38/45, no false high negative) is chosen; today's
  model stays only when no better model qualifies (tested both ways).
- **R3** (`role_clients`, `CALL[...]["one_try"]`): events keep the client's retries, explain and
  brief call with `max_retries=0`, as production; `meta.json` records it. One events "call" may
  now be up to three attempts; only the answer's tokens are costed.
- **R4** (`summarize`, `decide`, the report): `cost_per_answer_usd` (calls less errors) decides;
  a model that answered nothing has no cost and is never the cheapest. The report shows $/call
  and $/answer.
- **R5** (`QUALITY_FLOOR`): a best quality at the bottom of its role's scale (0 for brief and
  events, 1 for the blind score, where every answer unshown or "no" lands) keeps today's model.
  Extending R5's "0" to the blind score's floor is a decision taken here.
- **R2** (`read_only()` in the collector): no product import at module load; inside the guard,
  logging off at CRITICAL, Python warnings ignored (the console archive copies warnings past
  logging), and the symbol cache's prune and learned mapping kept in memory (the memo is dropped
  on exit). Resolution unchanged: the test compares the guarded and bare runs' inputs.

**Tests:** `tests/unit/test_role_bench_pr012.py` and `test_serper_redirect_fix021.py`: 81 passed,
**1 failed**: `test_r2_the_collector_writes_nothing_but_the_serper_counter`. One existing test
now passes today's model (`current`), which R1 needs. No full suite, no guards run.

**The failure (a finding, not yet worked):** the guarded run also writes
`data/managed_tickers.json`, through the news query's company name
(`news._managed_ticker_names` → `services.api.log_buffer.load_managed_tickers`), in a sandbox
where that file was absent. **Next step:** read `load_managed_tickers`: if it only seeds an
absent file (production has it), seed it in the test's sandbox and say so; if it writes on a
read of an existing file, keep it in memory in `read_only()` too, with the test. Then the two
files' tests, the guards (broad-except, deletions, map check: `tools/architecture_map/model/
generate.py` if line counts moved), the full suite through the guard, commit on `story/PR-012`,
and only then the collection by the card (production, at the owner's 8 Dec word).

## Stage 2, phase 2: R2 finished, R1 to R5 committed

Autopilot `1208-2333-p8` (Opus 5.5, xhigh), 8 Dec 2026, from 23:33 IST. It moved phase 1's
uncommitted files to `story/PR-012` (fast-forwarded to `0427fb8`), read the whole diff, and
finished R2. **The story's code is built across two sessions** (`1208-2322-p7`, then this one);
this session self-reviewed the whole stage 2 diff and ran the suite and the guards itself.
Nothing was called, spent or read in production.

**Commit:** `89a1892` on `story/PR-012` (base `0427fb8`); diff digest `fefddb2b696a6493`
(`git diff 0427fb8 89a1892 | sha256sum`, first 16).

**The second write, worked.** The news query's company name reads the managed-ticker registry
(`news._managed_ticker_names` → `log_buffer.load_managed_tickers`). That loader writes its
five-ticker seed over a file it finds absent, **empty or malformed**, so in production a torn
registry read by the collector would have been overwritten. `read_only()` now also keeps that
seed in memory (`log_buffer.save_managed_tickers` is a no-op inside the guard and put back on
exit); the seed is still returned, so names, queries and resolution are unchanged.

**Tests** (`tests/unit/test_role_bench_pr012.py`, `test_serper_redirect_fix021.py`): 83 passed.
- The end-to-end R2 test now also checks the registry: the guarded collection changes only the
  Serper counter; the bare one changes the counter, the symbol cache (the poisoned entry pruned)
  and the registry (the seed written where it was absent); both give the same inputs.
- New: `test_r2_an_empty_managed_ticker_registry_is_not_overwritten_under_the_guard`, the
  production case: an existing `[]` stays as it is under the guard, the seed is returned, and
  outside the guard the loader writes as before.
- **Both R2 tests fail with the guard's registry line removed** (mutant run here, then restored).

**Self-review of the whole stage 2 diff** (R1, R3, R4, R5 by phase 1, read in full): `decide`
reads today's models from settings at decide time (`advisor.narrate_model` for explain and
brief, `llm.model_bulk` for events), so R1's comparison and R5's "keep" name production's
models; a model with no answer has no cost and sorts last; the report prints `-` for it; R5's
floor for explain is the blind scale's 1, where every unshown answer lands. No finding.

**Guards:** broad-except OK (129 grandfathered), deletions OK, the map's `check.py` OK after
`generate.py` (line counts of the two scripts; `model.json`, `TREES.md` in the commit; no page
rebuild: no curated, setting or job change). **Full suite (guarded) on `89a1892`:** PASS, 9,748 passed, 5 skipped, 1 xfailed (526 s, peak anon 1,546 MB); browser step 62 passed (1,219 s, peak 2,084 MB).

**Next: the collection** (production, at the owner's 8 Dec word; up to 20 Serper searches,
no model call). Production runs stage 1's collector, which has no R2 guard, so the guarded
one from `story/PR-012` is piped over `railway ssh` (the read-only probe pattern), with
`__file__` set for its path setup, for example:

    railway ssh "cd /app && python -c \"__file__='/app/scripts/role_bench_collect.py'; exec(open('/dev/stdin').read())\" --user primary --news 20" < scripts/role_bench_collect.py > analysis_data/pr012/inputs.json

The guard fits the deployed code: `git diff origin/main story/PR-012` (`dbd6ba2` against
`89a1892`) touches none of the modules it patches or reads through (`symbol_resolver`,
`log_buffer`, `news`, `core/events`); check again if `origin/main` has moved. The count line
goes to stderr: check that `inputs.json` parses. Then labels by a session that did not build the bench (not
`1207-1723-p7`, `1208-2322-p7` or `1208-2333-p8`), before any model output exists.

## Stage 2, phase 3: the collection and the labelled set

Autopilot `1209-0006-p9` (Opus 5.5, xhigh), 9 Dec 2026, 00:06 to about 00:30 IST. Nothing
called a model; nothing was spent but the Serper searches below. No code changed.

**The collection, in production** (the owner's 8 Dec word; the standing word for read-only
reads, CLAUDE.md section 9, for the checks after it). `story/PR-012`'s guarded collector
(`89a1892`, file SHA-256 `50d693f95a3668b8`) was piped over `railway ssh` inside a small wrapper
that sets `__file__` to `/app/scripts/role_bench_collect.py` and the arguments
`--user primary --news 20`, run with `python -B` (no bytecode written). Before it, the modules
the collector reads through were checked unchanged between production (`dbd6ba2`) and the
branch: `explain`, `store`, `cases`, `brief`, `core/events`, `log_buffer`, `symbol_resolver`,
`core/config` (`git diff --stat origin/main story/PR-012` names none of them). Run 00:08:16 to
00:09:22 IST, exit 0, nothing on stderr but the SSH key line. No production job was due
(the next is 07:30).

- `analysis_data/pr012/inputs.json` (ignored): 126,776 bytes, SHA-256 first 16
  `d346e6421f7a6bc3`, `collected_at` 2026-12-09T00:08:18. **20 explain inputs** (all with
  risk lines), **20 briefs** (7 with the user's stocks), **20 event sets, 153 items**
  (136 NSE announcements, 1 NSE board meeting, 16 news), source ids unique. At most 20 Serper
  searches (one for each of the first 20 tracked stocks, by the code).
- **What production wrote in the run's window, read after it** (file times, `find -newermt`
  in the container's IST clock): `data/logs/api_usage.json` (the Serper counter, expected) at
  00:09:22.32 and **`data/atlas.db` at 00:09:22.56**, the collector's exit. Nothing else on the
  data volume or the root filesystem. The symbol cache (29 Sep), the managed-ticker registry
  (8 Dec 17:28) and `company_names.json` (5 Dec) kept their times: R2's guard held.
- **The `atlas.db` write, a finding (low; [BACKLOG B-243](../BACKLOG.md)).** Opening the
  portfolio store opens `atlas.db`'s process-wide connection read-write: `journal_mode=WAL`,
  the schema script (`CREATE TABLE IF NOT EXISTS`), the additive migrations and a commit. With
  no other connection open, closing it at exit checkpoints the write-ahead log into the file,
  which moves its time. The collector ran production's own modules, so the schema and the
  migrations were production's and changed no table (inferred from the code). Read after
  (read-only, `immutable=1`): WAL mode already (header 2/2), `quick_check` ok, 13 tables.

**The labelled set** (this session did not build the bench; no model output existed, and none
was read). `analysis_data/pr012/labels.json` (ignored), SHA-256 first 16 `727e53bad891a052`,
records the inputs' full SHA-256. All **153 items** labelled for direction and materiality on
the classifier prompt's own scale: **91 routine** (meeting schedules, transcripts, newspaper
notices, trading window, the results board-meeting intimation, ESOP allotments, RTA address,
postal ballots, MCLR, industry strike notices, branch openings), **2 high negative** (one
company's CFO resigning with immediate effect and no successor, in its two filings), 3 neutral
high (a results filing; a CMD handing over within the promoter family, in its two filings),
1 negative medium, 15 positive medium, 5 positive low, 15 neutral medium, 112 neutral low;
every item about its company. The rule for a contestable case: high negative only where a sale
on the item is defensible, so a model is not gated for a defensible sale; each contestable
label carries a note (the CFO's exit, where the prompt says neutral when unstated; a promoter's
sale for minimum public shareholding, labelled negative medium; the company's foundation as
about the company). `check_labels` on the branch: no problem (40 and 10 asked).

**Decision taken: the run goes to production, as `PR-032-B1` does.** This box has no OpenRouter
key (none in the environment, no `.env`), so stage 1's "then here" cannot run; copying
production's key here would be a credential this machine does not hold (CLAUDE.md section 6).
`run` has `--out`; its client is `get_llm_client()`.

**Next (stage 2, phase 4):** read what `run` writes besides its `--out` folder (the client's
usage or cost records), wrap it in B-41's guard as the collector is, and add the guard's test
on `story/PR-012`; send the bench and the inputs into the container compressed (one `railway
ssh` argument is capped at 128 KB; the inputs are 127 KB), write the run to the container's
`/tmp` and copy it back to `analysis_data/pr012/`, then remove it. Then `run --max-usd 3`
(about $0.50) at the owner's 8 Dec word, and `sheet` for the owner's blind scores. The labels
above stay as they are: a later change to them is recorded with its reason.

## Stage 2, phase 4: the run's guard, the run in production, the blind sheet

Autopilot `1209-0528-p10` (Opus 5.5, xhigh), 9 Dec 2026, 05:29 to about 06:15 IST.

**What `run` writes in production besides `--out`, read from the code:** production's client
(`ObservedOpenAI`, SA-035 step B) observes every call. A success resets production's failure
streak in `data/ops_alerts_state.json` when it is above 0; a failure counts in it, alerts the
owner at 10 in a row, and a credits refusal sends the owner the day's credits alert. Importing
product modules attaches the handlers that store WARNING+ rows in `telemetry.db` and archive
warnings. `record_llm_call` (the `llm_calls` rows and `llm_log`) is not called by the bench.

**The guard** (`634f6de` on `story/PR-012`, base `89a1892`; diff digest `06255a5bba22fbe2`):
`run` runs under `quiet_run()`. Logging is off at CRITICAL and warnings are ignored before any
product import. `ops_alerts.record_llm_result` and `alert_llm_credits` are no-ops inside the
guard and put back on exit, so the streak is neither fed nor reset and no alert is sent. The
calls themselves are unchanged. A failed call's error is stored through `llm_failures.sanitize`,
so no key reaches the rows. `sheet` and `decide` take `--inputs` for a run copied back from the
container, and refuse inputs whose digest is not the run's (exit 2).

**Tests:** two new tests in `tests/unit/test_role_bench_pr012.py`.
- `test_b41_run_writes_only_its_out_folder_and_leaves_the_streak_and_alerts_alone` builds
  production's own `ObservedOpenAI` over an httpx `MockTransport`. One model answers. The other
  is refused for credits (402) with the key in the message, and each call raises a warning.
  Under the guard, the only files written are `--out`'s two, and nothing is stored, archived or
  sent. Without the guard, the same run changes the streak file, stores the observer's ERROR
  row, archives the warning and sends one credits alert.
- `test_sheet_and_decide_read_a_copied_run_with_its_inputs_and_refuse_other_inputs`.
- **Four mutants of the guard each fail the first test:** no streak or alert patch, no logging
  off, the error stored unsanitized, warnings shown. Each was run here and the file restored.

**Guards:** broad-except OK (129 grandfathered), deletions OK, and the map's `check.py` OK after
`generate.py` (`model.json` and `TREES.md` are in the commit). No page rebuild was needed: no
curated, setting or job change. **Full suite (guarded) on `634f6de`:** main step 9,750 passed,
5 skipped, 1 xfailed (533 s, peak anon 1,549 MB); browser step 62 passed (1,238 s, peak 2,112 MB);
**PASS**.

**The run, in production, at the owner's 8 Dec word** ("run the PR-012 bench", about $0.50,
capped at $3).
- Production ran `9945e10` (Railway `3e395c49` SUCCESS). `git diff origin/main story/PR-012 --
  '*.py' '*.yaml'` names only the two bench scripts and their test, so the product modules
  imported were the branch's.
- The payload was `634f6de`'s `role_bench.py` (SHA-256 first 16 `a21c9c02b1f66aed`),
  `inputs.json` (`d346e6421f7a6bc3`, the labelled inputs) and a three-line `go.py`. `go.py`
  executes the bench as `/app/scripts/role_bench.py`, so it imports production's modules, with
  `run --inputs /tmp/pr012/inputs.json --out /tmp/pr012/run --max-usd 3`. All three went into
  one `railway ssh` argument as a 54 KB tar.gz in base64 and ran detached (`nohup setsid`,
  `python -B`) from `/app`.
- The run went from 05:42:36 to 05:51:03 IST: 240 calls, 0 errors, exit 0. It spent
  **$0.0927** at OpenRouter's list prices, read at the start. Per M tokens in/out: v4-flash
  0.09/0.18, mimo-v2.6-pro 0.435/0.87, v4.1-flash-1017 0.02/0.2, v4-pro 0.89/1.5169. It used
  154,884 tokens in and 52,397 out. No job ran in the window (the next was 06:25).
- **Production wrote nothing** (read-only, before and after, at the owner's standing word,
  CLAUDE.md section 9). `data/ops_alerts_state.json` kept its SHA-256 (`6fe4d63ba88fbe45`) and
  its time (23 Oct). `find -newermt '05:42:30'` over `/app` and `/app/data` named no file.
  `telemetry.db`'s `app_logs` has no row since then (its newest is 8 Dec 23:47 IST).
  The container's `/tmp/pr012` was removed at 05:53:08 and checked gone.
- Copied back to `analysis_data/pr012/run-2026-12-09-0542/` (ignored): `rows.jsonl` (240 rows,
  SHA-256 first 16 `cc0251efb568f2d8`), `meta.json` (`387af21f576b1efa`), `log.txt` and `exit`.

**The blind sheet:** `sheet --seed 12` wrote `blind-sheet.md`: 10 purchases, 4 answers each,
all shown, and no model name in it. Its key, `blind-key.json`, is beside it, unopened. The sheet
went to the owner's app at 05:55 IST for scoring 1 to 5, "would I agree with this?".

**The measures before the scores** (`decide` without `--scores`, `report-no-scores.md`; figures
only, no text):

| role | model | shown | grounding | agree / 153 | false HN | missed HN | $/answer |
|---|---|---|---|---|---|---|---|
| events | v4-flash (today) | 100% | 0 | 106 | 5 | 0 | 0.000167 |
| events | mimo-v2.6-pro | 100% | **1** | 138 | 1 | 1 | 0.000801 |
| events | v4.1-flash-1017 | 100% | 0 | 124 | 3 | 1 | 0.000112 |
| events | v4-pro | 100% | 0 | 122 | 0 | 1 | 0.001563 |
| brief | v4-flash | 100% | 0 | - | - | - | 0.000053 |
| brief | mimo-v2.6-pro (today) | 95% | **1** | - | - | - | 0.000280 |
| brief | v4.1-flash-1017 | 100% | 0 | - | - | - | 0.000025 |
| brief | v4-pro | 80% | 0 | - | - | - | 0.000527 |
| explain | v4-flash, mimo (today), v4.1-flash, v4-pro | 100, 100, 100, 95% | 0 each | - | - | - | 0.000066, 0.000367, 0.000028, 0.000646 |

No routine item was called high negative by any model. **The rule's outcome so far:**
- Events: **v4.1-flash-1017**, the cheapest within 10% of the best qualifying (0.810, bar 0.729).
  mimo's 0.902 is out on one grounding violation.
- Brief: **v4.1-flash-1017**, all shown, the cheapest.
- Explain: waits for the owner's scores. Today's model stays until then.

**For the config step and its review.** These are notes, not findings.
- v4-pro's valid-JSON rate is 80% on events and on brief.
- Brief's quality is the share of answers shown. v4.1-flash cites 1.15 facts an answer against
  mimo's 3.00, the card's "verbose" question turned round.
- On events, v4.1-flash misses one of the two labelled high negatives (the CFO's exit). Today's
  model misses none.
- Explain and brief share `advisor.narrate_model`, so brief's pick needs a setting of its own
  if explain's differs.

**Decision taken:** PR-012 is `blocked` on the owner's blind scores, the owner's step. The config
for all three roles is one step after the scores: `decide --scores`, the settings, then the
fresh review of stage 2's code and the config together. Until then the queue goes on (HARNESS-2).

## Stage 2, phase 5: the blind judge, the rule's choice, the settings (handed over at the context budget)

Autopilot `1210-0909-p5` (Opus 5.5), 10 Dec 2026, from 09:09 IST. **Handed over** at the context
budget (TOKEN-2) with the code and its focused tests done, before the documents, the map, the
guards and the full suite, so **the code is not committed**. Nothing called a candidate model or
touched production.

**The judge** (the owner's word, 9 Dec; CLAUDE.md section 9). A fresh `claude-opus-5-5` subagent got
a copy of the sheet alone, in a folder outside the repository (SHA-256 first 16 `0d0b2a104c9d27f5`,
the original's), the question "Would the owner agree with this?", 1 to 5, halves allowed, and the
rule not to reward length. Its own call record shows it read that one file and wrote its scores;
`blind-key.json` and `rows.jsonl` still carried their 9 Dec access times when it ended. The scores
were copied and their digest taken before the key was opened: `analysis_data/pr012/scores.json`
`7dfa0f34e7f7c63c`, notes `382dc4e4e9438f9c`, key `93e8bd440b17152d` (all ignored).

**The rule's outcome** ([report](PR-012-bench.md)): **`deepseek/deepseek-v4.1-flash-1017` for all
three roles.**

| role | today | chosen | why |
|---|---|---|---|
| explain | mimo-v2.6-pro, 2.8 | v4.1-flash, **3.3** | best score and cheapest; bar 2.97, no other model reaches it |
| events | v4-flash, 106 of 153 | v4.1-flash, **124** | 3 false "high negative" against 5, none routine; mimo (138) is out on an invented figure |
| brief | mimo-v2.6-pro, 95% shown, 1 invented figure | v4.1-flash, 100% | cheapest of the two that show every answer |

**How firm it is.**
- Explain: v4.1-flash stays within 10% of the best in all of 20,000 resamples of the ten cases;
  mimo in 17%. One judge and ten cases: a ranking, not a measure of how good the sentences are.
  No answer scored above 4, for jargon left unexplained.
- Price: the list price moved from 0.02/0.20 (9 Dec, the bench) to 0.045/0.25 (10 Dec). Explain and
  events do not depend on it, since v4-flash misses the bar on quality. **Brief does:** v4-flash
  also shows every answer, and at the 22 Oct price (0.15/0.60) it would win. That is one call a
  morning for each account, under $0.0003. The rule reads the bench day's prices, so v4.1-flash stands.
- Events, the cost of the choice: it misses one of the two labelled high negatives (the CFO's exit)
  that today's model catches. Two cases cannot rank models on misses. The fresh review should weigh it.

**Built, uncommitted on `story/PR-012`** (the checkout; `main` merged in first as `59ce971`, the
map regenerated). `git diff | sha256sum` first 16: `0bd44ba800eba716`, plus one new file,
`tests/unit/test_role_models_pr012.py`.
- `events.model` (`settings.EVENTS_MODEL`), new: the classifier's own model, `""` = the bulk tier
  (the rollback). `llm.model_bulk` and the ten other modules on it do not move. `classify.py`
  sends, records and stores it.
- `advisor.narrate_model` is set to v4.1-flash: both its users, the purchase sentence and the
  brief, got the same pick, so neither needs a setting of its own.
- `llm.cost_rates` read from OpenRouter's public list on 10 Dec, each with its date; glm-5.2 keeps
  its 17 Jul measured rate, and says why. The code defaults equal the file (tested).
- `role_bench.current_models()`: "today's model" is what each call site sends (tested against the
  three call sites). The stale config comment "nothing reads it yet" on the event store is corrected.
- **Tests:** the seven new ones failed before the change (no such setting). After it, the new file,
  the bench's and the cost tests pass (85). Four mutants each fail: the classifier sending the bulk
  tier, the event stored under the bulk tier, the bench comparing with the bulk tier, no fallback.
  The PR-006, PR-007 and PR-008 files passed too. **Not run: the guards and the full suite.**

**Next, in order** (a session on Opus; it reads the whole diff first and self-reviews the story):
1. Documents, current design only: M7 (lines 30, 38, 85 and the `llm.model_bulk` row at 300, which
   becomes `events.model`), M9 (43, 199), M5 (262), M1 (258 to 260, 290); AGENTIC_DESIGN section 2;
   PRODUCT_MAP (tiers; "Benches" at 702 lacks `role_bench.py`, review N1); ARCHITECTURE line 22;
   README's stack table; CODEBASE 645 to 660 ("the only place models are chosen", the v4-flash
   price); TECHNICAL_DESIGN 1038, 1683, 2434, 4295; TEAM_TESTING_GUIDE 11-Q.
2. The map's curated text: atlas `M1.yaml:333`, `M7.yaml:14` and `:116`, `M5.yaml:482`; modules
   `M01-platform.yaml:209` to `:220`, `M05-portfolio.yaml:269`, `M07-events.yaml:16` and `:29`,
   `M09-delivery.yaml:30`. Then `generate.py`, and `npm run build` in `viewer` and `atlas`.
3. Guards, the full suite through the guard, commit on `story/PR-012`, status `review_required`, and
   leave the checkout on `main` (the runner pushes only from a clean `main`).
4. A later fresh session reviews stage 2 whole. At acceptance it adds the dated line to
   `config/decision_changes.yaml` (the exit rule reads the classifier) and a production watch: the
   callers `company_events`, `plain_reasons` and `morning_brief` on v4.1-flash with no failures,
   briefs using the model's words, and every new NSE "high negative" read by eye.

**Found by the judge, not this story's:** some purchase cases name a "would prove it wrong" line
that was already crossed when it was written ([BACKLOG B-257](../BACKLOG.md)).

## Stage 2, phase 6: the documents and the map (handed over at the usage limit)

Autopilot `1210-0916-p6` (Opus 5.5), 10 Dec 2026, from 09:16 IST. **Handed over** when the account's
usage limit was reached. Phase 5's "Next, in order", steps 1 and 2, are done; **nothing is
committed**: code, tests, documents and map are in the checkout on `story/PR-012`.

- **Documents:** M1, M5, M7, M9, AGENTIC_DESIGN, PRODUCT_MAP, ARCHITECTURE, README, CODEBASE,
  TECHNICAL_DESIGN. Guide 11-Q needed no change: it names no model. M7's measured facts of 2 Dec
  stay as read, with "Changed by PR-012" beside them.
- **Map:** curated text of M1, M5, M7, M9; `atlas.yaml`'s count for M1.5 (10 lines, still no money
  rule); `generate.py`; both pages built.
- **Self-review:** the uncommitted diff and the two scripts' diff against `main` were read; no defect found.
  The tests' diff against `main` was not read.
- **Guards** (map, KT documents, watches, handoff size, deletions, broad except, whitespace) passed
  once. The last wording edits (config comments, M7's doc and Atlas text) came after, so they run again.
- **Full suite: no result.** One run was started and stopped after a few minutes to make those edits.

**For the fresh review, from the saved run** (counts only):
- The two labelled high negatives are two filings of **one** event, 7 minutes apart. All four models
  read at least one of them as high and negative, so the missed one would not have stopped the exit rule.
- v4.1-flash's 3 false high negatives are NSE filings, all `management`, all from one event set
  (labels: two neutral high, one neutral medium). v4-flash gives the same 3 and 2 more.
- The pre-open check sends `provider.require_parameters` because a host of v4.1-flash ignores
  `response_format` (FIX-013). These three call sites do not; the bench ran the same way, 60 calls,
  all valid JSON. Weigh whether they need it; a bad answer here is asked again (events) or falls back.
- `decide` reads "today's model" from the settings when it runs, so a rerun now compares events with
  v4.1-flash, not with v4-flash as the report did.

**Next, in order:** 1. the guards again; 2. the full suite through the guard; 3. `autopilot.sh proof
main..HEAD` after the commit; 4. commit on `story/PR-012`, status `review_required`, records on `main`,
checkout left on `main`; 5. the fresh review (phase 5's step 4).

## Stage 2, phase 7: built, `review_required`

Autopilot `1210-0923-p7` (Opus 5.5), 10 Dec 2026, from 11:25 IST. This session finished the build that
`1210-0909-p5` (settings, tests) and `1210-0916-p6` (documents, map) began. Nothing was called, spent
or read in production.

- **Self-review of the whole story diff** against `main`: code, configuration, the two scripts, the
  documents, the map's sources, and the tests' diff, which phase 6 had not read. No defect found. Every
  figure quoted in `config.yaml` and the documents is the [report](PR-012-bench.md)'s. Only
  the three call sites and the bench read the two settings (searched).
- **Map:** both pages rebuilt; `index.html` and `atlas.html` came out byte for byte the same, so phase
  6's last wording edits were already in them.
- **Guards:** map, KT documents, watches, handoff size, deletions, broad except, whitespace: pass.
- **Full suite** (guarded) on this tree: PASS. Main step 9,812 passed, 5 skipped,
  1 xfailed (521 s, peak anon 1,249 MB); browser step 62 passed (1,176 s, peak 1,729 MB). The commit
  holds the tree it ran on: the digest below was the same before the run and after the commit.
- **Commit:** `5ccc4ae` on `story/PR-012`, base `main` `cbd37db`. Digest of the story diff without the
  planning records (`git diff main -- . ':!docs/planning' | sha256sum`, first 16): `f7a53c48f2d1ba6e`.
- **Proof** (`autopilot.sh proof main..HEAD`): exit 0, with 0 fixes in the range: the story has no `FIX` commit, so it
  checked nothing. What shows the settings work is phase 5's: seven tests that failed before the change,
  and four mutants caught.

**For the fresh review** (it reads the whole diff of `story/PR-012` against `main`, and runs the checks
itself; phases 5 and 6 list more to weigh):
1. **What the events pick costs.** v4.1-flash misses one of the two labelled high negatives; today's
   model misses none. V4 Pro gives no false high negative at all and agrees on 122, two fewer than the
   pick, at 14 times the price ($0.0016 a call). The card's rule takes the cheapest within 10%, so it
   decided; with two true cases the bench cannot rank models on misses.
2. **`provider.require_parameters`** is not sent by these three call sites (phase 6's note).
3. **More on one vendor.** The purchase sentence and the brief move from Xiaomi's model to DeepSeek's, so a
   DeepSeek outage now takes them too. Both fall back to words written by code; events are asked again.
4. At acceptance: the dated line in `config/decision_changes.yaml`, the production watch (phase 5,
   step 4), the merge to `main`, and the full suite on the merged commit.
