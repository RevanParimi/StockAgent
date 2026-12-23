# SA-025 — resume (in progress, light)

**Done:** step A on `main` (`0a75e0b3`, push pending). Step B **built, uncommitted on `main`**: 58 SA-025 tests pass, Opus check done, **no suite
result** (stopped for the fix), `proof` not run. Do not commit step B before the fix.

**Next:** fix the check's findings, listed in `SA-025-implementation.md`, "Step B" (1 high: hook the `curl_cffi` `Session` class, drop
`counted_call` and the `nse_market.py` edits; 2 medium: causes on the paid fallbacks; lows 5-7). Then: Opus check of the fixes, `generate.py` and both
page builds if a `.py` moved, the suite, commit, `autopilot.sh proof`.

**Files (uncommitted):** new `services/clients/request_attempts.py`, `tests/unit/test_request_attempts_sa025.py` (`count_yahoo`/`plain_nse`
tests near the middle); changed `llm_attempts.py`, `tavily_fetcher.py`, `log_store.py`, `news.py`, `macro_news_fetcher.py`, `search_shadow.py`,
`mf_herding.py`, `nse_market.py`, `calendar_updater.py`, `factor_regime.py`, `price_interpolator.py`, `feedback_agent.py`, `thesis_reviewer.py`,
`unified_analyst.py`, `ui_data.py`, `server.py`, `M01-platform.yaml`, map model and pages, `TECHNICAL_DESIGN.md`, `M1-platform.md`,
`CODEBASE.md`, BACKLOG (B-343).

**Decisions:** provider's own cost/credits, NULL = unknown; no user id; no setting; `kind` = 'model' | 'search' | 'market' in one table; NSE hooked
on `nse.NSE._req`/`_download`; `yf.download` threads carry no run id (B-343).

**Then step C:** one run's requests and cost, readable; a TEAM_TESTING_GUIDE case; watch at acceptance.
