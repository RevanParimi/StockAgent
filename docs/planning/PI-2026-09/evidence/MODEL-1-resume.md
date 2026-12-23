# MODEL-1 resume (23 Dec 2026, after phase 2)

**Done:** `scripts/tier_replay.py` + `tests/unit/test_tier_replay_model1.py` (38 pass), commit `5e2dc2cc` on
`story/MODEL-1`. Nothing run. Gates and readings: [MODEL-1.md](MODEL-1.md), "The gates" and "Phase 2"; change none after a result.

**Failing tests:** none. Not yet run: full suite, proof, map.

**Next step, 10:00-16:00 or 20:00-22:45 IST** (no redeploy meanwhile: it wipes `/tmp`):
1. Check out the branch. Send the script: `B=$(gzip -c scripts/tier_replay.py | base64 -w0)`, then `railway ssh
   "mkdir -p /tmp/model1 && echo $B | base64 -d | gunzip > /tmp/model1/tier_replay.py"`.
2. `cd /app && python -B /tmp/model1/tier_replay.py prepare --to /tmp/model1/app`: it prints the environment E (about 400 MB copied).
3. In `/tmp/model1/app`: `env $E python -u -B scripts/tier_replay.py <part> --out /tmp/model1/out`. Every part
   without `--yes` first (plan), then `reports --per-path 1 --yes` as a trial.
4. Detached (`setsid nohup`), two chains side by side: `reports`, `bundles`, `chain`; and `shock`, `chat`,
   `resolver`, `distill`, `ipo`. Guess 1 to 1.5 hours. A part started again asks only what is missing.
5. A local poller copies `/tmp/model1/out` to `analysis_data/model1/` and writes the `waits_for_run` done file. Then
   `judge --out analysis_data/model1` here, and delete `/tmp/model1` in production.

**Then, a tier that passes:** the receipt's "Then, for each tier that passes" (config, chat fallback setting, tests, docs, map,
watch), suite, proof, fresh review. A tier that fails stays, with its counts.
