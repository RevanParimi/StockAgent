# HARNESS-34 resume (24 Dec, `1224-1051-p5`, Sonnet; handed over at the context budget)

**Done, uncommitted on main:** `scripts/ci/push_window.py` rewritten (windows from the scheduler's own
timetable; `--for`, `--live`); new `tests/unit/ops/test_push_window_harness34.py`, 33 passed (alone).
Its table equals CLAUDE.md section 3's windows. No Opus check, suite, proof or commit yet.

**Next, in order (tests first):**
1. Drop `tests/unit/ops/test_push_window_harness1.py` (old window, now fails); run `check_deletions.py`.
2. The app does not record hand-started runs: `core/ops/background_owner.py` `manual_run(kind)` writes
   `data/ops/manual_runs/<pid>-<hex>.json` {kind, started_at, host, pid}, removed at the end, never raises.
   Wrap `scheduler_api` `_review_task`/`_forecast_task`, `server._self_heal_rl`, `discovery_api` `/run`,
   `portfolio_api` manual advisor `_task`.
3. `autopilot/`: `config.py` takes `[push] check` (list) OR the old three settings. `autopilot.sh`
   `in_window`: run it `--for 45 --live` before the suite (in `$REPO`), `--live` after (in the copy);
   a hold returns 6; one push per window (`flags/pushed_in` = the check's line); with `check`, documents
   go alone only within 4 h of `docs_alone_from`. Old path unchanged (`test_decide`, `test_harness10`
   cut `in_window`/`docs_wait` out by text). Also example toml, README.
4. Daytime pushes: PAPER-3 planting holds the suite lock. Idea: `[push] pause_file`
   (`paper/experiment/planting.pause`), touched for the push, removed only if the runner made it.
5. `harness.toml` `check`; CLAUDE.md section 3, HANDOFF's push rule, M12 (lines 86, 150-161),
   CODEBASE.md:259; map check.
6. Sim over `devops-product/docs/push-window/runs.txt`; suite; checker (opus xhigh); proof; commit
   `HARNESS-34:`; push agent-harness. Live only after the autopilot restarts.
