# PAPER-2 resume (after autopilot 1222-1100-p1, Sonnet 5.6)

**Done** (receipt [PAPER-2.md](PAPER-2.md), "Phase 4"), outside git in `/home/coder/project/paper/experiment/`: review code (`live.py`), the draw (`draw.json`), and the planting driver `plant.py` (258 tests green; two Opus checks, accepted). No paid planting call yet, ledger empty.

**Files:** `plant.py` (`drive`, `check`, `plant_session`, `collect`), `tests/test_plant.py`, `live.py`, `expt.py` (hash filed, do not change).

**Exact next step:** (1) with `CLAUDE_CONFIG_DIR` of the account set, run one session: `/home/coder/project/StockAgent/.stockai/bin/python plant.py run --sessions-only --max 1` (06:20-23:00 IST); read its ledger row, `key/<folder>.json` and patch. (2) `plant.py run --max 1` (check, 06:20-20:30, up to 3 h; no other suite meanwhile). (3) Then `plant.py run` in tmux `-L replay` session `planting`, log to `runs/plant.log`; later phases read `plant.py status`. Stop it with one signal only.
(4) Before the reviews: `live.run_review` takes the box suite lock (test first, Opus check), run `item_copy` on all 10 items; `expt.drive` with `live.review`, stop $285. (5) Amendment 2 draft, PAPER-3's estimate.
No failing tests. Open Lows: receipt. Known gap for the paper: raw sockets pass the regex layers.
