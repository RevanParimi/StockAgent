# FIX-045 — fresh-session review: the analyst gets the dossier's guidance and recent observations

**Verdict: accepted.** Merged to `main` as `425727e`; not deployed (push pending, next window
00:10 IST Sun 6 Dec 2026). No critical, high or medium finding: two low (L1, a BACKLOG entry;
L2, a guide case added here) and three observations.

## Review context

- **Fresh session:** autopilot `1205-1844-p3`, code-server, Opus 5.5 at xhigh, Sat 5 Dec 2026
  from 18:44 IST. It did not write the change; the implementing sessions were `1205-1756-p1`
  and `1205-1810-p2`.
- **Reviewed:** `story/FIX-045` = `0ef1285` on baseline `d820597`.
  `git diff d820597 0ef1285 | sha256sum` = `3fca784a…2371`, as the receipt says;
  `kt_manifest.py verify FIX-045-manifest.json --rev 0ef1285`: 19 files, mismatches `[]`,
  review input `0a4f4945…db83`. No drift. `main` had moved only by the records commit
  `de79c7a` (planning files); the merge was clean and outside `docs/planning` it equals
  `0ef1285` (`git diff 0ef1285 425727e` empty there).
- **Production:** one read-only probe at the owner's standing word (CLAUDE.md section 9),
  5 Dec about 18:50 IST: `railway ssh`, the receipt's replay rebuilt from git (old rule
  `d820597`, new `0ef1285`, `scripts/fix045_replay.py`) plus the review's own counts. It
  imported no product module, wrote, sent and spent nothing, and printed counts and lengths
  only. Probe and output: `analysis_data/fix045/r1_review.py`, `.out` (ignored).

## Contract checked

The card's acceptance: tests on the final prompt text (long signatures; nine full earlier
sections) hold the open guidance and the newest observations; no digest over its budget; a
short dossier's digest unchanged; the replay's counts in the receipt. Every reader of
`to_digest` and of the bundle's dossier section:

| Reader | What reaches it |
|---|---|
| `bundle_builder._fetch_dossier` (1,500) → `to_prompt_text` → `UnifiedAnalyst._build_prompt` (`unified_analyst.py:516-521`) | the digest, whole, after the nine sections' 18,000 cut, on all five paths (`SECTOR_SPECS`); nothing cuts the prompt after `ANALYSIS_PROMPT.format(bundle=…)` |
| the daily curator (2,500, `dossier_curator.py:199`) | more guidance and observations (O3); its guidance updates match by text (`:111-114`), so the digest's layout cannot misdirect them |
| the chat's `get_ticker_dossier` (2,000, `ui_data.py:2896`) | display only |
| `run_schedule.py:524` | a whole digest's length, unchanged |
| the bare judge (`bare_judge.py:94`) | leaves the dossier out; its own 18,000 cut is unchanged |

Nothing outside tests reads `sections["dossier"]` but `to_prompt_text`.

## Independent adversarial examples [local reproduction, scratch, not committed]

`tests/unit/test_zz_review_fix045.py` in a detached worktree at `0ef1285` (9 passed). Expected
lines written by hand, not from the rule:

1. **The writers' caps, to the final user prompt.** Business 500, thesis 400, nine signatures
   of 200, four open guidance items (source 80, text 200) stored out of date order (20 Nov
   stored after 26 Nov, as the event ingestor can), a `met` item learned last, six
   observations at 300 with a 120-character source (the newest, 29 Nov, stored first), a
   future-dated observation and guidance item. Saved by the real store, read by the real
   `_fetch_dossier`, nine fetchers returning 12,500 characters each, an industry block, and
   `UnifiedAnalyst._build_prompt` with each path's real prompt module: the digest (1,332) is
   in the user prompt once and whole, after the nine cut at exactly 18,000; the 29 Nov
   observation and the latest-learned guidance (20 Nov) are in; the future rows and the `met`
   item are not. The 26 Nov guidance and the thesis are not in: header 40, guidance 316,
   observation 462 and business 514 make 1,332, and no other line fits the 168 left (L1, O1).
2. **3,000 random dossiers against the old rule** (loaded from `d820597`): 0 to 12 signatures,
   0 to 9 guidance items with `met` ones, 0 to 9 observations at random dates, empty sections,
   budgets 0 to 10^6. The whole digest is the same text under both rules; where it fits, the
   new digest equals the old; otherwise it is never over its budget, every line is a whole line
   of the whole digest, titles print in order with no empty title, and the latest-learned
   guidance and the newest observation are in whenever they fit beside the header.
3. **`to_prompt_text` at three caps** (the ten sections' length, the nine's, just under the
   ten's): at the first the text equals the old join; at all three the dossier's block ends the
   text whole and the nine are as before.

## The tests and the replay

- **On the original defect:** the story tests copied onto `d820597` (detached worktree):
  **16 fail**, 9 pass, as the receipt says (16 of its 22; the other 3 are the rest of
  `TestBlockIsNotASection`). The passing ones check that nothing else changes. Expected results
  are hand-written (`SHORT_WHOLE`, the `NEWEST-*` markers), not derived from the rule. Mocks: the
  nine fetchers only; the store and `_fetch_dossier` are real; no model client is built, no
  network.
- **The replay reproduced:** the probe's counts equal the receipt's in every row (read and other
  folders, 1,500 and 2,500). The receipt's run used a rule that differs from `0ef1285` only in
  the header clamp (`header[:max_chars]` → `header[:max(0, max_chars)]`), which neither budget
  reaches.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low | `dossier.py::_digest_sections` (guidance `newest_first`: stored order reversed); the receipt's self-review | **The guidance offered first is the one learned last, not the newest by date.** The receipt's [C] "its only writer, the curator, appends with the day's date, so stored order is date order" does not hold: `merge_curator_output` stamps the date its caller passes, the reviewed day for the daily curator (`dossier_curator.py:219`) and the event's date for the event ingestor (`event_ingestor.py:253`), so a filing digested on Saturday lands after items dated later in the week. **[M]** 5 Dec, 25 read dossiers with open guidance: 3 hold it out of date order, and in 2 an open item is dated after the one stored last. The latest-learned item is in the new digest for 25 of 25; the latest-dated (the first stored of a tie) for 21 of 25 (old rule 2). Example 1 reproduces it at the writers' caps. The docs' "newest open guidance" means latest learned (`open_guidance`: "the latest learned last") | [BACKLOG B-209](../BACKLOG.md). No wrong decision traced; both are open guidance, and the later-learned one is often the filing itself. If promoted: offer guidance by date, newest first, stable on stored order; print order unchanged |
| L2 | low | `docs/TEAM_TESTING_GUIDE.md`, HT-04 | No human test case for the changed digest, and the receipt does not say why | Case **04-I** added with this review (documents only) |
| O1 | — | the replay | The thesis gives way in 3 of 22 read dossiers. In all three the newest observation is at the writers' cap (437 characters with its source) and the business summary at 488 to 500 of its 500 | Within the card ("say what gives way"); the receipt says it. No action |
| O2 | — | `to_digest`'s fill loop | A line passed over is not offered again, though it could fit later as its section's second line (the title no longer due). Only near a full budget | No action |
| O3 | — | the curator at 2,500 | It sees guidance in 25 dossiers (was 5) and observations in 37 (was 8), but catalysts in 7 (was 8), flows 10 (13), questions 6 (9). Its adds are matched by name or text (`dossier_curator.py:117-140`), so a section it no longer sees is not duplicated. Learning layer, observe-only | No action |

## Commands, environment and results

- Code-server, `.stockai` Python 3.13.5; worktrees at `0ef1285` and `d820597` (scratch).
- Focused, on `0ef1285`: 46 files (every test naming `to_digest`, `to_prompt_text`, the bundle
  builder, `_fetch_dossier`, `TickerDossier` or FIX-045, and the map's tests): **1,682 passed,
  4 skipped** (62 s).
- On the merge `425727e`: `generate.py` changes only the map's commit stamp (not committed);
  `check.py`: the map matches the code. Guards: broad-except OK (129 grandfathered), deletions
  OK (44), watches OK, the handoff size OK, docs check no errors.
- **Full suite:** not run again. The implementer's guarded run passed on `0ef1285`; the merge's
  code is the same; the runner runs it on the exact commit before its push.
- **Not exercised:** live bundles (their searches spend), so how often the nine sections reach
  18,000 stays the receipt's inference from input tokens **[I]**; what the change does to a score
  (paired runs spend).

## Acceptance checklist

- Final prompt text with long signatures and with nine full earlier sections holds the open
  guidance and the newest observation: **yes** (story tests; example 1 through every path's
  prompt module).
- No digest over its budget: **yes** (story test, 300 cases; example 2, 3,000).
- A short dossier's digest unchanged: **yes** (hand-written text; example 2).
- The replay's counts in the receipt: **yes**, reproduced.
- Fresh-session review: this one.

## Production

`production_verification`: `pending_deployment`. **`FIX-045-W1`** (STATE row and registry entry
added with this review): read-only, from Mon 14 Dec 18:00 IST if the 6 Dec window deploys it.
The replay's counts with the deployed module, and the analyst's input tokens by path (seven
days against the seven before). FIX-043's prompt text deploys with it (112 to 620 more
characters a path), so the token bound allows for both.

## Production read, 22 Dec 2026: FIX-045-W1 (passed)

Pass. 37 dossiers read at 1,500: latest-learned guidance 28 of 28, newest observation 37 of 37; latest-dated guidance missing from 1 (B-209 needs more than 3); median input tokens up at most 402 by path (limit 600).

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.
