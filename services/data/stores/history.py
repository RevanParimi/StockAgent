"""
services/data/stores/history.py
===============================
DATA-3: a run log's closed months live in the bucket, 90 days stay close by,
and one reader sees both as one unbroken history.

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

`history(name, start, end)` reads a store over any days, from the volume and
the bucket. When the bucket is needed and does not answer it raises: a shorter
history is never passed off as the whole.

No store that names an account is in MOVED, and a row with such a field is
refused.
"""
from __future__ import annotations

import glob
import hashlib
import json
import logging
import re
import tempfile
from collections.abc import Iterator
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
    folder: str                 # "logs", or a folder under data/
    live: str                   # the live file, or a pattern for several
    when: str | None            # the field that dates a row; None: text, dated by its file's last write
    counted_by: str | None = None      # its card in metrics_cards.py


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
    folder = _folder(moved, data_dir)
    pattern = Path(moved.live)
    found = folder.glob(f"{pattern.parent.as_posix()}/{pattern.stem}.[0-9][0-9][0-9][0-9]-[0-9][0-9]{pattern.suffix}")
    return {p.relative_to(folder).as_posix(): p for p in sorted(found) if p.is_file()}


def _live_files(moved: Moved, data_dir: Path) -> dict[str, Path]:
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
                   data_dir: Path, now: datetime) -> str:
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
                 "encrypted": _put(bucket, parquet, name, key)}
        parquet.unlink()
        _check_copy(bucket, key, entry, Path(td))
        manifest = Path(td) / (name + ".json")
        manifest.write_text(json.dumps(entry, sort_keys=True), encoding="utf-8")
        _put(bucket, manifest, manifest.name, key)      # so the bucket alone can rebuild the index
    atomic_write_json(_index_dir(data_dir) / f"{name}.json", entry)
    return name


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
    oldest = (today - timedelta(days=volume_days)).isoformat()
    for moved in MOVED:
        def one_store(moved: Moved = moved) -> None:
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
        if not here:
            continue
        if not backup_confirmed:
            done["waiting"][entry["object"]] = "tonight's backup is not confirmed off-site"
        elif day := _not_counted(moved, entry):
            done["waiting"][entry["object"]] = f"{day} is not counted in metrics.db"
        else:
            freed = guarded(entry["object"], lambda: _leave(moved, entry, here, bucket, key))
            if freed is not None:
                done["left"].append(entry["object"])
                done["freed_bytes"] += freed


def last_run(data_dir: Path = DATA_DIR) -> dict | None:
    path = _index_dir(data_dir) / STATUS_NAME
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


# -- reading --------------------------------------------------------------------------------------

def history(name: str, start: date, end: date, *, data_dir: Path = DATA_DIR) -> Iterator[tuple[str, dict]]:
    """(file, row) of every row of a store whose IST day is from `start` to
    `end`, oldest month first and in the order written. `file` is the live
    file's path in its store's folder, the same wherever the row now lives.

    Rows of a month on the volume are read there, others from the bucket; what
    must come from the bucket is fetched before the first row is given, and
    raises when it cannot be. It raises after the last row when the night closed
    a month meanwhile, since that month's rows may be missing. Lines that are no
    row, or have no day, are left out and counted in the log."""
    moved = store(name)
    if moved.when is None:
        raise HistoryError(f"{name} is text and has no rows")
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
        fetched: dict[str, Path] = {}
        needed = {e["object"]: e for e in sources.values() if isinstance(e, dict)}
        if needed:
            bucket, key = _bucket(data_dir)
            if bucket is None:
                raise HistoryError(f"{name}: {len(needed)} month(s) are in the bucket and no bucket is set")
            for object_name, entry in needed.items():
                fetched[object_name] = _fetch(bucket, key, entry, Path(td))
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
