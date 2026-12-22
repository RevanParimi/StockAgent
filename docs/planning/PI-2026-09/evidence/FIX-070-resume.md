# FIX-070 resume

**State:** built and committed on `story/FIX-070` (`bab12bbd`, one commit on `31cc15a5`), **review required**. Nothing
uncommitted. A fresh session (Opus) that did not implement reviews the diff and the code itself: `git diff main...story/FIX-070`.

**What it does:** the insider list is asked once more after 300 s; any dark signal makes `discovery_weekly` `partial`;
new check `discovery_signals_lit` tells the owner right after the job.

**Where:** `core/discovery/insider.py` (`_list_market`, `refresh_insider_trades`); `core/discovery/signals.py`
(`dark_lines`); `services/scheduler/python/scheduler.py` (`_discovery_weekly_job`); `core/ops/watchdog/checks.py`
(`_read_screens`, `discovery_signals_lit`); `config.yaml` (`after_job`); `config/milestones.yaml`.
Tests: `tests/unit/test_insider_signal_fix070.py`.

**Failing tests:** none known. The guarded suite's verdict was FAIL on one map browser test under load; its 108 checks
pass alone on this commit ([receipt](FIX-070.md), B-83). **A full PASS on this commit is still owed: run the suite.**

**Next step:** the fresh review, then merge to main and a push in the 00:10-06:20 window. Wanted live before
**Sat 26 Dec 12:30 IST**. On acceptance: receipt, "On acceptance" (B-160, the watch), and delete this file.
