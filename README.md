<p align="center"><img src="docs/images/icon.png" width="76" alt=""></p>
<h1 align="center">StockAgent</h1>
<p align="center"><b>AI reads the evidence. Code makes the trade. The market grades both.</b><br>
Research and a paper portfolio for Indian listed stocks (NSE), on real prices with virtual money.</p>

<p align="center">
<a href="https://github.com/RevanParimi/StockAgent/actions/workflows/ci.yml"><img src="https://github.com/RevanParimi/StockAgent/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
<img src="https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11">
<img src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/money-virtual_only-f59e0b" alt="Virtual money only">
</p>

<p align="center">
<a href="https://stockagent-ai.up.railway.app/app/index.html"><b>Live app</b></a> (by invitation) ·
<a href="#quick-start">Quick start</a> ·
<a href="docs/USER_GUIDE.md">User guide</a> ·
<a href="docs/ARCHITECTURE.md">Architecture</a>
</p>

<p align="center"><img src="docs/images/portfolio-sample.png" width="88%" alt="The portfolio screen, filled with sample data"></p>
<p align="center"><sub>The portfolio screen with the app's sample data. These are not results.</sub></p>

## How it works

<img src="docs/images/architecture.svg" width="100%" alt="Sources feed three loops: research, daily review and the paper portfolio. AI reads and explains, code scores, gates, trades and grades.">

## One analysis, step by step

<img src="docs/images/one-analysis.svg" width="100%" alt="Evidence arrives with a status, AI scores each dimension, code computes the weighted score and verdict, and the decision gate lets it stand or stops it.">

After step 3, a second AI call explains the conflicts and writes the reasons. It cannot change the verdict.

<details>
<summary><b>What is scored in each sector</b></summary>

| Sector | Dimensions |
|---|---|
| Automobile (9) | fundamentals, sales and demand, risk and macro, valuation and catalyst, price patterns, raw materials, policy, competition, sentiment |
| Banking (6) | fundamentals, risk, macro and policy, institutional flows, price patterns, universe setup |
| IT (8) | fundamentals, global macro, risk and macro, peers, price patterns, sentiment, call transcripts, insider and smart money |
| Renewable energy (6) | fundamentals, business, valuation, sentiment and policy, technicals, risk |
| Any other (8) | business, fundamentals, valuation, technicals, macro, risk, management, earnings |

One model call scores them all from the same evidence. The project began with one agent per
dimension; that design was retired and the name stayed.

</details>

<details>
<summary><b>The same request, call by call</b></summary>

```mermaid
sequenceDiagram
    actor U as User or timed job
    participant API as FastAPI
    participant O as Sector orchestrator
    participant D as Evidence bundle
    participant M as AI models
    participant G as Decision gate
    U->>API: POST /analyse
    API->>API: session and daily quota
    API->>O: route by sector
    O->>D: gather once
    D-->>O: sections, each with a status
    O->>M: score every dimension
    M-->>O: scores and reasons
    Note over O: code: weighted score, conflicts
    O->>M: explain conflicts, write thesis
    M-->>O: thesis, risks, its own verdict
    Note over O: code: verdict from the score
    O->>G: is the evidence enough?
    G-->>O: actionable, degraded or abstain
    O-->>U: report as JSON
```

The steps run in order. Blocking work is moved to threads, so other requests are still answered. If
the scoring call fails, there is no analysis that day; nothing is guessed.

</details>

## How it trades

| Action | When | Limits |
|---|---|---|
| **EXIT** | The loss passes a stop scaled to the stock's volatility, or evidence shows the case has broken | Always checked first |
| **TRIM** | Well in profit, but confidence has fallen | Once per reason |
| **ADD** | Forecast, market regime, recent accuracy and latest analysis all agree | Under 10% of the portfolio |
| **SWITCH** | An exit, when a clearly better idea is waiting | Needs a researched idea |
| **HOLD** | None of the above | |

A buy also needs the AI's own verdict and the code's verdict to agree. Missing evidence can block a buy,
but does not block a sale. Rules and worked examples: [user guide](docs/USER_GUIDE.md#the-verdicts).

## What works today

| | State on 31 December 2026 |
|---|---|
| ✅ **Live** | Analysis · decision gate · paper portfolio · weekly discovery of ideas · IPO facts · chat · morning brief, weekly review and alerts · nightly grading |
| 🟡 **Recorded, not used** | Learned weights · IPO buy-or-skip verdicts |
| ⬜ **Planned** | One analysis engine for all sectors |
| ❌ **Not built** | Real-money trading: there is no broker connection |

## What we have measured

| Question | Answer so far |
|---|---|
| Does it beat the Nifty 50? | **Not shown yet.** Too few graded calls |
| Does the daily forecast call the direction? | **No.** Right 25–32% of the time; a bare AI model 38–44%; "same as yesterday" 65–77% (Aug–Oct 2026, [source](docs/planning/PI-2026-09/EDGE-ROADMAP.md)) |
| Does learning from mistakes help? | **Not shown**, so learned weights are switched off |

Every call is graded 10, 30 and 60 sessions later against the Nifty 50, rejected ideas included. Any
figure resting on fewer than 30 cases reads "too few to judge".

## Quick start

You need Git, Python 3.11 or newer, and an [OpenRouter](https://openrouter.ai) key.

```bash
git clone https://github.com/RevanParimi/StockAgent.git && cd StockAgent
bash scripts/setup_dev.sh        # .venv with pinned packages
cp .env.example .env             # add OPENROUTER_API_KEY, and SERPER_API_KEY for news
.venv/bin/python -m uvicorn services.api.server:app --port 8000
```

Open <http://localhost:8000/app/index.html>, or the API reference at <http://localhost:8000/docs>.

> [!WARNING]
> Sign-in is off by default, so anyone who can reach the port acts as the owner. Set
> `AUTH_REQUIRED=true` on any shared machine.

<details>
<summary><b>Try the API</b></summary>

```bash
curl -s http://localhost:8000/health
curl -s -X POST http://localhost:8000/analyse \
     -H "Content-Type: application/json" -d '{"ticker": "MARUTI"}'   # makes paid model calls
```

The answer, shortened and with **invented values**:

```json
{
  "ticker": "MARUTI",
  "final_score": 0.61,
  "verdict": "BUY",
  "model_verdict": "BUY",
  "conviction_drivers": ["..."],
  "top_risks": ["..."],
  "investment_thesis": "...",
  "decision_gate": {"...": "..."}
}
```

If the analysis cannot be completed, the API answers 503 with a reason and no score.

</details>

<details>
<summary><b>Settings</b></summary>

Behaviour lives in [`config.yaml`](config.yaml). Keys and per-machine values live in the environment.

| Variable | Needed? | For |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes | All model calls |
| `SERPER_API_KEY` | Strongly advised | News and search |
| `TAVILY_API_KEY` | Optional | Second search source |
| `AUTH_REQUIRED` | `true` on a shared machine | Sign-in |
| `SCHEDULER_ENABLED` | Off by default | Timed jobs, which make paid model calls |
| `SCHEDULER_KEY` | With the scheduler, on a shared machine | Protects the endpoints that start jobs |

Email, web push, backup and monitoring are optional: see [`.env.example`](.env.example).

</details>

<details>
<summary><b>Tests</b></summary>

```bash
.venv/bin/python -m pytest -q          # no keys, no network needed
npm ci && npm run test:frontend        # screens in a real browser
```

The Python suite blocks outside connections, `.env` and the checkout's own `data/`
([tests/hermetic.py](tests/hermetic.py)). CI runs both, and also checks the documents, the architecture
map, the dependency lock and silent error handling. Coverage is not measured.

</details>

## When something goes wrong

| If | Then |
|---|---|
| A source fails or is stale | Its section is marked, and the gate stops the verdict if it was essential |
| The AI call fails or returns nonsense | "No analysis" that day |
| A split or bonus looks like a crash | Corporate actions are applied before profit, loss and stops |
| Two companies could be confused | Buying is blocked until the identity is clear |
| The app restarts mid-day | A missed critical job runs once, or the owner is told |
| An email fails | Temporary failures are retried; an unclear one is never sent twice |
| Data is lost | Nightly backup, with a restore drill |

## Under the hood

| Layer | Used |
|---|---|
| AI | OpenRouter in three tiers: `mimo-v2.6-pro` for judgement, `deepseek-v4-flash` for bulk work, `deepseek-v4.1-flash-1214` for speed. No agent framework |
| Backend | Python, FastAPI, Pydantic, APScheduler |
| Data | yfinance, NSE, Serper, Tavily |
| Storage | SQLite, append-only JSONL, Parquet |
| Frontend | React, installable as a phone app |
| Hosting | Docker on Railway, GitHub Actions |

<details>
<summary><b>Deployment</b></summary>

```mermaid
flowchart LR
    M[Push to main] --> CI[GitHub Actions<br/>tests and guards]
    M --> R[Railway<br/>Docker build]
    subgraph C[One container]
        W1[Worker 1<br/>requests]
        W2[Worker 2<br/>requests and timed jobs]
    end
    R --> C
    C --> V[(Data volume)]
    C -.->|encrypted, if configured| B[(Off-site copy)]
```

If the worker that runs the jobs stops, the other takes over. CI and the deploy start together, so CI
reports a fault but does not hold the release; the full suite runs before each push for that reason.
[`docker-compose.yml`](docker-compose.yml) is for self-hosting and is not tested by CI.

</details>

<details>
<summary><b>Folders</b></summary>

```text
core/        product logic: forecasts, portfolio, discovery, IPO, grading, delivery
services/    API, data fetchers and stores, model clients, timed jobs
src/         sector paths, analyst, decision gate, settings, and the web app
config/      instrument registry and sector lenses (settings are in config.yaml)
tests/       unit, integration, contract and browser tests
scripts/     setup, CI guards, operator tools
docs/        design, guides, audits and plans
```

Some files in `core/` only forward to `src/backend/`, left from an unfinished move.

</details>

<details>
<summary><b>Known weak points</b></summary>

- One container with file storage: simple, but it does not scale out.
- JSX is compiled in the browser, so the first open on a phone is slow.
- Some inputs, such as vehicle registrations, come from web search and not from a structured feed.
- There is no staging environment, and test coverage is not measured.

</details>

## Learn more

| To understand | Read |
|---|---|
| Every screen, rule and term | [User guide](docs/USER_GUIDE.md) |
| The system on a few pages | [Architecture](docs/ARCHITECTURE.md) |
| Every job, record and contract | [Technical design](docs/TECHNICAL_DESIGN.md) |
| Where AI is used, and where not | [Agentic design](docs/AGENTIC_DESIGN.md) |
| The trading rules | [Autopilot guide](docs/AUTOPILOT_GUIDE.md) |
| What audits found | [Audit ledger](docs/audit/LEDGER.md) |
| What comes next | [Edge roadmap](docs/planning/PI-2026-09/EDGE-ROADMAP.md) |

AI agents write, review and release this code for a human owner. The tool that runs them is
[agent-harness](https://github.com/RevanParimi/agent-harness).

## Limits, security and licence

> [!IMPORTANT]
> StockAgent is a research tool, not investment advice, and its owner is not a registered adviser. Its
> output can be wrong. Paper results are not real results, and past results do not predict future ones.

- **Keys** stay in `.env`, which Git ignores. If one is ever committed, revoke it.
- **Problems and ideas** are welcome as [issues](https://github.com/RevanParimi/StockAgent/issues). Never
  post a key or the details of a security hole there; ask for a private contact.
- **Licence:** all rights reserved. The source is published to be read, so code contributions are not
  accepted for now. Third-party parts keep their own licences, such as the
  [web design guidelines](scripts/ui/web-design-guidelines/LICENSE) (MIT).
- **Market data** belongs to its sources. Check their terms before you reuse it.
