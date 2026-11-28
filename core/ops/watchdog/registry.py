"""Watchdog registry — loads and validates config/milestones.yaml.

A registry that cannot be parsed is a loud failure, never a silent skip:
the caller turns RegistryError into an `unknown`-state alert. A watchdog
that quietly watches nothing is worse than no watchdog at all.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

import yaml

_WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}

_ALLOWED = {"id", "kind", "title", "check", "prep", "window", "deadline",
            "lead_days", "schedule", "action", "docs"}
_REQUIRED = {"id", "kind", "title", "check"}

# PR-034: an open production watch, the `watches:` list. Its `id` is the id of
# its row in STATE.json's pending_production_checks.
MANUAL_CHECK = "manual_confirmation"
WATCH_NEEDS = ("eyes", "read")    # the owner looks on a screen; a session reads production
_WATCH_ALLOWED = {"id", "story", "title", "check", "since", "needed", "needs",
                  "due", "deadline", "action", "docs"}
_WATCH_REQUIRED = {"id", "story", "title", "check", "since", "deadline"}
_IST = ZoneInfo("Asia/Kolkata")


class RegistryError(Exception):
    """config/milestones.yaml is malformed."""


@dataclass(frozen=True)
class Window:
    weekdays: tuple[int, ...]

    def is_open(self, on: date) -> bool:
        return not self.weekdays or on.weekday() in self.weekdays


@dataclass(frozen=True)
class Milestone:
    id: str
    kind: Literal["milestone", "invariant", "watch"]   # "watch": a violation's notice only
    title: str
    check: str
    prep: str | None = None
    window: Window | None = None
    deadline: date | None = None
    lead_days: int = 3
    schedule: Literal["daily", "monthly"] = "daily"
    action: str = ""
    docs: str = ""


@dataclass(frozen=True)
class Watch:
    """One open production watch of a deployed story (PR-034). A coded watch
    (a name registered in watches.py) counts occasions and violations since
    `since` and passes at `needed` occasions with no violation. A manual one
    (`manual_confirmation`) is closed by a person, and `needs` says who:
    the owner's eyes or a production read."""
    id: str
    story: str
    title: str
    check: str
    since: datetime               # aware; a bare date is IST midnight
    deadline: date
    needed: int | None = None
    needs: str = ""
    due: date | None = None
    action: str = ""
    docs: str = ""

    @property
    def manual(self) -> bool:
        return self.check == MANUAL_CHECK


def _parse_window(raw, mid: str) -> Window | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise RegistryError(f"{mid}: window must be a mapping")
    days = raw.get("weekdays") or []
    out = []
    for d in days:
        key = str(d).strip().lower()[:3]
        if key not in _WEEKDAYS:
            raise RegistryError(f"{mid}: unknown weekday {d!r}")
        out.append(_WEEKDAYS[key])
    return Window(weekdays=tuple(sorted(set(out))))


def _parse_entry(raw: dict, kind: str) -> Milestone:
    if not isinstance(raw, dict):
        raise RegistryError(
            f"{kind} entry must be a mapping, got {type(raw).__name__}")
    mid = str(raw.get("id") or "").strip()
    if not mid:
        raise RegistryError(f"{kind} entry missing 'id'")
    extra = set(raw) - _ALLOWED
    if extra:
        raise RegistryError(f"{mid}: unknown field(s) {sorted(extra)}")
    missing = _REQUIRED - set(raw)
    if missing:
        raise RegistryError(f"{mid}: missing required field(s) {sorted(missing)}")

    deadline = raw.get("deadline")
    if deadline is not None and not isinstance(deadline, date):
        raise RegistryError(f"{mid}: deadline must be an ISO date (YYYY-MM-DD)")
    schedule = str(raw.get("schedule", "daily"))
    if schedule not in ("daily", "monthly"):
        raise RegistryError(f"{mid}: schedule must be 'daily' or 'monthly'")

    return Milestone(
        id=mid,
        kind=raw["kind"],
        title=str(raw["title"]),
        check=str(raw["check"]),
        prep=(str(raw["prep"]) if raw.get("prep") else None),
        window=_parse_window(raw.get("window"), mid),
        deadline=deadline,
        lead_days=int(raw.get("lead_days", 3)),
        schedule=schedule,
        action=str(raw.get("action", "")).strip(),
        docs=str(raw.get("docs", "")),
    )


def _a_date(value, wid: str, name: str) -> date:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise RegistryError(f"{wid}: {name} must be an ISO date (YYYY-MM-DD)")
    return value


def _since(value, wid: str) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise RegistryError(f"{wid}: since needs its UTC offset, such as "
                                "2026-10-31T09:32:00+05:30")
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min, tzinfo=_IST)
    raise RegistryError(f"{wid}: since must be a date, or a time with its UTC offset")


def _parse_watch(raw) -> Watch:
    if not isinstance(raw, dict):
        raise RegistryError(f"watches entry must be a mapping, got {type(raw).__name__}")
    wid = str(raw.get("id") or "").strip()
    if not wid:
        raise RegistryError("watches entry missing 'id'")
    extra = set(raw) - _WATCH_ALLOWED
    if extra:
        raise RegistryError(f"{wid}: unknown field(s) {sorted(extra)}")
    missing = _WATCH_REQUIRED - set(raw)
    if missing:
        raise RegistryError(f"{wid}: missing required field(s) {sorted(missing)}")
    check = str(raw["check"])
    needed = raw.get("needed")
    needs = str(raw.get("needs") or "").strip()
    if check == MANUAL_CHECK:
        if needs not in WATCH_NEEDS:
            raise RegistryError(f"{wid}: a manual watch needs 'needs', one of {WATCH_NEEDS}")
        if needed is not None:
            raise RegistryError(f"{wid}: a manual watch takes no 'needed'")
        if not str(raw.get("action") or "").strip():
            raise RegistryError(f"{wid}: a manual watch needs an 'action'")
    else:
        if needs:
            raise RegistryError(f"{wid}: 'needs' belongs to a manual watch")
        if isinstance(needed, bool) or not isinstance(needed, int) or needed < 1:
            raise RegistryError(f"{wid}: 'needed' must be a whole number of 1 or more")
    since = _since(raw["since"], wid)
    deadline = _a_date(raw["deadline"], wid, "deadline")
    due = raw.get("due")
    if due is not None:
        due = _a_date(due, wid, "due")
    if deadline < since.date():
        raise RegistryError(f"{wid}: deadline {deadline} is before since {since.date()}")
    return Watch(
        id=wid, story=str(raw["story"]), title=str(raw["title"]), check=check,
        since=since, deadline=deadline, needed=needed, needs=needs, due=due,
        action=str(raw.get("action") or "").strip(), docs=str(raw.get("docs") or ""))


def load_watches(path: str | Path = "config/milestones.yaml") -> list[Watch]:
    """The `watches:` list (PR-034). Imports nothing beyond YAML, so CI's guard
    can read it with only the documentation tools installed."""
    doc = _read_doc(path)
    watches = [_parse_watch(raw) for raw in (doc.get("watches") or [])]
    seen: set[str] = set()
    for w in watches:
        if w.id in seen:
            raise RegistryError(f"duplicate watch id: {w.id}")
        seen.add(w.id)
    return watches


def _read_doc(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        raise RegistryError(f"registry not found: {p}")
    try:
        doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, ValueError) as exc:      # ValueError: a date that does not exist
        raise RegistryError(f"registry is not valid YAML: {exc}") from exc
    if not isinstance(doc, dict):
        raise RegistryError("registry root must be a mapping")
    return doc


def load_registry(path: str | Path = "config/milestones.yaml") -> list[Milestone]:
    doc = _read_doc(path)

    entries: list[Milestone] = []
    for key in ("milestones", "invariants"):
        for raw in (doc.get(key) or []):
            entries.append(_parse_entry(raw, key))

    seen: set[str] = set()
    for e in entries:
        if e.id in seen:
            raise RegistryError(f"duplicate id: {e.id}")
        seen.add(e.id)
    return entries
