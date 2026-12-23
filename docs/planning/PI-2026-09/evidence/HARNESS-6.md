# HARNESS-6: the undo test also covers new features

Autopilot `1223-0840-p13`, 23 Dec 2026, Sonnet 5.6 at high; checked by Opus at xhigh. Light lane, accepted
without a fresh-session review. Harness repository `f3293bf` (public, code and invented data only).

## What changed

`autopilot.sh proof` (`proof.py`), which the push gate runs before every push, checked only commits that call
themselves fixes. It now also holds every other commit that changes a product file, grouped by the story id
that leads its subject, until a test fails without it. The rules by case are the table in the harness
README, "No fix or feature without a test that proves it":

- **Need no test:** documents, the architecture map, the dated registers in `config/`, the guards' baselines,
  generated files, and a `.py` or `.yaml` file that means the same as before.
- **Refactor:** let through by a commit-body line `Proof-exempt: refactor, <why>`, printed at every run. Never
  a setting, never a fix.
- **Revert:** a change like any other; it needs a test of the state it returns to.

## Decisions

- One failing test proves a whole story, as one already proved a whole fix.
- A proof must fail twice: with the product files put back, and with the map, its `model.json`, the registers
  and the baselines put back too. So a drift guard or a register test cannot stand in for a behaviour test.
- An exact-revert shortcut was built and then removed: it let a fix through without a test.

## Checks

- **Tests:** `test_proof.py`, 39 tests (32 new), each new one for a rule or a finding seen failing first; in
  the live folder `test_proof` with `test_behaviour`: 112 tests OK. With `test_push_copy`, `test_token1`,
  `test_harness17`, `test_harness22`, `test_harness30` on the scratch copy: 100 OK (before the last fix).
- **Opus check, three passes** (packet, then two re-reads): first pass 6 high or medium and 3 low (a records
  commit taking the code away from the tip; a map guard or register counted as proof; an exempt move making
  a blind test a proof; commits without an id; reverts and YAML comments held; a mistyped exemption; the
  `.lock` file; an inbox line skipped), second pass 3 high (the revert shortcut opened a fix; browser map
  tests as proof; a test reading a register), third: nothing blocks, one false hold, fixed with the
  checker's own line (byte-identical to the copy it tried). All fixed but the items under "Left".
- **Real range:** `proof origin/main..HEAD` in the live folder: PR-028 proven (fails without the change, 139
  passed with it), 0 not proven.
- **History since 10 Dec noon** (without running the tests): 11 story groups with product changes, all with a
  test file; none would have been held for having none.

## Found on the way

PR-028's `test_off_the_run_is_the_run_without_the_reading` compared the archive's `archived_at`, a clock
reading, and failed about 1 run in 10 (seen once inside the new proof, once in 10 repeats). It could have held
tonight's push. Shown with a 1.1 s wait between its three runs (fails), fixed in one line (passes); the file's
53 tests pass. StockAgent `1fd7515e`; the full suite runs on it at the push.

## Left

- `autopilot.sh:19` still says "does each fix have a test": the runner was running that file.
- An exemption reason naming an id like `SA-035b` is refused and prints `NOTE`.
- The old fix rule holds a records-only commit that names a FIX (B-332).
- One test proves a story; a test that imports a new name fails without the change whatever it asserts.

**Production:** not applicable (box tooling). The push gate reads the new file at tonight's push.
