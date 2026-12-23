# UI-1 — implementation receipt

Lane: **light** (developer tooling on demo data; no buy, sell, size, grade, ledger or access change).
Accepted without a fresh-session review. Built by autopilot `1224-0316-p23` (Sonnet), finished by
`1224-0352-p24` (Sonnet), checked by an Opus subagent. 24 Dec 2026. Baseline `a534bd88`.

## What it is

`npm run ui:screens` (`scripts/ui/screens.mjs`) draws 17 screens at phone and PC size from this
checkout on demo data and invented answers (`scripts/ui/demo-api.json`), runs axe-core on each and
Lighthouse on sign-in and Today, and writes images, `scores.json` and `REPORT.md` under
`analysis_data/ui/<IST time>/`, with what moved since the last complete run. It exits 1 when a screen
did not draw or Lighthouse gave no score, and 3 when a suite or another browser is running.
`--live` opens the deployed app twice with a kept phone profile and fails if the second open does not
hold the files of the version the app serves (FIX-062).

Every UI story runs it: the rule is in AGENTS.md, the reviewer's step in REVIEW.md, the case is
TEAM_TESTING_GUIDE 11-Y. "After each deploy" is that rule, not a runner hook. The script lives in
StockAgent, not the autopilot folder, because the app and its browser tests are here.

Files: `scripts/ui/`, `tests/frontend/ui_screens.test.mjs`, `package.json`, `package-lock.json`,
`.github/workflows/ci.yml` (a sixth browser step, `test:frontend:ui`, 15 minutes; job limit 65 → 80:
the screens step already took 341 s of its 10 minutes and these tests take about 7), AGENTS.md,
REVIEW.md, PRODUCT_MAP, TEAM_TESTING_GUIDE, BACKLOG (B-344 to B-346).

## Licences and what each tool sends

| Added | Licence | What it sends |
|---|---|---|
| lighthouse 13.9.1 (dev) | Apache-2.0 | Loads the local demo server and the two Google Fonts hosts the app loads. Its error reporting is never switched on (off when used as a library). |
| axe-core 4.14.1 (dev; already in the tree through Lighthouse) | MPL-2.0, used unchanged | Nothing: it runs inside the page. |
| web-design-guidelines `command.md` (pinned copy, SHA-256 in `SOURCE.md`) | MIT | Nothing: it is text. |

73 packages are new in the lock file, all dev only, none with an install script: 50 MIT, 10
Apache-2.0, 8 BSD, 4 ISC, 1 BlueOak-1.0.0, 1 MPL-2.0, 1 MIT or CC0. The Dockerfile installs none.
A default run resolves only 127.0.0.1 and the two font hosts (`--offline`: 127.0.0.1 only).
`--live` requests the app and what it loads, signed out.

## First results (24 Dec, demo data, run `20261224-043012`)

34 of 34 drawn, no sideways scroll. axe-core: `color-contrast` 940 elements, `region` 88,
`button-name` 66, `label-content-name-mismatch` 28, three smaller rules. Lighthouse accessibility 79
(sign-in) and 89 (Today), best-practices 100 and 96, performance 43 to 64 in this run (it moves with
the box's load). `analytics` and `logs` are drawn without data, and the report says so. `--live`
passed against the deployed app: service worker v24, as in the checkout. Findings are B-344, B-346.

## The Opus check (three passes, read only)

First pass: changes requested. Acted on: Today and the inbox's Brief tab were one screen (merged; a
test hashed only phone images and passed by luck); a screen showing its own error counted as drawn;
`--live` did not compare the phone with the server's version; the axe and Lighthouse test could pass
with no result; the phone's sideways-scroll check could not see an overflow (`innerWidth` grows with
the content: confirmed, 52 px reported for about 1,300); the comparison's baseline, per-rule changes,
seeded chart numbers, the busy check's wiring and report wording; backlog wording. Six new or changed
tests were seen failing on the earlier code. Second pass: the stuck-phone test passed for a reason it
did not claim (`sw.js` activates even when its install fails) and nothing tested the error-state
check; both fixed. Third pass: accepted, one comment corrected.

Not done: a tall page's image can show the bottom bar about 40 px above its end (cutting the image at
the window could lose real content on a part sized by the window's height). No test for exit 1 on a
Lighthouse error. `--live` checks the version's name and that its cache holds files, not each file
(`app_update.test.mjs` covers refilled-with-old-files in CI).

## Tests

- `node --test tests/frontend/ui_screens.test.mjs`: 14 of 14 (418 s). After the third pass's small edits
  the 5 tests they touch were rerun and passed; the other 9 were not rerun.
- `tests/unit/ops/test_ci_checks_fix035.py` 35 passed; KT, handoff, resume and broad-except guards pass.
- Full guarded suite on this code, 24 Dec 04:50 to 05:23 IST: main step 11,433 passed, 5 skipped,
  1 xfailed; browser step 61 passed, **1 failed**: `test_architecture_map_browser_suite` (107 of 108 node
  tests; the failing one's name was cut from the log). The step took 32 minutes at load average about 70.
  UI-1 touches no file of the architecture map, so load is the likely cause; **not confirmed**.
- Finished by autopilot `1224-0608-p1` (Sonnet), which rebased the commit onto `a87cf373` (records only; no
  code changed, so the Opus check still covers it). Full guarded suite, 24 Dec 06:10 to 06:54 IST: main step
  11,433 passed, 5 skipped, 1 xfailed; browser step **62 passed**, the map test that failed before included.
- `autopilot.sh proof main..HEAD`: `proven  UI-1: fails without the change, passes with it`.
- Reviewed code: base `a87cf373`, diff digest (sha256, docs excluded) `dfa88f2433079407`.
- **Accepted without a fresh-session review** (light lane).
