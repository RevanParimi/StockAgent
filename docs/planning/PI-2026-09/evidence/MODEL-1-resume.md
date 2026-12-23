# MODEL-1 resume (23 Dec 2026, after phase 1)

**Done:** design and pass rules only, in [MODEL-1.md](MODEL-1.md) (read "The gates" and "Build sheet"; do not
change a gate after seeing a result). No code, no branch, no paid run. Explain, brief and events passed on 15 Dec.

**Decisions:** reasoning needs two replays, R1 (aggregator, stored reports) and R2 (analyst then aggregator on
frozen fresh bundles), since the analyst sets the verdict; chat keeps mimo as fallback through a new
`llm.model_chat_fallback`; each tier moves only on its own pass.

**Files to open:**
- `scripts/fix042_replay.py` (`select_sample`, `StoredOutput`, `prompt_blocks`, `unusable`, `call_arm`)
- `scripts/role_bench.py` (`quiet_run`), `scripts/spend_cap.py`, `scripts/model_bench.py` (chat)
- `src/backend/shared/pipeline/unified_analyst.py:380-620`, `signal_aggregator.py:100-375`
- `services/data/context/bundle_builder.py:679-756`; `base_orchestrator.py:417-435`, `:525-640`
- `core/intelligence/rl/workflows/preopen_check.py:62-155`; `core/ipo/extract.py:285-350`;
  `core/intelligence/rl/agents/dossier_curator.py` (`distill_dossier`)
- `services/api/routes/ui_data.py:3463-3468`; `config.yaml:9-75`, `:796`, `:889`

**Failing tests:** none written.

**Next step:** branch `story/MODEL-1` from main; tests, then `scripts/tier_replay.py` (build sheet 1-5); run it in
production 10:00-16:00 or 20:00-22:45 IST. If the run outlasts the phase, use STATE `waits_for_run`.
