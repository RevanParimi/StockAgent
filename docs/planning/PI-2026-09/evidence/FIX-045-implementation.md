# FIX-045 — implementation receipt (handed over, in progress)

**Status: `in_progress`.** Autopilot `1205-1756-p1` (Opus, 5 Dec 2026, 17:56 to about 19:00
IST) built the change and ran the replay, then handed over at the context budget (TOKEN-2).
The code is **not committed**: docs, the map, the guards, the full suite and the self-review
of the whole diff have not run on it. The finishing session self-reviews the whole story diff,
runs the suite and the guards itself, and names both sessions here. No Opus check is owed
(built on Opus).

**Lane: decision path**: what the analyst reads when it scores a stock, so the verdict a buy
needs and the SELL verdict the sell rule reads. Profit-path step: invest, and sell. A fresh
review follows.

## Uncommitted, on `story/FIX-045` (the branch is at `main`)

| File | What |
|---|---|
| `src/backend/shared/schemas/dossier.py` | `to_digest` shares its budget; `_digest_sections`, `_DigestSection`, `_SHARED_FILL` |
| `services/data/context/bundle_builder.py` | `to_prompt_text`: the nine sections before the dossier are capped at 18,000, the dossier's block follows outside the cap; `DOSSIER_SECTION` |
| `tests/unit/test_dossier_digest_fix045.py` | new, 18 tests (the digest; the final prompt text through the real `_fetch_dossier` and store) |
| `tests/unit/test_bundle_builder.py`, `tests/unit/test_lenses_pr032.py` | the old cap assertions now read the new contract (the nine cut at the cap, the dossier after it) |
| `scripts/fix045_replay.py` | new: the step 3 replay, self-contained (B-41), old and new rule loaded from source |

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

`railway ssh` piped probes from StockAgent, 5 Dec about 18:10 to 18:55 IST, imported no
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

## Tests so far

- Focused: the story file and the digest, bundle, lens, provenance and FIX-004 suites,
  **337 passed**.
- On the old code (`dossier.py`, `bundle_builder.py` from `fc5931f`): **14 of 20** story tests
  fail (12 of 18 new, and the two changed cap tests); the six that pass are the "nothing
  else changes" checks.
- **Not yet run:** the full suite, the guards, a test for `scripts/fix045_replay.py`.

## Found on the way

- **The daily curator is asked to confirm or contradict a signature by its id**
  (`core/config/prompts/shared/dossier_curator.py:21`), **but the digest shows no id**, so
  `merge_curator_output` (`dossier_curator.py:85-97`) never matches one **[C]**. Pre-existing,
  latent (the learning layer; nothing decided reads it beyond the digest's order): a BACKLOG
  entry, not yet written.
- B-134's trigger ("FIX-045 is built") is met once FIX-045 is accepted.

## Next, in order (the finishing session)

1. `git switch story/FIX-045`; read the whole uncommitted diff.
2. Living docs: `docs/modules/M4-learning.md` (1.5, the rule and the table above),
   `docs/RL_DESIGN.md:1203`, `docs/AGENTIC_DESIGN.md:172-174`, `docs/modules/M3-research.md:131`,
   `docs/modules/M2-data.md:245`, `CODEBASE.md:700` and `:878`; the Atlas if a cited section
   changes.
3. BACKLOG: the curator's signature ids (above); B-134's note.
4. A small test for `scripts/fix045_replay.py`.
5. Stage the new files, then `python tools/architecture_map/model/generate.py` and the
   guards (`check_broad_except` skips untracked files).
6. Full suite through `scripts/ci/guarded_suite.py`, in the background.
7. Self-review of the whole diff; commit on `story/FIX-045`; records on `main`
   (`review_required`, this receipt with its manifest and digest). Then FIX-045's fresh review.

Replay command, for the reviewer: compose `analysis_data/fix045/p3_replay.py` again (the old
rule as `OLD_SRC` from `git show fc5931f:src/backend/shared/schemas/dossier.py`, the new as
`NEW_SRC`, then the script) and pipe it by the read-only probe pattern.
