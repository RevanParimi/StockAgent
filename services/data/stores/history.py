"""
services/data/stores/history.py
===============================
DATA-3: the closed months of a run log, or of a table of telemetry.db, live in
the bucket, 90 days stay close by, and one reader sees both as one unbroken
history.

Every night, after the backup (`run`, called by the 23:30 job):

1. **Archive.** Each closed month's files that are not in the bucket yet become
   one Parquet object (zstd), encrypted like the backup. It is fetched back and
   every file in it must come out with the same rows, size and hash as on the
   volume. Only then is it written into the index, data/archive/history/.
2. **Roll.** In a new month, `search_shadow.jsonl` is renamed to
   `search_shadow.2026-12.jsonl`; the next row starts a new file. A rename
   loses nothing: a writer opens the file by name for each row, and one that
   had it open ends its row in the renamed file. That file is archived the
   night after, so such a row is in it.
   A month's file holds the rows up to the roll, so its first day too.
3. **Leave the volume.** A month whose last row is older than
   `history.volume_days` goes from the volume when: tonight's backup is
   confirmed off-site; every day in it is counted in metrics.db (stores with a
   card there); and the bucket's copy, fetched again, still equals the files on
   the volume, byte for byte. Any doubt removes nothing and is named.

The object keeps each line as it was written, not its fields, so what comes
back is the same bytes whatever shape the rows had. Nothing here deletes from
the bucket.

**A table** (step 2) has no file to rename. Once every day of a month is older
than `history.volume_days`, its rows are written out as such a file, one line a
row, and archived the same way; they then leave the table under the same three
conditions, all in one transaction that first makes the lines again and
compares them. A row that comes later for that month gets an object of its own.
The index names the runs of each month, since a run's id is used again weeks
later (the reason judge, core/audit/reasons.py).
A row whose time cannot be read stays in the table. SQLite uses the freed pages
again, so the database stops growing and does not shrink.

`history(name, start, end)` reads a store over any days, from the volume and
the bucket. When the bucket is needed and does not answer it raises: a shorter
history is never passed off as the whole.

No store that names an account is in MOVED, and a row with such a field is
refused.
"""
from __future__ import annotations

import glob
import hashlib
import heapq
import json
import logging
import re
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from core.utils.atomic_io import atomic_write_json
from services.data.stores import metrics_store
from services.data.stores.console_archive import logs_dir

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
DATA_DIR = Path("data")
FORMAT = "stockagent-history/1"
MIN_VOLUME_DAYS = 30          # a smaller setting is taken for a slip
STATUS_NAME = "status.json"
_BATCH_ROWS = 1000
_BATCH_BYTES = 8_000_000
_PERSONAL = ("user_id", "user", "email", "account", "account_id")


class HistoryError(RuntimeError):
    """A month could not be archived, checked or read. Nothing was removed."""


@dataclass(frozen=True)
class Moved:
    name: str
    folder: str                 # "logs", a folder under data/, or "telemetry.db"
    live: str                   # the live file, a pattern for several, or the table
    when: str | None            # the field that dates a row; None: text, dated by its file's last write
    counted_by: str | None = None      # its card in metrics_cards.py

    @property
    def is_table(self) -> bool:
        return self.folder == "telemetry.db"


MOVED: tuple[Moved, ...] = (
    Moved("search_shadow", "logs", "search_shadow.jsonl", "time", "search_shadow"),
    Moved("analysis_rich", "logs", "analysis_rich.jsonl", "ts", "analyses"),
    Moved("reported_financials", "logs", "reported_financials.jsonl", "time", "reported_financials"),
    Moved("agent_calls", "logs", "agent_calls.jsonl", "ts", "agent_calls"),
    Moved("api_usage_events", "logs", "api_usage_events.jsonl", "timestamp", "api_usage_events"),
    Moved("data_health", "logs", "data_health.jsonl", "ts"),
    Moved("decision_gate", "logs", "decision_gate.jsonl", "ts"),
    Moved("analysis_readable", "logs", "analysis_readable.log", None),
    Moved("prediction_versions", "archive/predictions", "**/*.dropped.jsonl", "archived_at"),
    Moved("request_attempts", "telemetry.db", "request_attempts", "ts", "request_attempts"),
)


def store(name: str) -> Moved:
    for moved in MOVED:
        if moved.name == name:
            return moved
    raise HistoryError(f"no store {name!r} (known: {', '.join(m.name for m in MOVED)})")


# -- files on the volume ------------------------------------------------------------------

def _folder(moved: Moved, data_dir: Path) -> Path:
    return logs_dir() if moved.folder == "logs" else data_dir / moved.folder


def month_file(live: Path, month: str) -> Path:
    """search_shadow.jsonl, 2026-12 -> search_shadow.2026-12.jsonl"""
    return live.with_name(f"{live.stem}.{month}{live.suffix}")


def files_of(live: Path) -> list[Path]:
    """One run log's files on the volume: its months, oldest first, then the live one."""
    months = sorted(live.parent.glob(f"{glob.escape(live.stem)}.[0-9][0-9][0-9][0-9]-[0-9][0-9]{live.suffix}"))
    return months + ([live] if live.exists() else [])


_MONTH = re.compile(r"\.(\d{4}-\d{2})\.[a-z]+$")


def _month_files(moved: Moved, data_dir: Path) -> dict[str, Path]:
    """{path in the store's folder: file} of the store's closed months."""
    if moved.is_table:
        return {}
    folder = _folder(moved, data_dir)
    pattern = Path(moved.live)
    found = folder.glob(f"{pattern.parent.as_posix()}/{pattern.stem}.[0-9][0-9][0-9][0-9]-[0-9][0-9]{pattern.suffix}")
    return {p.relative_to(folder).as_posix(): p for p in sorted(found) if p.is_file()}


def _live_files(moved: Moved, data_dir: Path) -> dict[str, Path]:
    if moved.is_table:
        return {}
    folder = _folder(moved, data_dir)
    return {p.relative_to(folder).as_posix(): p for p in sorted(folder.glob(moved.live)) if p.is_file()}


def _month_of(rel: str) -> str:
    return _MONTH.search(rel).group(1)


def _row(line: bytes) -> dict | None:
    try:
        row = json.loads(line)
    except ValueError:                  # not JSON, or not UTF-8
        return None
    return row if isinstance(row, dict) else None


def _day(moved: Moved, row: dict | None) -> str | None:
    try:
        return metrics_store.ist_day(row[moved.when])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def _written_on(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, IST).date().isoformat()


def _first_day(moved: Moved, path: Path) -> str | None:
    if moved.when is None:
        return _written_on(path)
    with open(path, "rb") as stream:
        return next((day for line in stream if (day := _day(moved, _row(line)))), None)


def roll(data_dir: Path = DATA_DIR, *, today: date) -> list[str]:
    """Close last month's files. One with no row from before this month stays."""
    first = today.replace(day=1)
    month = f"{first - timedelta(days=1):%Y-%m}"
    rolled = []
    for moved in MOVED:
        known = _archived_files(moved, data_dir)
        for rel, live in _live_files(moved, data_dir).items():
            target = month_file(live, month)
            if target.exists() or target.relative_to(_folder(moved, data_dir)).as_posix() in known:
                continue
            day = _first_day(moved, live)
            if day is not None and day < first.isoformat():
                live.rename(target)
                rolled.append(rel)
    return rolled


# -- a table's rows ---------------------------------------------------------------------------

def _telemetry() -> Path:
    from core.config import settings
    return Path(settings.TELEMETRY_DB_PATH)


def _open_db(mode: str = "ro") -> sqlite3.Connection:
    """telemetry.db, never created here; a transaction starts only when asked."""
    return sqlite3.connect(f"{_telemetry().absolute().as_uri()}?mode={mode}", uri=True, timeout=10.0,
                           isolation_level=None)


def _table_rows(conn: sqlite3.Connection, moved: Moved, where: str, args: tuple) -> Iterator[tuple[str | None, dict]]:
    """(IST day, row) by id, the order written. A row comes without its NULLs, so
    a column added later changes no row from before it."""
    found = conn.execute(f"SELECT * FROM {moved.live} WHERE {where} ORDER BY id", args)
    names = [column[0] for column in found.description]
    for values in found:
        row = {name: value for name, value in zip(names, values) if value is not None}
        yield _day(moved, row), row


def _month_lines(conn: sqlite3.Connection, moved: Moved, month: str, ids: list[int]) -> Iterator[tuple[int, bytes]]:
    """(id, line) of the month's rows from the first to the last of `ids`."""
    for day, row in _table_rows(conn, moved, "id BETWEEN ? AND ?", tuple(ids)):
        if day is not None and day[:7] == month:
            yield row["id"], json.dumps(row, sort_keys=True).encode() + b"\n"


def _closed_months(conn: sqlite3.Connection, moved: Moved, before: date, entries: list[dict]) -> dict[str, list[int]]:
    """{month: [first id, last id]} of the rows of the days before `before` that
    are in no object yet."""
    known = [(e["month"], *e["ids"]) for e in entries if e["store"] == moved.name]
    found: dict[str, list[int]] = {}
    # Read a day further than asked: the day is the IST one, whatever zone a time was written in.
    for row_id, when in conn.execute(f"SELECT id, {moved.when} FROM {moved.live} WHERE {moved.when} < ? ORDER BY id",
                                     ((before + timedelta(days=1)).isoformat(),)):
        day = _day(moved, {moved.when: when})
        if day is None or day >= before.isoformat():
            continue
        if not any(month == day[:7] and first <= row_id <= last for month, first, last in known):
            found.setdefault(day[:7], [row_id, row_id])[1] = row_id
    return found


def _held(conn: sqlite3.Connection, moved: Moved, entry: dict) -> int:
    """How many of an object's rows are in the table. They leave all at once, so
    it is all or none, and a part only when an older telemetry.db was put back.
    A table made anew gives the same ids to other rows, so the month counts too."""
    days = (_day(moved, {moved.when: when}) for (when,) in conn.execute(
        f"SELECT {moved.when} FROM {moved.live} WHERE id BETWEEN ? AND ?", tuple(entry["ids"])))
    return sum(day is not None and day[:7] == entry["month"] for day in days)


def _still_in_table(moved: Moved, entry: dict) -> bool:
    with closing(_open_db()) as conn:
        return _held(conn, moved, entry) > 0


# -- the index: which month is in which object -----------------------------------------------

def _index_dir(data_dir: Path) -> Path:
    return data_dir / "archive" / "history"


def _index(data_dir: Path) -> list[dict]:
    """Every archived object's manifest, oldest month first. One that cannot be
    read raises: a month would be missing unseen."""
    found = []
    for path in sorted(_index_dir(data_dir).glob("stockagent-history-*.json")):
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
            if entry["format"] != FORMAT:
                raise ValueError(f"format {entry['format']!r}")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise HistoryError(f"{path.name} in the index cannot be read: {exc}") from exc
        found.append(entry)
    return sorted(found, key=lambda e: (e["month"], e["object"]))


def _archived_files(moved: Moved, data_dir: Path) -> set[str]:
    return {f["file"] for e in _index(data_dir) if e["store"] == moved.name for f in e["files"]}


def has_left(name: str, data_dir: Path = DATA_DIR) -> bool:
    """Whether months of the run log `name` (its live file) are in the bucket:
    with no file on the volume it has had no new row, and is not lost."""
    return any(_archived_files(m, data_dir) for m in MOVED if (m.folder, m.live) == ("logs", name))


# -- the bucket -------------------------------------------------------------------------------

def _bucket(data_dir: Path):
    """(the archive's own place in the backup's bucket, the key), or (None, None)
    when no bucket is set. Its names are apart from the backups', so their rota
    never sees them."""
    from services.data import offsite
    cfg = offsite.config_from_settings()
    if not cfg.target:
        return None, None
    cfg = replace(cfg, s3_prefix=cfg.s3_prefix.rstrip("/") + "/history/" if cfg.s3_prefix.strip("/") else "history/",
                  dir_path=str(Path(cfg.dir_path) / "history") if cfg.dir_path else "")
    return offsite.make_store(cfg, data_dir=data_dir), offsite.encryption_key(cfg)


def _schema():
    import pyarrow as pa
    return pa.schema([("file", pa.string()), ("line", pa.binary())])


def _write_parquet(moved: Moved, files: dict[str, Path], out: Path) -> list[dict]:
    """Every line of `files`, as written, into one Parquet file. Returns what
    each file held."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    schema, facts = _schema(), []
    with pq.ParquetWriter(out, schema, compression="zstd") as writer:
        for rel, path in files.items():
            digest, rows, size = hashlib.sha256(), 0, 0
            days: set[str] = set()
            batch: list[bytes] = []
            held = 0

            def flush() -> None:
                writer.write_table(pa.table({"file": [rel] * len(batch), "line": batch}, schema=schema))
                batch.clear()

            with open(path, "rb") as stream:
                for line in stream:
                    digest.update(line)
                    rows, size = rows + 1, size + len(line)
                    if moved.when is not None and (row := _row(line)) is not None:
                        named = [key for key in _PERSONAL if row.get(key)]
                        if named:
                            raise HistoryError(f"{rel} has a row with {named[0]!r}: a store that names "
                                               "an account is never archived")
                        if day := _day(moved, row):
                            days.add(day)
                    batch.append(line)
                    held += len(line)
                    if len(batch) >= _BATCH_ROWS or held >= _BATCH_BYTES:
                        flush()
                        held = 0
            if batch:
                flush()
            if not days:                    # text, or no row with a date: the day of its last write
                days.add(_written_on(path))
            facts.append({"file": rel, "rows": rows, "bytes": size, "sha256": digest.hexdigest(),
                          "first_day": min(days), "last_day": max(days)})
    return facts


def _lines_in(parquet: Path, wanted: set[str] | None = None) -> Iterator[tuple[str, bytes]]:
    import pyarrow.parquet as pq
    with pq.ParquetFile(parquet) as source:
        for batch in source.iter_batches(batch_size=_BATCH_ROWS):
            names, lines = batch.column("file").to_pylist(), batch.column("line").to_pylist()
            for name, line in zip(names, lines):
                if wanted is None or name in wanted:
                    yield name, line


def _facts_in(parquet: Path) -> dict[str, tuple[int, int, str]]:
    """{file: (rows, bytes, sha256)} of what the object really holds."""
    held: dict[str, list] = {}
    for name, line in _lines_in(parquet):
        fact = held.setdefault(name, [0, 0, hashlib.sha256()])
        fact[0] += 1
        fact[1] += len(line)
        fact[2].update(line)
    return {name: (rows, size, digest.hexdigest()) for name, (rows, size, digest) in held.items()}


def _fetch(bucket, key: bytes, entry: dict, folder: Path) -> Path:
    """One object, downloaded and decrypted; its bytes must be those its
    manifest names."""
    from services.data import offsite
    from services.data.backup import file_digest
    encrypted, plain = folder / (entry["object"] + offsite.ENC_SUFFIX), folder / entry["object"]
    bucket.get(encrypted.name, encrypted)
    got = file_digest(encrypted)
    want = entry["encrypted"]
    if (got["bytes"], got["sha256"]) != (want["bytes"], want["sha256"]):
        raise HistoryError(f"{entry['object']} came back from the bucket changed or cut short")
    offsite.decrypt_file(encrypted, plain, key)
    encrypted.unlink()
    return plain


def _check_copy(bucket, key: bytes, entry: dict, folder: Path) -> None:
    """The bucket's copy, fetched now, holds exactly the files its manifest names."""
    plain = _fetch(bucket, key, entry, folder)
    want = {f["file"]: (f["rows"], f["bytes"], f["sha256"]) for f in entry["files"] if f["rows"]}
    if _facts_in(plain) != want:
        raise HistoryError(f"{entry['object']}: the rows or the hash in the bucket are not the volume's")
    plain.unlink()


def _put(bucket, path: Path, name: str, key: bytes) -> dict:
    from services.data import offsite
    encrypted = path.with_name(name + offsite.ENC_SUFFIX)
    facts = offsite.encrypt_file(path, encrypted, key)
    bucket.put(encrypted.name, encrypted, facts["sha256"])
    if bucket.head(encrypted.name) != facts["bytes"]:
        raise HistoryError(f"{name} did not read back at {facts['bytes']} bytes")
    encrypted.unlink()
    return {"bytes": facts["bytes"], "sha256": facts["sha256"]}


def _archive_month(moved: Moved, month: str, files: dict[str, Path], bucket, key: bytes,
                   data_dir: Path, now: datetime, of_table: dict | None = None) -> str:
    from services.data.offsite import ENC_SUFFIX
    taken = {e["object"] for e in _index(data_dir)}
    base = f"stockagent-history-{moved.name}-{month}"
    name, n = f"{base}.parquet", 1
    # Never over an object that is there: an index restored from an older
    # backup does not know every one.
    while name in taken or bucket.head(name + ENC_SUFFIX) is not None:
        n += 1
        name = f"{base}-{n}.parquet"
    with tempfile.TemporaryDirectory(prefix="stockagent-history-") as td:
        parquet = Path(td) / name
        facts = _write_parquet(moved, files, parquet)
        entry = {"format": FORMAT, "object": name, "store": moved.name, "month": month,
                 "archived_at": now.astimezone(timezone.utc).isoformat(timespec="seconds"),
                 "first_day": min(f["first_day"] for f in facts),
                 "last_day": max(f["last_day"] for f in facts),
                 "rows": sum(f["rows"] for f in facts), "files": facts,
                 "encrypted": _put(bucket, parquet, name, key), **(of_table or {})}
        parquet.unlink()
        _check_copy(bucket, key, entry, Path(td))
        manifest = Path(td) / (name + ".json")
        manifest.write_text(json.dumps(entry, sort_keys=True), encoding="utf-8")
        _put(bucket, manifest, manifest.name, key)      # so the bucket alone can rebuild the index
    atomic_write_json(_index_dir(data_dir) / f"{name}.json", entry)
    return name


def _archive_table(moved: Moved, before: date, bucket, key: bytes, data_dir: Path, now: datetime) -> Iterator[str]:
    """Archive each month of a table that was over before `before`. Gives each
    object's name once it is in the index."""
    with closing(_open_db()) as conn, tempfile.TemporaryDirectory(prefix="stockagent-history-") as td:
        for month, ids in sorted(_closed_months(conn, moved, before, _index(data_dir)).items()):
            path = Path(td) / f"{moved.live}.{month}.jsonl"
            runs: dict[str, int] = {}               # each run's first row, and so its place in the order of runs
            with open(path, "wb") as out:
                for row_id, line in _month_lines(conn, moved, month, ids):
                    out.write(line)
                    if (run_id := _row(line).get("run_id")) is not None:
                        runs.setdefault(run_id, row_id)
            yield _archive_month(moved, month, {path.name: path}, bucket, key, data_dir, now,
                                 {"ids": ids, "run_ids": runs})


# -- leaving the volume ------------------------------------------------------------------------

def _not_counted(moved: Moved, entry: dict) -> str | None:
    """The first day of an object that metrics.db has not closed, or None."""
    if moved.counted_by is None:
        return None
    held = metrics_store.days_of(moved.counted_by)
    day, last = date.fromisoformat(entry["first_day"]), date.fromisoformat(entry["last_day"])
    while day <= last:
        if not held.get(day.isoformat(), {}).get("closed"):
            return day.isoformat()
        day += timedelta(days=1)
    return None


def _leave(moved: Moved, entry: dict, files: dict[str, Path], bucket, key: bytes) -> int:
    """Remove an object's files from the volume, after the bucket's copy has
    been fetched and compared with them once more. Returns the bytes freed."""
    from services.data.backup import file_digest
    for fact in entry["files"]:
        if fact["file"] in files:
            got = file_digest(files[fact["file"]])
            if (got["bytes"], got["sha256"]) != (fact["bytes"], fact["sha256"]):
                raise HistoryError(f"{fact['file']} changed after it was archived: it stays on the volume")
    with tempfile.TemporaryDirectory(prefix="stockagent-history-") as td:
        _check_copy(bucket, key, entry, Path(td))
    freed = 0
    for fact in entry["files"]:
        if fact["file"] in files:
            files[fact["file"]].unlink()
            freed += fact["bytes"]
    return freed


def _leave_table(moved: Moved, entry: dict, bucket, key: bytes) -> int:
    """Remove an object's rows from the table, after the bucket's copy has been
    fetched and compared: all of them or, when one differs by now, none.
    Returns 0: the file does not shrink.

    Comparing takes seconds, and a writer waits 5 s at most before its row is
    lost (log_store.py). So the rows are compared without the write lock;
    SQLite refuses the delete if anything was written since, and then they are
    compared once more, holding it."""
    with tempfile.TemporaryDirectory(prefix="stockagent-history-") as td:
        _check_copy(bucket, key, entry, Path(td))
    (fact,) = entry["files"]
    for begin in ("BEGIN", "BEGIN IMMEDIATE"):
        with closing(_open_db("rw")) as conn:           # closed without a COMMIT, nothing has changed
            conn.execute(begin)
            ids, digest = [], hashlib.sha256()
            for row_id, line in _month_lines(conn, moved, entry["month"], entry["ids"]):
                ids.append((row_id,))
                digest.update(line)
            if (len(ids), digest.hexdigest()) != (fact["rows"], fact["sha256"]):
                raise HistoryError(f"{fact['file']} changed after it was archived: its rows stay in the table")
            try:
                conn.executemany(f"DELETE FROM {moved.live} WHERE id = ?", ids)
            except sqlite3.OperationalError:
                if begin == "BEGIN IMMEDIATE":
                    raise
                continue
            conn.execute("COMMIT")
            break
    return 0


# -- the night's run ----------------------------------------------------------------------------

def run(now: datetime | None = None, *, backup_confirmed: bool, data_dir: Path = DATA_DIR) -> dict:
    """Archive, roll, leave. Never raises: the backup it follows must not fail
    over it. What went wrong is in `faults`, read by the 06:30 check."""
    from core.config import settings
    from services.data.stores.store_classes import unclassed

    now = (now or datetime.now(IST)).astimezone(IST)
    today = now.date()
    done: dict = {"ran_on": today.isoformat(), "state": "ran", "archived": [], "rolled": [], "left": [],
                  "freed_bytes": 0, "waiting": {}, "faults": {}, "unclassed": []}

    def guarded(what: str, step):
        try:
            return step()
        except Exception as exc:
            done["faults"][what] = f"{type(exc).__name__}: {exc}"[:200]
            logger.error("[history] %s: %s", what, done["faults"][what])
            return None

    done["unclassed"] = guarded("classes", lambda: unclassed(data_dir)) or []
    place = guarded("bucket", lambda: _bucket(data_dir)) if settings.HISTORY_ENABLED else (None, None)
    if not settings.HISTORY_ENABLED:
        done["state"] = "off"
    elif place == (None, None):
        done["state"] = "no bucket"
    elif place is not None:
        guarded("night", lambda: _night(
            done, guarded, *place, today=today, now=now, backup_confirmed=backup_confirmed, data_dir=data_dir,
            volume_days=max(MIN_VOLUME_DAYS, settings.HISTORY_VOLUME_DAYS)))
    guarded("status", lambda: atomic_write_json(_index_dir(data_dir) / STATUS_NAME, done))
    logger.info("[history] %s: archived %d, rolled %d, left the volume %d (%.1f MB); faults: %s",
                done["state"], len(done["archived"]), len(done["rolled"]), len(done["left"]),
                done["freed_bytes"] / 1_000_000, ", ".join(done["faults"]) or "none")
    return done


def _night(done: dict, guarded, bucket, key: bytes, *, today: date, now: datetime,
           backup_confirmed: bool, data_dir: Path, volume_days: int) -> None:
    kept_from = today - timedelta(days=volume_days)
    oldest = kept_from.isoformat()
    for moved in MOVED:
        def one_store(moved: Moved = moved) -> None:
            if moved.is_table:
                if _telemetry().is_file():
                    for name in _archive_table(moved, kept_from.replace(day=1), bucket, key, data_dir, now):
                        done["archived"].append(name)
                return
            months: dict[str, dict[str, Path]] = {}
            known = _archived_files(moved, data_dir)
            for rel, path in _month_files(moved, data_dir).items():
                if rel not in known:
                    months.setdefault(_month_of(rel), {})[rel] = path
            for month, files in sorted(months.items()):
                done["archived"].append(_archive_month(moved, month, files, bucket, key, data_dir, now))
        guarded(f"{moved.name}: archive", one_store)
    done["rolled"] = guarded("roll", lambda: roll(data_dir, today=today)) or []
    for entry in guarded("index", lambda: _index(data_dir)) or []:
        moved = guarded(entry["object"], lambda: store(entry["store"]))
        if moved is None or entry["last_day"] >= oldest:
            continue
        here = {rel: path for rel, path in _month_files(moved, data_dir).items()
                if rel in {f["file"] for f in entry["files"]}}
        if moved.is_table:
            here = guarded(entry["object"], lambda: _still_in_table(moved, entry))
        if not here:
            continue
        if not backup_confirmed:
            done["waiting"][entry["object"]] = "tonight's backup is not confirmed off-site"
        elif day := _not_counted(moved, entry):
            done["waiting"][entry["object"]] = f"{day} is not counted in metrics.db"
        else:
            freed = guarded(entry["object"], lambda: _leave_table(moved, entry, bucket, key) if moved.is_table
                            else _leave(moved, entry, here, bucket, key))
            if freed is not None:
                done["left"].append(entry["object"])
                done["freed_bytes"] += freed


def last_run(data_dir: Path = DATA_DIR) -> dict | None:
    path = _index_dir(data_dir) / STATUS_NAME
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


# -- reading --------------------------------------------------------------------------------------

def _fetch_all(name: str, entries: list[dict], data_dir: Path, folder: Path) -> dict[str, Path]:
    """{object: its Parquet file, in `folder`}."""
    if not entries:
        return {}
    bucket, key = _bucket(data_dir)
    if bucket is None:
        raise HistoryError(f"{name}: {len(entries)} month(s) are in the bucket and no bucket is set")
    return {entry["object"]: _fetch(bucket, key, entry, folder) for entry in entries}


def _left(conn: sqlite3.Connection, moved: Moved, entries: list[dict]) -> list[dict]:
    """Those of a table's objects whose rows are not all in the table now."""
    return [entry for entry in entries if _held(conn, moved, entry) < entry["rows"]]


def _place(moved: Moved, row: dict) -> tuple[int, str]:
    """A row's place in the order written. Its time is part of it: a table put
    back from an older copy gives the ids of the rows it lost again."""
    return row["id"], row[moved.when]


def _table_history(moved: Moved, start: date, end: date, data_dir: Path) -> Iterator[tuple[str, dict]]:
    first, last = start.isoformat(), end.isoformat()
    with closing(_open_db()) as conn, tempfile.TemporaryDirectory(prefix="stockagent-history-") as td:
        # One view of the table from here on, and the index only after it: a month
        # that leaves meanwhile is still in this view.
        conn.execute("BEGIN")
        conn.execute(f"SELECT 1 FROM {moved.live} LIMIT 1").fetchone()
        entries = [entry for entry in _index(data_dir) if entry["store"] == moved.name
                   and entry["first_day"] <= last and entry["last_day"] >= first]
        fetched = _fetch_all(moved.name, _left(conn, moved, entries), data_dir, Path(td))
        parts = [((_day(moved, row), row) for _, line in _lines_in(path) for row in [_row(line)])
                 for path in fetched.values()]
        parts.append(_table_rows(conn, moved, f"{moved.when} >= ? AND {moved.when} < ?",
                                 ((start - timedelta(days=1)).isoformat(), (end + timedelta(days=2)).isoformat())))
        given = None
        for day, row in heapq.merge(*parts, key=lambda part: _place(moved, part[1])):
            if day is not None and first <= day <= last and _place(moved, row) != given:
                given = _place(moved, row)          # a month put back in part is in both places
                yield moved.live, row


def with_rows_that_left(name: str, run_id: str, rows: list[dict], *, data_dir: Path = DATA_DIR) -> list[dict]:
    """All rows of one run, in the order written: `rows`, which the caller has
    just read from the table, and those in the bucket. A run's id can be used
    again weeks later, so the index names the runs of each month and no day is
    asked for. Raises when the bucket is needed and does not answer: no row is
    never said for not known."""
    moved = store(name)
    entries = [entry for entry in _index(data_dir) if entry["store"] == name and run_id in entry["run_ids"]]
    with closing(_open_db()) as conn:
        left = _left(conn, moved, entries)
    found = {_place(moved, row): row for row in rows}
    with tempfile.TemporaryDirectory(prefix="stockagent-history-") as td:
        for path in _fetch_all(name, left, data_dir, Path(td)).values():
            for _, line in _lines_in(path):
                row = _row(line)
                if row.get("run_id") == run_id:
                    found.setdefault(_place(moved, row), row)
    return [found[place] for place in sorted(found)]


def runs_that_left(name: str, *, data_dir: Path = DATA_DIR) -> dict[str, int]:
    """{run id: the id of its first row} of the runs with rows in a month that
    has left the table, from the index alone. Read the table first: a month
    that leaves in between is then in both, and never in neither."""
    moved = store(name)
    entries = [entry for entry in _index(data_dir) if entry["store"] == name]
    with closing(_open_db()) as conn:
        left = _left(conn, moved, entries)
    first: dict[str, int] = {}
    for entry in left:
        for run_id, row_id in entry["run_ids"].items():
            first[run_id] = min(row_id, first.get(run_id, row_id))
    return first


def history(name: str, start: date, end: date, *, data_dir: Path = DATA_DIR) -> Iterator[tuple[str, dict]]:
    """(file, row) of every row of a store whose IST day is from `start` to
    `end`, oldest month first and in the order written. `file` is the live
    file's path in its store's folder, the same wherever the row now lives.

    Rows of a month on the volume are read there, others from the bucket; what
    must come from the bucket is fetched before the first row is given, and
    raises when it cannot be. It raises after the last row when the night closed
    a month meanwhile, since that month's rows may be missing. Lines that are no
    row, or have no day, are left out and counted in the log.

    Of a table, `file` is the table's name, a row comes without its NULLs, and
    the order is by id. One view of the table is read, so nothing is missing."""
    moved = store(name)
    if moved.when is None:
        raise HistoryError(f"{name} is text and has no rows")
    if moved.is_table:
        yield from _table_history(moved, start, end, data_dir)
        return
    first, last = start.isoformat(), end.isoformat()
    here = _month_files(moved, data_dir)
    sources: dict[tuple[str, str], Path | dict] = {(_month_of(rel), rel): path for rel, path in here.items()}
    for entry in _index(data_dir):
        if entry["store"] != name:
            continue
        for fact in entry["files"]:
            if fact["file"] not in here and fact["first_day"] <= last and fact["last_day"] >= first:
                sources[(entry["month"], fact["file"])] = entry
    with tempfile.TemporaryDirectory(prefix="stockagent-history-") as td:
        needed = {e["object"]: e for e in sources.values() if isinstance(e, dict)}
        fetched = _fetch_all(name, list(needed.values()), data_dir, Path(td))
        skipped = 0
        live = [("live", rel, path) for rel, path in _live_files(moved, data_dir).items()]
        for _, rel, source in [(m, r, s) for (m, r), s in sorted(sources.items(), key=lambda i: i[0])] + live:
            for line in _read_lines(source, rel, fetched):
                row = _row(line)
                day = _day(moved, row)
                if day is None:
                    skipped += bool(line.strip())
                elif first <= day <= last:
                    yield _MONTH.sub(Path(rel).suffix, rel), row
        if skipped:
            logger.warning("[history] %s: %d line(s) are no row with a day; left out", name, skipped)
        if _month_files(moved, data_dir).keys() - here.keys():      # the live file was renamed on the way
            raise HistoryError(f"{name}: a month was closed while it was read; read it again")


def _read_lines(source: Path | dict, rel: str, fetched: dict[str, Path]) -> Iterator[bytes]:
    if isinstance(source, dict):
        yield from (line for _, line in _lines_in(fetched[source["object"]], {rel}))
        return
    with open(source, "rb") as stream:
        yield from stream
