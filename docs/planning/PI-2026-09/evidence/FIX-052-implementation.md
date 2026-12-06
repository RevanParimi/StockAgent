# FIX-052 — implementation receipt: a paper run keeps its prompt hints and thesis lines in the paper tree

**Story:** [FIX-052](../stories/FIX-052.md), P2, from BACKLOG B-142's trigger seen in production by
[FIX-048](FIX-048.md)'s step 1 (5 Dec 2026); B-132 folded in by the card's step 2. Profit-path
step: **measure** (the live daily review grades each forecast and its miss analysis writes the live
lessons; the hints sit in that analysis's prompt).

**Lane: decision path, in doubt** (AGENTS.md step 4; the card's own call): the live daily review
puts these hints into its miss-analysis prompt. **Status: `review_required`.** Built in one
session: autopilot `1206-0848-p6`, code-server, Opus 5.5 at xhigh, from 08:48 IST on Sun 6 Dec.
The fresh review follows in another session.

## What changed

| File | Change |
|---|---|
| `core/intelligence/prompt_enhancer/enhancer.py` | `save_enhancements(..., base_dir=None)`: the hints go to `{base_dir}/{sector}/{TICKER}/{cycle}_prompt_enhancements.json`; `None` is the live root (`settings.PREDICTION_DATA_DIR`), as before. Its archive of a replaced file follows the same root (`dropped_log_for(path, base_dir)`). The module docstring now names the real reader (the store's daily review), not "each agent" |
| `core/intelligence/rl/workflows/generate_forecast.py` | One `store_root` (the paper root for `paper=True`, else `None`) builds the store and is passed to `save_enhancements` |
| `core/intelligence/rl/agents/thesis_reviewer.py` | `review(..., base_dir=None)`: the `thesis_calls.jsonl` line goes to `{base_dir or "data/predictions"}/{sector}/{ticker}/`; `None` keeps the live path byte for byte (the fixed relative path, not the setting) |
| `core/intelligence/rl/workflows/daily_review.py` | One `store_root` builds the store and is passed to the thesis review |
| `tests/unit/intelligence/rl/test_paper_hints_fix052.py` (new) | 5 tests, below |
| Docs | KT (`TECHNICAL_DESIGN.md`, Company knowledge): the paper lane keeps its lessons, hints and thesis lines in its root and trains nothing live (was "learning writes disabled", not so for its own ledger, B-142); `PRODUCT_MAP.md` (the paper-lane row, principle 11); M4 deep dive (the two "leaks" paragraphs become the current design plus the measured residue); M6 deep dive (the leak sentence, two line numbers). The map's paper-lane text (M4.2's tree, M6's tree, store `S.paper`) corrected; model regenerated; viewer and Atlas rebuilt |

No human testing case changes: nothing on a screen changes (HT-06 stays true).

**Decisions taken** (routine): B-132 in the same change (one keyword and one call site, as small
as the hints); the live thesis path kept as the literal `data/predictions` rather than the setting,
so a live review writes exactly where it did (aligning them is not this card); one root variable
per workflow so the store and its writes cannot diverge; the map's text corrected because B-142
names it.

## Tests

| Command | Result |
|---|---|
| `pytest -q tests/unit/intelligence/rl/test_paper_hints_fix052.py`, new code | 5 passed |
| The same, on the old code (the four code files stashed) | 3 failed (the three paper tests), 2 passed (the two live guards), as designed |
| Focused: `tests/unit/intelligence/rl` (77 files), `tests/unit/architecture_map/test_generators.py`, `test_guard.py`, `tests/unit/test_discovery_paper_runner.py`, `tests/unit/ops/test_overwrites_kept_log2c2.py` | 1,419 passed, 5 skipped (26 s) |
| `scripts/ci/guarded_suite.py` (full suite, memory guard) on the clean tree at `1dffb68` | PASS (exit 0): main 9,434 passed, 5 skipped, 1 xfailed in 7 min 30 s, peak anon 1,622 MB; browser 62 passed in 16 min 19 s, peak anon 2,104 MB; nothing left behind; 09:15 to 09:39 IST |
| Guards: `check_broad_except`, `check_kt_docs`, architecture map `check.py`, `check_watches`, `check_deletions`, `check_handoff_size` | all exit 0 |

**A first run, on `99177d8`** (the same diff on base `d09a37d`, from 08:59 IST): the main step had 1
failure in 9,434 (7 min 19 s, peak anon 1,593 MB), `test_the_repositorys_watches_load_and_name_real_checks`:
the `SA-042-W1` registry entry that SA-042's review added on `main` names no guide case, which an
eyes watch must. Not this diff (it does not touch `config/milestones.yaml`). Fixed on `main` as
`26e967a` (the action names guide 12-X; guide 12-X now says SA-042 accepted; the test file 81
passed, `check_watches` exit 0), the story rebased onto it as `1dffb68` (same diff, same digest),
and the browser step, then at 657 s, stopped by this session so that the suite runs once, whole,
on the commit under review.

What the 5 tests hold (the live tree is compared file by file, path and SHA-256, over
`PREDICTION_DATA_DIR` and its archive; the paper file's place is named by hand; the run happens
from a temporary folder laid out as production, `data/predictions` and `data/rl/paper/predictions`,
so the thesis reviewer's relative live path lands in the test's live root):

- **A paper forecast leaves the live tree and keeps its hints in the paper root.** A live hints file
  for the month (a sentinel list) and a paper ledger with a miss count are seeded; the real
  `generate_forecast(paper=True)` runs (the sector graph, the price, the profile and the F&O fetch
  stubbed): the live tree is identical, the live file byte for byte, and
  `<paper>/pharma/PAPERCO/PAPERCO_<month>_prompt_enhancements.json` holds hints whose
  `based_on_miss_counter` is the paper ledger's. Old code: the live file is replaced (fails).
- **A live forecast still writes its hints in the live root**, from the live ledger, and nothing
  in the paper root (passes on both, the "unchanged" guard).
- **End to end:** a paper forecast makes hints; then the paper review of the stock puts the first
  paper hint into the feedback agent's input ("RECURRING BLINDSPOTS") and not the live sentinel, and
  the live review of the same stock puts the live sentinel in and not the paper hint. Old code: the
  paper hints are not in the paper store (fails).
- **A paper review keeps its thesis line in the paper root** (the thesis review made to fire, its
  model answer stubbed): the live tree is identical and has no `thesis_calls.jsonl`; the paper
  folder holds one line, `PAPERCO`, 0.9, intact. Old code: the line lands in the live tree (fails).
- **A live review keeps its thesis line where it was** (`data/predictions/pharma/PAPERCO/`), and
  nothing in the paper root (passes on both).

No test starts a thread or process of its own (box rule: under 100).

## Self-review

- **Live paths are unchanged.** A live forecast and a live review pass `None`, which resolves to the
  same `settings.PREDICTION_DATA_DIR` (hints) and the same literal `data/predictions` (thesis line)
  as before; the guards above pin both.
- **One behaviour change in the paper lane, intended by the card's step 1:** the paper review now
  finds the paper forecast's hints and adds them to its own miss-analysis prompt (before, the paper
  store had no hints file, so it added none). No reader of the paper results feeds a buy, sell or
  size (M6 deep dive) **[C]**.
- **An empty `PAPER_PREDICTION_DATA_DIR`** sends the store and both writes to the live root
  together, as the store alone did before: the store and its writes cannot split.
- **What earlier paper runs left in the live tree stays** (the 19 December hint files of 2 Dec, 7 of
  them over the live forecast's; 20 folders holding only `thesis_calls.jsonl`): the card's step 4,
  production writes, at the owner's word only. January's live forecast writes the live hints again
  on 1 Jan.
- **O1 (note, no entry):** the thesis line's folder uses the ticker as passed, the store upper-cases
  it; the same before for the live path, and the paper lane passes shelf symbols, upper case **[I]**.
  No product code reads `thesis_calls.jsonl` (M4 deep dive).

## Review input

- Baseline `26e967a` (main), revision `1dffb68` (`story/FIX-052`, local only, one commit).
- `git diff 26e967a 1dffb68 | sha256sum` =
  `61ee9080bc92f3631eb3a77ed8c1532eecb4c21fd62916edcabd067dfbba634e` (16 files, +314 −51).
- Manifest [FIX-052-manifest.json](FIX-052-manifest.json): 16 files, git blob and SHA-256 per file; review-input SHA-256
  `a71a74bff2fc306140615768003c74e9f4116e57063c68a310172b75a751e613`; `kt_manifest.py verify … --rev 1dffb68`:
  mismatches [].
- Read first: the four code hunks (about 30 lines), then the test file.
- Hard questions for the reviewer: (1) can any paper path still create or change a file under
  `PREDICTION_DATA_DIR`, hints, thesis lines or anything else? (2) is a live forecast and a live
  review byte for byte as before? (3) does anything that buys, sells, sizes or grades a live position
  read the paper hints now?

## Rollout (after acceptance)

- Deploys with the runner's next push of `main` in a job-free window; the card's date: accepted and
  deployed before Sat 2 Jan 2027.
- Card step 4 (restore the 7 replaced live hint files, take the 6 paper-only ones out) only at the
  owner's word; silence leaves them.
- **Proposed watch `FIX-052-W1`** (the accepting review registers it, STATE and milestones), read-only,
  on or after Sat 2 Jan 2027: (a) no live-tree hints file for 2027-01 with `generated_at` after
  2027-01-01; (b) no `thesis_calls.jsonl` row in the live tree dated a Saturday on or after the
  deploy day (live reviews run Monday to Friday); (c) the paper tree holds 2027-01 hints files.
  (a) and (b) pass at zero; (c) missing is not a fail of (a) or (b).
