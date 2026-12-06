# FIX-052 — fresh-session review

**Verdict: accepted.** Fresh-session review by autopilot `1206-2345-p1` (code-server, Opus 5.5 at
xhigh, Sun 6 Dec 2026 from 23:45 IST), a session that implemented none of the story (it was built by
`1206-0848-p6`). Merged to `main` as `45605aa`. Not deployed: it goes out with the runner's next push
of `main` in a job-free window, after the full suite on that commit (the card's date: before Sat 2 Jan
2027).

## Review input, verified

- Baseline `26e967a`, revision `1dffb68` (`story/FIX-052`, one commit).
- `git diff 26e967a 1dffb68 | sha256sum` = `61ee9080…634e`, as the receipt says (16 files, +314 −51).
- `kt_manifest.py verify FIX-052-manifest.json --rev 1dffb68`: review-input `a71a74bf…e613`,
  mismatches [].
- `main` had moved since the baseline by records only (`760f44e`: STATE, HANDOFF, its archive,
  BACKLOG, the receipt, the manifest; `7ba81cd`: TOKEN-3's card). The merge was clean;
  `git diff 1dffb68 45605aa` lists only those 7 files, so the 16 reviewed files are byte-identical
  on `main`.

## Contract checked

The card's steps 1 to 3 and its acceptance, and the receipt's three hard questions. Read: the four
code hunks; `save_enhancements` whole; `PredictionStore.__init__` and `load_enhancements`; every
paper branch of `run_daily_review` (regime, weight memory, training, shared-ledger propagation,
re-forecast, news record, dossier, thesis review, month-end step) and of `generate_forecast`;
`paper_lane.ensure_paper_envelope` and `run_paper_reviews`; every `PredictionStore(` in product code
and every product use of `PREDICTION_DATA_DIR` and of the literal `data/predictions`; the month-end
seasonal validation.

**One run traced end to end.** The Saturday paper stage: `run_paper_reviews` →
`ensure_paper_envelope` → `generate_forecast(paper=True)`: `store_root` =
`data/rl/paper/predictions` builds the store, the paper ledger is loaded, `PromptEnhancer.enhance`
→ `save_enhancements(base_dir=store_root)` writes
`data/rl/paper/predictions/<sector>/<TICKER>/<TICKER>_<YYYY-MM>_prompt_enhancements.json` (a
replaced version is kept in `data/rl/paper/archive/predictions/…`: `dropped_log_for` follows the
root). Then `run_daily_review(paper=True)`: the same `store_root`; `store.load_enhancements` reads
the paper file into the feedback agent's context ("RECURRING BLINDSPOTS"); its lessons go to the
paper ledger only (weights, shared ledgers, regime and re-forecast are skipped in the paper lane);
a thesis review that fires appends to `data/rl/paper/predictions/<sector>/<ticker>/thesis_calls.jsonl`.
The live review of the same stock (`store_root` None) reads only the live forecast's file.

**The hard questions:**

1. **Hints and thesis lines:** no paper path writes either under `PREDICTION_DATA_DIR` **[C]**, and
   R1 below finds none. **Anything else:** one write, older than this story and not touched by it:
   the month-end seasonal validation (L1). The decision gate's log line is labelled `paper_review`
   and is outside the predictions root.
2. **A live forecast and a live review are as before:** `None` resolves to the same
   `settings.PREDICTION_DATA_DIR` (hints) and the same literal `data/predictions` (thesis line)
   **[C]**; the story's two live tests pass on the old code and the new.
3. **Nothing that buys, sells, sizes or grades a live position reads the paper hints:**
   `load_enhancements` has one caller (`daily_review.py:1014`), through the review's own store; a
   paper store is built only by `paper_lane.py` and by the two workflows with `paper=True` **[C]**.
   The paper review now reads its own hints (the card's step 1); what it writes reaches only the
   paper ledger, which nothing live reads (B-158) **[C]**.

**Edges:** an empty `PAPER_PREDICTION_DATA_DIR` sends the store and both writes to the live root
together, as the store alone did before **[C]**. The hints folder upper-cases the ticker; the thesis
folder uses it as passed (the receipt's O1; the same before for the live path). The archive path is
`relative_to` a root the path was built from, so it cannot raise.

**Tests.** The three paper tests fail on the old code (run here: the four code files at `26e967a`,
3 failed, 2 passed); the two live tests are the "unchanged" guards. Expected results do not come from
the changed code: the live tree is hashed file by file, the paper file's place is named by hand, the
miss counter is a seeded constant. Stubbed: the sector graph, the close, the profile, the F&O
snapshot, the regime detector, news, NSE's market data, the off-market fetch, the feedback agent and
the thesis model call; the hermetic conftest blocks the network. No thread or process is started.

## Reviewer cases

`analysis_data/fix052-review/test_review_cases_fix052.py` (ignored; run from a detached worktree at
`1dffb68`, copied under `tests/unit/intelligence/rl/` so the hermetic conftest applies):

- **R1, the sweep.** A paper forecast, then a paper review of the same stock on the month's last
  session (thesis review firing, dossier on, month-end step on), from a temporary folder laid out
  as production, with a live folder for the same stock. Created or changed outside the paper root:
  `data/predictions/automobile/_seasonal_validation.json` (L1), the paper store's own archive and
  `decision_gate.jsonl`. No hints file, thesis line, ledger, weights, dossier or envelope in the
  live tree. It fails on the one seasonal file.
- **R2.** The live seasonal state with each active pattern at 2 misses; one paper review of Mon
  30 Nov (automobile, `SEA_AUTO_002`) that contradicts it: the live state reads 3 misses,
  `invalidated: true`. It fails, as L1 says.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low; older than the story; confirmed by local reproduction | `month_end_validation.py:53-56`, reached from `daily_review.py:1775` | A paper review of a month's last session updates the live sector's `_seasonal_validation.json` (R1, R2). Its one reader is the live month-end validation, which then sets a live lesson with that pattern's id to `still_valid=False` (or adds 0.05 confidence). No buy, sell, size or grade is shown to change [I]. Outside the card's acceptance, which is about hints | [BACKLOG B-215](../BACKLOG.md), with its trigger |
| L2 | Low; documentation; added by the story | `PRODUCT_MAP.md:797`, `TECHNICAL_DESIGN.md:1428`, M4 deep dive line 279, M6 deep dive line 179 | The new text said a paper run writes nothing outside its root **[C]**; L1 makes that untrue | Corrected in this phase's records commit (documentation only): the four passages name the remaining write; the Atlas rebuilt |
| O1 | Observation | `daily_review.py:1013-1027` | A paper review's prompt now carries up to two hints per agent, a few hundred tokens, at most about 45 paper reviews a week. The card intends it | none |

No critical, high or medium finding.

## Commands and results

| Command | Result |
|---|---|
| `git diff 26e967a 1dffb68 \| sha256sum`; `kt_manifest.py verify … --rev 1dffb68` | `61ee9080…`; mismatches [] |
| `pytest -q tests/unit/intelligence/rl/test_paper_hints_fix052.py` with the four code files at `26e967a` | 3 failed, 2 passed |
| Focused, on `1dffb68`: `tests/unit/intelligence/rl`, `tests/unit/architecture_map/test_generators.py`, `test_guard.py`, `tests/unit/test_discovery_paper_runner.py`, `tests/unit/ops/test_overwrites_kept_log2c2.py` | 1,419 passed, 5 skipped (24.7 s) |
| Guards on `1dffb68`: `check_broad_except`, `check_kt_docs`, the map's `check.py`, `check_watches`, `check_deletions`, `check_handoff_size` | all exit 0 |
| The reviewer cases R1, R2 on `1dffb68` | both fail on L1, as designed |
| After L2's correction on `main`: `npm run build` (Atlas); `node --test tests/frontend/atlas_logic.test.mjs`; `check_kt_docs`; the map's `check.py`; `test_guard.py` and `test_generators.py` | built; 65 of 65; exit 0; exit 0; 200 passed |

Not rerun here: the full suite (the implementer's PASS on `1dffb68`; the merge changes no reviewed
file; the runner runs it on the commit it pushes). Not exercised: production (nothing read), the
paper stage on real data, the browser suites other than the Atlas logic file.

## Acceptance checklist

- [x] A paper forecast leaves the live hints file byte for byte and writes the paper one (test 1, R1).
- [x] A paper review reads the paper hints (test 3).
- [x] A live forecast and a live review are unchanged (tests 2, 3 and 5; code).
- [x] The new tests fail on the old code (the three paper tests; the two others are guards).
- [x] Independent check that no paper path creates or changes a hints file under
  `PREDICTION_DATA_DIR` (R1; the code search above).
- [x] B-132 folded in (step 2).
- [x] Full suite (the implementer's, on `1dffb68`), guards, the map.
- [ ] Step 4 (the 2 Dec files in production): at the owner's word only; silence leaves them.

## Decision and follow-up

**Accepted** `1dffb68`, merged as `45605aa`. B-132 and B-142 closed; B-158 annotated; B-215 new.
`production_verification`: `pending_deployment`.

**Watch `FIX-052-W1`** (STATE and `config/milestones.yaml`), read-only, from Sat 2 Jan 2027 16:00
IST, after the first paper stage of the January cycle; deadline Tue 5 Jan 2027:

- (a) Every live-tree hints file for 2027-01 has the same `generated_at` as the 2027-01 envelope in
  its folder (a live forecast writes both the same day), and none sits in a folder without one.
  The receipt proposed "none with `generated_at` after 1 Jan"; that would read a stock first
  forecast later in the month, or a restart's self-heal (B-213), as a fail.
- (b) No `thesis_calls.jsonl` row in the live tree dated a Saturday on or after the deploy day,
  unless a live review ran that Saturday.
- (c) The paper tree holds 2027-01 hints files (none is not a fail of (a) or (b): a paper ledger
  with no misses makes none).

Pass: (a) and (b). Fail: a FIX card.
