# FIX-045 — implementation receipt

**Status: `review_required`.** Built across two sessions (TOKEN-2):

- **Autopilot `1205-1756-p1`** (Opus 5.5 at xhigh, 5 Dec 17:56 to 18:10 IST by its run files'
  times): the rule, the bundle change, 18 story tests, the replay script and the replay on
  production; handed over at the context budget (`d820597`, code uncommitted).
- **Autopilot `1205-1810-p2`** (Opus 5.5 at xhigh, from 18:10 IST) finished it: read the
  whole diff and self-reviewed it, one fix (the header cut clamps a negative budget), two
  more story tests and the replay script's test, the living docs and the Atlas, BACKLOG,
  the map, the guards, the full suite, the commit.

No Opus check is owed (built on Opus). **Lane: decision path**: what the analyst reads when
it scores a stock, so the verdict a buy needs and the SELL verdict the sell rule reads.
Profit-path step: invest, and sell. Its fresh review is next.

## The change, on `story/FIX-045` (`0ef1285` on `d820597`, one commit, local only)

| File | What |
|---|---|
| `src/backend/shared/schemas/dossier.py` | `to_digest` shares its budget; `_digest_sections`, `_DigestSection`, `_SHARED_FILL` |
| `services/data/context/bundle_builder.py` | `to_prompt_text`: the nine sections before the dossier are capped at 18,000, the dossier's block follows outside the cap; `DOSSIER_SECTION` |
| `tests/unit/test_dossier_digest_fix045.py` | new, 20 tests: the digest; the final prompt text through the real `_fetch_dossier` and store; every line a whole digest prints can be given |
| `tests/unit/test_fix045_replay.py` | new, 4 tests of the replay script (counts by hand, no ticker or text printed) |
| `tests/unit/test_bundle_builder.py`, `tests/unit/test_lenses_pr032.py` | the old cap assertions read the new contract (the nine cut at the cap, the dossier after it) |
| `scripts/fix045_replay.py` | new: the step 3 replay, self-contained (B-41), old and new rule loaded from source |
| Docs | `docs/modules/M4-learning.md` 1.5 (the rule, the replay's table), `M2-data.md`, `M3-research.md`, `docs/RL_DESIGN.md` (23.x `to_digest`), `docs/AGENTIC_DESIGN.md` (6), `CODEBASE.md` (two settings) |
| Map | Atlas `M2.yaml` (the worked example, the check question, the dossier passage), `M04-learning.yaml` (the replay script); `model.json`, `TREES.md`, `atlas.html`, `index.html` regenerated |

## The rule (step 1)

- A dossier whose whole digest fits prints exactly as before (a test holds the old text
  written out by hand).
- One that does not fit fills the budget in `_SHARED_FILL`'s order: the newest open guidance
  item and the newest observation (by date), then business and thesis, then the second and
  third guidance and observation with one signature between, then the rest in print order.
  A line that does not fit is passed over and the next is offered, so one long section cannot
  remove the ones after it. Sections and lines print in the usual order; lines are whole.
- No digest is over its budget (the header is cut only below any budget a caller passes).
- The budget stays **1,500**: the replay shows it holds the newest guidance and observation
  in every dossier (the card's condition). What gives way: the thesis in 3 of 22 dossiers,
  and some catalyst and open-question lines.

## Step 2: the 18,000 cut

- **Measured with no spend instead of live bundles** (those spend on searches; the card asks
  first). `telemetry.db` holds the analyst's input tokens, not the bundle (probe 2, 1,037
  successful calls in 30 days). Fitting `tokens = (fixed prompt + bundle) / r` across the five
  paths' medians gives r about 3.2 characters a token and a **median bundle of about 10,500
  characters** on every path (all five within 4% of each other) **[I]**. The highest generic
  run implies about 18,500 (one run); 17 of 441 generic runs about 14,700 to 16,300. So the cut
  rarely if ever binds today.
- The dossier's block still follows the cut (the card's acceptance needs it with nine full
  sections). When the nine are under 18,000 the prompt text is as before (a test); when they
  fill it they are cut exactly as before and the dossier follows. The prompt can then be at
  most the digest plus 13 characters longer. Nothing else gives way.

## Step 3: the replay (read-only on production, standing word, CLAUDE.md section 9)

`railway ssh` piped probes from StockAgent, 5 Dec 17:59 to 18:08 IST (the output files' times), imported no
product module (the two rule files were sent as source), wrote, sent and spent nothing;
counts and lengths only, no ticker or text printed. Probes and outputs:
`analysis_data/fix045/` (`p1_shape`, `p2_tokens`, `p3_replay`). The old rule is `main`'s
`fc5931f`. **37 dossiers in folders an analysis path reads** (34 on 1 Dec), 17 in others.

At the analyst's **1,500** (read folders; dossiers whose digest reaches the section, lines):

| Section | Holding | Reach before | Reach after | Lines held | Before | After |
|---|---|---|---|---|---|---|
| business | 29 | 29 | 29 | 29 | 29 | 29 |
| thesis | 22 | 22 | **19** | 22 | 22 | 19 |
| signatures | 37 | 13 | 17 | 221 | 31 | 33 |
| **open guidance** | 25 | **2** | **25** | 96 | 6 | 50 |
| catalysts | 28 | 3 | 3 | 131 | 4 | 3 |
| flows | 34 | 7 | 7 | 34 | 7 | 7 |
| open questions | 29 | 5 | 3 | 97 | 11 | 5 |
| **recent observations** | 37 | **3** | **37** | 185 | 15 | 93 |

- Newest guidance item in the digest: **2 → 25 of 25**; newest observation: **3 → 37 of 37**.
- Length: before median 920 (max 1,493), after median 1,464 (max 1,500); none over budget;
  3 digests unchanged.
- At the curator's **2,500**: thesis 22 of 22 kept; signatures reach 19 → 37 (lines 77 → 110);
  guidance 5 → 25; observations 8 → 37; catalysts 8 → 7, flows 13 → 10, questions 9 → 6; median
  1,206 → 2,432; none over.
- The 17 dossiers no path reads (out of scope, SA-026): newest guidance 3 → 8 of 8,
  observations 4 → 17 of 17.

## Tests and checks (on `0ef1285`)

- **Story tests:** 22 (20 in the new digest file, the two changed cap tests). On the old code
  (`d820597`, in a detached worktree) **16 of 22 fail**; the six that pass are the "nothing
  else changes" checks (a short dossier unchanged, the text under the cap as before, the
  dossier last, a whole dossier printing every section). The replay script's 4 tests are
  new code and pass on both.
- **Near the change:** 14 files (the story files, bundle and sector bundles, lenses and their
  scripts, FIX-004's brief, no analysis, FIX-030's evidence, peers, the chat brief tool, the
  investment case, the map's generators and guard): **749 passed**.
- **Guards:** broad-except OK (129 grandfathered), deletions OK (44 listed), watches OK (64
  open), the handoff size OK, docs check no errors; map regenerated, viewer and Atlas rebuilt.
- **Full suite** (`scripts/ci/guarded_suite.py`) on `0ef1285` (about 18:16 to 18:42 IST): **PASS** (main 9,358
  passed, 5 skipped, 1 xfailed, 486 s, peak anon 1,641 MB; browser 62 passed, 1,010 s, peak
  anon 2,037 MB; nothing left running; anon back to 1,140 MB from 1,142).

## Self-review [code inspection; not the fresh review]

- **What moves once deployed:** for a dossier over 1,500 characters the analyst reads the
  newest open guidance and observations (replay: every read dossier that has them), and the
  thesis gives way in 3 of 22. A dossier that fits reads as before. What it changes in a
  score is not measured (paired runs spend).
- **The other readers of the same digest:** the daily curator (2,500) now sees guidance and
  observations in long dossiers, so its `met`/`missed` guidance updates may rise (the
  learning layer); the chat tool's `get_ticker_dossier` (2,000) shows the same. The bare
  judge leaves the dossier out (`LEFT_OUT`), unchanged. `run_schedule.py:524` prints a whole
  digest's length, unchanged.
- **Tokens [I]:** the median digest grows from 920 to 1,464 characters, about 170 input
  tokens an analysis at about 3.2 characters a token; about 1,037 analyst calls in 30 days,
  so about 176,000 input tokens a month. The bundle can be at most the digest plus 13
  characters longer than before, and only when the nine sections fill 18,000 (rare, step 2).
- **"Newest" guidance** is the latest stored: its only writer, the curator, appends with the
  day's date, so stored order is date order **[C]** (`dossier_curator.py:105-115`).
  Observations are sorted by date.
- **A line longer than the budget** is passed over. Writers cap guidance at 200 characters
  (source 80) and observations at 300, so none reaches 1,500 today.
- **Fixed in the self-review:** a negative budget cut the header from the end
  (`header[:-n]`) and returned more than the budget; it now clamps at 0. No caller passes one.
- **Merge with FIX-042** (`story/FIX-042`, not merged): both regenerate the map pages, and
  both edit `docs/modules/M3-research.md` (this story one sentence in 1.4). Whichever merges
  second regenerates the map and rebuilds the pages; a text conflict is resolved by hand.

## Found on the way

- **B-208** (BACKLOG): the daily curator is asked to confirm or contradict a signature by its
  id (`core/config/prompts/shared/dossier_curator.py:21`), but the digest shows no id, so
  `merge_curator_output` (`dossier_curator.py:85-97`) never matches one **[C]**. Latent,
  pre-existing; the digest's line format is kept.
- **B-134** (the distill's 20,000 cut): its trigger "FIX-045 is built" is noted; the replay
  leaves that cut as it was. Look again at acceptance.

## Review input

- Baseline `d820597`, revision `0ef1285` (`story/FIX-045`, local only, one commit).
- `git diff d820597 0ef1285 | sha256sum` =
  `3fca784aaa84f895974482677a44de0074b29367b6bbbc0c877e099c94322371` (19 files, +830 −109).
- Manifest [FIX-045-manifest.json](FIX-045-manifest.json): review-input SHA-256
  `0a4f4945bab906825e4a9c94d43a9d7b4f515383b3bc53ada16255d2f596db83`;
  `kt_manifest.py verify … --rev 0ef1285`: mismatches [].
- The replay's probes and outputs are on the code-server only (`analysis_data/fix045/`).
  Replay command, for the reviewer: compose `p3_replay.py` again (the old rule as `OLD_SRC`
  from `git show d820597:src/backend/shared/schemas/dossier.py`, the new as `NEW_SRC`, then
  `scripts/fix045_replay.py`) and pipe it by the read-only probe pattern.

## Production watch (proposed, added with acceptance)

`FIX-045-W1`, read-only, from the deploy: the replay's counts with the deployed module
(every dossier in a read folder, at 1,500), counts only. **Pass:** the newest open guidance
item and the newest observation are in the digest of every read dossier holding them, none
is over its budget, and the analyst's median input tokens a path (telemetry, 7 days) rise by
under 400.
