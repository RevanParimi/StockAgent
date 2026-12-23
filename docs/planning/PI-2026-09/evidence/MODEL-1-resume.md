# MODEL-1 resume (23 Dec 2026, after phase 3)

**Done:** fast passed, bulk failed (stays on v4-flash), explain, brief and events passed on 15 Dec: [MODEL-1.md](MODEL-1.md),
"Phase 3". Their switch to 1214 is on `story/MODEL-1` (`6400d4cf`), parked. Change no gate after a result.

**Running:** `reports`, `bundles`, `chain` in production's `/tmp/model1`. `tmux -L model1` (`~/work/model1_fetch.sh`) copies the rows to
`analysis_data/model1/` and writes `done` there when both have ended; its log is `fetch.log`.

**Next step:**
1. Remove `waits_for_run` from STATE. No `done` file: read `/tmp/model1/run-*.log` and `.err` in production. A part started
   again asks only what is missing (`/tmp/model1/go.sh` shows the command; only 10:00-16:00 or 20:00-22:45 IST).
   A redeploy wipes `/tmp`.
2. On the branch: `.stockai/bin/python scripts/tier_replay.py judge --out analysis_data/model1`. Reasoning moves only if
   `reports` and `chain` both pass with no row missing.
3. **If it passes:** `llm.model_reasoning` to 1214 (config, `base.py:32`), new `llm.model_chat_fallback` = mimo for
   `ui_data.py:3464-3468` (`test_the_chat_falls_back_to_another_vendor` holds it), the documents. **If not:** its counts go in
   `config.yaml`'s tier notes and the receipt.
4. `config/decision_changes.yaml`; the map's sources (`curated/modules/M01-platform.yaml:210-222`, `atlas/M1.yaml:327-334`),
   `generate.py`, both pages; a watch (calls on 1214 by caller, failures, brief's words).
5. Merge main into the branch, suite, proof, self-review of the whole diff; then `review_required`.
6. Delete `/tmp/model1` in production once judged (the safety rail wants a backup receipt: the rows here).

**Failing tests:** none known; the map's guards will fail until step 4.
