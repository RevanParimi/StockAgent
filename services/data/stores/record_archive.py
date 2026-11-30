"""
services/data/stores/record_archive.py
======================================
LOG-2 step B: a record that a retention rule removes is archived first.

The owner's word (29 Nov 2026): "lets make sure we are not deleting any logs or
data". The rules that used to delete records keep their limits, so every
reader sees exactly what it saw before; what they remove now goes to an
archive the readers never open. When the archive cannot be written, nothing
is removed. The inventory is docs/modules/DELETIONS.md.

Two shapes:

* **Rows** (`move_rows`): the rows are copied into `<table>_archive` in the
  same SQLite file and the same transaction as their delete. The archive has
  every column of its table (a column the table gains later is added to the
  archive on the next move) plus `archive_id`, `archived_at` and
  `archive_reason`, and none of the table's keys or checks: a row is kept as
  it was. The caller passes its own delete SQL as a literal, so the deletions
  guard (scripts/ci/check_deletions.py) still sees which table each one
  removes from.
* **Files and folders** (`move_into_archive`): renamed into a folder under
  `data/archive/`, on the same volume, without writing over anything there.
  `data/archive/` is outside every folder a reader or an evaluator walks
  (data/predictions, data/rl, data/macro_news), and inside the nightly backup
  (services/data/backup.py leaves out only its listed cache folders).

Erasure is separate: an archive that holds an account's data is erased with
the account (services/data/stores/atlas_store.py `delete_user_completely`).
"""
from __future__ import annotations

import logging
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

logger = logging.getLogger(__name__)

ARCHIVE_DIR_NAME = "archive"
ARCHIVE_SUFFIX = "_archive"
# SQLite allows 999 bound values in older builds; a chunk stays well under it.
_CHUNK = 400
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class ArchiveError(RuntimeError):
    """The rows could not be archived as they were removed; nothing was removed."""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ident(name: str) -> str:
    if not _IDENT.match(name or ""):
        raise ArchiveError(f"not a plain SQL name: {name!r}")
    return name


def _chunks(ids: Sequence) -> list[list]:
    items = list(ids)
    return [items[i:i + _CHUNK] for i in range(0, len(items), _CHUNK)]


def _marks(chunk: Sequence) -> str:
    return ",".join("?" * len(chunk))


def _columns(conn: sqlite3.Connection, table: str) -> list[tuple[str, str]]:
    """(name, declared type) of every column of `table`, in order."""
    return [(row[1], row[2] or "") for row in conn.execute(f"PRAGMA table_info({table})")]


def ensure_archive_table(conn: sqlite3.Connection, table: str) -> list[str]:
    """Create `<table>_archive` when it is missing, add any column of `table`
    it lacks, and return the column names of `table` (what a move copies)."""
    table = _ident(table)
    archive = _ident(table + ARCHIVE_SUFFIX)
    source = _columns(conn, table)
    if not source:
        raise ArchiveError(f"table {table} not found")
    for name, _ in source:
        _ident(name)
    have = {name for name, _ in _columns(conn, archive)}
    if not have:
        cols = ", ".join(f"{name} {decl}".strip() for name, decl in source)
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS {archive} ("
            "archive_id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "archived_at TEXT NOT NULL, archive_reason TEXT NOT NULL, "
            f"{cols})")
    else:
        for name, decl in source:
            if name not in have:
                conn.execute(f"ALTER TABLE {archive} ADD COLUMN {name} {decl}".rstrip())
    return [name for name, _ in source]


def move_rows(conn: sqlite3.Connection, table: str, ids: Sequence, *, delete_sql: str,
              reason: str, key: str = "id", archived_at: str | None = None) -> int:
    """Copy the rows of `table` whose `key` is in `ids` into `<table>_archive`,
    then run `delete_sql` on them, in the caller's open transaction. Returns
    the number of rows moved.

    `delete_sql` is the caller's literal, with `{marks}` where the ids go, for
    example ``"DELETE FROM chat_turns WHERE id IN ({marks})"``. Raises
    ArchiveError (the caller rolls back, so nothing is removed) when the copy
    fails or when the rows copied and the rows deleted differ. The caller
    commits."""
    key = _ident(key)
    if not ids:
        return 0
    # The caller's delete must remove from this table, by these ids.
    if [w.upper() for w in delete_sql.split()[:2]] != ["DELETE", "FROM"] \
            or delete_sql.split()[2:3] != [table] or "{marks}" not in delete_sql:
        raise ArchiveError(f"delete_sql must remove from {table} by {{marks}}")
    stamp = archived_at or now_iso()
    try:
        columns = ensure_archive_table(conn, table)
        names = ", ".join(columns)
        copied = deleted = 0
        for chunk in _chunks(ids):
            copied += conn.execute(
                f"INSERT INTO {table}{ARCHIVE_SUFFIX} (archived_at, archive_reason, {names}) "
                f"SELECT ?, ?, {names} FROM {table} WHERE {key} IN ({_marks(chunk)})",
                (stamp, reason, *chunk)).rowcount
            deleted += conn.execute(delete_sql.format(marks=_marks(chunk)), chunk).rowcount
    except sqlite3.Error as exc:
        raise ArchiveError(f"{table}: {type(exc).__name__}: {exc}") from exc
    if copied != deleted:
        raise ArchiveError(f"{table}: {copied} rows copied but {deleted} deleted")
    return deleted


def archive_dir_for(folder: Path) -> Path:
    """data/<name> -> data/archive/<name>: the archive beside the data folder
    it keeps, outside every folder a reader walks."""
    folder = Path(folder)
    return folder.parent / ARCHIVE_DIR_NAME / folder.name


def _free_target(dest_dir: Path, name: str) -> Path:
    """`dest_dir/name`, or `name` with .2, .3 … before its suffix, the first
    that does not exist."""
    target = dest_dir / name
    if not target.exists():
        return target
    stem, dot, ext = name.partition(".")
    for n in range(2, 10_000):
        target = dest_dir / (f"{stem}.{n}.{ext}" if dot else f"{name}.{n}")
        if not target.exists():
            return target
    raise FileExistsError(f"no free name for {name} in {dest_dir}")


def move_into_archive(src: Path, dest_dir: Path, name: str | None = None) -> Path:
    """Rename the file or folder `src` into `dest_dir` (as `name`, default its
    own name) without writing over anything there, and return where it went.
    Raises OSError when it cannot be moved; `src` then stays where it was.
    `dest_dir` must be on the same volume (a rename, never a copy and delete)."""
    src, dest_dir = Path(src), Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = _free_target(dest_dir, name or src.name)
    os.rename(src, target)
    return target
