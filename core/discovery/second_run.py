"""Do two runs agree? (PR-025 step 1, owner 15 Nov 2026, promoted 25 Dec.)

A model can answer the same question differently the second time. Here some of a
discovery run's analyses are asked again on the identical evidence bundle (one
analyst call and one aggregator call, as the first made) and both answers are
written side by side. Nothing reads the second answer to buy, sell, shelve or
grade: this measures how much of a BUY is luck.

- **Which dives**: of those the decision gate did not abstain on, drawn by the
  dive's reference (not its rank), at most `discovery.second_run_max_per_week`
  (20) in any 7 days, a failed repeat included. No new repeat starts after
  `second_run_max_minutes` (20).
- **How long**: `second_run_days` (14) from the first repeat, so two weekly runs.
- **When**: after the run has done everything it does with the first answers.
- **The record**: `{DISCOVERY_DATA_DIR}/second_runs.jsonl`, append-only, one row
  per repeat: reference `second:<dive date>|<symbol>`, the model, and for the
  `first` and `second` answer the conviction, the verdict, the model's own
  verdict, the data gate and `shelved` (would the shelf have taken it, judged on
  the day; the second answer passes the same gate as a run's). A failed repeat,
  an unreadable or empty answer included, has `second` null and its error's
  class.
- **The finding** (`summarise`), written before any answer: under 30 pairs, "too
  few to judge"; "not needed" when the verdict differs for under 5% of pairs and
  the conviction by under 0.05 on average (the card's line) AND the shelf's
  answer differs for under 5% of pairs (added: the conviction floor and the
  model's own verdict can flip it while the verdict holds); else "needed". The
  flips among ideas the first run shelved are reported beside them.

Example: ABC dived at 0.72 BUY is asked again and answers 0.54 NEUTRAL. The
shelf takes the first and refuses the second: one flip, a difference of 0.18.

Read it: `summarise(load())`.

Never raises: a failed repeat leaves the first answer standing and is counted.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Callable, Iterable

from backend.shared.config.settings.loader import cfg
from core.config import settings
from core.discovery.shelf import plain_verdict, verdict_wait

logger = logging.getLogger(__name__)

WEEK_DAYS = 7
ENOUGH_PAIRS = 30
FLIP_SHARE_LINE = 0.05
CONVICTION_DIFF_LINE = 0.05


def enabled() -> bool:
    return bool(cfg("discovery.second_run_enabled", fallback=True))


def _number(key: str, default: int) -> int:
    try:
        return max(0, int(cfg(f"discovery.{key}", fallback=default)))
    except (TypeError, ValueError):
        return default


def second_ref(dive_date: str, symbol: str) -> str:
    return f"second:{dive_date}|{symbol}"


def _path(base_dir: str | None) -> Path:
    return Path(base_dir or settings.DISCOVERY_DATA_DIR) / "second_runs.jsonl"


def load(base_dir: str | None = None) -> list[dict]:
    path = _path(base_dir)
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("ref") and _day(row) is not None:
            out.append(row)
    return out


def _day(row: dict) -> date | None:
    try:
        return date.fromisoformat(str(row.get("dive_date")))
    except ValueError:
        return None


def _answer(conviction, verdict, model_verdict, gate) -> dict:
    """One run's answer as recorded. `shelved` is the shelf's own test: the
    conviction floor and both verdicts a BUY (`shelf.verdict_wait`)."""
    conviction = float(conviction)
    idea = SimpleNamespace(verdict=str(verdict), model_verdict=str(model_verdict or ""))
    return {"conviction": round(conviction, 4), "verdict": idea.verdict,
            "model_verdict": idea.model_verdict, "data_gate": str(gate or ""),
            "shelved": conviction >= settings.DISCOVERY_MIN_CONVICTION and not verdict_wait(idea)}


def summarise(rows: Iterable[dict]) -> dict:
    """What the repeats say, with their n and dates."""
    rows = list(rows)
    pairs = [(r["first"], r["second"]) for r in rows if r.get("second")]
    days = sorted(str(r["dive_date"]) for r in rows)
    n = len(pairs)
    out = {"n": n, "failed": len(rows) - n,
           "from": days[0] if days else None, "to": days[-1] if days else None,
           "shelf_flips": sum(a["shelved"] != b["shelved"] for a, b in pairs),
           "verdict_flips": sum(plain_verdict(a["verdict"]) != plain_verdict(b["verdict"])
                                for a, b in pairs),
           "first_shelved": sum(a["shelved"] for a, _ in pairs),
           "first_shelved_flips": sum(a["shelved"] and not b["shelved"] for a, b in pairs),
           "model_verdict_flips": sum(
               plain_verdict(a["model_verdict"]) != plain_verdict(b["model_verdict"])
               for a, b in pairs),
           "mean_conviction_diff": None, "max_conviction_diff": None}
    diffs = [abs(a["conviction"] - b["conviction"]) for a, b in pairs]
    if diffs:
        out["mean_conviction_diff"] = round(sum(diffs) / n, 4)
        out["max_conviction_diff"] = round(max(diffs), 4)
    if n < ENOUGH_PAIRS:
        out["finding"] = "too few to judge"
    elif (out["verdict_flips"] / n < FLIP_SHARE_LINE
          and out["shelf_flips"] / n < FLIP_SHARE_LINE
          and sum(diffs) / n < CONVICTION_DIFF_LINE):
        out["finding"] = "not needed"
    else:
        out["finding"] = "needed"
    return out


def measure(dives: Iterable, replays: dict[str, Callable[[], object]], *, on: date,
            base_dir: str | None = None,
            clock: Callable[[], float] = time.monotonic) -> dict:
    """Ask again for the dives that have a replay, within the week's cap, the
    time limit and the measuring days; append one row per repeat. Returns
    {asked, compared, failed, skipped_cap, skipped_time, measured}. Never
    raises."""
    summary = {"asked": 0, "compared": 0, "failed": 0, "skipped_cap": 0, "skipped_time": 0}
    if not enabled():
        summary["disabled"] = True
        return summary
    try:
        done = load(base_dir)
    except OSError as exc:
        logger.warning("[second_run] record unreadable, no call made: %s", exc)
        return summary
    if done and on >= min(map(_day, done)) + timedelta(days=_number("second_run_days", 14)):
        summary["ended"] = True
        summary["measured"] = summarise(done)
        return summary

    seen = {r["ref"] for r in done}
    since = on - timedelta(days=WEEK_DAYS)
    room = _number("second_run_max_per_week", 20) - sum(_day(r) > since for r in done)
    todo = [d for d in dives
            if d.symbol in replays and second_ref(d.dive_date, d.symbol) not in seen]
    todo.sort(key=lambda d: hashlib.sha256(
        second_ref(d.dive_date, d.symbol).encode("utf-8")).hexdigest())
    deadline = clock() + _number("second_run_max_minutes", 20) * 60
    path = _path(base_dir)
    for d in todo:
        ref = second_ref(d.dive_date, d.symbol)
        if ref in seen:
            continue
        if room <= 0:
            summary["skipped_cap"] += 1
            continue
        if clock() >= deadline:
            summary["skipped_time"] += 1
            continue
        room -= 1
        summary["asked"] += 1
        second, error = None, ""
        try:
            report = replays[d.symbol]()
            second = _answer(report.final_score, report.verdict,
                             getattr(report, "model_verdict", ""),
                             getattr(getattr(report, "decision_gate", None), "status", ""))
        except Exception as exc:
            logger.warning("[second_run] %s not asked twice (non-fatal): %s", d.symbol, exc)
            error = type(exc).__name__
        summary["compared" if second else "failed"] += 1
        row = {"ref": ref, "symbol": d.symbol, "dive_date": d.dive_date, "model": d.model,
               "first": _answer(d.conviction, d.verdict, d.model_verdict, d.data_gate),
               "second": second, "error": error,
               "at": datetime.now(timezone.utc).isoformat()}
        seen.add(ref)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
            done.append(row)
        except OSError as exc:
            logger.warning("[second_run] write failed (non-fatal): %s", exc)
    summary["measured"] = summarise(done)
    return summary
