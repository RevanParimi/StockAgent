"""The one calendar of what lapses: config/expiries.yaml (EXPIRY-1).

A sign-in, a key or a pack of credits that runs out stops something without an
error until it has. The watchdog's `expiries_ahead` check reads this list daily.

The OpenRouter key carries its own end date, so it is read from OpenRouter
rather than listed. That read is here and not in `provider_budget`, whose
balance reader only its own job and the status route may call.

At import this needs only YAML and the standard library: the code-server's
autopilot loads this file by its path to show the same list in its status.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import yaml

CALENDAR = Path("config/expiries.yaml")      # prod cwd is /app
IST = timezone(timedelta(hours=5, minutes=30))
KEY_TIMEOUT_S = 10.0
_PLACEHOLDER_KEY = "your-openrouter-api-key-here"
_REQUIRED = {"id", "title", "expires", "action"}
_ALLOWED = _REQUIRED | {"basis", "signin"}
SIGNINS = ("a", "b")                         # the two Claude sign-ins on the code-server


class CalendarError(Exception):
    """config/expiries.yaml is missing or malformed."""


@dataclass(frozen=True)
class Expiry:
    id: str
    title: str
    expires: date
    action: str
    basis: str = ""       # how the date is known, when it was not read from the thing itself
    signin: str = ""      # a Claude sign-in: the code-server reads its date from its file


def _entry(raw) -> Expiry:
    if not isinstance(raw, dict):
        raise CalendarError(f"an item must be a mapping, got {type(raw).__name__}")
    name = str(raw.get("id") or "").strip()
    if not name:
        raise CalendarError("an item has no 'id'")
    extra, missing = set(raw) - _ALLOWED, _REQUIRED - set(raw)
    if extra or missing:
        raise CalendarError(f"{name}: unknown field(s) {sorted(extra)}, missing {sorted(missing)}")
    for field in ("title", "action"):
        if not isinstance(raw[field], str) or not raw[field].strip():
            raise CalendarError(f"{name}: {field} must be text")
    expires = raw["expires"]
    if isinstance(expires, datetime) or not isinstance(expires, date):
        raise CalendarError(f"{name}: expires must be a date (YYYY-MM-DD)")
    signin = str(raw.get("signin") or "")
    if signin and signin not in SIGNINS:
        raise CalendarError(f"{name}: signin must be one of {SIGNINS}")
    return Expiry(id=name, title=raw["title"].strip(), expires=expires,
                  action=raw["action"].strip(), basis=str(raw.get("basis") or "").strip(),
                  signin=signin)


def load(path: str | Path | None = None) -> tuple[int, list[Expiry]]:
    """(days of warning, what lapses). Raises CalendarError: a list that cannot
    be read, or holds nothing, is told and never taken as nothing to do."""
    path = Path(path or CALENDAR)
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError, ValueError) as exc:    # ValueError: no such date
        raise CalendarError(f"{path} cannot be read: {type(exc).__name__}") from exc
    if not isinstance(doc, dict):
        raise CalendarError(f"{path}: the root must be a mapping")
    warn_days = doc.get("warn_days")
    if isinstance(warn_days, bool) or not isinstance(warn_days, int) or warn_days < 1:
        raise CalendarError(f"{path}: warn_days must be a whole number of 1 or more")
    listed = doc.get("items")
    if not isinstance(listed, list) or not listed:
        raise CalendarError(f"{path}: items must be a list with at least one entry")
    items = [_entry(raw) for raw in listed]
    if len({i.id for i in items}) != len(items):
        raise CalendarError(f"{path}: two items share an id")
    return warn_days, items


def due(items: list[Expiry], today: date, warn_days: int) -> list[Expiry]:
    """What ends within `warn_days`, or has ended, soonest first."""
    return sorted((i for i in items if (i.expires - today).days <= warn_days),
                  key=lambda i: i.expires)


def day(on: date) -> str:
    return f"{on.day} {on:%b %Y}"


def when(item: Expiry, today: date) -> str:
    """One item in words."""
    left = (item.expires - today).days
    days = f"{abs(left)} day{'' if abs(left) == 1 else 's'}"
    if left < 0:
        return f"{item.title} ended on {day(item.expires)}, {days} ago"
    if left == 0:
        return f"{item.title} ends today, {day(item.expires)}"
    return f"{item.title} ends in {days}, on {day(item.expires)}"


def parse_key_expiry(payload: Any) -> date | None:
    """GET /key's `expires_at` as a day in India, None for a key with no end.
    Raises ValueError when the field is missing or is not a time: an answer
    without it must not read as a key that never ends."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or "expires_at" not in data:
        raise ValueError("no expires_at")
    stamp = data["expires_at"]
    if stamp is None:
        return None
    if not isinstance(stamp, str):
        raise ValueError("expires_at is not a time")
    ends = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if ends.tzinfo is None:
        ends = ends.replace(tzinfo=timezone.utc)
    return ends.astimezone(IST).date()


def read_openrouter_key_expiry(*, get: Callable | None = None, api_key: str | None = None,
                               base_url: str | None = None) -> dict:
    """When the key in use ends: {"status": ok | dark | no_key, "expires": a
    date or None, "error_type"}. One GET, never raises, and never repeats the
    request or an exception's text, which could carry the key."""
    def dark(why: str) -> dict:
        return {"status": "dark", "expires": None, "error_type": why}

    try:
        from core.config import settings
        key = settings.OPENROUTER_API_KEY if api_key is None else api_key
        base = settings.OPENROUTER_BASE_URL if base_url is None else base_url
        if not key or key == _PLACEHOLDER_KEY:
            return {"status": "no_key", "expires": None, "error_type": "no_key"}
        if get is None:
            import requests
            get = requests.get
        response = get(f"{str(base).rstrip('/')}/key",
                       headers={"Authorization": f"Bearer {key}"}, timeout=KEY_TIMEOUT_S)
        if response.status_code != 200:
            return dark(f"http_{response.status_code}")
        try:
            ends = parse_key_expiry(response.json())
        except (TypeError, ValueError, OverflowError):
            return dark("malformed")
    except Exception as exc:                # unreadable, never "no end date"
        return dark(type(exc).__name__)
    return {"status": "ok", "expires": ends, "error_type": None}
