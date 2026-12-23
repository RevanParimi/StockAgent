# HARNESS-30 — receipt

**Phase:** autopilot `1223-0721-p9` (Sonnet 5.6), 23 Dec 2026. **Lane: light** (harness tooling; no buy, sell, size
or grade). **Done**, accepted without a fresh-session review (finished by autopilot `1223-1040-p6`, Sonnet 5.6).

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

## Finishing session (`1223-1040-p6`)

- Merged `main` into `story/HARNESS-30`, then `story/FIX-006`. Self-review of the story diff: the code (all but tests and
  the map) is byte for byte what the Opus check read, sha256 `400dd9a7…`, so that check still holds. Since the base only
  a one-line test fix of PR-028 came to `main`.
- `autopilot.sh proof main..HEAD`: `proven  HARNESS-30: fails without the change (1 failed, 20 passed), passes with it
  (29 passed)`; 0 not proven.
- The new push rule needs no restart: the runner re-read `autopilot.sh` when the 09:55 start took it over.
- Watch `HARNESS-30-W1` (STATE and `config/milestones.yaml`), due 30 Dec.
- Full suite: PASS through the guard on 23 Dec (10:43 to 11:26 IST), on the merged code with these records: main 11,025 passed, 5 skipped, 1 xfailed, peak anon 1,825 MB; browser 62 passed, peak anon 1,934 MB.
- **Slip, after the suite:** a document-test command matched no file, so `pytest -q` got no path and ran the whole suite
  bare, outside the memory guard, for about 10 minutes (about 11:27 to 11:38 IST) beside HARNESS-29's own test run. Stopped;
  peak box anon 2,084 MB, box check clear, no file changed. Then only the 29 test files that read the records, by name:
  976 passed.
