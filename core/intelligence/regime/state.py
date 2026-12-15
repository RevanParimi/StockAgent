"""
core/intelligence/regime/state.py
==================================
Living Envelope (RL Phase 2.5) — Component 1: Sticky regime (hysteresis).

RegimeDetector.detect() classifies the market into one of six labels every
day (see detector.py docstring): MACRO_CRISIS, RISK_OFF, MOMENTUM_EXTENDED,
RISK_ON, OVERSOLD, NORMAL. That raw label is ephemeral — a single calm day
can flip MACRO_CRISIS straight back to NORMAL, which is too jumpy for
regime-weight multipliers and re-forecast triggers.

This module adds a market-wide sticky layer on top of the raw label:

  - Severity order (only RISK_OFF / MACRO_CRISIS are "severe"; every other
    label — NORMAL, RISK_ON, MOMENTUM_EXTENDED, OVERSOLD — is "calm" for
    hysteresis purposes):
        NORMAL/RISK_ON/MOMENTUM_EXTENDED/OVERSOLD (0) < RISK_OFF (1) < MACRO_CRISIS (2)
  - A severe label is entered IMMEDIATELY on first detection.
  - A milder detection while a severe label is sticky increments calm_streak.
  - After RL_REGIME_CALM_DAYS consecutive milder detections, the sticky label
    exits to the milder detected label (calm_streak resets to 0).
  - Any severe re-detection resets calm_streak to 0 (does not necessarily
    change the label if it's already at/above that severity).
  - Same-day repeat calls are idempotent — calling update_sticky_regime twice
    for the same `today` does not double-count calm_streak.

**A day whose label the live inputs do not establish** (FIX-023:
RegimeSnapshot.unavailable, e.g. India VIX did not answer, or the detector
failed) goes through `record_unavailable_day` instead. It moves nothing, except
that it enters a severer label the inputs that answered establish on their
own (`floor_label`); it never counts as a calm day, nor breaks a calm streak.
The day is marked unavailable, so `label_recorded_for` gives no label for it
and idle-cash deployment opens nothing. The first established detection of the
same day replaces the mark. Example: sticky NORMAL; on 30 Oct Yahoo's India
VIX is empty and the Nifty fell 3% in 5 sessions, so the label could be
anything from NORMAL to MACRO_CRISIS: the state stays NORMAL, marked "India VIX
did not answer", and deployment reads "market regime unavailable for
2026-10-30: India VIX did not answer".

**Only a day not older than the last update moves the state** (FIX-044,
`why_not_moved`). A day older than the stored last update, read after it (the
month's first session again at the month's first start, the self-heal going
stock by stock, a hand run), changes nothing: neither function writes, and
both return the stored state. A day after today (IST) is never stored, so a
hand run for a future date cannot freeze the label. A last update already
stored for a day after today (written before FIX-044) holds nothing back: the
first real day's review moves the state as a newer day would and replaces it.
Example: RISK_OFF since 8 Dec, last updated 9 Dec with one calm day; a calm
review of 1 Dec leaves it RISK_OFF, one calm day, last updated 9 Dec.

Persisted market-wide (NOT per ticker): data/predictions/_regime_state.json
(path follows PredictionStore's PREDICTION_DATA_DIR convention).

Flag: RL_REGIME_STICKY_ENABLED (default true). When disabled, this module
never touches disk and simply echoes the detected label back with calm_streak=0
— i.e. raw label pass-through (today's behavior).

NEVER raises. Corrupt/missing state file -> start fresh from detected label.

LOG-2 step C2: before the state file is written over, what it held that the
new state drops is kept in data/archive/predictions/_regime_state.dropped.jsonl
(so the days' labels stay readable), and a corrupt file is moved there
instead of written over. When that fails, the state is not written.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, asdict
from datetime import date
from pathlib import Path

from core.config import settings
from services.data.stores import record_archive

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Severity ordering
# ---------------------------------------------------------------------------
# Only RISK_OFF and MACRO_CRISIS are treated as "severe" regimes for sticky
# hysteresis. All other detector labels (NORMAL, RISK_ON, MOMENTUM_EXTENDED,
# OVERSOLD) are equally "calm" — severity 0 — matching the spec's
# NORMAL < RISK_OFF < MACRO_CRISIS ordering while accommodating the detector's
# full six-label set.
_SEVERITY = {
    "MACRO_CRISIS": 2,
    "RISK_OFF": 1,
}
_DEFAULT_SEVERITY = 0  # NORMAL, RISK_ON, MOMENTUM_EXTENDED, OVERSOLD, and unknowns


def severity(label: str) -> int:
    return _SEVERITY.get(label, _DEFAULT_SEVERITY)


@dataclass
class RegimeState:
    label: str          # NORMAL / RISK_OFF / MACRO_CRISIS / ... (sticky label)
    since: str          # ISO date the sticky label was entered
    calm_streak: int     # consecutive detections milder than the sticky label


def _state_path() -> Path:
    return Path(settings.PREDICTION_DATA_DIR) / "_regime_state.json"


def _read_state(path: Path) -> RegimeState | None:
    """Read and parse the persisted state file. None on missing/corrupt."""
    try:
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return RegimeState(
            label=str(data["label"]),
            since=str(data["since"]),
            calm_streak=int(data["calm_streak"]),
        )
    except Exception as exc:
        logger.warning("[RegimeState] Corrupt/unreadable state file %s: %s", path, exc)
        return None


def _kept(path: Path, payload: dict) -> bool:
    """LOG-2 step C2: keep what the state file held that `payload` drops (the
    day before's label, streak and day marker) in
    data/archive/predictions/_regime_state.dropped.jsonl. False, logged, when
    that cannot be done: the caller then does not write, as when a write
    fails."""
    try:
        record_archive.keep_previous(
            path, payload, what="regime_state",
            archive_file=record_archive.dropped_log_for(path, path.parent))
        return True
    except (OSError, ValueError) as exc:
        logger.error("[RegimeState] Archive failed for %s; state not written: %s", path, exc)
        return False


def _today_ist() -> str:
    """Today's date in IST, ISO (a seam: tests answer it)."""
    from core.intelligence.rl.nse_calendar import now_ist
    return now_ist().date().isoformat()


def _iso_day(value: str | None) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _why_held(path: Path, current: RegimeState | None, day: str) -> str:
    """`why_not_moved` for a state already read from `path` (None: none)."""
    asked, today = _iso_day(day), _iso_day(_today_ist())
    if asked is None or today is None:
        return ""
    if asked > today:
        return f"{day} is after today ({today.isoformat()})"
    if current is None:
        return ""
    last = _iso_day(_read_last_update(path) or current.since)
    if last is None or last > today:
        return ""
    if asked < last:
        return (f"{day} is older than the market regime's last update "
                f"({last.isoformat()})")
    return ""


def why_not_moved(day: str) -> str:
    """Why a review of `day` (ISO date) leaves the market-wide state as it is
    (FIX-044), "" when it may move it: "2026-12-01 is older than the market
    regime's last update (2026-12-09)", or "2026-12-20 is after today
    (2026-12-05)". A stored last update after today does not count (written
    before FIX-044 by a hand run; the next real day replaces it). Read-only,
    never raises: a day or a stored date that does not parse holds nothing
    back."""
    try:
        path = _state_path()
        return _why_held(path, _read_state(path), day)
    except Exception as exc:
        logger.error("[RegimeState] why_not_moved failed for %s: %s", day, exc)
        return ""


def _write_state(path: Path, state: RegimeState) -> None:
    """Atomically persist state. Logs and swallows any error (never raises)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not _kept(path, asdict(state)):
            return
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(state), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except Exception as exc:
        logger.error("[RegimeState] Failed to persist state to %s: %s", path, exc)


def update_sticky_regime(detected_label: str, today: str) -> RegimeState:
    """
    Update (and persist) the market-wide sticky regime state given today's
    raw RegimeDetector label.

    Parameters
    ----------
    detected_label : raw label from RegimeDetector.detect() (e.g. "MACRO_CRISIS")
    today : ISO date string "YYYY-MM-DD" for the current detection

    Returns
    -------
    The (possibly updated) RegimeState. Never raises.

    Behavior
    --------
    - RL_REGIME_STICKY_ENABLED == False: returns RegimeState(detected_label,
      today, 0) WITHOUT reading or writing any file (raw pass-through).
    - No/corrupt state file: start fresh — RegimeState(detected_label, today, 0),
      persisted.
    - detected severity > current sticky severity: enter the new (severer)
      label immediately, since=today, calm_streak=0.
    - detected severity >= current sticky severity (re-detection at same or
      higher severity, including equal severe label again): calm_streak
      resets to 0; label/since unchanged (unless strictly severer, handled
      above).
    - detected severity < current sticky severity (milder detection):
      calm_streak increments by 1 (once per distinct `today`); if calm_streak
      reaches RL_REGIME_CALM_DAYS, exit to the milder detected label
      (since=today, calm_streak=0).
    - Same-day repeat calls (same `today` as the persisted state's last
      update) are idempotent: state is returned unchanged without
      incrementing calm_streak again or re-writing the file. A state written
      fresh (no `_last_update` marker yet) counts as updated for the day it
      was entered (`since`). A day `record_unavailable_day` marked is not yet
      updated: the first call for it applies the transition and clears the
      mark.
    - FIX-044: a day older than the stored last update, or after today
      (IST), changes nothing (`why_not_moved`): no write, the stored state
      returned (with none stored, the detected label, not written).
    """
    try:
        if not getattr(settings, "RL_REGIME_STICKY_ENABLED", True):
            return RegimeState(label=detected_label, since=today, calm_streak=0)

        path = _state_path()
        current = _read_state(path)

        held = _why_held(path, current, today)
        if held:
            logger.info("[RegimeState] %s: the market regime is not moved", held)
            return current if current is not None else RegimeState(
                label=detected_label, since=today, calm_streak=0)

        if current is None:
            fresh = RegimeState(label=detected_label, since=today, calm_streak=0)
            _write_state(path, fresh)
            return fresh

        # Same-day idempotence: if this state was already updated for `today`,
        # return it unchanged. We track the last-processed date via a
        # sentinel stored alongside calm_streak bookkeeping — but RegimeState
        # itself has no "last_detected_date" field per spec, so we detect
        # same-day repeats by comparing `since` only when the label hasn't
        # moved AND the persisted file was written by THIS function for
        # `today` already. To keep this robust and simple, we persist an
        # internal `_last_update` marker in the JSON (not part of the
        # dataclass contract) so repeat calls for the same date are no-ops.
        if _established_for(path, current, today):
            return current

        detected_sev = severity(detected_label)
        current_sev = severity(current.label)

        if detected_sev > current_sev:
            # Enter the severer regime immediately.
            new_state = RegimeState(label=detected_label, since=today, calm_streak=0)
        elif detected_sev >= current_sev:
            # Same-severity re-detection (incl. severe re-detection at the
            # same level): reset calm streak, keep label/since.
            new_state = RegimeState(label=current.label, since=current.since, calm_streak=0)
        else:
            # Milder detection than the sticky label.
            new_streak = current.calm_streak + 1
            calm_days = int(getattr(settings, "RL_REGIME_CALM_DAYS", 3))
            if new_streak >= calm_days:
                new_state = RegimeState(label=detected_label, since=today, calm_streak=0)
            else:
                new_state = RegimeState(label=current.label, since=current.since, calm_streak=new_streak)

        _write_state_with_marker(path, new_state, today)
        return new_state
    except Exception as exc:
        logger.error("[RegimeState] update_sticky_regime failed, passthrough: %s", exc)
        return RegimeState(label=detected_label, since=today, calm_streak=0)


def record_unavailable_day(today: str, why: str, floor_label: str = "") -> RegimeState | None:
    """Record `today` (ISO date) as a day whose label the live inputs do not
    establish (FIX-023): `why` says which inputs did not answer, or that the
    detector failed; `floor_label` is the label the inputs that answered
    establish on their own ("" when none).

    Returns the sticky state, or None when there is none to carry (the sticky
    layer off, or no readable state: nothing is written, and the caller keeps
    the raw label). Never raises.

    - The day is already established (`_established_for`: updated for
      `today`, or written fresh on it, and not marked): no-op. Example (FIX-024):
      with no state file, Friday's first review writes a fresh NORMAL; a later
      review the same day that finds India VIX empty leaves Friday NORMAL.
    - Otherwise the state is kept, except that a `floor_label` severer than
      the sticky label is entered (since=today, calm_streak=0). calm_streak is
      neither incremented nor reset. The day is marked unavailable with `why`.
    - FIX-044: a day older than the stored last update, or after today
      (IST), changes nothing (`why_not_moved`): no write, the stored state
      returned.
    """
    try:
        if not getattr(settings, "RL_REGIME_STICKY_ENABLED", True):
            return None
        path = _state_path()
        current = _read_state(path)
        if current is None:
            return None
        held = _why_held(path, current, today)
        if held:
            logger.info("[RegimeState] %s: the market regime is not moved", held)
            return current
        if _established_for(path, current, today):
            return current
        new_state = current
        if floor_label and severity(floor_label) > severity(current.label):
            new_state = RegimeState(label=floor_label, since=today, calm_streak=0)
        _write_state_with_marker(path, new_state, today, unavailable=why or "unavailable")
        return new_state
    except Exception as exc:
        logger.error("[RegimeState] record_unavailable_day failed: %s", exc)
        return None


def label_recorded_for(today: str) -> str | None:
    """The sticky label as updated for `today` (ISO date) by the daily review,
    or None when the state was not updated for that day (missing, corrupt,
    stale, or written for a later day) or the day was recorded unavailable
    (`record_unavailable_day`). Read-only. Idle-cash deployment
    (core/portfolio/deployment.py) buys only on a label of its own review day.

    A state written fresh (no `_last_update` marker yet) counts for the day it
    was entered (`since`)."""
    path = _state_path()
    state = _read_state(path)
    if state is None or not _established_for(path, state, today):
        return None
    return state.label


def label_read_on(day: str) -> tuple[str, str] | None:
    """(the sticky label the reviews of `day` took, why it is not established
    for that day, "" when it is), or None when the state's last update is
    another day, there is no readable state, or the sticky layer is off: a
    review then takes its own raw reading. Read-only. A guest book's review
    (FRESH-1) asks this in place of moving the market's state; a day recorded
    unavailable gives the label it kept, as the main book's reviews take it."""
    if not getattr(settings, "RL_REGIME_STICKY_ENABLED", True):
        return None
    path = _state_path()
    state = _read_state(path)
    if state is None or (_read_last_update(path) or state.since) != day:
        return None
    return state.label, _read_unavailable(path)


def unrecorded_reason(today: str) -> str:
    """Why `label_recorded_for(today)` is None, as the deployment record
    says it: "market regime unavailable for 2026-10-30: India VIX did not
    answer" for a day recorded unavailable, else "no market regime recorded
    for 2026-10-30"."""
    path = _state_path()
    why = _read_unavailable(path) if _read_last_update(path) == today else ""
    if why:
        return f"market regime unavailable for {today}: {why}"
    return f"no market regime recorded for {today}"


# ---------------------------------------------------------------------------
# Internal: same-day idempotence marker
# ---------------------------------------------------------------------------
# RegimeState (per spec) only has {label, since, calm_streak}. To make
# same-day repeat calls idempotent without changing the public dataclass, we
# persist one extra "_last_update" field in the JSON file and ignore it when
# constructing RegimeState from disk. A day recorded unavailable also carries
# "_unavailable" (why); it always describes the `_last_update` day.

def _read_marker(path: Path, key: str) -> str | None:
    try:
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        val = data.get(key)
        return str(val) if val is not None else None
    except Exception:  # swallow-ok: an unreadable marker reads as none; _read_state logs the corrupt file
        return None


def _read_last_update(path: Path) -> str | None:
    return _read_marker(path, "_last_update")


def _established_for(path: Path, state: RegimeState, today: str) -> bool:
    """Whether `state` (read from `path`) holds an established label for
    `today`: updated for that day, a state written fresh (no `_last_update`
    marker yet) counting for the day it was entered (`since`), and the day
    not marked unavailable. The one test `update_sticky_regime`,
    `record_unavailable_day` and `label_recorded_for` share (FIX-024)."""
    return (_read_last_update(path) or state.since) == today and not _read_unavailable(path)


def _read_unavailable(path: Path) -> str:
    return _read_marker(path, "_unavailable") or ""


def _write_state_with_marker(path: Path, state: RegimeState, today: str,
                             unavailable: str = "") -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(state)
        payload["_last_update"] = today
        if unavailable:
            payload["_unavailable"] = unavailable
        if not _kept(path, payload):
            return
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except Exception as exc:
        logger.error("[RegimeState] Failed to persist state to %s: %s", path, exc)
