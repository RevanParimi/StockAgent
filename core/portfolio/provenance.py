"""
core/portfolio/provenance.py — which analysis a trade rests on (DATA-4).

Two halves, and neither decides anything:

- `advice_runs` names the analyses one holding's advice read, when the advice
  is written: the pipeline keeps them on the row as `source_run_ids`.
- `walk_back` goes the other way, from a trade to its advice, to the analyses
  that advice read, to the searches and model calls each of them made.

Example: a SELL of MARUTI keeps `advice_id` 5f0c…; that advice row keeps
`source_run_ids` ["a41b…"]; the score history holds the analysis of run a41b…,
and the call logs hold its searches and its model calls under the same id.

An old row keeps none of these. Its links are "not known", never guessed: two
advice rows of one day can share the old reference (`advice_ref`), so it names
the advice only when exactly one row carries it.
"""
from __future__ import annotations

import logging
import sqlite3
from contextlib import closing
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Iterable

logger = logging.getLogger(__name__)


def advice_runs(symbol: str, on: date, forecast_runs: Iterable[str],
                research_run_at: str = "",
                records: Callable[[str], list[dict]] | None = None,
                latest_before: Callable[[str, datetime], dict | None] | None = None,
                ) -> list[str]:
    """The run ids of the analyses the review of `on` read for the holding
    `symbol`, each once: its forecast's, then those of the score-history rows
    behind its own score (`exit_shadow.holding_score`), its top-up check
    (`candidates.top_up_wait`) and the exit rule's research verdict, the row
    run at `research_run_at`. The same rows are read again by the same rules;
    all of them are from before the session's close, so none can have moved.

    `records` and `latest_before` are the score history's `get_records` and
    `get_latest_before`, or a guest book's readers'. Never raises: a history
    that cannot be read costs these links, never the advice."""
    runs = [str(r) for r in forecast_runs or () if r]
    try:
        from core.discovery.candidates import source_run_id
        from core.intelligence.rl.nse_calendar import session_close_at
        from core.portfolio.exit_shadow import latest_actionable_verdict
        if records is None or latest_before is None:
            from services.data.stores.score_store import ScoreStore
            store = ScoreStore()
            records = records or store.get_records
            latest_before = latest_before or store.get_latest_before
        symbol = symbol.strip().upper()
        history = records(symbol)
        read = [latest_actionable_verdict(history, symbol, on, date.min),
                latest_before(symbol, session_close_at(on))]
        if research_run_at:
            read += [r for r in history if str(r.get("run_at") or "") == research_run_at]
        runs += [source_run_id(r) for r in read if r]
    except Exception as exc:
        logger.warning("[provenance] %s: the analyses its advice read are not all named "
                       "(non-fatal): %s", symbol, exc)
    return list(dict.fromkeys(r for r in runs if r))


def _advice_of(trade: dict, advice: list[dict]) -> dict | None:
    """The advice row `trade` was made on: by its id, else, for a row from
    before DATA-4, by the old reference when one row alone carries it."""
    advice_id = str(trade.get("advice_id") or "")
    if advice_id:
        return next((a for a in advice if a.get("advice_id") == advice_id), None)
    ref = str(trade.get("advice_ref") or "")
    same = [a for a in advice if ref and ref ==
            f"{a.get('date')}|{a.get('symbol')}|{a.get('rationale_hash')}"]
    return same[0] if len(same) == 1 else None


_SEARCH = ("ts", "provider", "outcome", "retry_cause")


def _searches(conn: sqlite3.Connection, run_id: str, run_at: str | None) -> list[dict] | None:
    """The searches logged under `run_id`, oldest first; those whose month has
    left the table come from the bucket (DATA-3). None when it does not answer:
    that is not known, and not "no search"."""
    from services.data.offsite import OffsiteError
    from services.data.stores.history import HistoryError, rows_that_left
    found = {r["id"]: r for r in map(dict, conn.execute(
        f"SELECT id, {', '.join(_SEARCH)} FROM request_attempts "
        "WHERE run_id = ? AND kind = 'search' ORDER BY id", (run_id,)))}
    try:
        when = run_at or next((row["ts"] for row in found.values()), None)
        for row in rows_that_left("request_attempts", run_id, when):
            if row["kind"] == "search":
                found.setdefault(row["id"], row)
    except (HistoryError, OffsiteError, OSError) as exc:
        logger.warning("[provenance] run %s: its older searches are in the bucket, unread (non-fatal): %s",
                       run_id, exc)
        return None
    return [{key: found[n].get(key) for key in _SEARCH} for n in sorted(found)]


def _model_calls(conn: sqlite3.Connection, run_id: str) -> list[dict]:
    """The model calls logged under `run_id`, oldest first."""
    return [dict(r) for r in conn.execute(
        "SELECT ts, caller, model, success FROM llm_calls WHERE run_id = ? ORDER BY id", (run_id,))]


def walk_back(trade: dict, advice: Iterable[dict], analyses: Callable[[str], list[dict]],
              telemetry_db: str | Path | None = None) -> dict:
    """What `trade` (a transactions.jsonl row) rests on, read-only:

    - `basis`: the trade's own word ("" = none, or a row from before DATA-4);
    - `advice`: its row of `advice` (advice-ledger rows), or None;
    - `runs`: one entry per analysis run named, the advice's first and then the
      idea's a buy opened from: `run_id`, `of` ("advice" or "idea"), `analysis`
      (its score-history row's ticker, run_at, verdict and score, or None when
      that row is not there), `searches` and `model_calls` (None when
      `telemetry_db` is not given or cannot be read, or an older run's searches
      are in the bucket and it does not answer);
    - `reaches_analysis`: whether an analysis of what the trade rests on, the
      advice or (with no advice) the idea, was found.

    `analyses(symbol)` answers that stock's score-history rows."""
    from core.discovery.candidates import source_run_id
    basis = str(trade.get("basis") or "")
    row = _advice_of(trade, list(advice))
    named = [(str(r), "advice") for r in (row or {}).get("source_run_ids") or () if r]
    if trade.get("source_run_id"):
        named.append((str(trade["source_run_id"]), "idea"))
    symbols = dict.fromkeys(str(s).strip().upper() for s in
                            ((row or {}).get("symbol"), trade.get("symbol")) if s)
    found = {}
    if named:
        for symbol in symbols:
            for record in analyses(symbol):
                found.setdefault(source_run_id(record), record)
    runs = []
    for run_id, of in named:
        record = found.get(run_id)
        runs.append({"run_id": run_id, "of": of, "searches": None, "model_calls": None,
                     "analysis": {k: record.get(k) for k in
                                  ("ticker", "run_at", "verdict", "final_score")}
                     if record else None})
    if telemetry_db is not None and runs:
        try:
            uri = f"file:{Path(telemetry_db).resolve().as_posix()}?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as conn:
                conn.row_factory = sqlite3.Row
                for run in runs:
                    run["searches"] = _searches(conn, run["run_id"], (run["analysis"] or {}).get("run_at"))
                    run["model_calls"] = _model_calls(conn, run["run_id"])
        except sqlite3.Error as exc:
            logger.warning("[provenance] call logs unread (non-fatal): %s", exc)
    rests_on = "advice" if row is not None or basis == "advice" else "idea"
    return {"basis": basis, "advice": row, "runs": runs,
            "reaches_analysis": any(r["analysis"] and r["of"] == rests_on for r in runs)}
