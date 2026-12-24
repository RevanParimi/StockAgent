# HARNESS-34 resume (24 Dec, `1224-1058-p6`, Sonnet; handed over at the context budget)

**Built, uncommitted; all of it tested, none of it reviewed** ([receipt](HARNESS-34.md)).

- StockAgent, on main: `git status` shows the set. `scripts/ci/push_window.py`, `manual_run` in
  `core/ops/background_owner.py` and its nine callers, `harness.toml` (`check`), M12, CODEBASE, HANDOFF's standing
  rule, two new tests in `tests/unit/ops/`, the old window's test deleted, one line of the phase brief's test.
- agent-harness (`/home/coder/project/autopilot`, live in the working folder; never `git add -A`): `autopilot.sh`,
  `config.py`, `prepush-suite.sh`, README, example toml, `tests/test_harness34.py`. With the committed
  `harness.toml` the runner behaves as before.
- CLAUDE.md section 3 already says it (outside git).

**Tests (11:19-11:40):** StockAgent's related tests 1,142 passed and the brief's 29; the runner's 273 and then
`test_harness34` 14. The replay over 476 runs and `--live` against production are in the receipt.

**Next, in order:**
1. `python tools/architecture_map/model/generate.py`; M1-platform line 211's link to M12; `check_kt_links` if present.
2. `touch /home/coder/project/paper/experiment/planting.pause`, wait for the test lock (remove it after).
3. One packet per repository (card: STATE's row plus RULES-CHECK.md part F); full suite and checker
   (opus, xhigh) together; fix; `autopilot.sh proof`.
4. Commit `HARNESS-34:` in both; push agent-harness; done, delete this file. Live from the runner's next start
   (the autopilot's restart); only then does a daytime push happen.
