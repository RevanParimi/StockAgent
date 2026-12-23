# PR-028 resume (autopilot 1223-0601-p6, 23 Dec 2026)

**Status: review required** (decision path). Everything is on the branch `story/PR-028`, e233e0ee, one commit over `main`.
Off by default: nothing it does today changes a trade.

**Done:** the code (`core/portfolio/loss_limit.py`, new; small changes in `autopilot.py`, `deployment.py`, `pipeline.py`,
`results.py`, `digest.py`, `digest_text.py`, `explain.py`, `digest-view.jsx`, the setting), 50 tests
(`tests/unit/test_loss_limit_pr028.py`), the living documents and the map, the evidence for X, the full suite.

**Next: a fresh session's review** (one that did not build it): `git diff main...story/PR-028`, the code itself and its
own checks, not this file. Questions worth its time:
1. Can the reading, the setting or a failure in either ever cost a day's sale (`execute_advice`, before `_execute_sells`)?
2. With the limit off, is a run the same as before but for the digest's row?
3. Money in and out, holdings added without cash, points without `recorded_at` (68 of production's 110).
4. The two end conditions after a fall of over twice the limit, and the words shown then.

**On acceptance:** merge to `main`; watches `PR-028-W1` (first review day and Sunday line) and `PR-028-R1` (8 weeks of
rows, then the owner) in STATE and `config/milestones.yaml`; testing guide 07-AE's status; this file goes.

**Order:** PAPER-2 goes first (it is `in_progress` and running by itself).
