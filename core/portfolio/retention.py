"""
core/portfolio/retention.py
===========================
Atlas C9 — nightly retention / prune (design spec §7).

Keeps the user-plane stores bounded. Every cap is a `cfg()` tunable; a None cap
means keep-all (skip that prune). `user_advice` and `feedback_events` are kept
indefinitely by default (they are the learning ledger). Each prune is
independently hot-path safe — one failure logs and is skipped, never aborting
the nightly lane. Dormant no-op unless ATLAS_ENABLED (wired as scheduler Job 18).

LOG-2 step B: the verdict and outbox rows a cap removes, and a dead message's
text before it is cleared, are first copied to `ticker_verdicts_archive` and
`outbox_archive` in atlas.db, in the same transaction
(services/data/stores/record_archive.py). No reader of these records opens
the archives (the watchdog reads only the last delivery time from
`outbox_archive`, FIX-057), so every reader sees what it saw before; when a copy fails, nothing is removed.
`outbox_archive` names the account: `delete_user_completely` erases it.

LOG-2 step C: the value-history lines the cap drops (older points, and lines
that cannot be read) are first appended, as they were, to
`<account>/archive/value_history.jsonl`; when that fails the file is not
trimmed. It sits in the account's folder, so account deletion erases it.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from backend.shared.config.settings.loader import cfg
from services.data.stores import atlas_store, record_archive

logger = logging.getLogger(__name__)


# -- cap resolvers (monkeypatchable seams) -----------------------------------

def _verdicts_cap_days():
    return cfg("atlas.retention.ticker_verdicts_days", fallback=400)


def _outbox_cap_days():
    return cfg("delivery.outbox_retention_days", fallback=30)


def _dead_letter_cap_days():
    return cfg("delivery.outbox_dead_letter_retention_days", fallback=180)


def _value_history_cap():
    return cfg("atlas.retention.value_history_cap", fallback=400)


# -- individual prunes -------------------------------------------------------

def _in_transaction(conn, work) -> int:
    """Run `work(conn)` under atlas_store's lock and commit it, or roll all of
    it back and re-raise: a copy that fails leaves every row where it was."""
    with atlas_store._lock:
        try:
            result = work(conn)
            conn.commit()
            return result
        except Exception:
            conn.rollback()
            raise


def _prune_ticker_verdicts() -> int:
    """Move ticker_verdicts older than the cap (by as_of_date) to
    ticker_verdicts_archive. Returns rows moved."""
    days = _verdicts_cap_days()
    if not days or int(days) <= 0:
        return 0                                       # keep-all
    cutoff = (date.today() - timedelta(days=int(days))).isoformat()

    def work(conn) -> int:
        keys = conn.execute("SELECT rowid FROM ticker_verdicts WHERE as_of_date < ?",
                            (cutoff,)).fetchall()
        return record_archive.move_rows(
            conn, "ticker_verdicts", [k[0] for k in keys], key="rowid",
            reason=f"older_than_{int(days)}d",
            delete_sql="DELETE FROM ticker_verdicts WHERE rowid IN ({marks})")

    return _in_transaction(atlas_store._get_conn(), work)


def _prune_outbox() -> int:
    """Move delivered outbox rows older than the outbox cap to outbox_archive.
    Queued/sending rows are never pruned regardless of age. Returns rows moved.

    SA-006: dead letters are the delivery history, so they outlive delivered
    rows. At the outbox cap only a dead row's payload is cleared (the message
    content is private and stale by then; LOG-2 step B copies it to the archive
    first); the row — channel, kind, attempts, last_error — stays until the
    dead-letter cap, then moves to the archive too."""
    removed = 0
    now = datetime.now(timezone.utc)
    conn = atlas_store._get_conn()
    days = _outbox_cap_days()
    if days and int(days) > 0:
        cutoff = (now - timedelta(days=int(days))).isoformat(timespec="seconds")

        def delivered(conn) -> int:
            ids = [r[0] for r in conn.execute(
                "SELECT id FROM outbox WHERE status='delivered' AND created_at < ?",
                (cutoff,))]
            moved = record_archive.move_rows(
                conn, "outbox", ids, reason=f"delivered_older_than_{int(days)}d",
                delete_sql="DELETE FROM outbox WHERE id IN ({marks})")
            # A dead row's text is copied, with the row as it stands, before
            # it is cleared; the row itself stays until the dead-letter cap.
            stamp = record_archive.now_iso()
            columns = ", ".join(record_archive.ensure_archive_table(conn, "outbox"))
            copied = conn.execute(
                f"INSERT INTO outbox_archive (archived_at, archive_reason, {columns})"
                f" SELECT ?, ?, {columns} FROM outbox WHERE status='dead'"
                " AND created_at < ? AND payload_ref != '{}'",
                (stamp, f"dead_text_cleared_after_{int(days)}d", cutoff)).rowcount
            cleared = conn.execute(
                "UPDATE outbox SET payload_ref='{}' WHERE status='dead'"
                " AND created_at < ? AND payload_ref != '{}'", (cutoff,)).rowcount
            if copied != cleared:
                raise record_archive.ArchiveError(
                    f"outbox: {copied} dead texts copied but {cleared} cleared")
            return moved

        removed += _in_transaction(conn, delivered)
    dead_days = _dead_letter_cap_days()
    if dead_days and int(dead_days) > 0:
        cutoff = (now - timedelta(days=int(dead_days))).isoformat(timespec="seconds")

        def dead(conn) -> int:
            ids = [r[0] for r in conn.execute(
                "SELECT id FROM outbox WHERE status='dead' AND created_at < ?", (cutoff,))]
            return record_archive.move_rows(
                conn, "outbox", ids, reason=f"dead_older_than_{int(dead_days)}d",
                delete_sql="DELETE FROM outbox WHERE id IN ({marks})")

        removed += _in_transaction(conn, dead)
    return removed


def _kept_value_lines(lines: list[str], cap: int) -> list[str]:
    """The lines `_split_value_lines` keeps."""
    return _split_value_lines(lines, cap)[0]


def _split_value_lines(lines: list[str], cap: int) -> tuple[list[str], list[str]]:
    """(kept, dropped). Kept: the last `cap` lines, plus every older point the Nifty comparison
    dates its deposits by (core/portfolio/results.py, SA-051): the first
    point with a capital_in, and each point whose capital_in differs from the
    point before it. A deposit then keeps its own date and amount however
    long the history grows; without them the first kept point's capital_in
    would read as an opening deposit on a later day. Dropped: every other
    line, in file order, blank ones left out (LOG-2 step C archives them)."""
    tail = len(lines) - cap
    if tail <= 0:
        return lines, []
    kept: list[str] = []
    dropped: list[str] = []
    previous = None
    for i, line in enumerate(lines):
        if i >= tail:
            kept.append(line)
            continue
        try:
            point = json.loads(line)
        except ValueError:
            point = None
        capital = point.get("capital_in") if isinstance(point, dict) else None
        if (not isinstance(point, dict)
                or not isinstance(point.get("total_equity"), (int, float))
                or not isinstance(capital, (int, float))):
            if line.strip():
                dropped.append(line)
            continue
        if previous is None or abs(float(capital) - previous) > 0.005:
            kept.append(line)
        else:
            dropped.append(line)
        previous = float(capital)
    return kept, dropped


def _prune_value_history() -> int:
    """Truncate every user's value_history.jsonl to the last `cap` points and
    the older points where capital_in changed (atomic), after appending the
    lines it drops to the account's archive/value_history.jsonl (LOG-2 step C;
    a file whose lines cannot be archived is left whole). Returns the number
    of files trimmed."""
    cap = _value_history_cap()
    if not cap or int(cap) <= 0:
        return 0
    cap = int(cap)
    from core.config import settings
    from core.utils.atomic_io import atomic_write_text
    root = Path(settings.PORTFOLIO_DATA_DIR)
    if not root.is_dir():
        return 0
    trimmed = 0
    for vh in root.glob("*/value_history.jsonl"):
        try:
            lines = vh.read_text(encoding="utf-8").splitlines()
            kept, dropped = _split_value_lines(lines, cap)
            if len(kept) < len(lines):
                record_archive.append_lines(vh.parent / "archive" / "value_history.jsonl",
                                            dropped)
                atomic_write_text(vh, "\n".join(kept) + "\n")
                trimmed += 1
        except Exception as exc:
            logger.warning("[retention] value_history trim failed for %s (non-fatal): %s",
                           vh, exc)
    return trimmed


def _prune_sessions() -> int:
    """Sweep expired auth sessions (idempotent with the startup sweep). Returns rows removed."""
    from services.data.stores.user_store import sweep_expired_sessions
    return sweep_expired_sessions()


# -- lane orchestration ------------------------------------------------------

def run_retention() -> dict:
    """Nightly retention sweep. Dormant no-op unless ATLAS_ENABLED. Each prune is
    guarded independently so one failure never aborts the lane. Never raises."""
    if not atlas_store.enabled():
        return {"skipped": "atlas_disabled"}
    summary: dict = {}
    for name, fn in (("ticker_verdicts", _prune_ticker_verdicts),
                     ("outbox", _prune_outbox),
                     ("value_history", _prune_value_history),
                     ("sessions", _prune_sessions)):
        try:
            summary[name] = fn()
        except Exception as exc:
            logger.warning("[retention] %s prune failed (non-fatal): %s", name, exc)
            summary[name] = "error"
    logger.info("[retention] nightly prune: %s", summary)
    return summary
