# DATA-2 resume (phase 6 of 0101-0846-p6, 1 Jan 09:00, Sonnet; handed over at the context budget)

**Done, uncommitted in the tree** (nothing committed; `story/DATA-2` not made yet): the engine `core/ops/metrics_bridge.py`,
`services/data/stores/metrics_store.py` and `metrics_cards.py` (19 stores), `services/api/page_timing.py`, table `page_times`
(log_store), `scripts/ops/metrics.py`, check `metrics_current` (checks.py, milestones.yaml), the bridge run first in the 06:30
job, settings and `config.yaml metrics`. Tests: `tests/unit/ops/test_metrics_bridge_data2.py`, `tests/unit/api/test_page_times_data2.py`, 21 pass.

**Decisions:** a step of the 06:30 job, not a new job (no push window lost); a day under 95% understood stays open, a
half-of-usual day closes but reads "not known"; usual = same weekday, 4 weeks, 20 rows or more; state and copy stores have only
their size (`store_sizes`), changes of state files are not counted (no rows to count them from).

**Next, in order:** 1. `git switch -c story/DATA-2`. 2. Self-review the diff (also: `scripts/ops/metrics.py` was never run;
`by`/`where` only tested in part). 3. Docs: a short DATA-2 part in `docs/TECHNICAL_DESIGN.md`; map
(`python tools/architecture_map/model/generate.py`, test its logic) and Atlas build. 4. Guards (`git add -N` new files for
`check_broad_except`); a test reset of `page_timing` in conftest if the suite needs it. 5. Read-only production probe: the cards'
fields fit the real rows (caller values, jsonl keys; rule: read-only, counts and names only). 6. Commit, `proof main..story/DATA-2`,
packet, Opus `checker` (xhigh, still owed) with `suite start` in the clean copy. 7. Stop at `review_required` (fresh review).
Watch at acceptance: 7 days of figures against raw SQL counts in production.
