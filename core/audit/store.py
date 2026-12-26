"""Append-only JSONL store for graded outcome rows.

Deliberately separate from advice_ledger.jsonl. The ledger is the audit
authority for what the system told the user and its append-only property is
enforced by test_advice_ledger_append_only; a nightly grading job must not be
in the business of rewriting it.

YARD-1: each row's figure against its size-matched index lives in its own
append-only file beside it (`size_grades.jsonl`, written by
core/audit/size_yard.py), never in the outcome line. `load_all` joins it onto
the rows (`size_index`, `size_pct`, `size_excess_pct`); `load_raw` reads the
outcome lines alone.

FIX-076: `load_all` also leaves out the grades known to be wrong
(`WRONG_GRADES`). The file is never rewritten, and they stay in
`existing_keys`, so they are not graded again.
"""
from __future__ import annotations

import json
import logging
import math
import re
from pathlib import Path

from backend.shared.schemas.audit import IDEA_FIELDS, SIZE_FIELDS, AuditOutcome
from core.config import settings

logger = logging.getLogger(__name__)

_USER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

# FIX-076: the grades written before a bonus or a split was allowed for (production, 25 Dec 2026):
# KMEW's 5-for-1 split ex 6 Nov read as -79% and -77%, TECHM's 1:1 bonus ex 30 Nov as -46%. The
# same (ref, horizon) with a `basis` was graded since, in one price basis, and is read.
WRONG_GRADES: frozenset[tuple[str, int]] = frozenset({
    ("shelf:2026-10-24|KMEW", 10),
    ("shelf:2026-10-24|KMEW", 30),
    ("shelf:2026-10-31|TECHM", 30),
})


class AuditOutcomeStore:
    """One file per user: data/portfolio/<user_id>/advice_outcomes.jsonl."""

    def __init__(self, user_id: str | None = None, base_dir: str | None = None) -> None:
        self.user_id = (user_id or settings.PORTFOLIO_DEFAULT_USER_ID).strip()
        if not _USER_ID_RE.fullmatch(self.user_id):
            raise ValueError(
                f"invalid user_id {self.user_id!r} — allowed: [A-Za-z0-9_-], max 64 chars"
            )
        self._dir = Path(base_dir or settings.PORTFOLIO_DATA_DIR) / self.user_id
        self._dir.mkdir(parents=True, exist_ok=True)

    @property
    def path(self) -> Path:
        return self._dir / "advice_outcomes.jsonl"

    def append(self, row: AuditOutcome) -> None:
        """One line per row. The idea-lane fields (PR-017) are left out where
        they hold their default, so every other lane's line keeps the exact
        shape it had before they existed. The size fields (YARD-1) are never
        written here: they live in `size_grades.jsonl`."""
        unset = {name for name in IDEA_FIELDS
                 if getattr(row, name) == AuditOutcome.model_fields[name].default}
        unset |= set(SIZE_FIELDS)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(row.model_dump_json(exclude=unset) + "\n")

    def load_all(self) -> list[AuditOutcome]:
        """Every row but the wrong ones (WRONG_GRADES), with its size-matched
        figure joined where one is recorded (YARD-1). A size file that cannot
        be read joins nothing."""
        rows = [r for r in self.load_raw() if r.basis or r.key() not in WRONG_GRADES]
        try:
            sized = SizeGradeStore(self._dir).load()
        except Exception as exc:          # the grades never fail on the side file
            logger.warning("[audit] size grades unread (non-fatal): %s", exc)
            sized = {}
        if not sized:
            return rows
        out: list[AuditOutcome] = []
        for row in rows:
            grade = sized.get(row.key())
            if grade is not None and grade.get("lane") != row.lane:
                grade = None                  # another lane's key: never joined
            out.append(row if grade is None else row.model_copy(update={
                "size_index": str(grade.get("index") or ""),
                "size_pct": grade.get("index_pct"),
                "size_excess_pct": grade.get("size_excess_pct")}))
        return out

    def load_raw(self) -> list[AuditOutcome]:
        """The outcome lines alone, as written."""
        path = self.path
        if not path.exists():
            return []
        out: list[AuditOutcome] = []
        bad = 0
        first: Exception | None = None
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.append(AuditOutcome(**json.loads(line)))
            except Exception as exc:   # a corrupt line must never break the report
                bad, first = bad + 1, first or exc
        if bad:    # FIX-068: one line per read, the count and the first error's type only
            logger.warning("[audit] %d outcome lines unreadable, skipped (%s)",
                           bad, type(first).__name__)
        return out

    def existing_keys(self) -> set[tuple[str, int]]:
        """Every (ref, horizon_td) already graded — the idempotency guard."""
        return {row.key() for row in self.load_raw()}


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


class SizeGradeStore:
    """YARD-1: `size_grades.jsonl` in a user's audit folder, one line per
    (ref, horizon_td), written once (core/audit/size_yard.py)."""

    def __init__(self, folder) -> None:
        self._dir = Path(folder)

    @property
    def path(self) -> Path:
        return self._dir / "size_grades.jsonl"

    def append(self, row: dict) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, sort_keys=True) + "\n")

    def load(self) -> dict[tuple[str, int], dict]:
        """{(ref, horizon_td): row}, the first line of a key; a line that is
        not a row, or whose figures are not numbers, is skipped."""
        path = self.path
        if not path.exists():
            return {}
        out: dict[tuple[str, int], dict] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
                key = (str(row["ref"]), int(row["horizon_td"]))
            except (ValueError, KeyError, TypeError):
                continue
            if _number(row.get("size_excess_pct")) is None or _number(row.get("index_pct")) is None:
                continue
            out.setdefault(key, row)
        return out
