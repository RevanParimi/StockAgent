# PR-032 resume (24 Dec, 1224-1757-p14)

**Done:** code accepted and live, setting off; coverage read passed (28 Nov). The bench `PR-032-B1` was started once, in
production, on 24 Dec 17:58 IST: 20 stocks, 20 industries, analyst mimo-v2.6-pro. **Never start it a second time: it spends.**

**Running:** the bench in the container (about 35 min), and here `autopilot/runs/pr032-bench.sh` (detached, log beside it),
which copies the rows to `analysis_data/pr032/bench-2026-12-24/` and writes `autopilot/runs/pr032-bench.done`, saying how it ended.

**Next:**
1. Remove `waits_for_run` from the row. Read the `.done` file. "lost" or "gave up": look for `/tmp/pr032_bench.json` over
   `railway ssh` first; a second run is a new spend, so record why before it.
2. Work the figures out again from `pr032_bench.json` with `summarise` and `render` of `scripts/lenses/bench.py`, and by hand
   for the share and |C - B|. Errored stocks: name them, with n. Read some A and B titles.
3. Receipt, section "PR-032-B1": every figure with its n, the rule's outcome as the script's docstring fixes it, and the limits
   already written there.
4. Outcome:
   - **No benefit:** the setting stays off, the card closes `done`.
   - **B, or B and C, ready:** the setting still stays off. Switching on is the owner's word (CLAUDE.md section 9): ask
     "switch the lenses on?" in one line with the figures, and go on with other work. If C is held back, B alone needs a way to
     drop the block, which the one setting does not have: say so.
5. The watch leaves STATE and `config/milestones.yaml` together, its row to the history archive. HANDOFF; when `done`,
   delete this file and run `scripts/docs/archive_done_tasks.py`.
