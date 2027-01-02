# HARNESS-42 resume (light)

**Done:** built on `story/HARNESS-42` (`ec449abb`), 7 of 8 Opus findings fixed, 80 tests pass; harness part done
and pushed (`aac74aa`). Detail: [receipt](HARNESS-42.md).

**Decided:** one hash in each field; `"none: <why>"` for no merge; light rows skipped; comment-only .py changes
still count (the reviewer commits them before recording).

**Ruled out:** reading the first hash of a free-text field (DATA-3's row holds step 1's first); asking each stacked
story to match the merge alone (`50a79a05` held nine).

**Next, in order:**
1. On the branch, merge main. Add watch `HARNESS-42-W1` (STATE row and `config/milestones.yaml`, `needs: read`,
   due 13 Jan, deadline 15 Jan): run the check, and on a false alarm fix it and move `BLOCKS_FROM`. The module's
   docstring already names it.
2. `generate.py` and the Atlas build, then `autopilot.sh proof main..story/HARNESS-42`.
3. Opus checker on the StockAgent diff (`bench_packet.py main ...`) beside the full suite.
4. `git merge --no-ff` to main; card's "After"; STATE done (no watch verdict owed for production:
   `not_applicable`); delete this file.

If DATA-3 is done by then, its row needs `reviewed_revision` and `merged_revision`, one hash each.
