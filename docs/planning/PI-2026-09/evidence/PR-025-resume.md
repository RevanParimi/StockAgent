# PR-025 resume (25 Dec 22:46, autopilot 1225-2239-p34, Sonnet; light: step 1 only)

**State:** code and tests written, **never run, never checked**. Uncommitted in `/home/coder/project/StockAgent`
(branch `story/PR-025` exists, empty, at `3dfd4598`): `git switch story/PR-025` carries them.
New: `core/discovery/second_run.py`, `tests/unit/test_second_run_pr025.py`. Edited: `base_orchestrator.py`,
`signal_aggregator.py`, `deep_dive.py`, `core/discovery/__init__.py`, `config.yaml`, `push_window.py`,
`test_push_window_harness34.py`, M12 runbook.

**Decisions:** a repeat is two calls (analyst, aggregator: conviction comes from the second), so 20 analyses a week,
not the card's "20 calls" (10 repeats give n 20, under 30). Run after shelf and paper reviews. A flip = the shelf's
answer differs. No new repeat after 20 min (19 Dec calls: median 24 s + 13 s), so `discovery_weekly` is 120 min
in the push window (Saturday opens 14:30). Stops itself 14 days after the first repeat.

**Next, in order:**
1. After any running suite: run the new test, `test_push_window_harness34`, discovery, orchestrator and aggregator tests.
2. Docs: AGENTIC_DESIGN §9; TECHNICAL_DESIGN (by "the bare judge"); CODEBASE (tree, config, files); TEAM_TESTING_GUIDE;
   M6-discovery; `stores.yaml` (second_runs.jsonl); `__init__.py` docstring. Then map `generate.py`, both pages.
3. Opus `checker` with the packet (owed). Proof, guards, suite. Receipt `evidence/PR-025-implementation.md`.
4. Watch `PR-025-W1` (STATE + milestones; read about 11 Jan: `second_run.summarise(second_run.load())`).
   Once on main, CLAUDE.md §3's Saturday window reads 14:30.
