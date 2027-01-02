# HARNESS-43 — the push gate runs the documents check that CI runs (2 Jan 2027, autopilot 0102-1114-p7)

Lane: **light** (harness tooling, no app code). **Accepted without a fresh-session review.** Built on Sonnet 5.6;
checked by an Opus 5.6 checker (xhigh). Code in `agent-harness`: base `aac74aa`, commit `f185889`.

## Changed (`agent-harness`)
- `prepush-suite.sh`: after the note checks, `scripts/docs/check_kt_docs.py`, `scripts/ci/check_watches.py` and
  `tools/architecture_map/model/check.py` run with the product's own Python (`harness.toml`); a failing one prints its
  last 30 lines and holds the push (exit 1), before the proof and the suite.
- `tests/test_scan_secrets.py` (`PushGate`): two tests (a broken link holds, whole links let it go; each of the three
  holds by name, in the product's Python, and a passing one prints nothing).
- `docs/OPERATING.md`: the gate's new checks.

Compared with CI's `guards` job: the gate already had the notes' size, resume and reviewed-code checks; these three were
missing. The lock, broad-except and deletions guards are code checks the suite runs on the real tree: not repeated.

## Tests
- Before the change: `PushGate` 13 run, 4 failures and 1 error (both new tests). After: with `test_harness34` and
  `test_harness10`, 119 OK (6 skipped).
- The harness's whole suite (`analysis_data/fix082/harness.sh`): 63 modules, 1,926 tests, none red.
- The path that failed, with the real checks and the real gate cut before the proof: on `e9f14e5` (the commit that went
  red) exit 1, naming `evidence/HARNESS-42-resume.md` in `HANDOFF-archive.md`; on `3343d9a` all pass in 13 s.
- `autopilot.sh proof` counts no file at that repository's root as product: fail-then-pass by hand, above.

## Opus check
Accept; nothing had to change before the push. Fixed: one sentence in `OPERATING.md`. Older than this story ─► B-444 (a
hold before the suite waits and reads like a failed suite). Kept: a check that StockAgent renames is skipped silently.

## Seen in this phase, not this story
The hook that checks pushes raised a false "no change" after the harness push ─► B-445 (cause replayed).

## Production
Nothing deploys. The runner reads `prepush-suite.sh` afresh, so its 15:00 push of 2 Jan is the first to use it.
