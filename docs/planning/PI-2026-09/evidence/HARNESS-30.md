# HARNESS-30 — receipt

**Phase:** autopilot `1223-0721-p9` (Sonnet 5.6), 23 Dec 2026. **Lane: light** (harness tooling; no buy, sell, size
or grade). **Not accepted yet:** StockAgent's full suite has not run; the paper reviews hold its lock.

## Built

- **agent-harness:** `autopilot.sh` (documents-only commits wait; `push_wait` 48 h), `protocol.md` (checker beside
  the suite, read only; never watch a background run, `waits_for_run`), `README.md`, `tests/test_harness30.py`.
- **StockAgent, branch `story/HARNESS-30`** (base `55dc5fb1`): `scripts/docs/phase_brief.py`, its test
  `tests/unit/test_phase_brief_token1.py`, `AGENTS.md` step 2, the regenerated map.
- **On main (records):** STATE (`HARNESS-27`, `HARNESS-28`: `depends_on` PAPER-3 became `comes_after`; PAPER-2
  `waits_for_run`), the card, this receipt.

## Decisions

- "Documents" = `docs/` and `.md` at the root. A prompt kept as `.md` elsewhere is code. In doubt it is pushed sooner.
- Documents go out alone from 04:45 IST, or once one is 20 h old (a phase can run across 04:45).
- A wait has a `look_at` time as well as a done file, so a run that died is found.
- Selected before PR-020: the owner's line says "before PR-032", which heads STATE's ready queue, and it could be
  built while the suite lock was held.

## Tests (each part's test seen to fail first)

- agent-harness: the whole test folder, 1,007 tests OK on the final files (`test_harness30` holds parts 1 to 3);
  committed and pushed as `6f68b53`.
- StockAgent, this one file only: `test_phase_brief_token1` 29 of 29 (part 4).

## Opus check (`checker`, xhigh), with the autopilot packet cut to the story's files

No bug in the push path. Fixed, failing tests first: documents could miss a night; a waiting `todo` story was still
selected; `~nobody` in `done_file` crashed the brief; a finished run lost to the active story; four gaps in the
protocol's wording. Left: an unknown id in `comes_after` is ignored (low). No test names a held `next_task` as failing
before (the code was right).
Second look at the fixes (same checker): one more gap, nothing removed `waits_for_run` after the run ended, so that
story would stay ahead of all others; the protocol and AGENTS.md now say the phase that takes it up removes it
(test seen to fail first). Known: the runner may pick the model from the old `active_task` once, and a documents push
started after about 05:35 can still miss the window, as before.

## Owed before "done"

Full suite on `story/HARNESS-30` through the guard, merge to main, watch `HARNESS-30-W1` (STATE and
`config/milestones.yaml`), a restart for the push rule (the runner that is running has the old `autopilot.sh`).
