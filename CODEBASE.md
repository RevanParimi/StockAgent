# CODEBASE.md

Developer quick-reference for the StockAgent codebase. All entries verified against source files.
Last full verification: **2026-07-18** (post audit Waves A–H — the Wave E deletion pass removed
~570 dead files, so trees you may remember from older commits are intentionally absent).
For the system-level map (the three loops, the 25 scheduled job IDs, data layout), start with
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 1. Module Map

```
StockAgent-main/
├── services/                      # Runtime services layer
│   ├── api/                       # FastAPI application
│   │   ├── server.py              # App factory, lifespan, route mounting, RL self-heal, the background work's start
│   │   ├── auth.py                # M0 identity: get_current_user / require_owner (bearer session,
│   │   │                          #  owner-passthrough when AUTH_REQUIRED=false) + check_scheduler_key
│   │   │                          #  machine gate; Atlas C8 binds the request user to LLM-cost
│   │   │                          #  telemetry (_attribute_telemetry → log_store.current_user_id)
│   │   ├── log_buffer.py          # In-memory ring buffer for /ui/logs
│   │   └── routes/                # All API route files (see Section 2)
│   │                              # NB: the agentic chat loop lives in routes/ui_data.py
│   │                              #     (the old chat_graph.py LangGraph DAG was removed 2026-06-03)
│   │                              # rl_monitor.py — real /ui/rl/* adapters over PredictionStore
│   ├── background/                # Background jobs
│   │   ├── macro_news_cache.py    # Daily macro news cache reader/writer
│   │   └── macro_news_fetcher.py  # Serper/Tavily-based macro news fetcher
│   ├── clients/                   # Shared HTTP/API clients
│   │   ├── llm_client.py          # OpenRouter LLM wrapper (single factory; per-call telemetry,
│   │   │                          #  JSON_MODE_EXTRA_BODY, retry/deadline helpers); its clients
│   │   │                          #  observe every chat completion (SA-035 step B)
│   │   ├── llm_attempts.py        # SA-025 A: one `request_attempts` row per model request sent,
│   │   │                          #  the SDK's retries included (cause, latency, reported cost)
│   │   ├── llm_failures.py        # SA-035 B: a failed call's class (auth/credits/rate_limit/
│   │   │                          #  network/invalid_output/other), one [llm] line, the class
│   │   │                          #  kept for its llm_calls row; feeds the streak, alerts credits
│   │   ├── request_attempts.py    # SA-025 B: the same rows for search and market-data requests
│   │   │                          #  (requests calls, the curl_cffi session class, the nse package)
│   │   └── tavily_fetcher.py      # Tavily full-page extraction client
│   ├── data/                      # Data persistence
│   │   ├── backup.py              # Nightly volume backup: zip + manifest + restore drill + 7-copy rotation that keeps the last drill-passing archive; a bad file is left out and named (never emailed)
│   │   ├── offsite.py             # Encrypted off-site copy (S3-compatible or mounted dir)
│   │   ├── restore.py             # Restore drill + CLI (never restores over data/)
│   │   ├── verdict_store.py       # Atlas C2 — VerdictStore facade (the ONLY user-plane importer
│   │   │                          #  of the intelligence plane; delegates PredictionStore reads +
│   │   │                          #  publishes ticker_verdicts projections — plane boundary, R1)
│   │   ├── stores/                # eod_store.py (per-day parquet EOD cache) · telemetry stores
│   │   │                          #  (run_logger, api_usage, analysis_logger, score_store,
│   │   │                          #   log_store — BP4: llm_calls.user_id + cost_by_user_day;
│   │   │                          #   SA-035 B: llm_calls.error_class + status_code) ·
│   │   │                          #   user_store.py (M0 auth: users/sessions/invites/quota) ·
│   │   │                          #   atlas_store.py (Atlas M1: FK-linked data/atlas.db user-plane
│   │   │                          #    core — user_instruments, ticker_verdicts, outbox,
│   │   │                          #    feedback_events; DPDP delete_user_completely) ·
│   │   │                          #   job_outcomes.py (record_job_run: each run's row in
│   │   │                          #   telemetry.db job_runs + last-run view
│   │   │                          #   → /scheduler/status "last_runs")
│   │   ├── cache/                 # Data caching utilities
│   │   ├── financials/            # Reported figures, each with the day it became public
│   │   │                          # (filings, yahoo, store, block, shadow; read by no analysis)
│   │   ├── context/               # Context-building helpers + bundle_builder.py
│   │   │                          # (Unified Sector Analyst — one-pass SectorDataBundle)
│   │   └── fetchers/              # Market/news data fetchers (+ bhavcopy.py, bulk_block.py,
│   │                              #  surveillance.py — discovery guard data; ipo.py — IPO lists;
│   │                              #  corporate_action_list.py — NSE's split/bonus list, cached;
│   │                              #  nse_disclosures.py — insider, SAST, pledge, shareholding, results rows;
│   │                              #  close_verifier.py — yfinance×NSE close cross-check +
│   │                              #  poisoning detector + non-finite sanitizer, the RL loop's
│   │                              #  price-integrity gate)
│   └── scheduler/
│       └── python/
│           ├── scheduler.py       # APScheduler BackgroundScheduler — all 28 jobs (Jobs 16-18 =
│           │                      #  Atlas universe/cost-rollup/retention, dormant until ATLAS_ENABLED)
│           │                      # (see docs/ARCHITECTURE.md §3 for the full schedule table)
│           ├── job_runs.py        # the wrapper every job runs through: records each run's
│           │                      #  outcome (ok/partial/failed/skipped_by_gate) · JOB_IDS
│           ├── guest_book.py      # FRESH-1: the guest books' 20:00 job (reviews, forecasts, trades)
│           └── review_runs.py     # the daily review's run record, whoever ran it: the 16:30
│                                  #  job's, and manual reruns (the two routes, the self-heal)
│                                  #  merged into the session's record
├── src/                           # Source packages
│   ├── backend/                   # Python backend agents
│   │   ├── sectors/               # The five analysis paths (one call each)
│   │   │   ├── registry.py        # Unified ticker→sector map + SectorRegistry class
│   │   │   ├── automobile/        # Automobile path (9 dimensions)
│   │   │   │   ├── pipeline/
│   │   │   │   │   └── orchestrator.py   # AutomobileAgentOrchestrator (SECTOR_NAME only)
│   │   │   │   ├── prompts/       # unified.py: the one analysis prompt
│   │   │   │   ├── config/settings.py    # Automobile-specific config
│   │   │   │   └── schemas/
│   │   │   ├── banking_bfsi/      # Banking/BFSI path (6 dimensions)
│   │   │   │   └── pipeline/orchestrator.py  # BankingAgentOrchestrator
│   │   │   ├── it_sector/         # IT path (8 dimensions)
│   │   │   │   └── pipeline/orchestrator.py  # ITAgentOrchestrator
│   │   │   ├── renewable_energy/  # Renewable energy path (6 dimensions)
│   │   │   │   └── pipeline/orchestrator.py  # RenewableAgentOrchestrator
│   │   │   └── generic/           # Compass Phase B — sector-agnostic unified graph for
│   │   │       │                  #  auto-promoted tickers outside the 4 native sectors
│   │   │       ├── pipeline/orchestrator.py  # GenericSectorOrchestrator (8 dimensions)
│   │   │       ├── prompts/       # unified.py (one-call prompt)
│   │   │       └── config/settings.py        # AGENT_WEIGHTS ← settings.GENERIC_AGENT_WEIGHTS; TICKERS=[]
│   │   └── (dead intelligence/, api/ subtrees deleted — audit Wave E 2026-07-17)
│   │
│   │   # src/backend/shared/ — shared machinery across sectors:
│   │   ├── shared/
│   │       ├── clients/           # Shared API clients
│   │       ├── config/
│   │       │   └── settings/base.py   # Master settings file (all env vars)
│   │       ├── data/              # Data helpers
│   │       │   ├── instruments.py         # Instrument registry: dated identity + price basis
│   │       ├── pipeline/          # THE analysis engine:
│   │       │   ├── base_orchestrator.py   # resolve → bundle → analyse → aggregate;
│   │       │   │                          #  a run that scores nothing raises
│   │       │   │                          #  AnalysisUnavailable (no backup method)
│   │       │   ├── no_analysis.py         # AnalysisUnavailable, scored_nothing, the user message
│   │       │   ├── unified_analyst.py     # Unified Sector Analyst — one-call dimension scoring
│   │       │   ├── signal_aggregator.py   # learned weights + conflict detection + LLM verdict
│   │       │   ├── decision_gate.py       # Essential-data gate: actionable/degraded/abstain,
│   │       │   │                          #  decision_gate.mode record|enforce, skip log
│   │       │   ├── verdict_shadow.py      # observe-only threshold(composite) lane
│   │       │   │                          #  → data/rl/verdict_shadow.jsonl (audit Wave G)
│   │       ├── prompts/           # Shared prompt templates
│   │       └── schemas/
│   │           └── feedback.py    # Feedback/RL schemas (src path)
│   └── frontend/
│       ├── UI_SPEC.md             # Internal UI spec (outside the served folder)
│       └── prototypes/            # THE real frontend — vanilla-React JSX; the image serves it
│                                  #  compiled (scripts/frontend/build.mjs), a checkout as it
│                                  #  is (Babel in the browser); PWA (sw.js + VAPID push).
│                                  #  chat-markdown.js = the chat reply → HTML boundary;
│                                  #  demo-fixtures.js = sample data, requested only with
│                                  #  ?demo=1 (no screen falls back to it); members load the
│                                  #  Today/Portfolio/Ideas/Ask screens only, the owner's browser
│                                  #  also loads the operator screens (SA_OPERATOR_FILES);
│                                  #  browser tests in tests/frontend/ (npm run test:frontend).
│                                  #  (The old TypeScript/Vite src/frontend/web scaffold was
│                                  #   deleted in audit Wave E — it was never the deployed UI.)
├── core/                          # Core intelligence layer (shared across sectors)
│   ├── config/                    # Settings (config.yaml is the tunables source of truth)
│   ├── utils/
│   │   └── atomic_io.py           # mkstemp + os.replace atomic JSON/text writes (audit AUD-057);
│   │                              #  replace_with_retry: Windows-only retry of a transient
│   │                              #  PermissionError on the rename
│   ├── intelligence/
│   │   ├── rl/                    # Reinforcement learning feedback loop
│   │   │   ├── agents/            # feedback_agent (direction scoring: NEUTRAL correct only on
│   │   │   │                      #  FLAT moves — Wave G), weight_adapter, thesis_reviewer,
│   │   │   │                      #  dossier_curator, event_ingestor, question_researcher
│   │   │   ├── algorithms/        # price_interpolator.py, forecast_basis.py, lesson_emphasis.py (executable claims)
│   │   │   ├── conviction/        # tracker.py (conviction streak)
│   │   │   ├── eval/              # Read-only evaluation harness (metrics, synthetic, run_eval CLI)
│   │   │   ├── stores/            # prediction_store.py, ledger_propagator.py (archival +
│   │   │   │                      #  resurrection), offmarket_fetcher.py (bulk/block off-market),
│   │   │   │                      #  store_inventory.py + store_migration.py (store manifest, quarantine)
│   │   │   ├── workflows/         # generate_forecast.py, daily_review.py (Step 8.5 = dossier
│   │   │   │                      #  curator), preopen_check.py, month_end_validation.py,
│   │   │   │                      #  sector_router.py, review_outcomes.py (daily-review job counts)
│   │   │   ├── nse_calendar.py    # NSE trading day calendar
│   │   │   └── calendar_updater.py
│   │   ├── regime/                # Market regime detection
│   │   │   └── detector.py
│   │   ├── seasonal/              # Seasonal pattern calendar + validator
│   │   ├── fno/                   # F&O data helpers
│   │   └── prompt_enhancer/
│   │       └── enhancer.py        # Prompt enhancement with RL lessons
│   ├── portfolio/                 # Compass Phase A: per-user virtual portfolio (see below)
│   │   ├── store.py               # PortfolioStore — per-user JSON holdings/ledger/digest
│   │   ├── pricing.py             # close_on() — yfinance + NSE cross-check entry pricing;
│   │   │                          #  session_close() also names the bar's session
│   │   ├── corp_actions.py        # Corp-action sync (splits/bonuses) into holdings
│   │   ├── identity_reconcile.py  # Operator plan/apply for demerged or unresolved holdings
│   │   ├── promotion.py           # Auto-promotion into managed_tickers.json universe
│   │   ├── advisor.py             # Deterministic HOLD/ADD/TRIM/EXIT verdicts, ATR-scaled stops
│   │   │                          #  + explain_triggers() (codes -> plain English, shared by
│   │   │                          #  brief/weekly/alerts); SWITCH never targets a held symbol
│   │   ├── narrator.py            # BULK-tier LLM narration of advice
│   │   ├── digest.py              # EOD portfolio digest builder (carries switch_candidate
│   │   │                          #  so the brief can name the destination)
│   │   ├── pipeline.py            # run_post_review_pipeline() orchestration entry point
│   │   ├── autopilot.py           # Compass Autopilot: deterministic verdict executor (see below)
│   │   ├── deployment.py          # Idle-cash deployment: breadth, the regime's target, the
│   │   │                          #  stop rule and the run's record (switch ships off)
│   │   ├── universe.py            # Atlas C4 — nightly Universe recompute (Job 16): user_instruments
│   │   │                          #  refcounts → instruments demand tiers/cadence (no user_id, R1)
│   │   └── retention.py           # Atlas C9 — nightly prune (Job 18): bounds ticker_verdicts /
│   │                              #  outbox / value_history / sessions; all caps via cfg()
│   ├── discovery/                 # Compass Phase B: weekly discovery funnel (see below)
│   │   ├── __init__.py            # run_discovery_cycle() — single orchestration entry point
│   │   ├── price_view.py          # The EOD store read as each share's own history: one
│   │   │                          #  equity row a day, splits and bonuses converted (FIX-034)
│   │   ├── universe.py            # EQ-series + price-floor universe from the EOD window
│   │   ├── guards.py              # Threshold gates (liquidity, T2T, circuits, ASM/GSM and
│   │   │                          #  suspension, float, promoter pledge); a source dark for
│   │   │                          #  every symbol is one degraded check, not one per symbol
│   │   ├── signals.py             # 6 quant signals (pure pandas, zero LLM); None = unavailable
│   │   ├── insider.py             # insider_buying: every company's NSE insider filings, cached
│   │   ├── screen.py              # Weighted percentile-rank composite → ScreenResult persistence
│   │   ├── deep_dive.py           # Stage-3 LLM one-call dives + sector inference
│   │   ├── shelf.py               # Discovery Shelf (cap/displace, stale rotation, promote)
│   │   ├── dive_record.py         # dives.jsonl: every dive as issued, append-only (PR-017); dive_reads.jsonl: what each read (PR-044)
│   │   ├── bare_judge.py          # The second judge: a plain model's BUY/SKIP per new dive
│   │   ├── challenge.py           # PR-024: a second call argues against each BUY dive; recorded and graded, never used
│   │   ├── second_run.py          # PR-025: some analyses asked twice on one bundle; measured, never used
│   │   ├── paper_lane.py          # Paper envelopes + weekly paper reviews (ISOLATED lane)
│   │   └── ipo_tracker.py         # Stage-2 IPO/new-listing scoring + lock-in calendar
│   ├── events/                    # Daily company-event feed (Jobs company_events_am/_pm; KT §4).
│   │   │                          #  Outside intelligence/: it reads users' holdings (R1)
│   │   ├── feed.py                # run_event_feed(): tracked stocks → NSE filings + news →
│   │   │                          #  classifier → store; caps, identity, same-day ingestion
│   │   ├── sources.py             # NSE rows / Serper results → cited items (id, source date,
│   │   │                          #  company mention check)
│   │   ├── classify.py            # One events.model call per batch + grounding (cited item, figures)
│   │   ├── sale_kinds.py          # Which NSE announcements may sell a holding, by NSE's own words
│   │   ├── disclosures.py         # NSE insider/SAST/pledge/shareholding rows → events, by rules
│   │   └── store.py               # EventStore: data/events/<SYMBOL>.jsonl, state.json, runs.jsonl,
│   │                              #  ownership/<SYMBOL>.json (shareholding XBRL figures)
│   ├── delivery/                  # Compass Phase C: M4 proactive delivery (see below)
│   │   ├── channels.py            # web-push (pywebpush+VAPID) + SMTP email; PushStore;
│   │   │                          #  deliver(): queued (outbox) or delivered (inline); stale-sub pruning
│   │   ├── alerts.py              # AlertEvent + deduped emit, queued vs delivered (alerts_sent.jsonl)
│   │   │                          #  + emit_owner_alerts (operator notices: the owner only),
│   │   │                          #  emit_alerts_broadcast (market notices: every subscriber)
│   │   │                          #  and a per-account Inbox read (load_recent_alerts)
│   │   │                          #  + optional title/headline/status/next_step/docs (Inbox card)
│   │   │                          #  and render_alerts_html for the email body
│   │   ├── ops_alerts.py          # Job crashed / zero-output / partial-output / reconcile-drift
│   │   │                          #  operational alerts (audit AUD-039/084/090); `detail`
│   │   │                          #  names the missing tickers and why; the first model call
│   │   │                          #  of a day refused for credits (SA-035 B)
│   │   ├── brief.py               # Morning brief builder (08:50 IST job)
│   │   ├── weekly.py              # Weekly review builder (Sun 18:00 IST job); switch
│   │   │                          #  suggestions carry why-leave + the destination's thesis
│   │   ├── index_watch.py         # Index constituent diff -> inclusion/exclusion alerts: each
│   │   │                          #  account's own stocks to it (emit_alerts), shelf ideas to all
│   │   └── outbox.py              # Atlas C7 (BP2) — durable delivery outbox: deliver() enqueues
│   │                              #  per-channel rows when ATLAS_ENABLED; singleton-owner drainer
│   │                              #  claims each atomically (queued→sending CAS) → send + backoff
│   ├── pipeline/                  # Live shim for the automobile path via sector_router
│   │   └── orchestrator.py
│   └── schemas/
│       ├── feedback.py            # Canonical feedback/RL schemas
│       └── pipeline.py
├── scripts/
│   ├── model_bench.py             # Chat-tier model comparison harness (fabrication/latency/cost)
│   ├── reasoning_bench.py         # Reasoning-tier model benchmark
│   ├── role_bench.py              # One model per role (explain, events, brief) on our own data
│   ├── role_bench_collect.py      # Its inputs, collected read-only from production's stores
│   ├── gen_vapid_keys.py          # One-time VAPID keypair generation (web-push)
│   ├── clean_ledger_errors.py     # One-off ledger repair utility
│   ├── seed_autopilot.py          # One-time Autopilot seed: equal-weight holdings + autopilot=True
│   ├── missed_risers.py           # Read-only report: where the discovery funnel lost the stocks
│   │                              #  that rose (and the ones that fell) over the last 60 sessions
│   ├── screen_cut.py              # Read-only report: does the weekly screen's cut choose? Each
│   │                              #  stored screen's candidates against the rest, graded forward
│   ├── rule_replay.py             # Read-only report: the fixed rules replayed over past years, two
│   │                              #  versions side by side, nothing later than the day read
│   ├── rule_replay_live.py        # Read-only report: that replay set beside the live book
│   ├── ci/check_broad_except.py   # CI guard: no new unlogged broad except; the
│   │                              #  grandfathered handlers are in broad_except_baseline.txt
│   ├── ci/check_deletions.py      # CI guard: no new delete of a file or table without a
│   │                              #  listed reason (deletions_allowlist.txt; docs/modules/DELETIONS.md)
│   ├── ci/guarded_suite.py        # Runs the tests in two steps under a memory and time guard
│   │                              #  (Linux): stops over 2,400 MB anon, ends what tests leave;
│   │                              #  one guarded run at a time on the box (a second exits 6)
│   ├── ci/push_window.py          # May main be pushed now? No job running or due in 40 minutes, from
│   │                              #  the job timetable; --live asks the app; the autopilot asks it
│   ├── ci/guard_forced_memory.py  # The guard's proof: grows to 3.5 GB; skips without the guard
│   ├── ci/check_github_ci.py      # What GitHub's CI says about a pushed commit (no token)
│   ├── ci/check_handoff_size.py   # CI guard: HANDOFF.md's current section stays within 8 KB
│   ├── ci/check_resume.py         # CI guard: a story in flight has its resume file (≤ 2 KB); a done one has none
│   ├── ci/check_reviewed_code.py  # CI guard: a merged decision-path story holds the code its review
│   │                              #  accepted; reports until 16 Jan 2027, then fails
│   ├── ci/check_lock.py           # CI guard: requirements.lock agrees with requirements.txt, and
│   │                              #  the image, CI and setup_dev.sh install through it
│   ├── docs/phase_brief.py        # One call under 6 KB for the start of a planning phase: box
│   │                              #  check, git and the push window, STATE's top fields and one
│   │                              #  story's row, watches due, the handoff's "Now"; never STATE whole
│   └── ci/gha_test_annotations.mjs # CI's failed browser tests as GitHub annotations
├── tests/                         # Test suite (how to run: tests/TEST_DOCUMENTATION.md)
│   ├── conftest.py                # Shared fixtures; imports hermetic.py before any app code
│   ├── guard_plugin.py            # The guard's pytest plugin: running test, leftover processes
│   ├── proc_tree.py               # Linux process-tree helpers: ends processes by lineage
│   ├── hermetic.py                # Hermetic boundary: no .env, no outbound network (sockets,
│   │                              #  DNS, curl_cffi), each test in an empty working directory,
│   │                              #  checkout data/ logs/ outputs/ unreachable
│   ├── ci_annotations.py          # In GitHub Actions, each failure as an annotation (hermetic.py
│   │                              #  writes them at the run's end)
│   ├── api/                       # API-level tests
│   ├── contract/                  # Cross-module contract tests (LLM migration, scheduler wiring)
│   ├── fixtures/                  # Shared test fixtures
│   ├── integration/               # Integration tests
│   └── unit/                      # Unit tests
├── tools/                         # Developer tooling: never copied into the image
│   └── architecture_map/
│       ├── model/                 # The architecture map's model (MAP-001): generate.py writes
│       │                          #  docs/architecture-map/model.json and TREES.md from the code
│       │                          #  and curated/ (YAML); check.py is the CI guard
│       └── atlas/                 # The map's page, the Atlas (ATLAS-2): its own npm project
│                                  #  (plain DOM, Vite, ELK for flowcharts); npm run build writes
│                                  #  docs/architecture-map/atlas.html from model.json,
│                                  #  model/curated/atlas.yaml and model/curated/atlas/*.yaml
│                                  #  (the written parts, held to the model by src/lib/written.js)
│                                  #  and cited sections of docs/TECHNICAL_DESIGN.md; "Ask the
│                                  #  Atlas" (ATLAS-7): src/lib/{passages,kt,words,ask,packet}.js;
│                                  #  Stories, overlays and glossary (ATLAS-8):
│                                  #  src/lib/{story,money,glossary}.js (money rules and words
│                                  #  curated in atlas.yaml, held to the model by the build)
├── config/
│   ├── instruments.yaml           # Instrument registry (ticker → symbol, basis, identity status)
│   ├── lenses/                    # Industry lenses, one YAML per industry group (PR-032)
│   └── sector_toggles.json        # Enable/disable sectors at runtime
├── data/                          # Runtime data volume (see docs/ARCHITECTURE.md §11)
│   └── logs/                      # THE log dir: every LOGS_DIR consumer defaults here
│                                  #  (B1) because only data/ is volume-backed
├── logs/                          # ⚠ EPHEMERAL container storage — wiped by every
│                                  #  redeploy. Nothing should default here.
├── outputs/                       # Report output files
├── docs/                          # Design documentation (index: docs/README.md)
│   └── architecture-map/          # atlas.html, TREES.md, model.json (generated:
│                                  #  never edit by hand), the design files, README.md
├── Dockerfile                     # THE deploy artifact: core/ services/ src/backend→backend/
│                                  #  scripts/ config.yaml config/ prototypes → anything outside
│                                  #  its COPY set is dead in prod by construction
├── docker-compose.yml
├── harness.toml                   # The autopilot's settings for this product: paths, tracker, suite, push window
├── pyproject.toml
├── .github/workflows/ci.yml       # CI: tests, guards and browser suite on Linux 3.11
├── requirements-test.txt          # Pinned test-only tools
├── requirements.lock              # One version of every runtime package: what production runs
└── requirements.txt               # What the app needs; installed with -c requirements.lock
```

> **The architecture map.** After a change to the code (any `.py` under `core/`, `services/`,
> `src/backend/` or `scripts/`, even one line), to `config.yaml` or to the map's curated files, run
> `python tools/architecture_map/model/generate.py` and commit what it writes. The guard
> (`tools/architecture_map/model/check.py`, in CI's guards job and in the tests) fails otherwise,
> and also when a new job, route or Python file belongs to no module in `curated/`. Read it as
> trees in [docs/architecture-map/TREES.md](docs/architecture-map/TREES.md), or open the
> Atlas, [docs/architecture-map/atlas.html](docs/architecture-map/atlas.html). The page holds a copy
> of the model: rebuild it after a change to the curated files, a setting's default or a job, and
> after a Python file moves or goes, since it links to files
> ([README](docs/architecture-map/README.md)); a test fails otherwise.

> **Deleted in audit Wave E (2026-07-17, −34.8K lines)** — if you're looking for these, they're
> gone on purpose: `core/sectors/` (22 sector skeletons, never live), `core/graphs/`,
> `src/backend/intelligence/`, `src/frontend/web/` (TS scaffold), `scripts/api_exploration/`,
> the legacy per-sector prompt trees, and the duplicate root-level test copies. History:
> [docs/audit/LEDGER.md](docs/audit/LEDGER.md) Wave E section.

- `core/portfolio/` — Compass Phase A: per-user virtual portfolio (store, corp-action
  sync, auto-promotion into managed universe, deterministic HOLD/ADD/TRIM/EXIT advisor
  with ATR-scaled stops, BULK-tier narration, EOD digest). Event-triggered from
  scheduler_api._review_task after daily reviews. Spec:
  docs/superpowers/specs/2026-07-06-portfolio-intelligence-discovery-design.md

- `core/portfolio/autopilot.py` — Compass Autopilot: deterministic executor that turns
  each review-day's advisor verdicts into paper trades (sells first, then buys; no LLM
  in the loop). Writes append-only to `transactions.jsonl` (audit trail) and
  `value_history.jsonl` (daily equity curve); executor writes stay inside
  `data/portfolio/<user>/` — never `data/rl/paper` or PredictionStore paths (isolation
  invariant, spec §8; sell + buy paths pinned by `tests/unit/test_autopilot_isolation.py`).
  One designed exception: a SWITCH or idle-cash buy promotes the candidate into the
  managed universe (`data/managed_tickers.json` via `core/portfolio/promotion.py`,
  mocked in that test). With `autopilot.deploy_idle_cash` on for a portfolio, the run
  then opens new positions from the day's buy candidates up to the sticky regime's
  target invested share (`core/portfolio/deployment.py`).
  Seeded one-time via `scripts/seed_autopilot.py`. Spec: docs/superpowers/specs/2026-07-10-compass-autopilot-design.md

- `core/discovery/` — Compass Phase B: weekly quant discovery funnel (~2000 NSE
  mainboard stocks → composite rank → guards → ≤10 LLM deep-dives → Discovery Shelf
  with paper envelopes in an ISOLATED paper lane — `data/rl/paper/predictions` is
  never mixed into real RL metrics; `run_daily_review(paper=True)` hard-disables all
  learning writes). Driven by scheduler Job 12 (Sat 12:30 IST) + `/discovery/*` routes.
  Same spec as Phase A; plan: docs/superpowers/plans/2026-07-07-compass-phase-b.md

- `core/delivery/` — Compass Phase C: M4 proactive delivery (morning brief, weekly
  review + index watch, deduped event alerts, web-push + email channels). Jobs 13/14
  + event-triggered hooks in the advisor pipeline, pre-open check and discovery cycle.
  IPO tracker (`core/discovery/ipo_tracker.py` + `services/data/fetchers/ipo.py`)
  feeds the same Stage-3 deep-dive budget. Same spec; plan:
  docs/superpowers/plans/2026-07-09-compass-phase-c.md

- **Atlas M1 — user-data ↔ central-intelligence relational plane** (Phase C, all
  **dormant behind `cfg("atlas.enabled", env="ATLAS_ENABLED")` = false** until the
  weekend cutover; flag-off is byte-for-byte today's JSON/`users.db`/dir-scan path and
  the instant-rollback lever). One FK-linked SQLite DB `data/atlas.db` folds `users.db`
  + the global `watchlist.json` + `push_subscriptions.json` and adds the missing
  `user_instruments` join, the plane-boundary `ticker_verdicts` projection, `user_advice`,
  and the greenfield `outbox` + `feedback_events`. Modules: `services/data/stores/atlas_store.py`
  (schema + FK-on connection, `user_instruments` write-through, `active_user_ids()`, DPDP
  `delete_user_completely`, `record_feedback_event`/`feedback_aggregate`),
  `services/data/verdict_store.py` (the plane boundary — advisor/pipeline read verdicts through
  this instead of importing `PredictionStore`; the intelligence plane never gains user references,
  Learning Constitution R1, enforced by `tests/unit/test_atlas_import_boundary.py`),
  `core/delivery/outbox.py` (BP2 durable delivery), `core/portfolio/universe.py` (BP1 demand
  tiers), `core/portfolio/retention.py` (nightly prune). Telemetry `llm_calls.user_id`
  (BP4, `services/data/stores/log_store.py`) attributes cost per user (NULL = shared brain).
  Spec: docs/superpowers/specs/2026-07-26-m1-data-architecture-design.md · plan:
  docs/superpowers/plans/2026-07-26-atlas-user-data-program.md

---

## 2. API Endpoints

All endpoints are served on port 8001. No global auth middleware — auth is per-endpoint.
Since audit Wave B (2026-07-16), **every mutation route** (all `/ui/*` writes,
portfolio/discovery/delivery POST/PUT/DELETE) passes through the
shared `services/api/auth.py::check_scheduler_key` gate: requests must carry
`X-Scheduler-Key` **when `SCHEDULER_KEY` is set in the environment**; when unset the gate
logs a warning and allows (dormant enforcement — flipping it on is one env var). The only
deliberately keyless writes are the push subscribe/unsubscribe endpoints (pre-login 🔔).
Unknown paths under the API prefixes return 404 (the SPA catch-all no longer masks them).

### Auth (`/auth/*`) — M0 multi-user identity + DPDP

Bearer-session identity (`services/api/auth.py`). The `owner` (`user_id='primary'`) signs up
with a one-time code from `scripts/ops/owner_token.py` (once, 60 min, only while no owner
exists), typed in the invite field; every other signup needs an owner's invite, and the
first signup is not the owner by being first. `AUTH_REQUIRED=false` ⇒ anonymous acts as
owner (single-user passthrough); production (`RAILWAY_ENVIRONMENT_NAME=production`) refuses
to start with it off. Sign-in limit: 5 wrong passwords per account or 20 per visitor address
in 15 min ⇒ the next try gets 429 with `Retry-After`, the right password too, until the
oldest failure leaves the window (`user_store.reserve_login_attempt`; keys stored hashed).

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/signup` · `/auth/login` · `/auth/logout` | mixed | Session lifecycle; returns `{token, user}`. |
| GET | `/auth/me` | session | Current user. |
| POST | `/auth/password` | session | Change the password: old (wrong ⇒ 400, counted by the sign-in limit) and new (≥ 10 characters, not the old); ends the account's other sessions. |
| POST · GET | `/auth/invites` | owner | Create / list invite codes. |
| DELETE | `/auth/account` | session (not owner) | **DPDP right-to-erasure (Atlas C6)** — runs `user_store.delete_user` + `atlas_store.delete_user_completely` (single atlas.db cascade → 7 PII tables + portfolio dir + chat_turns; telemetry anonymised) + session revoke. Owner cannot self-delete. |

### Analysis

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/analyse` | session | Run full multi-sector 9-agent pipeline for a ticker. Auto-detects sector; accepts `ticker`, `sector` (optional override), `output_format`. Returns `FinalReport` as JSON. Metered per user via `analyse.daily_quota` → 429 when exhausted. |
| WS | `/ws/stream?ticker=<sym>` | session | WebSocket stream. Emits `agent_progress` events per agent, then a final `complete` event with the full report. Token rides in the `sa.bearer` subprotocol (`new WebSocket(url, ['sa.bearer', tok])`) — browsers cannot set headers on a WS handshake, and a `?token=` param would land in access logs. Same per-user quota as `/analyse`. Concurrent viewers of the **same ticker share one pipeline run** (fan-out hub in `stream.py`); the run is cancelled when the last viewer leaves. |

### History

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/history/{ticker}?limit=30` | None | Score history from SQLite, newest first. `limit` range 1–365. |
| GET | `/history/{ticker}/latest` | None | Most recent score record; 404 if none. |

### UI Data (`/ui/*`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/ui/bootstrap` | session optional | All UI data in one call: agents, tickers, market summary, trending, categories, watchlist, and `NIFTY50` (last close, its change on the close before, and that close's date; `null` when the fetch failed). Nothing is invented: a failed price is 0 with `hasData` false, a failed sector move is `null`, drivers and agent votes come only from analyses. With sign-in required, a caller with no session (an invalid or expired token counts as none here) gets an empty `WATCHLIST`, never the legacy `data/watchlist.json`, and suggestions that leave no stock out on account of a watchlist. |
| GET | `/ui/agents?sector=automobile` | None | Agent definitions + current weights for a sector. |
| PUT | `/ui/agents/weights?sector=automobile` | owner or machine key | Persist owner-adjusted agent weights. Weights 0.00–0.30, sum must be 0.95–1.05. |
| GET | `/ui/agents/tasks` | None | Get persisted agent task enabled/disabled flags. |
| PUT | `/ui/agents/tasks` | owner or machine key | Persist task toggle state to `data/agent_tasks.json`. |
| GET | `/ui/tickers` | None | All tickers with latest score + live yfinance price. |
| GET | `/ui/trending` | None | Tickers ranked by score delta between last two analysis runs. |
| GET | `/ui/market/summary` | None | Market pulse, driver cards, sector index changes, Nifty Auto sparkline. Built from shared stocks only. |
| GET | `/ui/nifty-ranges?range=1M` | None | The Nifty 50 over a calendar span (`1W`, `1M`, `3M`, `6M`, `1Y`): closes, last `value`, its date `asOf`, and `change`; `value`/`asOf`/`change` are `null` when the fetch failed. |
| GET | `/ui/watchlist` | session optional | User watchlist with live prices. When `ATLAS_ENABLED`, the session user's `Portfolio.watchlist` (per-user); else the global `data/watchlist.json` (Atlas C5). With sign-in required, a caller with no session gets `{"watchlist": [], "tickers": []}`, never the default user's list; an invalid token gets 401. |
| PUT | `/ui/watchlist` | None → owner | Change the watchlist: `add` (stocks from the home page's own list) and `remove` (any stock on it) name only the change; the whole-list form `watchlist` only adds. Answers the whole list after the change. When `ATLAS_ENABLED`, the session user's `Portfolio.watchlist`, and each removed stock is demoted when no portfolio holds it and no user's own watchlist lists it; else owner-only global `data/watchlist.json` (Atlas C5). |
| GET | `/ui/search?q=<term>` | session optional | Ticker + thesis text search (falls back to yfinance lookup). A thesis match names only stocks the caller may see. |
| GET | `/ui/categories` | None | Categories (EV, mass-market, etc.) with ticker lists. |
| PUT | `/ui/categories/{key}/tickers` | owner or machine key | Add/remove tickers from a category (body: `{add: [], remove: []}`). |
| GET | `/ui/learnings` | session optional | `{items, since}`: dated verdict changes (a verdict that differs from the run before it; `turned-bullish`, `turned-bearish`, …) across the kept runs of each stock the caller may see (shared stocks plus the caller's own holdings and watchlist; an anonymous caller with sign-in required gets shared stocks only), newest first, at most 10; then forecast misses (`forecast-miss`), newest first, at most 5. `since` is the date of the oldest kept run among those stocks (`null` with none). Empty if the score history cannot be read. No money figure, summary rate or advice text. |
| POST | `/ui/feedback` | session user | Atlas C8 (BP5) — record a user's accept/override/ignore on an advice card (`symbol`, `action`, optional `verdict_shown`/`override_direction`/`position_state`). Append-only to `feedback_events`; dormant no-op until `ATLAS_ENABLED`. |
| POST | `/ui/chat/stream` | None | **Primary chat** — agentic streaming tool-loop (SSE). Deterministic intent pre-router pre-fetches screen+news for buy/sell/momentum queries; runs on the FAST tier (`llm.model_fast`) with reasoning disabled, and after two tries that hit a rate limit or 5xx escalates to the REASONING tier (`llm.model_reasoning`, a different vendor); **45s per-turn wall-clock budget**, ≤4 upstream attempts per logical call, one budget-free final synthesis. Server-side session memory (`session_id`). Events: `intent`, `tool_result`, `token`, `done`. |
| POST | `/ui/chat` | None | Non-streaming twin of the chat loop (blocking JSON reply; same server session memory — returns `session_id`, client-sent history is ignored). Frontend fallback. |
| GET | `/ui/logs` · `/ui/logs/stream` | owner or machine key | Recent server log lines (ring buffer) + SSE tail. Lines carry user ids and the buffer redacts nothing, so a member gets 403 and a caller without a session 401 before the buffer is read. The Logs screen reads the stream with `fetch` so the session header is sent. |

### Managed Tickers (`/ui/tickers/managed*`) — RL universe administration

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/ui/tickers/managed` | session or machine key | The managed-ticker list (the RL scheduling universe). The owner and the machine key get every field; a member gets each entry's `sym`, `name`, `sector` and `enabled` only, never `origin`, `cadence` or `promoted_at`. With sign-in required, no session is a 401. |
| PUT | `/ui/tickers/managed` | optional key | Replace the whole list (rejects empty/whitespace `sym` entries — whole-list clobber guard). |
| POST | `/ui/tickers/managed/{sym}` | optional key | Add one ticker. |
| POST | `/ui/tickers/managed/{sym}/generate-envelope` | optional key | Kick a first 30-day envelope for a newly added ticker (~2 min LLM run, background). |
| DELETE | `/ui/tickers/managed/{sym}` | optional key | Remove one ticker. |

### RL Monitor (`/ui/rl/*`) — real data behind the RL Monitor page (audit Wave C)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/ui/rl/tickers` | None | Managed tickers with RL-data-present flags. |
| GET | `/ui/rl/summary/{ticker}` | None | Summary card: envelope, accuracy, weight version. |
| GET | `/ui/rl/predictions/{ticker}` | None | Per-day predicted vs actual close rows (feedback log). |
| GET | `/ui/rl/weights/{ticker}` | None | Agent weight state + drift history. |
| GET | `/ui/rl/misses/{ticker}` | None | Miss-type attribution counts. |

Ticker path params are validated against the managed list *before* any store construction
(unknown tickers 404 without creating directories).

### Scheduler (`/scheduler/*`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/scheduler/forecast?ticker=<sym>` | `X-Scheduler-Key` header | Generate 30-day prediction envelopes (full 9-agent pipeline). Returns 202, runs in background. |
| POST | `/scheduler/daily-review?ticker=<sym>&review_date=<ISO>` | `X-Scheduler-Key` header | Run RL daily feedback loop for one date. Returns 202, runs in background. |
| POST | `/scheduler/backfill?ticker=<sym>` | `X-Scheduler-Key` header | Backfill all past trading days this month. Returns 202, runs in background. |
| GET | `/scheduler/status` | `X-Scheduler-Key` header | Full RL state for all configured tickers: envelope, feedback log, weight memory — plus `last_runs`: every job id of `JOB_IDS` with its last run from `data/scheduler_job_outcomes.json` (`status` ok/partial/failed/skipped_by_gate, `scheduled_for`/`started_at`/`finished_at`, `expected`/`produced` counts, `error_type`, `note`, `deploy_id`/`git_sha`, and the job's own `detail`), or `null` when none is recorded. `rl_daily_review`'s `detail` holds the review record: `status` (ok/partial/failed/empty), `required`/`attempted`, the five outcome counts (completed/degraded/data_gated/skipped/failed), `missing`, `by_ticker`, `retried`/`runs`, `excluded`, `duplicates` and `pipeline_status`; `produced` counts only reviews that wrote feedback. `analyses_failed_today`: analyses that scored nothing today (IST), from `data/rl/analysis_failures.jsonl`; each stock was skipped by its caller. |

### Portfolio — Compass Phase A (`/portfolio/*`)

All endpoints take an optional `user_id` query param (default `portfolio.default_user_id`, i.e. `"primary"`); `user_id` is validated against `[A-Za-z0-9_-]{1,64}`. Auth mirrors the scheduler pattern (optional `X-Scheduler-Key`; lockdown deferred while the portfolio is virtual — user decision 2026-07-06).

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/portfolio` | optional key | Holdings + watchlist marked to market at latest NSE close (per-holding `last_close`, `pnl_pct`), the shares counted as that close counts them (a bonus or split not booked yet included). |
| POST | `/portfolio/holdings` | optional key | Add virtual holding `{symbol, sector?, qty, buy_date, price?}` — `sector` omitted → resolved via `SectorRegistry`; `price` omitted → real NSE close on `buy_date`. 422 on unsupported sector / bad date / no price, or while that day's close is not out yet. Auto-promotes (origin=held, daily cadence). Wired to the prototype portfolio page's Add-holding modal (portfolio-live-wiring). |
| DELETE | `/portfolio/holdings/{symbol}` | optional key | Remove holding; with cash accounting on it is a sale at the newest session's close, after booking any bonus, split or dividend due; 409 from 09:00 to 15:30 IST on a trading day and until that close is out; 503 when NSE's list of them cannot be read; demotes it from the managed universe when no portfolio holds it and no user's own watchlist lists it (a held entry only a watch keeps turns weekly). 404 if absent. |
| POST | `/portfolio/watchlist` | optional key | Add watchlist symbol `{symbol, sector?, reason?}` — `sector` omitted → resolved via `SectorRegistry`; promotes with weekly cadence. |
| DELETE | `/portfolio/watchlist/{symbol}` | optional key | Remove watchlist symbol; demotes it when no portfolio holds it and no user's own watchlist lists it. |
| POST | `/portfolio/import-csv` | optional key | Raw CSV body `symbol,sector,qty,avg_buy_price,buy_date`; sector as for `POST /portfolio/holdings` (lowercased; blank → `SectorRegistry`; not a well-formed key → that row's error); blank price → real close on buy date, a row error while it is not out yet; per-row errors reported. With cash accounting on, each row is fresh capital like a manual add: `capital_in` rises by its cost and a `manual` BUY ledger row is written with no cash moved. |
| GET | `/portfolio/advice?limit=<1-500>` | optional key | Advice-ledger tail (append-only JSONL of every verdict). |
| GET | `/portfolio/digest/latest` | optional key | Latest EOD digest (404 until the advisor has run). |
| POST | `/portfolio/run-advisor?review_date=<ISO>` | optional key | Manually trigger the post-review pipeline (corp-action sync → events → advisor → ledger → digest). 202, background. |
| GET | `/portfolio/transactions?limit=<1-1000>` | optional key | Transaction audit trail, newest first — every Autopilot trade (source, verdict, qty/price, realized P&L). |
| POST | `/portfolio/deposit` | owner or machine key | Add paper capital to the caller's portfolio: body `{amount, reference}`; one `DEPOSIT` row dated that IST day, cash and `capital_in` up by the amount; idempotent on (date, amount, reference); 409 without cash accounting. |
| GET | `/portfolio/cases?symbol=<SYMBOL>` | optional key | The caller's own investment cases (PR-005): the newest version of each, or every version of one symbol's. |
| GET | `/portfolio/performance` | optional key | P&L summary + daily equity curve: cash, market value, total equity, the in-stocks and cash shares of it, day-change %, realized P&L, sourced from `value_history.jsonl` (falls back to a live mark when history is empty). With cash accounting on, also the same deposits in the Nifty 50 under each value point, the gap since the first deposit, each chart range's money-weighted return beside the Nifty's, and the closed-trade record (`core/portfolio/results.py`). |

The pipeline also runs automatically: `scheduler_api._review_task` event-triggers `core.portfolio.pipeline.run_post_review_pipeline` after every daily-review job completes (never clock-scheduled).

### Discovery — Compass Phase B (`/discovery/*`)

Reads need a session; every write is owner or machine key (`require_owner`). The shelf is one list for every account, so a member may not promote or drop an idea; a member adds a stock to their own watchlist through `/portfolio/watchlist`.

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/discovery/shelf` | session | Discovery Shelf — active/promoted/dropped ideas with conviction, entry zone, invalidation level, paper-review status. |
| GET | `/discovery/screen/latest` | session | Most recent weekly `ScreenResult` (candidates, rejected gates, dark signals, degraded checks). 404 until a screen has run. |
| POST | `/discovery/run` | owner or machine key | Trigger a full discovery cycle now (sync → screen → dives → shelf → paper reviews). 202, background. |
| POST | `/discovery/shelf/{symbol}/promote` | owner or machine key | One-command promote a shelf idea to the caller's watchlist (the owner's for the key; `source="discovery"`, weekly cadence) and the managed list. The idea leaves every account's idle-cash buying. A member gets 403. 404 if not an active idea. |
| DELETE | `/discovery/shelf/{symbol}` | owner or machine key | Drop a shelf idea (`reason="manual_api"`). 404 if not an active idea. |

### Company events (`/events/*`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/events/{symbol}?since=<ISO day>&limit=<1-500>` | session | The company-event feed's stored events for one stock, newest first; `since` keeps events published on or after that IST day (an undated event never). A member reads only their own holdings and watchlist and the active shelf, and gets the same 404 for any other symbol whether or not it has events; the owner reads any. 422 for anything that is not an NSE symbol. |

The cycle also runs automatically: scheduler Job 12 (`discovery_weekly`, Sat 12:30 IST) calls `core.discovery.run_discovery_cycle()`; Job 11 (`bhavcopy_daily_sync`, Mon-Fri 19:00 IST) keeps the EOD parquet cache topped up, then refreshes NSE's corporate-action list (`data/discovery/corporate_actions.json`) that the price view converts splits and bonuses with. Both are gated on `discovery.enabled`.

### Delivery — Compass Phase C (`/delivery/*`)

Auth mirrors the portfolio pattern (optional `X-Scheduler-Key`), except the push
endpoints (`public-key` is public by design; `subscribe` carries no secrets).

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/delivery/brief/latest` | optional key | Latest morning brief (404 until one is built). |
| GET | `/delivery/weekly/latest` | optional key | Latest weekly review (404 until one is built). |
| POST | `/delivery/run-brief` | optional key | Build + deliver the morning brief now. 202, background. |
| POST | `/delivery/run-weekly` | optional key | Build + deliver the weekly review now. 202, background. |
| GET | `/delivery/alerts?limit=50` | optional key | The caller's own alerts, newest first (deduped sent-log). |
| GET | `/delivery/push/public-key` | none | VAPID application server key for the browser. |
| POST | `/delivery/push/subscribe` | none | Store a web-push subscription (body = PushSubscription JSON). |
| DELETE | `/delivery/push/subscribe?endpoint=` | none | Remove a web-push subscription. |

Jobs: 13 `morning_brief` (Mon-Fri 08:50 IST), 14 `weekly_review` (Sun 18:00 IST) —
both gated on `delivery.enabled`. Alerts also fire event-triggered from the advisor
pipeline, the 08:45 pre-open check, and the Saturday discovery cycle.

### Analytics (`/analytics/*`)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/analytics/rl-export?format=json\|csv` | None | Full RL performance rows: one row per reviewed trading day per ticker. |
| GET | `/analytics/agent-accuracy` | None | Per-agent direction hit rate and avg price error, aggregated across tickers. |
| GET | `/analytics/weight-drift` | None | Agent weight history time-series (WeightMemory snapshots) per ticker. |
| GET | `/analytics/miss-breakdown` | None | Miss type counts per ticker and aggregated; includes chart colors. |
| GET | `/analytics/conviction-outcomes` | None | Conviction streak bucketed accuracy + scatter points. |
| GET | `/analytics/sector-comparison` | None | Cross-sector verdict distribution, avg score, best/worst ticker per sector, over shared stocks only. |
| GET | `/analytics/powerbi-feed` | None | OData v4 JSON feed for Power BI Web connector. |
| GET | `/analytics/powerbi-feed/$metadata` | None | EDMX XML schema for Power BI OData connector. |

### Meta / Health

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | None | Returns `{status: "ok", service, timestamp}`: the process answers. |
| GET | `/ready` | None | `{status, background}`: 200 `ready`, or 503 `starting`, `stopping` or `storage_unusable`; `background` is one word on the scheduled jobs and never changes the code. |
| GET | `/tickers` | None | Returns the `SCHEDULER_TICKERS` list from settings. |
| GET | `/docs` | None | Swagger UI (FastAPI auto-generated). |
| GET | `/redoc` | None | ReDoc (FastAPI auto-generated). |
| GET | `/` | None | Redirects to `/app/index.html`. |

**Scheduler auth note:** `SCHEDULER_KEY` is read from env. If not set, requests are allowed but a warning is logged.

---

## 3. Sector Registry

Source: `src/backend/sectors/registry.py`. Toggle state loaded from `config/sector_toggles.json`.

### Enabled sectors (tier=backend)

| Ticker | Sector |
|--------|--------|
| MARUTI, TATAMOTORS, M&M, HEROMOTOCO, BAJAJ-AUTO, EICHERMOT, TVSMOTORS, ASHOKLEY, ESCORTS, APOLLOTYRE, MRF, BALKRISIND, MOTHERSON, BOSCHLTD, SUNDRMFAST, ENDURANCE | automobile |
| HDFCBANK, ICICIBANK, SBIN, KOTAKBANK, AXISBANK, INDUSINDBK, BANKBARODA, PNB, CANARABANK, FEDERALBNK, IDFCFIRSTB, BANDHANBNK, RBLBANK, YESBANK, HDFCAMC, BAJAJFINSV, BAJFINANCE, MUTHOOTFIN, CHOLAFIN, MANAPPURAM, AAVAS | banking_bfsi |
| TCS, INFY, WIPRO, HCLTECH, TECHM, LTIM, COFORGE, MPHASIS, PERSISTENT, LTTS, KPITTECH, TATAELXSI, NIITLTD, MASTEK, HEXAWARE, HAPPSTMNDS | it_sector |
| ADANIGREEN, TATAPOWER, TORNTPOWER, CESC, SJVN, NHPC, NTPC, POWERGRID, ADANIPOWER, JSWENERGY, INOXGREEN, INOXWIND, WAAREEENER, SUZLON, PREMIERENE, RPOWER | renewable_energy |

### Mapped sectors without a native graph (routed to the generic graph)

Any sector key outside the 4 native ones routes to `GenericSectorOrchestrator`
(sector-agnostic unified analyst + neutral `generic_graph.agent_weights`), as does
any ticker that is not in `TICKER_SECTOR` at all. `PredictionStore` keeps the REAL
sector name for its directory layout (e.g. `data/predictions/pharma/SUNPHARMA/`) —
only the analysis graph is generic. The chat-path `CoreSectorAdapter` skeleton tier
(commit e30042f, `config/sector_toggles.json`) remains toggled off and unused.

**One resolver (PI task A1).** Compass Phase B put this behaviour on the RL path
only, and this section used to claim "the old silent degrade-to-automobile is
gone" — it was not: `SectorRegistry.get_handler` still degraded every disabled
sector to the automobile graph, so the same stock got two different analyses
depending on which entry point ran it. In prod that meant all 73 `generic`
tickers hit the automobile graph via the API path, and 13 tickers carried a
never-learned `automobile` weight store beside their real one. Routing now lives
in `SectorRegistry.get_graph_sector()` alone; `sector_router` and
`core/portfolio/promotion.py` import from it rather than keeping their own maps.

| Setting | Default | Description |
|---------|---------|-------------|
| `sectors.generic_fallback_enabled` | `true` | Unknown ticker / unrecognised sector key → `generic`. `false` is the A1 rollback line and sends **only those** back to `automobile` — a known sector without a native graph stays on the generic graph either way (Compass Phase B) |

| Sector | Example Tickers |
|--------|----------------|
| pharma | SUNPHARMA, DRREDDY, CIPLA, DIVISLAB, LUPIN, MANKIND, BIOCON, ZYDUSLIFE |
| fmcg | HINDUNILVR, ITC, NESTLEIND, BRITANNIA, DABUR, MARICO, TATACONSUM |
| metals | TATASTEEL, JSWSTEEL, HINDALCO, SAIL, VEDL, COALINDIA |
| oilgas | RELIANCE, ONGC, BPCL, IOC, GAIL, HINDPETRO |
| capgoods | LT, ABB, SIEMENS, BEL, HAL, BHEL, THERMAX |
| chemicals | PIDILITIND, DEEPAKNTR, FINEORG, NAVINFLUOR |
| defence | COCHINSHIP, GRSE, MAZDOCK, MTARTECH, IDEAFORGE |
| infra | ULTRACEMCO, SHREECEM, ACC, LODHA |
| insurance | SBILIFE, HDFCLIFE, ICICIGI, STARHEALTH |
| logistics | DELHIVERY, BLUEDART, CONCOR |
| media | ZEEL, SUNTV, PVR, NAZARA |
| realestate | GODREJPROP, PRESTIGE, OBEROIRLTY |
| retail | DMART, TRENT, NYKAA, ZOMATO |
| agrochem | UPL, PIIND, COROMANDEL |
| hospitality | INDHOTEL, EIHOTEL, LEMONTREE |
| tech | DIXON, AMBER, KAYNES |
| telecom | BHARTIARTL, IDEA, INDUSTOWER, RAILTEL |

---

## 4. Configuration

Tunable configuration (model tiers, thresholds, RL parameters, crons, feature flags)
lives in repo-root **`config.yaml`**, resolved by
`src/backend/shared/config/settings/loader.py` with precedence
**environment variable > config.yaml > hardcoded fallback in `base.py`**.
Secrets (API keys, webhook URLs) stay in `.env` only. Structural constants
(data-source URLs, ticker symbols, indicator periods, file paths) remain in
`base.py`. All 40+ consumers keep reading `settings.<NAME>` — the YAML layer is
invisible to them. `CONFIG_FILE` env var points at an alternate YAML.

### LLM / OpenRouter (`config.yaml` → `llm.*`)

Models are tiered: FAST, REASONING and BULK. Every call site disables provider reasoning, so a
tier model must work with reasoning off, returning strict JSON where the call asks for it, and
OpenRouter must report its reasoning as optional. Candidates are compared with `scripts/reasoning_bench.py` (the JSON battery) and
`scripts/model_bench.py` (the real chat pipeline). `config.yaml` lists the rejected and retired
models with the reason for each. There is no single `LLM_MODEL` setting: every call site names a
tier, or a role's own setting (`EVENTS_MODEL`, `ADVISOR_NARRATE_MODEL`; empty gives the role its
tier again), and `config.yaml` is the only place models are chosen. `scripts/role_bench.py` compares
candidates for those roles on our own data.

| Name | Default | Description |
|------|---------|-------------|
| `OPENROUTER_API_KEY` | `""` (required) | OpenRouter API key (.env only) |
| `LLM_MODEL_FAST` | `deepseek/deepseek-v4.1-flash-1214` | **FAST tier** — the agentic chat tool-loop and the pre-open shock rating (`json_object`, with `provider.require_parameters` so only a host that honours every parameter sent can serve it); a dated snapshot slug |
| `LLM_MODEL_REASONING` | `xiaomi/mimo-v2.6-pro` | **REASONING tier** — SignalAggregator verdict, RL FeedbackAgent / ThesisReviewer, the Unified Sector Analyst for all four sectors (JSON-validated), and the chat fallback; a different vendor from FAST, so the fallback survives a provider-wide fault. Candidates are compared with `scripts/reasoning_bench.py`, `scripts/model_bench.py` and `scripts/tier_replay.py` (each tier's own calls on stored data, with the rule that decides) |
| `LLM_MODEL_BULK` | `deepseek/deepseek-v4-flash` | **BULK tier** — high-volume `json_object` scoring; $0.09/$0.18 per M, reasoning disabled via `JSON_MODE_EXTRA_BODY` |
| `ADVISOR_NARRATE_MODEL` | `deepseek/deepseek-v4.1-flash-1214` (base.py fallback: the REASONING tier) | `advisor.narrate_model`: a purchase's company sentence and the morning brief's words |
| `EVENTS_MODEL` | `deepseek/deepseek-v4.1-flash-1214` (base.py fallback: the BULK tier) | `events.model`: types company filings and news. A high, negative NSE filing can sell a holding, so change it only with `scripts/role_bench.py` on the labelled set |
| `LLM_TEMPERATURE` | `0.2` | LLM sampling temperature |
| `LLM_MAX_TOKENS` | `2048` | Max output tokens per LLM call |
| `LLM_TIMEOUT_SECONDS` | `60` | Per-call LLM timeout |
| `LLM_INPUT_COST_PER_M` | `0.09` | Cost tracking fallback: USD per 1M input tokens for models NOT in `llm.cost_rates` |
| `LLM_OUTPUT_COST_PER_M` | `0.18` | Cost tracking fallback: USD per 1M output tokens for models NOT in `llm.cost_rates` |
| `LLM_COST_RATES` | per-model table | Tier-correct cost rates (config.yaml `llm.cost_rates`, AUD-105) — every cost site calls `settings.llm_cost_usd(model, pt, ct)` |

### Data / Search APIs

| Name | Default | Description |
|------|---------|-------------|
| `SERPER_API_KEY` | `""` | Serper (Google search) — since 2026-06-13 a single paid 50k-credit key serves all sectors via `get_serper_key(sector)` (credits are one-time purchases valid 6 months, no monthly reset); its credits are read daily by `provider_budget_read` (SA-035 step C) |
| `TAVILY_API_KEY` | `""` | Tavily full-page extraction (Policy agent) |
| `ATEVE_API_KEY` | `""` | Ateve search, asked only by the search shadow (PR-049): recorded, never read. Empty: its entry says so |
| `NEWSAPI_KEY` | `""` | NewsAPI (optional) |

### Agent Execution

| Name | Default | Description |
|------|---------|-------------|
| `AGENT_TIMEOUT_SECONDS` | `120` | Per-agent execution timeout |
| `MAX_RETRIES` | `3` | LLM/API retry count |
| `RETRY_DELAY_SECONDS` | `2.0` | Delay between retries |

### Logging / Output

| Name | Default | Description |
|------|---------|-------------|
| `LOG_LEVEL` | `INFO` | Python logging level |
| `LOG_FILE` | `logs/automobile_agent.log` | Log file path |
| `LOGS_DIR` | `data/logs` | Run history, analysis logs and API counters. One default for every consumer (B1) — `data/` is the only volume-backed path. |
| `OUTPUT_DIR` | `outputs` | Report output directory |
| `REPORT_FORMAT` | `json` | Output format: `json` or `markdown` |

### Data Fetching Tuning

| Name | Default | Description |
|------|---------|-------------|
| `NEWS_ARTICLES_PER_QUERY` | `5` | Number of news articles per Serper/NewsAPI query |
| `SERPER_MAX_QUERIES` | `3` | Max Serper queries per agent run |
| `FINANCIALS_LOOKBACK_QUARTERS` | `4` | Historical quarters to fetch |

### Unified Sector Analyst (2026-06-12 redesign)

| Name | Default | Description |
|------|---------|-------------|
| `UNIFIED_ANALYST_MAX_TOKENS` | `6000` | Max output tokens for the single Unified Analyst LLM call. Every path runs this one call; no setting selects another method, and a call that scores nothing is "no analysis" |
| `UNIFIED_SECTION_MAX_CHARS` | `2500` | Per-section cap in `SectorDataBundle` |
| `UNIFIED_BUNDLE_MAX_CHARS` | `18000` | Cap on the nine bundle sections before the dossier; the dossier's digest follows outside it, and so do a reading dive's excerpts (`discovery.second_search.max_chars`) |

**Data health (`config.yaml` → `observability.*`).** Every unified run writes one `data_health` row describing what it actually received — see the module table below. Every `_fetch_<section>` returns a `FetchResult` (`services/data/context/fetch_result.py`) whose producer states the status — `ok` / `cache_hit` / `stale` / `fallback` / `empty` / `n/a` / `failed:<Type>`, or `unverified` for untyped text — plus source, as-of and reason; a status is never read from the section's text. The row is `ok` only with every dimension scored and every applicable section verified and fresh; `essential_unusable` lists the unusable essential sections (`observability.data_health_essential_sections`), and `health_reasons` says why. Freshness bounds: `data_health_price_max_age_days` (7), `data_health_fundamentals_max_age_days` (200). A newest listed quarter without figures (NaN) makes fundamentals `fallback`, dated by the newest quarter with figures (`get_financials` `missing_values`). A bank-format statement (interest income and net interest income, no operating row) reads net interest income in the operating line's place. Rows carry `contract_version: 2`; older rows stay as written, and `normalize_health_row` labels them unknown provenance. `SectorDataBundle.has_real_data` (`live >= 3` of 10 sections, counting `n/a` as live) only feeds a log line and is not evidence. Rollback: `observability.data_health_enabled: false`.

**Decision gate (`config.yaml` → `decision_gate.*`).** `src/backend/shared/pipeline/decision_gate.py` turns the same section statuses and dimension counts into a typed `FinalReport.decision_gate`: `abstain` when an essential section is not `ok`/`cache_hit`, fewer than `decision_gate.min_dimensions_fraction` (0.5) of the dimensions scored, or the run built no bundle (legacy fallback); `degraded` (actionable) when only ordinary enrichment is missing; else `actionable`. It is computed whether or not the health row is recorded. Switch `decision_gate.mode` (env `DECISION_GATE_MODE`): `record` (checked in) changes nothing and logs what enforcement would stop to `data/logs/decision_gate.jsonl` (ticker-level, no user id); `enforce` makes an abstaining verdict `INSUFFICIENT DATA` (original in `withheld_verdict`), and then `generate_forecast` raises `InsufficientDataError`, `regenerate_envelope` returns None, `run_daily_review` returns `data_gated` before any write (graded row not actionable, close not from the session's bar, or re-run not actionable), `run_deep_dives` shelves nothing, and the advisor withholds ADD and SWITCH buy legs (`DATA_GATE` note, `AdviceRecord.data_gate`). EXIT/TRIM are never blocked. Unknown values fail closed to `enforce`. Forecast rows carry `data_gate` + `source_run_id`; `daily_review._fetch_session_close` / `pricing.session_close` return a `SessionClose(close, bar_date, source)`.

**Instrument identity.** `config/instruments.yaml` (parsed by `src/backend/shared/data/instruments.py`) holds, per ticker, effective-dated segments naming the provider symbol, the price basis (a rename keeps it, a demerger or relisting starts a new one) and a status (`active` resolves; `unresolved`/`suspended`/`delisted` quarantine). A symbol other than the ticker's own listing needs `via` (alias with a reason; rename/demerger/relisting with evidence). Invalid records, uncovered dates and an unreadable registry fail closed (unresolved). `symbol_resolver.resolve_identity(ticker, on)` = registry → learned cache (a different-code learned mapping is unresolved) → naive `.NS`; `resolve_yf_symbol` is its symbol; `identity_break` compares bases; `nse_symbol` gives the close verifier the registry's NSE code; `heal_symbol` never heals a registered ticker. The gate: `decision_gate.apply_identity` abstains on an unresolved identity or on technicals whose provenance `symbol` (from `get_price_history`'s `df.attrs["symbol"]`) is not the identity's; `DecisionGate.identity` stamps the instrument, and forecast rows, envelopes and advice records carry it as `instrument`. `run_daily_review` adds stage `identity` (identity resolved and the row's basis the session's). The advisor holds (`IDENTITY` note, EXIT/TRIM included) a holding whose identity is unresolved or whose basis changed since purchase; unresolved SWITCH destinations and autopilot buy legs are refused. All of it acts through `decision_gate.mode`. `python -m core.portfolio.identity_reconcile plan|apply` is the operator path (read-only plan with a digest; apply needs the digest, backs up `portfolio.json`, writes `identity_reconciliations.jsonl`). TMPV is tracked as its own listing by the owner's decision of 2026-09-29 (automobile `TICKERS`, so the exact-match short cut skips the LLM; `TICKER_SECTOR`), and TATAMOTORS stays quarantined. Five configured codes NSE renamed (PVR, MCDOWELL-N, ZOMATO, LTIM, ICICIPRULI) are dated `rename` records citing NSE's circular: each keeps its ticker's basis and is priced and cross-checked under NSE's current code on every date. Two codes that no longer trade (GATI, INOXLEISUR) are `delisted` from the first day NSE suspended them, with no successors. A code is mapped only on exchange evidence, never on a company name. Tests read `tests/fixtures/instruments_empty.yaml` via `INSTRUMENT_REGISTRY_PATH` unless they point at the shipped file.

**Prediction-store ownership.** A ticker's RL history belongs to `data/predictions/<managed sector>/<TICKER>/`, the store the scheduled forecast and review use; an unmanaged ticker has no owner. `services/api/server.py`'s startup self-heal uses each managed entry's sector, and the daily review rebuilds a missing weight file from `sector_router.get_sector_weights(sector)`. `store_inventory` reports every store's evidence and duplicates; `store_migration` moves stray stores into `data/prediction_quarantine/` and back, by rename, after re-checking their SHA-256s. Production's quarantine was applied on 2026-10-01 (KT section 1).

### Scheduler

| Name | Default | Description |
|------|---------|-------------|
| `SCHEDULER_ENABLED` | `false` | Master toggle for periodic scheduled runs |
| `SCHEDULER_CRON` | `30 8 * * 1-5` | Cron for scheduled analysis runs (8:30am IST weekdays) |
| `SCHEDULER_TICKERS` | `MARUTI,TATAMOTORS,M&M,HEROMOTOCO,BAJAJ-AUTO` | Tickers processed by scheduler |
| `SCORE_DB_PATH` | `data/scores.db` | SQLite database path |
| `SCHEDULER_KEY` | `""` | API key for scheduler endpoints (header `X-Scheduler-Key`); M0: now expected to be set in prod to enforce the Wave-B gate |
| `OPS_READ_TOKEN` | `""` | The read-only token for `GET /ops/status` (header `X-Ops-Token`), at least 16 characters and not `SCHEDULER_KEY`; unset, only an owner's session reads it |
| `FEEDBACK_CRON` | `0 11 * * 1-5` | Cron for daily RL feedback review (4:30pm IST weekdays) |
| `AUTO_TICKERS` | `MARUTI,...,ASHOKLEY` | Automobile sector ticker list override |

### Portfolio + Position Advisor — Compass Phase A (`config.yaml` → `portfolio.*` / `advisor.*`)

| Name | Default | Description |
|------|---------|-------------|
| `PORTFOLIO_DATA_DIR` | `data/portfolio` | Per-user roots: `data/portfolio/<user_id>/` (volume-persisted) |
| `PORTFOLIO_DEFAULT_USER_ID` | `primary` | Single-user launch default; per-user layout from day one |
| `AUTH_REQUIRED` | `false` | M0: when true, user-scoped routes require a bearer session; false = anonymous acts as owner (single-user compatibility). Production refuses to start with it false |
| `CHAT_DAILY_QUOTA` | `30` | M0: member daily LLM chat turns; owner exempt; 0 = unlimited |
| `ANALYSE_DAILY_QUOTA` | `10` | Member daily on-demand pipeline runs (`POST /analyse` + `WS /ws/stream`); owner exempt; 0 = unlimited. **`config.yaml` key `analyse.daily_quota` only — no env override.** One run ≈ 8 LLM calls, hence tighter than chat |
| `watchdog.enabled` | `true` | Master gate for the `ops_watchdog` job (06:30 IST daily). **`config.yaml` only — no env override.** |
| `watchdog.prep_enabled` | `true` | Auto-run idempotent prep (e.g. the Atlas ETL) when a milestone's window is open. Set false for notify-only. |
| `error_backlog.new_days` / `quiet_days` / `verify_days` | `2` / `7` / `7` | Operations backlog: an issue first seen (or back) this recently is new/regressed; absent this long is quiet, and an open issue's return after it regresses; a fix is verified after this long with no recurrence, once the archive covers the window |
| `error_backlog.ack_quiet_days` | `35` | An acknowledged issue regresses only after this long quiet, longer than a monthly job's cadence |
| `error_backlog.spike_baseline_days` / `spike_sigma` / `spike_min` | `14` / `3.0` / `10` | Spiking: today's or yesterday's count above the trailing mean + sigma·sd of its own baseline, and at least this many |
| `error_backlog.retention_days` / `max_issues` | `90` / `2000` | Prune an inactive issue after this long unseen; table cap that never drops an active issue |
| `error_backlog.daily_days` / `keep_ids` | `30` / `20` | Per-issue daily counts and run ids/tickers kept |
| `error_backlog.batch_rows` / `max_rows_per_refresh` | `2000` / `20000` | `app_logs` rows per transaction / per read; the next read continues from the cursor |
| `PORTFOLIO_MAX_MANAGED_TICKERS` | `40` | Auto-promotion cap — guards LLM spend; oldest watchlist-origin entry rotates out at cap |
| `PORTFOLIO_WEEKLY_REVIEW_WEEKDAY` | `4` | Friday — watchlist-cadence names review this weekday only (held names review daily) |
| `ADVISOR_ENABLED` | `true` | Master switch for the post-review advisor pipeline |
| `ADVISOR_NARRATE` | `true` | BULK-tier LLM narration of verdicts (deterministic fallback text on any failure) |
| `ADVISOR_ATR_PERIOD` / `ADVISOR_STOP_ATR_MULT` | `20` / `3.0` | Stop = clamp(mult × ATR(period)%, bucket floor, bucket cap) |
| `ADVISOR_STOP_BUCKETS` | large `[8,12]` · mid `[12,18]` · small `[15,22]` | Stop floor/cap % per market-cap bucket; `conservative` profile tightens one notch |
| `ADVISOR_LARGE_CAP_FLOOR_CR` / `ADVISOR_MID_CAP_FLOOR_CR` | `65000` / `20000` | ₹ crore mcap thresholds for bucket resolution (unknown → mid) |
| `ADVISOR_TRIM_PROFIT_PCT` | `25.0` | Profit threshold before TRIM rules are considered |
| `ADVISOR_REVERSION_PRIOR_ELEVATED` | `0.20` | Conviction-streak reversion prior considered "elevated" (TRIM trigger) |
| `ADVISOR_CONFIDENCE_DECLINE_THRESHOLD` | `0.05` | Average drop of the remaining forecast rows' confidence below what the same rows were issued with that counts as declining (TRIM trigger) |
| `ADVISOR_ENVELOPE_FLAT_BAND_PCT` | `1.0` | Remaining-forecast drift within ±this% = FLAT (neither ADD nor EXIT signal) |
| `ADVISOR_ADD_MIN_DIRECTION_ACCURACY` | `0.60` | Last-7-reviews hit rate required for ADD |
| `ADVISOR_MAX_POSITION_PCT` | `10.0` | Position cap, of total equity: gates ADD, marks `POSITION_LARGE`, caps every autopilot buy after the trade |
| `ADVISOR_MAX_SECTOR_PCT` | `30.0` | Sector cap, of total equity: marks `SECTOR_CONCENTRATION_HIGH` and the weekly flag, caps every autopilot buy after the trade |
| `ADVISOR_LTCG_WAIT_MIN_MONTHS` | `10` | TRIM at age 10–12 months with intact thesis → `WAIT_FOR_LTCG` note (never softens EXIT) |
| `ADVISOR_EARNINGS_GAP_DAYS` | `3` | Profitable + results within N trading days → `EARNINGS_GAP_PROTECTION` note |

### Discovery + Generic Graph — Compass Phase B (`config.yaml` → `discovery.*` / `generic_graph.*`)

| Setting | Default | Description |
|---------|---------|-------------|
| `discovery.enabled` | `true` (base.py fallback `false`) | Master gate for scheduler Jobs 11/12 and the discovery funnel |
| `discovery.history_days` | `550` | Rolling EOD window (~2.2yr; 12m momentum needs 252 sessions) |
| `discovery.bhavcopy_dir` | `data/market_cache/bhavcopy` | Per-day parquet EOD cache root |
| `discovery.data_dir` | `data/discovery` | `screens/`, `shelf.json`, `shelf_events.jsonl`, `insider_trades.json` |
| `discovery.paper_data_dir` | `data/rl/paper/predictions` | ISOLATED paper-lane store root (spec §6.3) |
| `discovery.liquidity_floor_cr` | `5.0` | Median daily traded value floor (₹ cr) |
| `discovery.float_mcap_floor_cr` | `500.0` | Free-float mcap floor (₹ cr) |
| `discovery.min_price` | `20.0` | No penny stocks |
| `discovery.max_promoter_pledge_pct` | `25.0` | Promoter shares pledged, % of the promoter holding (NSE pledge data), above which a shortlisted stock is rejected (`promoter_pledge_high`) |
| `discovery.pledge_guard` | `true` (base.py fallback `false`) | The pledge guard on; `false` records the one degraded check `promoter_pledge` |
| `discovery.circuit_streak_max` | `3` | > N trailing upper-circuit days = operator pattern, rejected |
| `discovery.shortlist_size` | `120` | Ranked names that get per-symbol guard checks |
| `discovery.max_candidates` | `60` | ScreenResult size after guards |
| `discovery.deep_dive_count` | `45` | Weekly analyst calls, re-dives and IPO slots included, a failed call counted (LLM cost cap) |
| `discovery.new_dive_floor` | `15` | Calls the week's re-dives leave for the screen's new companies; a re-dive past the room waits behind the screen and takes what is left; `0` = off |
| `discovery.shelf_size` | `45` | Max active shelf ideas (stronger idea displaces weakest): 30 holdings plus 15 waiting |
| `discovery.max_ideas_per_sector` | `6` | Active ideas per sector key; a 7th replaces the sector's weakest only if stronger; `0` = no cap |
| `discovery.redive_after_days` | `30` | An idea whose latest dive is older is re-dived on Saturday and is not a buy candidate until then; also how long the dive memo keeps a rejected candidate from the budget; `0` = off |
| `discovery.bare_judge_enabled` | `true` | The second judge: one plain-model call per new dive (`core/discovery/bare_judge.py`) |
| `discovery.bare_judge_max_per_week` | `20` | Bare-model calls in any 7 days, a failed one included |
| `discovery.challenge_enabled` | `true` | Each dive the shelf would take is argued against by one more call on the evidence it read; what its conviction would become is recorded, never used (PR-024) |
| `discovery.challenge_max_per_week` / `challenge_max_minutes` | `20` / `10` | Challenges in any 7 days, a failed one included; no new one after this many minutes |
| `discovery.second_run_enabled` | `true` | Some of the run's analyses are asked a second time on the same evidence, after the shelf and paper reviews; recorded, never used (PR-025 step 1) |
| `discovery.second_run_days` / `second_run_max_per_week` / `second_run_max_minutes` | `14` / `20` / `20` | Measuring days from the first repeat; repeats in any 7 days, a failed one included; no new one after this many minutes |
| `discovery.second_search.enabled` | `true` (base.py fallback `false`) | Half the deep dives also read a second search engine's dated excerpts (`services/data/fetchers/second_search.py`); `false` = every dive reads the prompt it read before |
| `discovery.second_search.engine` / `control_share` | `{engine: exa}` / `0.5` | OpenRouter's web_search parameters; the share of dives that read none, drawn by the dive's reference (`0` = every dive reads) |
| `discovery.second_search.max_age_days` / `max_items` / `item_max_chars` / `max_chars` | `30` / `6` / `1000` / `5000` | What may be read: strong dates only, this recent, this many, this long; the block sits outside the bundle's cap |
| `discovery.second_search.weekly_budget` / `deadline_seconds` | `100` / `40` | Calls a week, apart from the shadow's; the search and its pages together, per dive |
| `reported_financials.enabled` | `true` (base.py fallback `false`; env `REPORTED_FINANCIALS_ENABLED`) | After each analysis a thread fills the company's dated store of reported figures and records the block it would have given (`services/data/financials/`); `false` = nothing is asked or written |
| `reported_financials.data_dir` / `max_documents_per_run` | `data/financials` / `40` | Where the store is; filings read in one run, the rest at the company's next analysis |
| `discovery.max_unnamed_redives` | `2` | A shelf idea still without a sector key after this many re-dives in a row is dropped with the reason; `0` = no limit |
| `discovery.watchlist_buys` | `true` | A user's own watchlist stock whose latest analysis is a fresh, actionable BUY or STRONG BUY is a buy candidate for that user |
| `discovery.stale_days` | `60` | An idea whose latest deep dive is older rotates out (a passed re-dive restarts the clock) |
| `discovery.min_conviction` | `0.55` | Deep-dive final_score floor to reach the shelf |
| `discovery.include_sme` | `false` | SME platform excluded (spec §6.2) |
| `discovery.signal_weights` | momentum 0.30, delivery_surge 0.15, volume_breakout 0.15, bulk_block 0.15, high_52wk_rs 0.10, insider_buying 0.10 | Relative weights of the composite; the screen renormalises over the available signals and names an unavailable one in `ScreenResult.dark_signals` (its reason in `degraded_checks`), never scoring it neutral. No mutual-fund signal (no source) |
| `discovery.insider_window_days` | `28` | insider_buying: promoter and director open-market net buying over this window, from every company's NSE insider-trade filings; an unread list is asked once more after 5 minutes |
| `discovery.insider_max_documents` | `600` | New insider-filing XBRL documents read per discovery run; more leaves the signal unavailable that week |
| `generic_graph.agent_weights` | business 0.14, fundamentals 0.18, valuation 0.14, technical 0.12, macro 0.12, risk 0.12, management 0.09, earnings 0.09 | Neutral 8-dimension weights for sectors without a native graph (sum 1.0) |

### Delivery + IPO Tracker — Compass Phase C (`config.yaml` → `delivery.*` / `discovery.ipo_*`)

| Setting | Default | Description |
|---------|---------|-------------|
| `delivery.enabled` | `true` (base.py fallback `false`) | Master gate: Jobs 13/14 + every channel send |
| `delivery.data_dir` | `data/delivery` | `push_subscriptions.json`, `alerts_sent.jsonl` |
| `delivery.email_enabled` | `false` | Needs `SMTP_HOST/PORT/USER/PASSWORD` (or `RESEND_API_KEY`) in .env; `DELIVERY_EMAIL_TO` is the single-user recipient only, never a fallback for an account |
| `delivery.push_enabled` | `true` | Needs `VAPID_PRIVATE_KEY/PUBLIC_KEY/CLAIM_EMAIL` in .env (`scripts/gen_vapid_keys.py`) |
| `audit.switch_min_n` | `30` | Independent (strided) pairs needed before the switch blocks give a verdict |
| `audit.switch_horizon_td` | `10` | Horizon the switch blocks report on |
| `audit.per_trigger_horizon_td` | `10` | Was hardcoded to 60td, which made the block render empty |
| `audit.conviction_horizon_td` | `10` | Was hardcoded to 30td, which made the block render empty |
| `audit.shock_atr_mult` | `3.0` | Single-session move (× ATR) that classifies a switch miss as unforeseeable |
| `audit.switch_lane_enabled` | `true` | Grade the evaluated switch pairs (switch lane) |
| `audit.switch_grade_max_rows_per_run` | `2000` | Caps the first switch backfill so it cannot stall the nightly job |
| `audit.idea_horizons_td` | `[10, 30, 60, 90, 180]` | Horizons of the idea lanes (dive, screen, bare), counted from the call's day; the other lanes keep `audit.horizons_td` |
| `audit.idea_max_symbol_reads` | `200` | NSE corporate-action lists the idea lanes read per night; the rest wait a night |
| `advisor.switch_eval_enabled` | `true` | Record every (holding, shelf-candidate) pair the advisor evaluates (switch validation, design 2026-08-20) |
| `advisor.switch_eval_max_candidates` | `5` | Top-N active shelf ideas by conviction evaluated per holding per run |
| `delivery.alert_html_enabled` | `true` | HTML alert email body; `false` = plain text only (the Inbox card is unaffected) |
| `delivery.index_watch` | NIFTY 50 / NEXT 50 / MIDCAP 150 / SMALLCAP 250 | Weekly constituent diff → inclusion/exclusion alerts |
| `delivery.outbox_max_attempts` | `5` | BP2 outbox: sends before a TRANSIENT failure is dead-lettered; permanent failures stop after one (active only when `ATLAS_ENABLED`) |
| `delivery.outbox_backoff_minutes` | `[1, 5, 30, 120]` | BP2 outbox: wait after each failed attempt; five attempts span about 2.6 hours (FIX-058) |
| `delivery.outbox_retry_after_cap_minutes` | `360` | Longest provider `Retry-After` the outbox honours |
| `delivery.outbox_sending_stale_minutes` | `60` | A `sending` row older than this was left by a stopped process: dead-lettered as unknown outcome, never re-sent |
| `delivery.outbox_poll_seconds` | `30` | BP2 outbox: drainer loop interval |
| `delivery.outbox_retention_days` | `30` | Prune delivered outbox rows older than this; dead rows only lose their payload (Atlas C9) |
| `delivery.outbox_dead_letter_retention_days` | `180` | Prune dead-letter rows older than this |
| `delivery.push_ttl_seconds` | `43200` | How long a push service holds an undelivered push (pywebpush default 0 drops it) |
| `discovery.ipo_enabled` | `true` (fallback `false`) | Stage-2 IPO tracker in the Saturday cycle |
| `discovery.ipo_listing_window_days` | `90` | Listings younger than this are candidates |
| `discovery.ipo_max_deep_dives` | `2` | Reserved Stage-3 slots (WITHIN `deep_dive_count`) |
| `discovery.ipo_lockin_warn_days` | `7` | Lock-in expiry flag window (30/90/180-day cliffs) |
| `discovery.ipo_qib_weight` | `3.0` | QIB subscription weighted 3× retail |
| `advisor.switch_conviction_gap` | `0.15` | SWITCH: least gap between the idea's conviction and the holding's own analysis score |

### Atlas M1 — user-data plane (`config.yaml` → `atlas.*` / `universe.*`)

The whole Atlas relational plane is gated on `atlas.enabled` (env `ATLAS_ENABLED` wins).
**Default `false` = dormant** — every Atlas feature is a behavioral no-op and the app runs
today's JSON/`users.db`/dir-scan path; flipping to `true` at the weekend cutover activates
the plane and flag-off is the instant-rollback lever.

| Setting | Default | Description |
|---------|---------|-------------|
| `atlas.enabled` | `false` | Master flag for the entire Phase-C data plane (read live per call) |
| `atlas.db_path` | `data/atlas.db` | The FK-linked user-plane SQLite DB |
| `atlas.feedback.aggregation_floor_users` | `20` | `feedback_aggregate()` refuses below this many distinct users (privacy, reviewer R3) |
| `atlas.retention.ticker_verdicts_days` | `400` | Nightly prune of `ticker_verdicts` older than this (`null` = keep-all) |
| `atlas.retention.value_history_cap` | `400` | Keep the last N daily value points per user |
| `universe.demand_weights` | holders×3 / watchers×1 / chat_hits_7d×0.5 | BP1 demand score for the nightly recompute (Atlas C4) |
| `universe.max_daily_analyses` | `25` | Daily-cadence budget; governor alerts at `universe.budget_alert_pct` (`0.8`) |
| `universe.archive_grace_days` | `30` | Refcount-0 + no history + archivable origin → archive after this |

### Alerts

| Name | Default | Description |
|------|---------|-------------|
| `ALERT_SCORE_CHANGE_THRESHOLD` | `0.10` | Minimum score delta to trigger alert |
| `ALERT_ON_VERDICT_CHANGE` | `true` | Fire alert on verdict change (BUY→NEUTRAL etc.) |
| `ALERT_CHANNELS` | `console,file` | Notification channels |
| `ALERT_WEBHOOK_URL` | `""` | Slack/Discord/custom webhook URL |
| `ALERT_LOG_FILE` | `outputs/alerts.log` | Alert log file path |
| `SCORE_HISTORY_MAX_ROWS` | `90` | Score history rows retained per ticker |

### RL / Feedback Loop

| Name | Default | Description |
|------|---------|-------------|
| `PREDICTION_DATA_DIR` | `data/predictions` | Root directory for prediction JSON files |
| `RL_SCHEDULER_MAX_WORKERS` | `1` | Concurrent ticker reviews (keep at 1 without file locking) |
| `RL_WEIGHT_DRIFT_ESCAPE_DAYS` | `14` | Consecutive correct days to unlock drift ceiling |
| `RL_WEIGHT_DRIFT_ESCAPE_MULTIPLIER` | `1.5` | Drift ceiling multiplier when escape active |
| `RL_CALIBRATION_REWARD_ENABLED` | `true` | Per-agent calibration reward (agent scored on its own lean, not just ensemble) |
| `RL_CALIBRATION_WEIGHT` | `0.5` | Blend of own-calibration vs ensemble-direction in agent hit-rate |
| `RL_FORGETTING_ENABLED` | `true` | Recency-weighted miss ranking + weighted feedback aggregation |
| `MISS_RECENCY_HALFLIFE_DAYS` | `21` | Miss-event recency decay half-life |
| `MISS_PENALIZABLE_DISCOUNT` | `0.3` | Weight of non-penalizable (external_shock) misses in ranking |
| `ARCHIVE_CONF_FLOOR` / `ARCHIVE_EFFECTIVENESS_FLOOR` / `ARCHIVE_STALE_DAYS` | `0.12` / `0.25` / `60` | Dead-lesson archival criteria (weekly, with resurrection) |
| `FEEDBACK_HALFLIFE_MONTHS` | `3` | Recency half-life for cross-cycle feedback aggregation |

### RL Knowledge Layer (Ticker Dossier + Executable Claims)

| Name | Default | Description |
|------|---------|-------------|
| `RL_DOSSIER_ENABLED` | `true` | Daily dossier curator (Step 8.5) + agent prompt digest injection |
| `DOSSIER_MAX_OBSERVATIONS` | `30` | Episodic observation buffer cap per dossier |
| `DOSSIER_DIGEST_MAX_CHARS` | `2500` | Full digest budget (chat tool, curator input) |
| `DOSSIER_AGENT_DIGEST_CHARS` | `1500` | Digest budget in the analyst's bundle (`dossier` section) |
| `DOSSIER_MAX_NEW_OBS_PER_DAY` | `3` | Max curator observations merged per day |
| `DOSSIER_DISTILL_INPUT_MAX_CHARS` | `20000` | Weekly distillation LLM input bound |
| `RL_CLAIMS_ENABLED` | `true` | Executable claims: tagged lessons fire on matching event days |
| `RL_LESSON_EMPHASIS_DELTA` | `0.03` | Per-lesson agent-score nudge when a claim fires |
| `RL_LESSON_EMPHASIS_CAP` | `0.06` | Per-agent total emphasis cap per day |
| `RL_LESSON_MATCH_MIN_CONF` | `0.45` | Min effective confidence for a claim to fire |

### RL Phase 1 — Monthly Scorecard

| Name | Default | Description |
|------|---------|-------------|
| `SCORECARD_ENABLED` | `true` | Monthly scheduler job (1st, 02:00 IST): the money-side audit mail |
| `RL_LEARNING_DIAGNOSTICS_ENABLED` | `false` | Also build the scorecard, the learning evidence and, in `observe`, the daily weight proposal (`rl.learning_diagnostics_enabled`) |
| `SCORECARD_DIR` | `data/eval/scorecards` | Persisted monthly scorecard time series |
| `LEARNING_EVIDENCE_DIR` | `data/eval/learning_evidence` | Monthly Learning Evidence Report (self-ablation: adapted vs frozen vs uniform weights) |

### RL Phase 3 — Event-Driven Dossier Ingestion

| Name | Default | Description |
|------|---------|-------------|
| `RL_EVENT_INGEST_ENABLED` | `true` | Weekly NSE-event scan → dossier digestion (Sat 10:00 IST + CLI) |
| `EVENT_INGEST_LOOKBACK_DAYS` | `8` | Scan window |
| `EVENT_INGEST_MAX_EVENTS_PER_SCAN` | `3` | LLM/Tavily call cap per ticker per scan |
| `EVENT_INGEST_TEXT_MAX_CHARS` | `6000` | Per-event text bundle truncation |

A results or concall filing found by the company-event feed also runs this ingestor for its stock in the feed's run (below).

### Company-event feed (`config.yaml` → `events.*`)

| Name | Default | Description |
|------|---------|-------------|
| `EVENTS_ENABLED` | `true` (base.py fallback `false`) | Registers `company_events_am`/`_pm`; `false` is the rollback |
| `EVENTS_DATA_DIR` | `data/events` | Event store root |
| `EVENTS_MORNING` / `EVENTS_EVENING` | `08:15` / `18:30` | IST run times, Mon–Fri; NSE holidays skipped |
| `EVENTS_MAX_SYMBOLS` | `60` | Stocks per run: held, then watched, then shelf |
| `EVENTS_NEWS_QUERIES_PER_DAY` | `60` | Serper `/news` searches per IST day; each run may use half |
| `EVENTS_NEWS_ARTICLES_PER_QUERY` | `5` | Articles per search |
| `EVENTS_NEWS_RECENCY` | `qdr:d` | Serper recency bound (past 24 hours) |
| `EVENTS_LOOKBACK_DAYS` | `7` | NSE filing window per run |
| `EVENTS_MAX_ITEMS_PER_SYMBOL` | `24` | New items per stock per run, newest first |
| `EVENTS_MAX_ITEMS_PER_CALL` | `12` | Items per classifier call (`EVENTS_MODEL`) |
| `EVENTS_SEEN_DAYS` | `30` | How long an item judged "not about this company" is not asked again |
| `EVENTS_INGEST_ON_RESULTS` | `true` | A new qualifying NSE announcement runs the dossier ingestor that run |
| `EVENTS_DISCLOSE_INSIDER` / `_SAST` / `_PLEDGE` / `_OWNERSHIP` | `true` (base.py fallbacks `false`) | `events.disclosures.*`: NSE insider trades, SAST Reg 29 filings, Reg 31 pledge events and the quarterly shareholding pattern, typed by rules; `false` switches one off |
| `EVENTS_OWNERSHIP_MOVE_POINTS` | `1.0` | A promoter, FII, DII or mutual-fund share moving this many points quarter on quarter makes an `ownership` event |
| `EVENTS_MAX_DOCUMENTS_PER_SYMBOL` | `10` | Insider-filing XBRL documents read per stock per run, newest first |

### Living Envelope (RL Phase 2.5)

| Name | Default | Description |
|------|---------|-------------|
| `RL_REFORECAST_ENABLED` | `true` | Shock-triggered mid-month re-forecast (`regenerate_envelope`) on/off |
| `RL_REFORECAST_MAX_PER_MONTH` | `2` | Hard cap on re-forecasts per ticker per calendar month |
| `RL_REFORECAST_THESIS_MULT_THRESHOLD` | `0.5` | `thesis_break` trigger fires when `horizon_confidence_multiplier` drops to/below this |
| `RL_REGIME_STICKY_ENABLED` | `true` | Sticky market-wide regime hysteresis on/off |
| `RL_REGIME_CALM_DAYS` | `3` | Consecutive milder detections before exiting a severe sticky regime |
| `RL_PREOPEN_CHECK_ENABLED` | `true` | Pre-open overnight shock check (08:45 IST job + CLI) on/off |
| `RL_PREOPEN_SHOCK_SEVERITY` | `0.7` | Severity threshold above which contradicted tickers trigger a re-forecast |

### Macro News Feed

| Name | Default | Description |
|------|---------|-------------|
| `MACRO_NEWS_ENABLED` | `true` | Enable macro news APScheduler jobs |
| `MACRO_NEWS_RETAIN_DAYS` | `90` | Days to keep daily feed JSON files |
| `MACRO_NEWS_CONTEXT_MAX_ITEMS` | `3` | Max HIGH-severity items injected into chat context |
| `MACRO_NEWS_REVIEWER_MAX_ITEMS` | `5` | Max HIGH-severity items passed to reviewer |

### GitHub

| Name | Default | Description |
|------|---------|-------------|
| `GITHUB_TOKEN` | `""` | Optional token the watchdog uses to read `config/milestones.yaml` from `main` (`core/ops/watchdog/checks.py`) |

---

## 5. Key File Locations

All paths verified to exist. Paths are relative to project root.

| File | Purpose |
|------|---------|
| `services/api/server.py` | FastAPI app factory, lifespan hooks, route mounting, startup RL self-heal (its reviews recorded as `rl_daily_review` runs), `_start_background_work()` (everything only one worker may run, at start-up and at a takeover) |
| `services/api/routes/analyse.py` | POST /analyse — full pipeline entry point |
| `services/api/routes/stream.py` | WebSocket /ws/stream — real-time agent progress |
| `services/api/routes/history.py` | GET /history — score history from SQLite |
| `services/api/routes/ui_data.py` | All /ui/* routes (bootstrap, agents, tickers, chat, learnings, etc.) |
| `services/api/routes/scheduler_api.py` | POST/GET /scheduler/* — RL trigger and status endpoints; event-triggers the portfolio advisor pipeline after daily reviews; `daily-review` refuses a future session or one not yet closed (15:30 IST); `daily-review` and `backfill` runs are recorded as `rl_daily_review` runs (SA-036 step D) |
| `services/api/routes/portfolio_api.py` | /portfolio/* — Compass Phase A: holdings, watchlist, CSV import, advice ledger, EOD digest; Autopilot: transactions audit trail, performance (P&L + equity curve), the owner's paper-capital deposit; `run-advisor` refuses a future session or one not yet closed (15:30 IST) |
| `core/portfolio/pipeline.py` | `run_post_review_pipeline()` — corp-action sync → events refresh → advisor → ledger → digest, per user; returns what it left undone (`holdings`, `not_advised`, `actions_unread`, `steps_failed`; SA-036 step D) |
| `core/portfolio/corp_actions.py` | `sync_corp_actions()` — bonus/split/dividend adjustments to each holding before any advisor rule (idempotent by action key; whatever its words, a bonus or split once per ex-date and a dividend once for each row NSE lists of its ex-date and amount, FIX-087); returns each symbol's `ActionRecord` for the exit rule's invalidation level and its grading. The record reads each row in full or not at all: a bonus or split is a ratio only when every word is known (`_read_ratios`: a split's two face values read after the word that names it, NSE's short "Fv Splt Frm" included; a row naming a bonus and a split gives both ratios, the second keyed `<row key>|split`), else unparsed; `basis_changes` holds the demerger, scheme, consolidation, capital reduction and rights rows no ratio converts (`basis_change_kind`) and any row not wholly of a neutral kind (a dividend, meeting, vote, buy back, interest, redemption), as of no known kind; it also records how far back NSE's list reaches and how many rows it returned (`rows`). The sync asks NSE under `symbol_resolver.nse_symbol` and applies only `sync_reading`'s actions: the record's ratios, once per ex-date and kind (two ratios of one kind on one day: neither), and `parse_action`'s dividends; a share-count row it cannot read, and a bonus or split applied under an earlier reading that NSE's row no longer gives, leave the holding unchanged and are named in the result's `gaps` and a `data health` warning. A stock NSE did not answer for is looked up in the whole market's list, which answers only for a stock it names (it holds no fund and no SME stock); one no list answers for is in the result's `unread`, and `positions_unread` gives the pipeline every position to leave alone (FIX-075). Between two syncs `counted_at()` gives the screens and the Sunday review a copy of the book with the shares each close counts, and a hand sale books what is due through `book_actions()`, as the sync does; both read `corporate_action_list.known_actions()`, and `known_rows_of()` for a fund or an SME stock the whole market's list never holds (FIX-079) |
| `core/portfolio/advisor.py` | Deterministic HOLD/ADD/TRIM/EXIT engine (EXIT>TRIM>ADD>HOLD), ATR-scaled stops, LTCG/earnings-gap notes, `POSITION_LARGE` / `SECTOR_CONCENTRATION_HIGH` against total equity, `explain_triggers()`; `evaluate_switch_candidates` sets each idea's conviction against the holding's own analysis score (`switch_base`: `signals.analysis_score`, or the 0.5 default with no forecast; none read = no destination, reason `holding_score_unknown`); `data_gate_blocks` / `decide(add_blocks=, blocked_candidates=)` withhold ADD and SWITCH destinations on a stale close or unverified forecast (never EXIT/TRIM); `signals.regime_unavailable` (from the feedback entry) holds ADD in either gate mode (note `REGIME_UNAVAILABLE`, the record's `regime_unavailable` names the day and why); `envelope_at_close` reads the envelope as it stood at the review session's close (a re-forecast whose `at` is at or after that close is replaced by the archive made before it), and an ADD only the later path allows is held (note `ENVELOPE_AFTER_CLOSE`, the record's `envelope_after_close`); the path is read in the review day's shares (`forecast_basis.rows_on`), and one no ratio converts gives no direction (note `FORECAST_BASIS`, the record's `forecast_basis_gap`); `confidence_at` reads each row's confidence as it stood at that close (undoing `confidence_revisions` made at or after it) and `written_before` reads only a thesis review whose feedback entry was written before it (`written_at`; an unstamped entry dated on or after the session counts as after); `decide(identity_hold=)` holds every verdict (note `IDENTITY`) when the holding's identity is unresolved or its price basis changed since purchase; `decide(exit_rule=, evidence=)`: `legacy` sells on `thesis_break`, `evidence` on `case_broken` (`case_broken_reasons`: a high negative event from a `CASE_EVENT_SOURCES` source (an NSE filing or rule-typed disclosure; news is a watch item), an actionable SELL, the invalidation level; after `advisor.min_hold_sessions`); `analysed_elsewhere()` (FIX-033: from the ledger, each holding a BUY of whose open position names another symbol's analysis) feeds `AdvisorSignals.bought_on_other`, which EXITs under either rule (`bought_on_other_analysis`); FIX-073: `issued_confidence` (a row's confidence before its first revision) is what `confidence_trend` compares with, and a TRIM of a holding whose `trimmed_on` is set is HOLD (note `ALREADY_TRIMMED`); the record's `trim_rule` says "fired", "clear" or "" (not judged) |
| `core/portfolio/cases.py` | PR-005, the investment case of each holding: `CaseStore` (`data/portfolio/<user>/cases/<SYMBOL>.jsonl`, append-only, one case per holding by buy date, `append` takes only the next version), `build_bundle`/`read_inputs` (A1 the newest actionable analysis, F1 its fundamentals reading, S1 the shelf idea, D1.. dated dossier guidance, E1.. medium/high events of 60 days, each known before `as_of`), `figures`/`ungrounded` (figures with units, exact), `check_model_case` (the reasoning-tier answer's rules), `deterministic_case` (the fallback, copied word for word), `purchase_invalidation`/`invalidation_from` (the idea's level in the buy day's basis via `level_at_buy`: `exit_shadow.level_in_basis` for a dive before the buy, put back over the bonuses and splits between for a dive after it; inside the window of `purchase_stop`'s stop and `advisor.case_noise_atr_mult` × ATR%; `read_gap` when a read fell short), `level_after_buy` (the evidence rule's reading: the holding's own bonuses and splits only), `write_case`/`write_for_buy`/`write_for_trades` (the SWITCH and deployment buys, from `execute_advice`; the manual add, from the route), `review_pillars` (events challenge watched pillars; results re-check all), `retry_invalidation` (a `read_gap` worked again from the day's sync, a new version when it settles), `backfill` (`scripts/backfill_cases.py`, `after_purchase`, entry `buy_day_entry`) |
| `core/portfolio/exit_shadow.py` | The two exit rules: `exit_rule_mode()` (`advisor.exit_rule`: legacy, shadow, evidence; unknown reads shadow), `EvidenceReader`/`exit_evidence` (events, score history and shelf as known at the review session's 15:30 close: `recent_negative_events` counts an event for 5 closes from the first close after its `published_time` (a date alone = that day's close); one published after the buy also through `advisor.min_hold_sessions` and for 5 closes from the first at which `case_broken` may act, `latest_actionable_verdict` a run before the close, after the buy day and at most `RESEARCH_VERDICT_SESSIONS` (22) sessions old, `invalidation_for` a shelf idea whose `decision_time` is before the close), `holding_score` (the `final_score` of that latest usable run, from before the buy too: the holding's side of a SWITCH's gap), `level_in_basis` (the shelf idea's invalidation level in the review day's price basis, from the holding's applied actions and the sync's NSE `ActionRecord`, or unused with a named gap), `shadow_row` (both verdicts, the holding's buy date, the close's session and the decision's `benchmark` from `decision_benchmark`: `cash` for a plain EXIT or a SWITCH whose buy the executor would refuse (`switch_buy_lands`, asked by the pipeline before the autopilot runs), `nifty` for a SWITCH whose buy lands; one row per holding per review day in `exit_shadow.jsonl`), `first_disagreements` (one decision per holding, its first disagreeing day) / `grade_disagreements` (10- and 30-session result against the row's benchmark; `horizon_in_basis` puts the horizon close in the decision close's price basis with every bonus or split between, from NSE's action list read at grading, else the decision has no result that week, as it has across a change no ratio converts (`ActionRecord.basis_changes`) or a new basis the instrument registry records (`registry_break`, over `identity_break`); each ungraded grade's `no_result` is `lasting` (no later read can change it: an empty list, a change or unread row between the closes, a registry basis change) or `temporary` (a list not read, a missing or Yahoo-only close); the scorecard's lookups are `results.stock_quote_fn` and `results.corp_actions_fn`, which reads NSE's list with `read_corp_actions` under the code the close is read under, `symbol_resolver.nse_symbol`, None when it could not be read) / `gate_look` (the predeclared switch gate: a decision with a lasting gap is set aside, named; the rest right on half and a mean result of at least 0 at both horizons, "not worse"; a `better` label; a `worse` flag when a fail shows the evidence rule behind in count or money; more than `GATE_MAX_SET_ASIDE` (2) or `GATE_MAX_SET_ASIDE_PCT` (10%) set aside turns a pass into `cannot_judge`) / `latest_acting` (the rule the latest recorded review acted on, from its rows' `mode`) / `scorecard_block` (the week's block, with `acting`) / `scorecard_text` (the line: the acting rule first, the gate worded for it) |
| `core/portfolio/executable.py` | The book at prices that could be had, for the weekly scorecard (KT section 7): `price_trade` gives each autopilot BUY and SELL two real opens from the EOD panel (`panel_fn`, the day's own file, equity series first, under `symbol_resolver.nse_symbol`): `open_next` (the first session after the booked close's) and `open_as_run` (the first session the run that booked it could still act at, `first_session_after_run`), each in the booked close's price basis (`exit_shadow.horizon_in_basis`, `registry_break`; the booked close checked against its session's panel close), or `no_price` / `pending` with the reason; `refresh` writes each settled row once to `data/portfolio/<user>/executable_prices.jsonl` (`PortfolioStore.append_executable_prices_once`), never touching the ledger; `scorecard_block` (the book since the start at each price, the same cost rates via `cash_effect`, the average buy and sell gaps, the counts, `round_trips` / `round_trip_loss`), `rule_flag` (the predeclared `paper_prices` red flag: more than `ROUND_TRIP_MAX_LOSS_POINTS` (0.5) lost per round trip at the next open, or the lead over the Nifty changing sign at either price, over at least `MIN_CASES` (30)) and `line_text` |
| `core/portfolio/identity_reconcile.py` | `holding_identity_issue` / `symbol_identity_issue` (registry only, for the advisor and autopilot); operator CLI `plan` (read-only, digest) and `apply --approve <digest>` (refuses a changed plan, backs up `portfolio.json`, replaces a demerged holding with its recorded successors, logs `identity_reconciliations.jsonl`); `applied_moves` reads that log back for the realized costs and the tax estimate (`core/portfolio/costs.py`) |
| `src/backend/shared/data/instruments.py` | Parses and validates `config/instruments.yaml` (fail closed); `registry_identity(ticker, on)` → `Identity(status, symbol, basis, via, source, reasons)`; `registry_bases`, `segment_on`; path `INSTRUMENT_REGISTRY_PATH` or `config/instruments.yaml` |
| `core/portfolio/autopilot.py` | `execute_advice()` — deterministic verdict executor (sells, then buys, then idle-cash deployment when on; no LLM; every buy sized by `sizing`, a buy that opens a position only inside its shelf idea's entry band as `entry_basis` converts it, every buy cleared by NSE's surveillance report, a skipped buy leg's reason on the SELL's note, a refused top-up's in the run's report for the digest; one TRIM a reason: its sale sets `Holding.trimmed_on`, which `_rearm_trims` unsets at a review whose `trim_rule` is "clear"); `surveillance_report()` — the report a buy is checked against (a test seam); `record_value_point()` — daily equity snapshot, naming holdings valued at cost in `at_cost` |
| `core/portfolio/deployment.py` | Idle-cash deployment: `breadth()` (config with a per-portfolio override), `active()`, `recorded_regime()` and `regime_gap()` (why none), `switch_closed()` (why a SWITCH buys nothing that day: a crisis, or no regime), `Breadth.position_inr()` (the NORMAL share of equity over `target_holdings`), `target()` (the regime's share), `stop_reason()` (when another position may open), `below_aim()` (the soft minimum's sentence; it never buys), `run_record()` (what was bought and why the rest was not, for the digest) |
| `core/portfolio/entry_basis.py` | A shelf idea's entry band and invalidation level in the rupees of the close they are set against: `EntryBands(session)`, one a run, reads NSE's list for the whole market once, before any lock, and NSE's own list for a stock that one does not name (`rows_of_unnamed()`); called with an idea it gives its `EntryBand` (converted by `cases.level_at_buy`, or with a `gap` when the basis cannot be told, which refuses the buy); those two functions are the test seams |
| `core/portfolio/sizing.py` | One sizing and entry rule for every autopilot buy: `weights()` (shares of total equity: holdings at their marks plus cash), `size_buy()` (position and sector caps after the trade, cash floor), `whole_shares()` (counted in paisa), `entry_check()` (at or below `entry_high`, above `invalidation_level`, both as `entry_basis` gives them), `surveillance_issue()` (active and under no ASM/GSM stage, for a new position or a top-up) |
| `services/data/fetchers/corporate_events.py` | NSE corp-actions feed + forward board-meetings calendar (degraded-mode safe): `read_corp_actions` raises on a failed read and returns `[]` only for an empty answer (the holding sync and the exit rule's grading); `fetch_corp_actions` returns `[]` for both (the investment case at a buy) |
| `services/data/fetchers/serper_errors.py` | Why a Serper call failed (SA-035 step C): `classify()` (credits, auth, rate_limit, network, invalid_output, other) and `log_serper_failure()`, one `[serper] <CLASS> class=... status=... search=web/news/macro` line per failed search, ERROR for credits and auth; only Serper's message is quoted, with the key removed. Used by `news.py` and `macro_news_fetcher.py`; what the searches return is unchanged. Imports only the standard library and `requests` |
| `core/ops/provider_budget.py` | The daily balance read (SA-035 steps A and C): `run_budget_read()` (OpenRouter `GET /key`) and `run_serper_read()` (Serper `GET /account`, its `balance` of credits), each one try, a dark read never 0; spend and runway from the readings; one owner notice a day per provider below its thresholds; `budget_status()` is `GET /scheduler/status`'s `provider_budget`. Nothing on the pipeline's path imports it |
| `services/data/fetchers/nse_announcements.py` | Per-analysis NSE prefetch (`prefetch_nse_data`, agent context; its `buyback` entry says when the company last filed one) and the event feed's lean `fetch_company_filings` (dated announcements + board meetings, no key-registry writes) |
| `core/events/feed.py` | `run_event_feed()` — the daily company-event feed (08:15 + 18:30 IST): every held, watched and shelf stock, NSE filings and one news search each, typed by `EVENTS_MODEL`, and its NSE disclosures typed by rules, stored once per item; caps, identity skips and same-day dossier ingestion |
| `core/events/disclosures.py` | NSE disclosures as events, by fixed rules: `parse_pit_xml` + `insider_event` (insider trades), `sast_events` (deal; a promoter's inter-se transfer is neutral; a row marked "Both" is read by its figures), `beside_other_promoters` (at reading: a promoter's sale less the promoters' purchases of the same days), `pledge_events` (pledge), `parse_shareholding_xbrl` + `ownership_event` (quarter-on-quarter ownership); dated by NSE dissemination, trade days in `occurred_*`; a filing NSE lists as a revision (`is_revision`) is neutral and low and says so |
| `services/data/fetchers/nse_disclosures.py` | NSE disclosure endpoints as raw rows (`corporates-pit-gg`, `corporate-sast-reg29`, `corporate-pledgedata-sast3132`, `corporate-pledgedata`, `corporate-share-holdings-master`; the results lists `corporates-financial-results` and `integrated-filing-results`) and `fetch_document` (5 MB, or the caller's own limit), from NSE's two archive hosts only (`.com` and `.in`), whose error starts with its kind (`document_error_kind`: refused, too large, request failed) and names the document's file and host; never raises |
| `src/backend/shared/schemas/events.py` | `CompanyEvent` — the one event schema (publication time vs fetch time vs a disclosure's `occurred_*` days, cited source, `facts`) |
| `services/api/routes/events_api.py` | `GET /events/{symbol}` — a member's own stocks and the shelf; the owner any |
| `data/portfolio/<user>/` | Per-user volume state: `portfolio.json` (a holding bought on several days keeps `lots`, its shares by buy day, so a bonus, split or dividend reaches only the ones bought before its ex-date: `Holding.add_lot` in `src/backend/shared/schemas/portfolio.py`), `advice_ledger.jsonl`, `transactions.jsonl` (Autopilot audit trail), `value_history.jsonl` (daily equity curve), `digests/`, `exit_shadow.jsonl` (both exit rules per holding per review day), `executable_prices.jsonl` (each autopilot trade's two real opens, written once) |
| `scripts/seed_autopilot.py` | One-time Autopilot seed: equal-weight virtual holdings from managed tickers + `autopilot=True`; idempotent |
| `services/api/routes/discovery_api.py` | /discovery/* — Compass Phase B: shelf, latest screen, manual run, promote/drop |
| `core/discovery/__init__.py` | `run_discovery_cycle()` — weekly funnel orchestration (every stage non-fatal); the result's `sectors` names each dive by how its key was named, and `budget` (`budget_split()`) how the week's calls were shared |
| `core/discovery/screen.py` | Stage-1 quant screen: composite rank over the available signals, guards, `ScreenResult` persistence |
| `core/discovery/insider.py` | The insider_buying signal: `refresh_insider_trades()` (every company's insider filings over the window, the list asked once more after 5 minutes when it is unread or empty, each XBRL read once and its trades kept, the promoter share read for each company with a promoter-group sale, `data/discovery/insider_trades.json`; each document not read counted by kind with the first two texts of each, and one warning), `counted_trades()` (each trade once, a revision's trades replacing their closest earlier match, only trades whose last day is in the window), `symbol_net()` (a promoter-group sale counts nothing above 75% promoter holding), `usable_insider_trades()` (only when every listed filing and needed promoter share was read), `net_by_symbol()` (₹ crore) |
| `core/discovery/deep_dive.py` | Stage-3 LLM dives (≤`discovery.deep_dive_count` calls/wk, companies only, re-dives flagged `redive` and held to a room of calls ahead of new companies, a stock the autopilot sold flagged `sold` to pass the managed skip), each asked for its exact symbol (`exact_symbol=True`) and kept only when the report is of it (`analysed_symbol`; another company's is refused and named in the tally's `other_company`, FIX-033), keeping the model's own verdict beside the band's (`model_verdict`, PR-047), `entry_levels()` (band + invalidation) ; the same analyst call names the sector key (`sector_question`), checked and decided in `sector_naming.py`; Yahoo's classification is stored beside it as evidence |
| `core/discovery/shelf.py` | `ShelfStore` — size cap and displacement, under `enforce` only actionable dives become ideas, the per-sector cap (on the sector key, as SA-050 counts it), re-dives (`redive_due`, a sold stock's idea first, then unverified ideas: no gate, or no key named, a key the old Yahoo-label table set included; `apply_redives` names an idea's missing key, never changes a decided one, and drops an idea the second re-dive in a row leaves unnamed (`unnamed_redives`)), `no_longer_held`, non-company drops, Yahoo-label backfill, the dive memo (`dives.json`), stale rotation, promote-to-watchlist (refused for an idea with no key), `shelf_events.jsonl`; `decision_time` / `close_before_dive` (a buy that opens a position takes only a close struck after the idea was decided: a watchlist analysis at its own time, a deep dive, which keeps only its day, after that day's 15:30 IST close); `sale_day` / `sold_since_dive` / `autopilot_sales` (the one rule that stops a re-buy and puts its re-dive first); FIX-033: `analysis_of_other` (an idea whose `analysed_symbol` is another symbol; every buy door and the shelf refuse it), `history_identity` / `with_history_identity` (an idea shelved before FIX-033 read with the symbol its score-history row shows) and `ShelfStore.verify_analyses` (the weekly run stamps those, or drops one of another company and forgets its dive); PR-047: `verdict_wait` needs the composite's band (`band_verdict`) and the model's own verdict (`model_verdict`, `plain_verdict`) to be a BUY at every door, `shadow_rows` / `model_verdict_from_shadow` / `with_model_verdicts` (an idea shelved before PR-047 read with its own dive's row in `verdict_shadow.jsonl`, failing closed) and `ShelfStore.verify_model_verdicts` (the weekly run stamps a BUY, drops any other verdict, leaves one it cannot tell for a re-dive, which `redive_due` puts first) |
| `core/discovery/dive_record.py` | `DiveRecord`: `dives.jsonl`, append-only. One row per dive as issued (reference `dive:<day>|<symbol>`, conviction, verdict, the model's own verdict (`model_verdict`, PR-047), graph, sector key, close, band, gate, new or re-dive) and one run row per run (the screen it read, the stocks it dived), written before the memo and the shelf change; the first write seeds it from the memo, the shelf events and the shelf (`seed_rows`; `python -m core.discovery.dive_record` previews the seed, read-only). Each row also has the second search's half (`second_search`) and the analysis model (`model`); `append_reads()` writes `dive_reads.jsonl`, one row per dive that was to read the excerpts: the company section word for word, each item's link, date and date source, what was left out, status, cost, seconds (PR-044) |
| `core/discovery/bare_judge.py` | The owner's second judge: one call per new dive to the analysis's model with the dive's data bundle less the dossier and one instruction, BUY or SKIP with a conviction; at most `discovery.bare_judge_max_per_week` in any 7 days; `bare_judgements.jsonl`, append-only |
| `core/discovery/challenge.py` | PR-024, shadow only: `brief_of` keeps what a dive's analysis read and wrote; `challenge_buys` asks the analysis's model to argue against each dive the shelf would take (cap, time limit, once a dive); `check` decides which objection counts (quoted from the evidence, a hard fact, not used by the first analysis); `challenges.jsonl`, append-only; `summarise(load())` gives the share challenged. Graded by `core/audit/ideas.py::challenge_table` |
| `core/discovery/second_run.py` | PR-025 step 1: do two runs agree? `measure` asks the orchestrator's `repeat_analysis` again for dives the gate did not abstain on (cap, time limit, 14 days), passes the second answer through the decision gate, appends both to `second_runs.jsonl`; `summarise(load())` gives the finding. Never raises; nothing decides by it |
| `core/discovery/sector_naming.py` | FIX-026: how a stock's sector key is named: `configured_sectors()` (the registry's toggle list), `sector_question()` (the text the deep dive's one analyst call answers), `read_answer()` (membership, never a pattern; an explicit `generic` needs a reason), `known_key()` / `decide_key()` (decided once: managed record, ticker map, an idea's key an analysis named, then the answer; `named_on` keeps the day an analysis named it), `analysis_named()` / `key_decided()` (only an analysis, a managed record or the ticker map decides a key; FIX-030), `graph_guess()` (the graph only, before the answer), `unnamed_why()`, `summarise()` for the weekly summary |
| `core/discovery/universe.py` | The EQ/price-floor universe and the instrument rule: `instrument_kind()` from series and ISIN (company, fund, trust), `companies_only()` |
| `core/discovery/candidates.py` | `buy_candidates()` — what one portfolio's autopilot may buy at a review (as a SWITCH destination or with idle cash): shelf ideas dived in the last 30 days and before the review session's close (whose close the trades are booked at) plus the user's own fresh, actionable watchlist BUYs run before that close (band from the last close the analysis could read), each under the sector it will be held under (`holding_sector()`: a managed stock's managed-record sector first, else a configured key of its own, else the ticker map's; a shelf idea with no key named, or a watchlist stock with none, is not offered); an idea whose analysis is of another symbol is never offered (FIX-033); nor is one its own model did not rate a BUY, the band's BUY notwithstanding: a watchlist analysis reads `model_verdict` from its stored report, and one made before reports kept it waits for the next (PR-047) |
| `core/discovery/paper_lane.py` | Paper envelopes + weekly paper reviews via `paper=True` RL workflows |
| `services/data/fetchers/ipo.py` | NSE IPO lists (current/upcoming/past) + degraded-mode cache |
| `core/discovery/ipo_tracker.py` | IPO candidate scoring (QIB 3×, post-listing evidence) + lock-in calendar |
| `core/delivery/channels.py` | Web-push (pywebpush + VAPID) + SMTP email; `deliver()` fan-out |
| `core/delivery/alerts.py` | Deduped alert engine (`data/delivery/alerts_sent.jsonl`) |
| `core/delivery/brief.py` | Morning brief builder/renderer/runner |
| `core/delivery/weekly.py` | Weekly review builder (allocation, laggards, scoreboard) |
| `core/delivery/index_watch.py` | Index constituent snapshot diff → alerts: an account's held or watched stocks to that account only, shelf ideas as market notices |
| `services/api/routes/delivery_api.py` | /delivery/* — briefs, weekly, alerts, push subscriptions |
| `services/api/routes/ops_api.py` | /ops/status — the production status, kept 10 s and limited to 30 calls a minute per worker (read-only token or owner session); /ops/errors* — the operations backlog: ranked issues, plain-text digest, triage (owner or machine key) |
| `scripts/gen_vapid_keys.py` | One-time VAPID keypair generation for web-push |
| `scripts/setup_dev.sh` | Prepares any checkout for a `continue` session: `--check` says what is missing; without it, creates `.venv` (oldest Python from 3.11 up) and installs the three requirement files, the Node packages and Playwright's Chromium into ignored folders. Needs no `.env` |
| `services/data/stores/eod_store.py` | `EodStore` — per-day parquet EOD cache (canonical 12-column schema); `load_day` reads one day's own file (None when it is not on disk) |
| `services/data/fetchers/bhavcopy.py` | NSE delivery-bhavcopy fetcher + resumable `sync_recent()`; the instrument listing (series and ISIN per symbol from the UDiFF bhavcopy): `refresh_listing()`, `load_listing()`, cached in `data/discovery/listing.json` |
| `services/data/fetchers/bulk_block.py` | Bulk/block deals cache: `refresh_bulk_block()` (an unread report asked once more after 5 minutes, then the last deals kept with a `refresh_error`), `usable_bulk_block(cache, on)` (only the deals of the four weeks to the run day, and none when they cover under three quarters of it: a cache more than a week old), `net_accumulation()` |
| `services/data/fetchers/surveillance.py` | `surveillance_list()`: NSE's daily Surveillance Indicator report (GSM, long/short-term ASM stage and status per security), read once a run and cached in `data/discovery/surveillance.json`, never dated after the screen's session nor more than 7 days before it + yfinance float mcap and `market_classification()` (Yahoo sector and industry, the one industry source) |
| `src/backend/sectors/generic/pipeline/orchestrator.py` | GenericSectorOrchestrator — sector-agnostic 8-dimension path (one call, generic weights) |
| `data/market_cache/bhavcopy/` | Per-day parquet EOD cache, ~550 sessions rolling |
| `data/discovery/` | `screens/`, `shelf.json`, `shelf_events.jsonl`, `insider_trades.json` |
| `data/events/` | Company events: `<SYMBOL>.jsonl` (one per source item), `state.json` (the day's search count, items judged unrelated), `runs.jsonl` (one line per run), `ownership/<SYMBOL>.json` (each quarter's FII, DII and mutual-fund % from its shareholding XBRL). No user id |
| `data/financials/` | Reported figures: `<NSE CODE>.json`, one file a company (rows by period, source and publication time; NSE's list of its filings; which were read). Rows are only added. No user id |
| `data/rl/paper/predictions/` | ISOLATED paper-lane RL store — never mixed into real metrics |
| `services/api/routes/analytics.py` | /analytics/* — RL performance exports and Power BI feed |
| `services/api/log_buffer.py` | In-memory ring buffer for real-time log streaming (read only through the owner-only `/ui/logs` routes); the managed-ticker file's readers (`load_managed_tickers`, which seeds a missing file, and the read-only `managed_symbols`, `managed_sectors`) |
| `services/scheduler/python/scheduler.py` | APScheduler: daily RL review (4:30pm IST), monthly forecast (1st, 9am IST), calendar update (Dec 31), pre-open shock check (`preopen_shock_check`, Mon-Fri 08:45 IST, Living Envelope §27.3), Job 13 morning brief (Mon-Fri 08:50 IST) + Job 14 weekly review (Sun 18:00 IST, Compass Phase C), `ops_watchdog` (06:30 IST daily) |
| `core/ops/watchdog/` | **The watchdog.** Reads `config/milestones.yaml` — the authoritative registry of dated milestones and standing invariants — runs named checks, and notifies the owner alone on transitions (`emit_owner_alerts`). `registry.py` loads/validates, `checks.py` probes state, `prep.py` auto-runs safe idempotent preparation, `engine.py` is the pure escalation ladder, `runner.py` wires it to state + delivery |
| `core/ops/background_owner.py` | Which web worker runs the background work: `BackgroundOwner` (owner or standby, the takeover, the scheduler's restart), `bind_lock()`, the record `data/ops/background_owner.json` and its readers `read_record()`, `state_of()`, `recent_losses()`; `job_started()` and `job_ended()`, which the job wrapper calls |
| `core/ops/readiness.py` | `Readiness`, the answer of `GET /ready`: the look at `data/` on its own thread, at most every 10 s, and the codes |
| `core/ops/status.py` | **The production status.** `build_status()`: one verdict (GREEN, AMBER or RED) with its reasons, from the job runs, who runs the jobs, source counts, balance readings, file dates, the last restore drill and the watchdog's open alerts. Writes nothing (`telemetry.db` read-only), a part it cannot read is AMBER, no private value leaves. Limits: `ops.status` and `watchdog.degradation` |
| `scripts/ops/fetch_status.py` | Asks `GET /ops/status` with `OPS_BASE_URL` and `OPS_READ_TOKEN` and prints a summary, or `--json`; exit 0 GREEN, 1 AMBER, 2 RED, 3 no answer. Standard library only; runbook `docs/modules/M12-status-runbook.md` |
| `scripts/ops/open_guest_book.py` | Opens the guest book (FRESH-1): a second paper portfolio of ₹1 crore on an existing empty account, named by `GUEST_BOOK_EMAIL` or a prompt. Dry run by default, `--apply` writes the marker with the index baseline, one DEPOSIT row and the cash; exit 0 done, 1 a write failed, 2 refused with every reason |
| `core/ops/error_backlog.py` | **The operations backlog.** Groups `telemetry.db` `app_logs` rows into issues by a deterministic fingerprint (normalised template of source, logger, message), keeps first/last seen, counts, run ids and a lifecycle (new/regressed/spiking/quiet; acknowledged/fixed/wontfix, fix verified by archive coverage; a fix time the recorded occurrences already contradict, a future one, or one without a UTC offset is refused) in `error_issues`, with bounded retention; a pruned or re-triaged row is first copied into `error_issues_archive`. Read and triaged at `/ops/errors`; `scripts/prod_errors.py` prints it; the `error_backlog_triaged` watchdog invariant warns the owner daily while an issue needs triage |
| `services/data/stores/score_store.py` | SQLite score history (read/write/delta/range queries). One row per completed analysis, written only by `BaseSectorOrchestrator._record_score_history`; `agent_scores` holds `{raw, weight, weighted}` per agent. List-shaped readers filter with `ui_data._only_visible` (`_shared_symbols`: built-in universe, managed list, active shelf ideas; `_visible_symbols`: plus the viewer's holdings and watchlist) |
| `services/background/macro_news_cache.py` | Daily macro news cache read/write |
| `services/clients/llm_client.py` | Async OpenRouter LLM client |
| `src/backend/sectors/registry.py` | `TICKER_SECTOR` dict + `SectorRegistry` singleton (resolve, key_for, get_graph_sector, get_handler, is_enabled) — the single resolution point for both the API and RL paths |
| `src/backend/shared/config/settings/base.py` | All environment variable definitions with defaults |
| `src/backend/shared/pipeline/base_orchestrator.py` | `BaseSectorOrchestrator` — ticker resolution (managed-ticker short-circuit, no LLM for exact `TICKERS` matches; `analyse(..., exact_symbol=True)`, passed by the deep dive, `generate_forecast` and the daily review, takes an NSE symbol as itself once the listing holds it, else raises `UnlistedSymbol`, never asking a model, FIX-033), RL weights, NSE prefetch, `_run_agents`/`_run_unified`/`_unified_enabled` dispatch, SignalAggregator; `analyse(..., sector_question=)` (the deep dive's) rides in the unified call and comes back as `report.sector_answer`; at both exits (`analyse`, `analyse_async`), after the decision gate, logs `run_summaries` and writes the score-history row (a failed write is a warning) |
| `services/data/context/bundle_builder.py` | `build_sector_bundle()` — one-pass `SectorDataBundle` (10 labeled, char-capped sections), sector-aware via `_SECTOR_BUNDLE_CFG` (per-sector queries, deep-dive Tavily target, commodities applicability, peer lists); `section_status` holds one outcome per section, taken from each producer's `FetchResult`, and `section_provenance` (source, as-of, reason; on the lens path also `lens`); `industry_block` (lens path only) renders above the sections as `## INDUSTRY` and is not a section. `second_search_on` (a deep dive of the `read` half only) adds the second search's excerpts right after the company section's text, outside the cap (`company_excerpts`, `with_excerpts()`; what was read is in `second_search`) |
| `services/data/context/fetch_result.py` | `FetchResult` (text, status, source, as_of, reason), the section status vocabulary, and the price/fundamentals freshness bounds |
| `services/data/context/buyback_check.py` | `check_buybacks(text, ticker, nse_data, heads)` checks each search result that names a share buyback, its headline (`heads`, as printed) apart from its text: takes the sentence out ("[left out]") when NSE has none filed by the company in 365 days, and an amount over the larger of half the book value and a tenth of the market value; a stake, a bond, a product or a policy of buybacks is left alone; returns the text and what was done |
| `services/data/context/lenses.py` | Industry lenses (PR-032): loads and checks `config/lenses/*.yaml` (`load_lenses`, `LensError`), picks a stock's lens from its Yahoo label (`LensSet.lens_for` → lens / default / none) and words the general path's four searches and its industry block from it; `active_lenses()` is None unless `lenses.enabled` is on and the files load; `coverage()` / `coverage_line()` give the weekly discovery line. `build_sector_bundle` asks for a lens only on the generic graph, sharing its one peer choice |
| `scripts/lenses/` | `draft_lens.py` drafts one lens from a fixed brief (one model call; nothing written to `config/lenses`); `coverage_report.py` (read-only) counts the last 8 weeks' general-path dives a lens covers; `bench.py` compares today's wording with the lenses on 20 stocks (plan only without `--yes`) |
| `src/backend/shared/pipeline/decision_gate.py` | The essential-data gate: `assess_analysis` / `gate_from_health_row` (actionable/degraded/abstain), `apply_gate` (enforce → `INSUFFICIENT DATA`), `decision_gate.mode` record|enforce (unknown → enforce), `record_gate_decision` → `data/logs/decision_gate.jsonl` (ticker-level); `apply_identity` (unresolved identity, or price history for another symbol → abstain; stamps `DecisionGate.identity`) |
| `services/data/stores/analysis_failures.py` | One row per analysis that scored nothing (`data/rl/analysis_failures.jsonl`: time, IST date, path, ticker, run id, reason); `failed_count_today()` is `analyses_failed_today` on `GET /scheduler/status`. Never raises |
| `services/data/stores/console_archive.py` | **LOG-1** — the console on the volume: a log handler on the root and uvicorn loggers (and a copy of Python warnings) writing `data/logs/console/<IST day>.log`, masked (`mask`: configured secrets by value, key and token shapes, query secrets, URL passwords, push endpoints, cookies, email addresses), finished days gzipped and read back before the plain file goes, nothing pruned, never raising. Attached by `log_store.configure_logging`; flag `logging.console_archive.enabled` |
| `services/data/stores/record_archive.py` | **LOG-2 step B** — retention moves, never deletes: `move_rows` copies the rows a rule removes into `<table>_archive` (same SQLite file, same transaction, `archived_at`/`archive_reason`, new source columns added) then runs the caller's literal delete, and removes nothing when the copy fails or the counts differ (`ArchiveError`); `move_into_archive` renames a file or folder into `data/archive/` without writing over anything. Used by the chat, score, outbox, verdict, news-feed and removed-ticker rules. **Step C1:** `append_lines` (an fsynced JSON-lines append that ends a torn last line first), `dropped(old, new)` (what an old JSON value holds that the new one lacks: dicts by key, lists as multisets, a replaced scalar's old value) and `keep_before_rewrite` (append that to `data/archive/<same path>/<name>.dropped.jsonl` before a record file is rewritten, or move an unreadable file there; raises, and the caller does not rewrite, when it cannot). Used by the dossier, ledger and weight-observation saves, the value-history, IPO and sent-alerts trims, the shareholding cache and the monthly search counters. **Step C2:** `keep_previous` (`keep_before_rewrite` with the archive at `archive_file_for(path)`: the same path under `data/archive/`, `<name>.dropped.jsonl`), `keyed` (a list of records as a dict by a key, so a changed record keeps only its changed fields) and `copy_rows` (copy the rows a caller is about to replace into `<table>_archive`, in its transaction). Used before a save writes over a record: `portfolio.json` and an account's digests, briefs and reviews (in its own `archive/`), envelopes, feedback, control and weight files, whole ledgers, the cold store, prompt enhancements, the regime, seasonal validation, scorecards, learning evidence, the day's screen, the shelf, the watch report, the owner's settings, the news day file, the IPO history and a day's verdict row |
| `services/data/stores/data_health.py` | B2 — one row per unified run: section outcomes, dimensions scored vs expected, derived `ok`/`degraded`/`hollow`. Contract v2: `health_reasons`, `essential_unusable`, `section_provenance`, stale/fallback/unverified counts; `normalize_health_row` / `recent_health_rows` read v1 rows with unknown provenance. Writes `data/logs/data_health.jsonl` + `telemetry.db.data_health`, attaches to `FinalReport.data_health`. Never raises. Flag `observability.data_health_enabled` (the row only: the decision gate reads the same inputs and does not depend on it); `build_record` is also the gate's source |
| `services/data/fetchers/search_shadow.py` | The search shadow, recorded and never read: `submit_shadow()` (called by the orchestrator after the unified analyst returns with outputs; returns at once, one daemon thread, bounded queue) sends the bundle's company search to each engine in `search_shadow.engines`, through OpenRouter's `openrouter:web_search` (`search_web`) or, for Ateve, its own API (`search_ateve`, PR-049), dates each result from its page (`read_page_date`: page metadata, a date in the URL, an NSE filing name strong; a month in the path, `Last-Modified` weak; public http(s) addresses only), and appends one row per analysis to `data/logs/search_shadow.jsonl`. Per-engine weekly budget in `data/logs/search_shadow_budget.json` (Saturday 00:00 IST to Friday). An engine whose answer came with the company search (`engines`: a deep dive read it) is not called again. Never raises; no key or page text written. Flag `search_shadow.enabled` |
| `services/data/financials/filings.py` | NSE's results filings as dated rows, pure: `listings()` (NSE's two lists ─► documents with their publication time and periods), `parse_filing()` (one XBRL document ─► a row per quarter or year, with the figures the filing gives and the reason for each it does not) |
| `services/data/financials/store.py` | `FinancialStore` (one file a company, rows only added), `as_known_on(rows, moment)` (the only reader: rows published at or before the moment, one basis, field by field from the newest), `coverage()` (companies with 12 or more quarters, 5 or more years, fields never given) |
| `services/data/financials/yahoo.py` | Yahoo's statements as rows for periods NSE does not give; only the lines that agreed with the companies' own filings |
| `services/data/financials/block.py` | `render()`: what was known as text, up to 8 years and 8 quarters in ₹ crore with each filing day, cash from operations over net profit, what is missing and what was restated |
| `services/data/financials/shadow.py` | Recorded and never read: `submit_shadow()` (called by the orchestrator after the unified analyst returns with outputs, not in the guest lane; returns at once, one daemon thread, bounded queue) reads the filings the store lacks (`fill`), then appends the block as known at the analysis's moment beside the fundamentals text it read to `data/logs/reported_financials.jsonl` (`record`). Never raises. Flag `reported_financials.enabled` |
| `services/data/fetchers/second_search.py` | The deep dive's second search (PR-044), built on the shadow's `search_web`, `read_page_date` and `reserve_call`: `arm_for(symbol, on)` puts a dive in the `read` or `control` half by a hash of its reference (`""` when off or without a key); `read(query, company=, ticker=, on=)` searches once, dates the pages within one deadline on daemon threads, and returns the block the analyst reads (strong dates of the last 30 days only, capped), its items, what was left out and why, and the engine's full entry for the shadow. Logs the call as `second_search`. Never raises: a failure leaves the prompt as it was. Flags `discovery.second_search.*` |
| `src/backend/shared/pipeline/unified_analyst.py` | `UnifiedAnalyst` — one reasoning-model call → all dimension `AgentOutput`s for a sector (9/6/8/6 per `SECTOR_SPECS`); an optional sector question is appended to the user prompt and its `SECTOR_ANSWER_KEY` block kept unvalidated (without it the prompt is unchanged); never raises, falls back to legacy on total failure |
| `src/backend/sectors/automobile/prompts/unified.py` | Unified Sector Analyst prompt for automobile (9 dimensions in one prompt) |
| `src/backend/sectors/banking_bfsi/prompts/unified.py` | Unified Sector Analyst prompt for BFSI (6 dimensions) |
| `src/backend/sectors/it_sector/prompts/unified.py` | Unified Sector Analyst prompt for IT (8 dimensions) |
| `src/backend/sectors/renewable_energy/prompts/unified.py` | Unified Sector Analyst prompt for renewable energy (6 dimensions) |
| `src/backend/sectors/automobile/pipeline/orchestrator.py` | AutomobileAgentOrchestrator — defines the 9 legacy per-dimension agents, used as the multi-agent fallback path when the unified analyst is off or fails |
| `src/backend/sectors/banking_bfsi/pipeline/orchestrator.py` | BankingAgentOrchestrator |
| `src/backend/sectors/it_sector/pipeline/orchestrator.py` | ITAgentOrchestrator |
| `src/backend/sectors/renewable_energy/pipeline/orchestrator.py` | RenewableAgentOrchestrator |
| `core/intelligence/rl/workflows/generate_forecast.py` | Generate 30-day PredictionEnvelope (runs full pipeline); `regenerate_envelope()` re-runs the pipeline mid-cycle for the remaining days only, anchored on the review session's own close, keeps the row of every session already closed when it runs, and stamps the event's `at` (Living Envelope, RL_DESIGN §27.2) |
| `core/intelligence/rl/workflows/daily_review.py` | Daily RL feedback: compare actual vs predicted, both in the session's shares (FIX-078; gate stage `price_basis` when that cannot be done), update weights; Step 7b records each row's confidence change (`confidence_revisions`) and Step 8 when the entry was written (`written_at`); Step 8.5 dossier curator; post-Step-6 trigger block (external_shock/thesis_break/regime_flip) calls `regenerate_envelope()` and skips Step 7 on success (§27.2) |
| `core/intelligence/rl/workflows/review_outcomes.py` | One outcome per required ticker for the scheduled daily review: `classify` (completed / degraded / data_gated / skipped / failed; unknown or malformed results fail closed; `timeout` vs `not started` at the harvest budget), `summarize` (required vs attempted, `by_ticker`, merge with an earlier run of the same session; `carry_unattempted` for a manual rerun of some tickers), `with_pipeline` (job `status`, `pipeline_ok`), `pipeline_shortfall` (holdings the pipeline did not advise, users whose autopilot or value point failed: `partial`), `missing_detail` for the alert text. Pure, no I/O |
| `core/intelligence/rl/workflows/preopen_check.py` | Pre-open overnight shock check (1 Serper + 1 fast LLM, market-wide); contradicted tickers trigger `regenerate_envelope(trigger="preopen_shock")` (§27.3) |
| `core/intelligence/regime/state.py` | Sticky market-wide regime hysteresis (`update_sticky_regime`, `data/predictions/_regime_state.json`) (§27.1); `record_unavailable_day` (a day whose label the live inputs do not establish: no move but a severer established label, marked unavailable), `label_recorded_for` (the day's label for idle-cash deployment, none for an unavailable day) and `unrecorded_reason`; `why_not_moved` (a day older than the stored last update, or after today in IST, moves nothing: both writers return the stored state; `_today_ist` is the clock); `_established_for`, the one "established for this day" test all three share (a fresh state counts for the day it was entered) |
| `core/intelligence/rl/stores/prediction_store.py` | JSON R/W for envelopes, feedback logs, weight memory, ledgers, ticker dossier; `archive_envelope()` copies the superseded envelope to `{ticker_dir}/archived_envelopes/{YYYY-MM}_v{n}.json` before a re-forecast overwrite (§27.2). The feedback logs, weight memory and ledgers it creates carry its own sector; files already on disk keep what they say |
| `core/intelligence/rl/stores/store_inventory.py` | Read-only manifest of the predictions tree: per store its identity, sector evidence (a recognised dimension roster must agree with the directory's graph), owner (`<managed sector>/<TICKER>`), schema markers and consumer classes; duplicate tickers, envelope cycle ids and graded days, identical or conflicting. CLI `python -m core.intelligence.rl.stores.store_inventory` |
| `core/intelligence/rl/stores/store_migration.py` | Quarantine of stores no live writer owns: `plan` (read-only, digest), `apply --approve <digest>` (recomputes the plan, re-hashes each store before one directory rename into `prediction_quarantine/<id>/stores/`, lineage record), `rollback` (never merges into a live store that reappeared) |
| `core/intelligence/rl/stores/ledger_propagator.py` | Propagate lessons to sector/market ledgers; stale-lesson archival + resurrection |
| `core/intelligence/rl/agents/feedback_agent.py` | LLM-based miss classification and lesson generation (lessons carry trigger_tags) |
| `core/intelligence/rl/agents/weight_adapter.py` | Agent weight adjustment with per-agent calibration reward (RL_CALIBRATION_REWARD_ENABLED) |
| `core/intelligence/rl/agents/thesis_reviewer.py` | Conditional thesis review on significant miss (Section 21) |
| `core/intelligence/rl/agents/dossier_curator.py` | Daily dossier curator (Step 8.5, runs hits AND misses) + weekly distillation |
| `core/intelligence/rl/algorithms/price_interpolator.py` | Price interpolation for RL feedback (recency-weighted median when RL_FORGETTING_ENABLED) |
| `core/intelligence/rl/algorithms/forecast_basis.py` | FIX-078: a stored forecast read in the share basis of a given session. `rows_on(env, on, record, applied)` divides each row by the bonuses and splits that went ex since the close its run was drawn from (a copy; nothing stored changes) and names the rows no ratio converts; `listed_actions(ticker, on)` is NSE's list for the daily review: the stored whole-market one for a stock it names or a main-board company (`price_basis._always_listed`), else NSE asked for the stock (a fund, an SME stock, a list that does not reach the session), else None. Used by `advisor.build_signals` and `run_daily_review` |
| `core/intelligence/rl/algorithms/lesson_emphasis.py` | Executable claims: tagged lessons nudge agent scores on matching event days |
| `core/intelligence/rl/eval/` | Read-only eval harness: `python -m core.intelligence.rl.eval.run_eval [--synthetic] [--ablate ...]` |
| `core/intelligence/rl/eval/baselines.py` | Naive baselines (persistence, always-up/down) for the monthly duel |
| `core/intelligence/rl/eval/scorecard.py` | Monthly scorecard builder: agent vs control vs baselines + MoM deltas; CLI `run_schedule scorecard` |
| `core/intelligence/rl/eval/learning_evidence.py` | Learning Evidence Report (AUD-116): counterfactual weight replay + sign test, credit-degeneracy, entropy/poverty-trap, per-lesson lift, Brier decomposition; CLI `python -m core.intelligence.rl.eval.learning_evidence` |
| `core/intelligence/rl/agents/event_ingestor.py` | Event ingestion: NSE filings → dossier guidance/business (weekly + CLI `ingest-events`) |
| `src/backend/shared/schemas/dossier.py` | TickerDossier schema + budgeted markdown digest (`to_digest`) |
| `src/backend/shared/schemas/scorecard.py` | ControlPrediction/ControlLog + MonthlyScorecard schemas |
| `core/intelligence/rl/conviction/tracker.py` | Conviction streak tracking |
| `core/intelligence/rl/nse_calendar.py` | NSE trading day calendar (holiday-aware); `session_close_at` (15:30 IST of a session) |
| `core/intelligence/rl/learning_mode.py` | Learning switch `rl.learning_mode` (adapt/observe; unknown → observe): `decision_weights()` returns sector defaults in observe; `weight_observation()` builds the would-be-weights diagnostic |
| `core/intelligence/regime/detector.py` | Market regime detection (VIX/FII/RSI-based, plus Brent, USD/INR and S&P 500 stress), read as of the classified session; a signal that does not answer has no value (`dark_inputs`), and `unavailable` says when the signals that answered do not establish the label's severity |
| `core/intelligence/prompt_enhancer/enhancer.py` | Injects RL lessons and regime context into agent prompts |
| `core/intelligence/seasonal/calendar.py` | Seasonal pattern calendar |
| `core/schemas/feedback.py` | Canonical RL schemas: FeedbackEntry, WeightMemory, PredictionEnvelope, LearningLedger |
| `config/sector_toggles.json` | Runtime sector enable/disable toggles |
| `config/lenses/*.yaml` | Industry lenses (one per industry group: Yahoo labels, KPIs, news terms, sector and page queries, macro drivers), read by `services/data/context/lenses.py` when `lenses.enabled` is on; format in its README |
| `data/scores.db` | SQLite: score history per ticker (created at runtime); `scripts/backfill_score_history.py` copies past `run_summaries` runs into it at the owner's word (dry run by default; marked rows, removable) |
| `data/predictions/` | RL prediction JSON files: `{sector}/{ticker}/{cycle_id}/` |
| `data/macro_news/` | Daily macro news feed JSON files: `{YYYY-MM-DD}_macro_feed.json` |
| `data/agent_weights.json` | Persisted user weight overrides (created at runtime) |
| `data/watchlist.json` | User watchlist (created at runtime) |
| `data/nse_holidays.json` | NSE holiday calendar (fetched on first deploy) |
| `src/frontend/web/` | TypeScript/React dashboard (Vite; `npm run dev` for local) |
