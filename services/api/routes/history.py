"""
api/routes/history.py
=====================
GET /history/{ticker}  — returns persisted score history from SQLite.
GET /history/{ticker}/latest  — returns the single most-recent record.

These endpoints are consumed by the TypeScript dashboard.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query

logger = logging.getLogger(__name__)
router = APIRouter()


def _get_store():
    from services.data.stores.score_store import ScoreStore
    return ScoreStore()


def _without_versions(row: dict[str, Any]) -> dict[str, Any]:
    """The row with DATA-4's `versions` (which code, model and switches were
    running) taken out of its stored report: the operator's, not a member's. A
    report that cannot be read is returned as it is stored."""
    try:
        report = json.loads(row.get("report_json") or "")
    except (TypeError, ValueError):
        return row
    if not isinstance(report, dict) or "versions" not in report:
        return row
    del report["versions"]
    return {**row, "report_json": json.dumps(report)}


@router.get("/history/{ticker}", summary="Get score history for a ticker")
async def get_history(
    ticker: str,
    limit: int = Query(default=30, ge=1, le=365),
) -> list[dict[str, Any]]:
    """Returns up to `limit` historical score records, newest first."""
    ticker = ticker.strip().upper()
    if not ticker:
        raise HTTPException(status_code=422, detail="ticker must not be empty")

    store = _get_store()
    rows = store.get_history(ticker, limit=limit)
    return rows


@router.get("/history/{ticker}/latest", summary="Get most-recent score for a ticker")
async def get_latest(ticker: str) -> dict[str, Any]:
    """Returns the single most-recent score record, or 404 if none exists."""
    ticker = ticker.strip().upper()
    store = _get_store()
    row = store.get_latest(ticker)
    if row is None:
        raise HTTPException(status_code=404, detail=f"No history found for {ticker}")
    return _without_versions(row)
