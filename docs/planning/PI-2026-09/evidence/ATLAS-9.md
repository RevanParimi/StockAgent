# ATLAS-9: the 3D map retired

**Lane: light** (developer documentation; nothing the app runs, ships or reads). Owner, 29 Dec 2026: "Ya retire 3D map, if
its no use". Built by hand in a chat, branch `story/ATLAS-9`, base `32636aaf`.

## What changed

- **Removed:** `tools/architecture_map/viewer/`, `docs/architecture-map/index.html`, the 3D, flat-map and galaxy tests and
  their harness, three npm scripts and three CI steps (the job's limit 80 to 45 minutes).
- **Kept and moved:** `flow.js` (a logic tree as a flowchart), unchanged, into `atlas/src/lib/`; its 23 tests into
  `tests/frontend/atlas_flow.test.mjs`, word for word except how a part is looked up.
- **Kept:** the generator, `model.json`, `TREES.md`, `check.py`. The guided tour stays in the model: TREES.md prints it.
- **Documents:** the map's README, DESIGN (section 11 keeps its number), UI-CHECKLIST, ATLAS-SPEC, CODEBASE, the technical
  design, the test documents, tester row 11-P, AGENTS.md's rule. The Atlas rebuilt from them.
- **Not built:** old addresses (`index.html#m=M5.2`) do not lead to the Atlas: the page that held them is gone.
- `test_viewer_browser_map002.py` keeps its name: the paper's running experiment (`plant.py`) lists it.

## Before and after

| | Before | After |
|---|---|---|
| Browser step of the suite | 1,814 s (62 passed) | 796 s (59 passed) |
| Full suite | about 48 min (29 Dec 04:00) | 34.5 min |
| The map's pages | 3,008,297 + 2,546,099 bytes | 2,546,146 bytes |
| Lines | | 16,269 removed, 386 added |

The three tests fewer are the three pytest wrappers of the removed browser files. One run each: load on the box differs.

## Checks

- **Full suite** in the clean copy on `1e82e1b572d3d9a729ee3f5e8a81c72b6bfa8502`, 29 Dec 13:58 to 14:32 IST: 12,739 passed,
  5 skipped, 1 xfailed; 59 passed.
- Diff digest (`git diff 32636aaf 1e82e1b5 | sha256sum`): `20f41c6d658e2fa9bc49856acfb296295758d07d8cc8ffb129f3f999a347f95e`.
- A search of the repository for the viewer's folder, page, tests and scripts finds them only in dated records (planning,
  the walkthrough of 26 Nov). Guards run: the map's, the KT's, broad-except.
- Self-reviewed by its builder; no second reader looked at it. CI has not run on it yet.
- **An accident:** the page was built at 13:56 beside a paper test run, which the guard stopped for memory. The paper's driver
  waits and repeats that check by itself.

## Left to do (needs no running phase)

1. Merge `story/ATLAS-9` into main. If a product file changed on main since `32636aaf`, run the generator and rebuild the
   Atlas (not beside a suite).
2. STATE: ATLAS-9 `done`, this receipt, `blocked_reason` cleared. HANDOFF: remove its line under "Waits for you"; the
   standing rule "And rebuild both pages" becomes "And rebuild the Atlas" (`tools/architecture_map/atlas` alone).
3. After the push: `check_github_ci.py` green, with three browser steps.

`tools/architecture_map/viewer/node_modules` and `dist` stay in the checkout, ignored by git: the harness's bench links them
for old commits.
