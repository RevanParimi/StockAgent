# FIX-070 resume

**Done (22 Dec, `1222-0702-p7`):** diagnosis, `FIX-036-W1` closed, build sheet. **No code, no branch, nothing uncommitted.**

**Read:** [receipt](FIX-070.md), "Build sheet" A, B, C and the test list: it is the design; build it as written.

**Decisions:** retry once after 300 s with a new NSE client, for the market list only; an empty market list is an error;
any dark signal makes the job `partial`; new watchdog check `discovery_signals_lit`, run right after `discovery_weekly`,
subject = signal and screen day, repeat 14 days.

**Files:** `core/discovery/insider.py:194-275`; `core/discovery/__init__.py` (`insider_trades` keys at the end of
`run_discovery_cycle`); `core/discovery/signals.py` (new `dark_lines`); `services/scheduler/python/scheduler.py:821-899`;
`core/ops/watchdog/checks.py:821-895`; `config/milestones.yaml` (`discovery_guard_sources_live`); `config.yaml:215-220`.

**Failing tests:** none written yet.

**Next step:** `git checkout -b story/FIX-070`, write `tests/unit/test_insider_signal_fix070.py`, see it fail, then build
A, B, C. Patch `ins._wait` in the fixtures `insider_env` and `market`, or a failing list sleeps 5 minutes.
Wanted live before Sat 26 Dec 12:30 IST: fresh review and push by the 26 Dec 00:10 window.
