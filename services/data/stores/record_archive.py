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

* **What a rewrite drops** (LOG-2 step C, `append_lines`, `dropped`,
  `keep_dropped`): a trim that rewrites a record file with less in it first
  appends what it drops to a JSON-lines file under an archive folder; when
  that append fails, the file is not rewritten.

* **What a save writing over a record replaces** (LOG-2 step C2,
  `keep_previous`, `keyed`, `copy_rows`): the same comparison, before a save
  writes over a record file (a portfolio, an envelope, the regime, a
  setting), into the same path under data/archive/ (`archive_file_for`); a
  row about to be replaced is copied into `<table>_archive` first. When that
  fails, nothing is written.

Erasure is separate: an archive that holds an account's data is erased with
the account (services/data/stores/atlas_store.py `delete_user_completely`).
"""
from __future__ import annotations

import json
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


# -- LOG-2 step C: what a rewrite drops -------------------------------------
#
# A trim rewrites a record file with less in it (a ledger's oldest lines, a
# dossier's oldest observations, a replaced thesis). Before the rewrite, what
# it drops is appended to a JSON-lines archive file; when that append fails,
# the caller does not rewrite, so nothing is lost. Readers never open the
# archive files, so what each sees is unchanged.

_EMPTY = (None, "", [], {})


def append_lines(path: Path, lines: Sequence[str]) -> int:
    """Append `lines` (one record each, without a newline) to the archive file
    `path`, flushed to disk before returning. Returns the number appended.
    Raises OSError when it cannot write them; the caller then removes nothing.
    A last line left without its newline (a crash mid-append) is ended first,
    so two records never share a line."""
    items = [str(line) for line in lines]
    if not items:
        return 0
    if any("\n" in line or "\r" in line for line in items):
        raise ValueError("an archive line cannot hold a line break")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as fh:
        fh.seek(0, os.SEEK_END)
        lead = b""
        if fh.tell() > 0:
            fh.seek(-1, os.SEEK_END)
            if fh.read(1) != b"\n":
                lead = b"\n"
            fh.seek(0, os.SEEK_END)
        fh.write(lead + "".join(line + "\n" for line in items).encode("utf-8"))
        fh.flush()
        os.fsync(fh.fileno())
    return len(items)


def _canon(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def dropped(old, new):
    """What `old` holds that `new` does not, or None when nothing is dropped.

    Dicts compare key by key; lists item by item, as a multiset (an item whose
    fields changed counts as its old version dropped); anything else by
    value, so a replaced text or number returns the old one. Empty values
    (None, "", [], {}) hold nothing to keep."""
    if old in _EMPTY:
        return None
    if isinstance(old, dict) and isinstance(new, dict):
        out = {}
        for key, value in old.items():
            if key in new:
                gone = dropped(value, new[key])
            else:
                gone = None if value in _EMPTY else value
            if gone is not None:
                out[key] = gone
        return out or None
    if isinstance(old, list) and isinstance(new, list):
        left: dict[str, int] = {}
        for item in new:
            c = _canon(item)
            left[c] = left.get(c, 0) + 1
        gone = []
        for item in old:
            c = _canon(item)
            if left.get(c, 0) > 0:
                left[c] -= 1
            elif item not in _EMPTY:
                gone.append(item)
        return gone or None
    return None if _canon(old) == _canon(new) else old


def keep_dropped(path: Path, old, new, *, what: str, reason: str,
                 ignore: Sequence[str] = (), archived_at: str | None = None) -> bool:
    """Append one line to the archive file `path` holding what `old` has that
    `new` lacks (`dropped`), leaving out the top-level keys in `ignore`
    (bookkeeping such as a save stamp). Returns True when a line was written,
    False when nothing was dropped. Raises OSError when the line cannot be
    written; the caller then keeps `old` as it is."""
    if isinstance(old, dict) and ignore:
        old = {k: v for k, v in old.items() if k not in set(ignore)}
    gone = dropped(old, new)
    if gone is None:
        return False
    record = {"archived_at": archived_at or now_iso(), "what": what,
              "reason": reason, "dropped": gone}
    append_lines(path, [json.dumps(record, ensure_ascii=False, default=str)])
    return True


def dropped_log_for(path: Path, data_root: Path) -> Path:
    """The archive file that keeps what rewrites of `path` drop:
    data/<area>/<sub>/<name>.json -> data/archive/<area>/<sub>/<name>.dropped.jsonl,
    where `data_root` is data/<area> (the folder the readers walk)."""
    path, data_root = Path(path), Path(data_root)
    rel = path.relative_to(data_root)
    return archive_dir_for(data_root) / rel.parent / f"{path.stem}.dropped.jsonl"


def keep_before_rewrite(path: Path, archive_file: Path, new, *, what: str, reason: str,
                        ignore: Sequence[str] = (), project=None) -> None:
    """Call before the JSON record file `path` is rewritten with `new`.

    What its current content holds that `new` lacks is appended to
    `archive_file` (`keep_dropped`; `project(old, new)`, when given, narrows
    both to the parts a trim cuts). A file that is there but cannot be read
    as JSON is moved beside the archive file as `<name>.unreadable-<UTC
    time>`, so the rewrite writes over nothing. Raises OSError when either
    cannot be done; the caller then does not rewrite."""
    path, archive_file = Path(path), Path(archive_file)
    if not path.exists():
        return
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:                       # not JSON, or not UTF-8
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        aside = move_into_archive(path, archive_file.parent,
                                  name=f"{path.name}.unreadable-{stamp}")
        logger.error("[record_archive] %s could not be read; moved to %s before it is"
                     " written again", path, aside)
        return
    # Compared as the file will hold it (tuples become lists, dates text).
    new = json.loads(json.dumps(new, ensure_ascii=False, default=str))
    if project is not None:
        old, new = project(old, new)
    keep_dropped(archive_file, old, new, what=what, reason=reason, ignore=ignore)


# -- LOG-2 step C2: files overwritten in place ------------------------------
#
# A record file that a save replaces (a settings file, a portfolio, a day's
# screen, a forecast envelope) keeps what its old version held that the new
# one does not, with the same comparison and the same rule: when the archive
# cannot be written, the file is not written either.

DATA_DIR = Path("data")


def archive_file_for(path: Path, data_dir: Path | None = None) -> Path:
    """Where `keep_previous` keeps what rewrites of `path` drop: the same path
    under data/archive/ (data/<rel>/<name>.json ->
    data/archive/<rel>/<name>.dropped.jsonl). A file outside the data folder
    (a test's temporary folder) keeps it beside itself, in <folder>/archive/."""
    path = Path(path)
    root = Path(data_dir if data_dir is not None else DATA_DIR)
    try:
        rel = path.resolve().relative_to(root.resolve())
    except ValueError:
        return path.parent / ARCHIVE_DIR_NAME / f"{path.stem}.dropped.jsonl"
    return root / ARCHIVE_DIR_NAME / rel.parent / f"{path.stem}.dropped.jsonl"


def keep_previous(path: Path, new, *, what: str, reason: str = "replaced_by_save",
                  ignore: Sequence[str] = (), project=None,
                  archive_file: Path | None = None) -> None:
    """Call before the JSON record file `path` is overwritten with `new`: what
    its old version held that `new` does not is appended to `archive_file`
    (default `archive_file_for(path)`), and an unreadable file is moved
    aside (`keep_before_rewrite`). Raises OSError (or ValueError) when that
    cannot be done; the caller then does not write."""
    keep_before_rewrite(path, archive_file or archive_file_for(path), new, what=what,
                        reason=reason, ignore=ignore, project=project)


def keyed(items, key: str) -> dict:
    """A list of records as a dict by `key`, so a comparison keeps the fields
    of a record that changed rather than the whole record. A second record
    with the same key is `<key>#2`, a third `#3`, in list order; a record
    that is not a dict, or has no key, is kept under `#<position>`."""
    out: dict[str, object] = {}
    seen: dict[str, int] = {}
    for n, item in enumerate(items if isinstance(items, list) else []):
        if isinstance(item, dict) and item.get(key) not in (None, ""):
            k = str(item.get(key))
            seen[k] = seen.get(k, 0) + 1
            out[k if seen[k] == 1 else f"{k}#{seen[k]}"] = item
        else:
            out[f"#{n}"] = item
    return out


def copy_rows(conn: sqlite3.Connection, table: str, *, where: str, params: Sequence,
              reason: str, archived_at: str | None = None) -> int:
    """Copy the rows of `table` matching `where` (the caller's literal, with
    ? placeholders) into `<table>_archive`, in the caller's open
    transaction, before the caller replaces them. Returns the number copied.
    Raises ArchiveError when the copy fails; the caller then rolls back and
    replaces nothing."""
    table = _ident(table)
    try:
        columns = ensure_archive_table(conn, table)
        names = ", ".join(columns)
        return conn.execute(
            f"INSERT INTO {table}{ARCHIVE_SUFFIX} (archived_at, archive_reason, {names}) "
            f"SELECT ?, ?, {names} FROM {table} WHERE {where}",
            (archived_at or now_iso(), reason, *params)).rowcount
    except sqlite3.Error as exc:
        raise ArchiveError(f"{table}: {type(exc).__name__}: {exc}") from exc
