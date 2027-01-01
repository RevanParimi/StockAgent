"""
services/data/stores/store_classes.py
=====================================
What every store under data/ is, and how long it is kept (DATA-3). One line a
store: where it is, its class, and what holds it there. A store in no class
fails tests/unit/ops/test_history_data3.py, and the nightly job names one it
finds on the real volume (`unclassed`).

Class | Examples                            | Kept
------|-------------------------------------|------------------------------------
A     | decisions: advice, reasons, trades, | at least 5 years. SEBI (Research
      | forecasts' results, verdicts        | Analysts) Regulations 2014, reg.
      |                                     | 25(2): "a minimum period of five
      |                                     | years"; longer while a dispute is open
B     | learning inputs: analyses, searches | 3 years
C     | operations: calls, jobs, warnings   | 1 year, daily figures for good
D     | grouped errors                      | 1 year after last seen
E     | console text                        | 90 days
F     | personal: accounts, chat            | the account's life; erased with it
copy  | can be fetched or built again       | its own limit
state | one small file, written over        | as long as it is used

These are the least a store is kept, not a date it is deleted on: nothing in
the product deletes a record by class (the owner, 29 Nov 2026: "lets make sure
we are not deleting any logs or data"). What a class allows is for a store to
leave the volume, and only the stores in `history.MOVED` do that, into the
verified archive. Everything else stays where it is, and its line says why.
"""
from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

CLASSES = ("A", "B", "C", "D", "E", "F", "copy", "state")


@dataclass(frozen=True)
class Store:
    where: str          # a path under data/; `*` matches anything, folders too
    cls: str
    why: str            # what reads it on the volume, or why it stays


# The first line that matches a file is its class: the narrow ones come first.
STORES: tuple[Store, ...] = (
    # -- files that are no record ------------------------------------------
    Store("*.lock", "state", "a lock"),
    Store("*.tmp", "state", "a file half written"),
    Store("*.part", "state", "a file half written"),
    Store("backups/*", "copy", "the nightly copies, by their own rota (DATA-1)"),
    Store("market_cache/size_yard/*", "B", "the size yardstick's members and closes"),
    Store("market_cache/*", "copy", "exchange files; fetched again"),
    Store("tavily_cache/*", "copy", "search answers kept for a day"),
    Store("nse/*", "copy", "the exchange's lists"),
    Store("market/*", "copy", "the last market snapshot"),
    Store("nse_holidays.json", "copy", "the exchange's calendar"),
    Store("peer_profiles.json", "copy", "company profiles; fetched again"),
    Store("yf_symbol_cache.json", "copy", "symbol names; fetched again"),
    Store("company_names.json", "copy", "company names; fetched again"),
    Store("category_tickers.json", "copy", "the sectors' lists"),
    Store("narrative_cache.json", "copy", "narration kept for 2 days"),
    Store("oem_profiles/*", "copy", "company profiles; fetched again"),
    Store("self_heal_checkpoint_*", "state", "where a repair stopped"),
    # -- run logs ----------------------------------------------------------
    Store("logs/search_shadow*.jsonl", "B", "moved by month"),
    Store("logs/analysis_rich*.jsonl", "B", "moved by month: the full record of an analysis"),
    Store("logs/analysis_readable*.log", "B", "moved; written no more, made on request from analysis_rich"),
    Store("logs/reported_financials*.jsonl", "B", "moved by month"),
    Store("logs/decision_gate*.jsonl", "B", "moved by month"),
    Store("logs/agent_calls*.jsonl", "C", "moved by month"),
    Store("logs/api_usage_events*.jsonl", "C", "moved by month"),
    Store("logs/data_health*.jsonl", "C", "moved by month; telemetry.db has the same rows"),
    Store("logs/run_summaries.jsonl", "C", "every start counts all its rows against telemetry.db; 0.5 MB a month"),
    Store("logs/llm_log/*", "C", "one small file a day; 1.3 MB a month"),
    Store("logs/console/*", "E", "gzipped, 6 MB in all; the errors' daily read opens it"),
    Store("logs/*", "C", "small state of the run logs"),
    # -- databases ---------------------------------------------------------
    Store("telemetry.db*", "C", "its tables: TABLES below"),
    Store("metrics.db*", "C", "the daily figures, for good"),
    Store("scores.db*", "A", "candidate picking and the daily review read each stock's history"),
    Store("users.db*", "F", "accounts"),
    Store("atlas.db*", "F", "each account's holdings and messages"),
    Store("chat_sessions.db*", "F", "chat"),
    Store("user_profiles/*", "F", "old chat sessions' profiles; no code writes or reads them"),
    # -- an account's own records ------------------------------------------
    Store("portfolio/settled_closes.json", "copy", "the last five sessions' closes"),
    Store("portfolio/*", "A", "the ledgers; they name an account and are erased with it"),
    Store("guest/*", "A", "the guest book's ledgers and analyses"),
    Store("delivery/*", "F", "messages and where they go"),
    # -- decisions and what they rest on -----------------------------------
    Store("discovery/*", "A", "every dive, screen and shelf change, with its reason"),
    Store("ipo/*", "A", "IPO verdicts and what they rest on"),
    Store("rl/verdict_shadow*.jsonl", "A", "the shelf reads all of it"),
    Store("eval/*", "A", "the graded results"),
    Store("predictions/*", "B", "forecasts, results and lessons; the learning reads them (step 2)"),
    Store("rl/*", "B", "the paper forecasts; the learning reads them (step 2)"),
    Store("prediction_quarantine/*", "B", "forecasts set aside, kept as they were"),
    Store("events/*", "B", "company events; the reviews read each stock's file"),
    Store("financials/*", "B", "reported results with the date they became public"),
    Store("macro_news/*", "B", "the news feed; the daily review reads 90 days"),
    # -- what rewrites and limits took out of a store ------------------------
    Store("archive/history/*", "B", "which month is where in the bucket (history.py)"),
    Store("archive/predictions/*.dropped*.jsonl", "B", "moved by month: older versions of the learning's files"),
    Store("archive/delivery/*", "F", "old alerts; they name accounts"),
    Store("archive/portfolio/*", "A", "older versions; they name an account"),
    Store("archive/ipo/*", "A", "older IPO rows"),
    Store("archive/discovery/*", "A", "older versions"),
    Store("archive/eval/*", "A", "older versions"),
    Store("archive/ops/*", "C", "older versions"),
    Store("archive/*", "B", "older versions and feeds past their limit"),
    # -- small files -------------------------------------------------------
    Store("ops/*", "C", "the background owner, the watch report, hand runs"),
    Store("managed_tickers.json", "state", "the owner's list"),
    Store("watchlist.json", "state", "the owner's list"),
    Store("agent_weights.json", "state", "settings"),
    Store("agent_tasks.json", "state", "settings"),
    Store("scheduler_job_outcomes.json", "state", "how each job last ended"),
    Store("watchdog_state.json", "state", "what the morning check last said"),
    Store("ops_alerts_state.json", "state", "what was last alerted"),
    Store("audit_last_run.json", "state", "when the audit last ran"),
    Store("audit_breach_state.json", "state", "what the audit last said"),
    Store("atlas_prep_done.json", "state", "a one-time step's mark"),
    Store("prompt_deploy_status.json", "state", "left by the removed prompt editor; no code writes it"),
)

# The tables of telemetry.db. All stay on the volume for now: DATA-3 step 2
# moves the large ones, once each reader of old rows reads through `history`.
TABLES: dict[str, str] = {
    "llm_calls": "C",            # names an account: a random number before it may be archived
    "request_attempts": "C",     # the largest: about 12 MB a month
    "app_logs": "C",
    "run_summaries": "C",
    "data_health": "C",
    "cost_by_user_day": "C",     # names an account, as llm_calls
    "job_runs": "C",
    "budget_readings": "C",
    "store_sizes": "C",
    "page_times": "C",
    "source_health_day": "C",
    "error_signatures": "D",
    "error_issues": "D",
    "error_issues_archive": "D",
}


def class_of(rel: str) -> Store | None:
    """The line of a file, by its path under data/; None when it has none."""
    return next((s for s in STORES if fnmatchcase(rel, s.where)), None)


def unclassed(data_dir: Path = Path("data")) -> list[str]:
    """The stores on the volume that are in no class: a file's name, or its
    folder's. Names only."""
    found: set[str] = set()
    for path in Path(data_dir).rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(data_dir)
        if class_of(rel.as_posix()) is None:
            found.add(rel.parts[0] if len(rel.parts) < 3 else "/".join(rel.parts[:2]))
    return sorted(found)
