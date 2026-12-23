# SA-025 — resume (in progress, light)

**Done:** step A, model requests: `services/clients/llm_attempts.py` (the wrapped `send`), `log_request_attempt`
and table `request_attempts` in `services/data/stores/log_store.py`, `tests/unit/test_llm_attempts_sa025.py`
(20). Receipt: `SA-025-implementation.md`. No failing tests.

**Decisions:** provider's own cost only, NULL = unknown; no user id; no setting; `kind` = 'model' | 'search' |
'market' in one table.

**Next, step B:** count search and market requests where they are sent:
- Serper `services/data/fetchers/news.py:148,228,271`, `services/background/macro_news_fetcher.py:249,290`
- Tavily `services/clients/tavily_fetcher.py:91`; Exa via `services/data/fetchers/search_shadow.py:343`
  (also its direct model call, `:361`)
- market: `observed_download` (`services/data/stores/source_health.py:111`), the `yf.Ticker(...)` `.info` and
  `.history` calls, `nse_client.py`. yfinance has no clean transport hook: count at the call, and say so.
Record a fallback cause where one provider stands in for another, and for app retries of a model call.
Tests owed: cache hit (no row), provider fallback, nested callers (no double row), cancellation.

**Then step C:** one run's requests and cost, readable; a TEAM_TESTING_GUIDE case; watch at acceptance.
