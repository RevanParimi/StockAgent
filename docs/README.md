# docs/ — Documentation Index

**Current KT (2026-10-10):** [Technical Design](TECHNICAL_DESIGN.md) and its [PDF](StockAgent-Three-Loops.pdf) describe the current design, the dated production state and every planned PI change. **Separate deliverable:** [Team Human Testing Guide](TEAM_TESTING_GUIDE.md), with 12 assignable functional duties; all cases start NOT RUN.

**Detailed production evidence (2026-09-10):** [repository and production audit](audit/2026-09-10-repository-production-review.md). For implementation work, use the [current PI and sprint stories](planning/PI-2026-09/README.md) and [next-task handoff](planning/PI-2026-09/HANDOFF.md). The audit distinguishes deployed behavior from older design claims; the PI state records what remains unimplemented.

Two kinds of documents live here. Know which kind you're reading.

## Living documents (kept current — update these when the system changes)

| Document | What it covers | Audience |
|---|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | **Start here.** Current-state system map: the three loops, runtime topology, the scheduled jobs, data volume layout, LLM tiers, security posture | Everyone |
| [PRODUCT_MAP.md](PRODUCT_MAP.md) | Every module and its parts, counted from the tree, with a four-week study order | Developers learning the codebase |
| [architecture-map/atlas.html](architecture-map/README.md#the-atlas) | The Atlas (opens offline by double click): the product as one tree, and a book with a chapter for each module and part: when it runs, its stores, settings and code, with search. Replaces the map as ATLAS-3 to ATLAS-9 land | Developers and technology managers |
| [architecture-map/README.md](architecture-map/README.md) | The architecture map (`architecture-map/index.html`, opens offline by double click): in 3D, flat on a phone or without WebGL, with flowcharts of each part's logic and a galaxy of the Python files and their imports: how to open it, its keys, how to rebuild it | Developers and technology managers |
| [architecture-map/TREES.md](architecture-map/TREES.md) | The architecture as trees: modules, logic, flows, stores, the daily clock and one stock's life. Generated from the code and the curated model in `tools/architecture_map/model/` (`model.json` beside it); the CI guard fails when they disagree. [The dated reading copy of 26 Nov](architecture-map/walkthrough-2026-11-26.md) is the owner's | Developers and technology managers |
| [../README.md](../README.md) | Product-level tour: what it does, sectors, verdicts, portfolio features, FAQ | Users / evaluators |
| [../CODEBASE.md](../CODEBASE.md) | Module map, API endpoint census, sector registry, configuration reference | Developers |
| [RL_DESIGN.md](RL_DESIGN.md) | The learning loop in full: envelopes, the daily review's steps and input checks, the learning mode, weight formulas, lessons, the Knowledge Layer, the Living Envelope | RL developers |
| [AUTOPILOT_GUIDE.md](AUTOPILOT_GUIDE.md) | Compass money path: advisor cascade, data and identity holds, execution rules, cash deployment, ledgers | Portfolio developers |
| [CHAT_ARCHITECTURE.md](CHAT_ARCHITECTURE.md) | The streaming tool loop behind `/ui/chat/stream`: runtime contract, tools, the sanitizing boundary | Chat developers |
| [AGENTIC_DESIGN.md](AGENTIC_DESIGN.md) | Every LLM component and model tier, the research pipeline and data bundle, static-vs-LLM boundaries | Prompt/agent developers |
| [TECHNICAL_DESIGN.md](TECHNICAL_DESIGN.md) | **Start here for KT.** Current workflows, examples, storage, jobs, IPO, P/L, report contracts and all PI targets | Everyone learning the system |
| [StockAgent-Three-Loops.pdf](StockAgent-Three-Loops.pdf) | Generated PDF edition of the technical KT, built on request or at the PI's end; [original PDF archive](archive/README.md) retained | KT sessions and sharing |
| [TEAM_TESTING_GUIDE.md](TEAM_TESTING_GUIDE.md) | Separate non-code-intensive duties, scenarios, expected results and evidence template | Human functional testers |

Update affected living documentation with every implementation story, describing the new behaviour as current design rather than adding change notes (commits, reviews and deploys belong in the PI state and evidence receipts). The PDF is built only when the owner asks for it or at the PI's end, so it can be older than its Markdown source. SA-031 is a final consistency check, not deferred documentation work. Each living deep-dive opens with its edition and the code revision it was checked against; measured production state lives only in KT section 1.

## StockAgent — Complete Module Map (at a glance)

The 19 major modules of the product. **Minor modules, file paths, the 4-week
study order and the cross-cutting laws live in
[PRODUCT_MAP.md](PRODUCT_MAP.md)** — each row below links straight to its
section there. Its counts come from the tracked tree at the KT's code
revision.

| # | Major module | What it owns |
|---|---|---|
| 1 | [Platform & Configuration Substrate](PRODUCT_MAP.md#1-platform--configuration-substrate) | `cfg()`, `config.yaml` (28 sections), settings precedence, the instrument registry, atomic writes |
| 2 | [LLM & External Service Clients](PRODUCT_MAP.md#2-llm--external-service-clients) | 3 model tiers, OpenRouter wrapper, Tavily, API quota counter |
| 3 | [Data Acquisition Layer](PRODUCT_MAP.md#3-data-acquisition-layer) | 17 fetchers (NSE, bhavcopy, news, macro, IPO…), typed section statuses, the bundle builder |
| 4 | [Persistence Layer](PRODUCT_MAP.md#4-persistence-layer) | SQLite / JSON / append-only JSONL / parquet; the RL file tree |
| 5 | [Analysis Engine](PRODUCT_MAP.md#5-analysis-engine--the-verdict-producer) | Sector routing, the one analysis call and "no analysis", aggregator, decision gate, chart indicators |
| 6 | [Regime & Market-State Intelligence](PRODUCT_MAP.md#6-regime--market-state-intelligence) | 6 regime labels, hysteresis, seasonal calendar, conviction streaks |
| 7 | [Adaptive Learning Loop (RL)](PRODUCT_MAP.md#7-the-adaptive-learning-loop-rl--the-heart) | **The heart.** Forecast envelope, the daily review (steps 0–9), the learning mode, lesson machinery |
| 8 | [Knowledge Layer (Ticker Dossier)](PRODUCT_MAP.md#8-knowledge-layer-ticker-dossier) | Permanent per-ticker knowledge: curator, event ingestor, research loop |
| 9 | [Portfolio & Advisory](PRODUCT_MAP.md#9-portfolio--advisory-compass) | Virtual book, advisor cascade, autopilot, narrator, corp actions |
| 10 | [Discovery Engine](PRODUCT_MAP.md#10-discovery-engine-compass-phase-b) | Weekly funnel: universe → signals → screen → guards → deep dive → shelf; IPO intelligence |
| 11 | [Delivery Layer](PRODUCT_MAP.md#11-delivery-layer-compass-phase-c) | Morning brief, weekly review, alerts, web-push/email, durable outbox |
| 12 | [Verification Layer ("the auditor")](PRODUCT_MAP.md#12-verification-layer-the-auditor) | Deterministic grading of issued advice vs `^NSEI`; breach thresholds |
| 13 | [Measurement & Scientific Evidence](PRODUCT_MAP.md#13-measurement--scientific-evidence) | Eval harness, baseline duel, monthly scorecard, self-ablation report |
| 14 | [Service & Interface Layer](PRODUCT_MAP.md#14-service--interface-layer) | 13 routers, 86 endpoints + 1 WebSocket, the chat tool loop, the PWA |
| 15 | [Time Orchestration](PRODUCT_MAP.md#15-time-orchestration) | APScheduler: 27 possible job IDs, registration controlled by gates (KT section 9) |
| 16 | [Identity, Multi-Tenancy & Data Governance](PRODUCT_MAP.md#16-identity-multi-tenancy--data-governance) | Auth/sessions/invites, Atlas `atlas.db`, the two-plane boundary, DPDP delete |
| 17 | [Ops, Cost & Reliability](PRODUCT_MAP.md#17-ops-cost--reliability) | Watchdog, backup and restore drill, cost telemetry, two-tier self-monitoring |
| 18 | [Quality](PRODUCT_MAP.md#18-quality) | 333 test files behind a hermetic boundary, CI, the audit records |
| 19 | [Legacy & dead](PRODUCT_MAP.md#19-legacy--dead--know-it-so-you-skip-it) | Migration shims, the legacy agent pool — what to skip |

Also in PRODUCT_MAP.md: [§0 Orientation](PRODUCT_MAP.md#0-orientation) (scale,
and the migration-shim trap), [§20 Suggested study
order](PRODUCT_MAP.md#20-suggested-study-order) (4 weeks), and [§21
Cross-cutting laws](PRODUCT_MAP.md#21-cross-cutting-laws) — the 11 invariants
that repeat in every module.

## Audit program (append-only working artifacts)

| Document | What it is |
|---|---|
| [audit/CHARTER.md](audit/CHARTER.md) | The audit program's scope, protocol, and hotspot ranking |
| [audit/LEDGER.md](audit/LEDGER.md) | Every finding (`AUD-###`) with evidence, severity, and fix status — the "why is the code like this" record |
| [audit/MAP.md](audit/MAP.md) | System reality map: LIVE / DARK / DEAD census of every module at audit time |
| [audit/ADAPTIVE_LEARNING_REVIEW.md](audit/ADAPTIVE_LEARNING_REVIEW.md) | Scientific review of the adaptive layer (gaps G1–G10) + how to read the monthly Learning Evidence Report (AUD-116) |

## Frozen history (do **not** update)

- `superpowers/plans/` — implementation plans as approved, one per feature/wave. 19 finished ones (May to
  August 2026) were removed on 25 Dec 2026 (CLEAN-008); git history keeps them.
- `superpowers/specs/` — design specs as approved.

These are provenance: they record what was *intended* at the time, and the
audit ledger records what was later found and changed. Editing them
retroactively would destroy that trail. When a plan and reality disagree, the
plan is the historical artifact — [ARCHITECTURE.md](ARCHITECTURE.md) and the
code are the truth.
