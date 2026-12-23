# SA-025 — resume (in progress, light)

**Done:** step A (`0a75e0b3`) and step B (`c9cceddf`) on `main`, both checked, full suite and `proof` pass. Push pending.

**Decisions:** provider's own cost and credits, NULL = unknown; no user id; no setting; `kind` = 'model' | 'search' | 'market' in one table
(`telemetry.db` `request_attempts`); `yf.download` threads carry no run id or cause (B-343).

**Next: step C**, the card's "a run's cost can be attributed": one run's requests and cost, readable (from `request_attempts` by `run_id`; model cost
is `kind = 'model'`, beside the count of rows with no cost); a case in `docs/TEAM_TESTING_GUIDE.md`; then accept (light: full suite, guards, Opus
check) with a watch for representative real fallback rows after the deploy, and delete this file.

**Read:** `services/clients/request_attempts.py`, `log_store.py` (`log_request_attempt`, `run_context`), TECHNICAL_DESIGN "Model requests
(SA-025 step A)" and the section after it, and who already reads a run's cost (`llm_calls`, the ops routes).
