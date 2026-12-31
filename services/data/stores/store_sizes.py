"""
services/data/stores/store_sizes.py
===================================
How large each store on the data volume is, night by night (DATA-1).

After the 23:30 backup, one row per store goes to telemetry.db `store_sizes`:
its bytes, its files and its rows. The 06:30 watchdog (`volume_free_space`)
reads the last month of them and says how fast the volume grows, which stores
grow most and when it reaches its warning line.

A store is one name directly under data/; the folders of `logs` and `archive`
count one by one. A database's -wal and -shm files count with it. Only names of
stores are kept: no user id, no ticker, no contents.
"""
from __future__ import annotations

import logging
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
WINDOW_DAYS = 30             # the pace is that of the last month
MIN_DAYS = 7                 # a shorter history says nothing about a month
DOUBLED_MIN_BYTES = 5_000_000        # a small store may double without a word
SPLIT = ("logs", "archive")
_SQLITE_MAGIC = b"SQLite format 3\x00"
_SIDE_FILES = ("-wal", "-shm", "-journal")


def _store_of(rel: Path) -> str:
    if rel.parts[0] in SPLIT and len(rel.parts) > 2:
        return "/".join(rel.parts[:2])
    name = rel.parts[0]
    if len(rel.parts) == 1:
        for suffix in _SIDE_FILES:
            name = name.removesuffix(suffix)
    return name


def _rows_in(path: Path) -> int | None:
    """Rows of a SQLite file (every table) or a .jsonl file; None for others."""
    with open(path, "rb") as stream:
        head = stream.read(len(_SQLITE_MAGIC))
        if path.suffix == ".jsonl":
            count = head.count(b"\n")
            while chunk := stream.read(1024 * 1024):
                count += chunk.count(b"\n")
            return count
    if head != _SQLITE_MAGIC:
        return None
    conn = sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True, timeout=5.0)
    try:
        names = [n for (n,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        return sum(conn.execute('SELECT COUNT(*) FROM "' + n.replace('"', '""') + '"').fetchone()[0]
                   for n in names)
    finally:
        conn.close()


def measure(data_dir: Path = Path("data")) -> list[dict]:
    """[{store, bytes, files, rows}], by name. A file that goes while it is
    counted is skipped. A store with a file that cannot be counted has rows
    None (unknown); its size still counts."""
    data_dir = Path(data_dir)
    sizes: dict[str, dict] = {}
    uncounted: set[str] = set()
    for path in sorted(data_dir.rglob("*")):
        try:
            if not path.is_file():
                continue
            size = path.stat().st_size
        except FileNotFoundError:
            continue
        name = _store_of(path.relative_to(data_dir))
        entry = sizes.setdefault(name, {"store": name, "bytes": 0, "files": 0, "rows": None})
        entry["bytes"] += size
        entry["files"] += 1
        if path.name.endswith(_SIDE_FILES):
            continue
        try:
            rows = _rows_in(path)
        except (OSError, sqlite3.Error):
            uncounted.add(name)
            continue
        if rows is not None:
            entry["rows"] = (entry["rows"] or 0) + rows
    for name in uncounted:
        sizes[name]["rows"] = None
    return [sizes[name] for name in sorted(sizes)]


def record_store_sizes(data_dir: Path = Path("data"), day: str | None = None) -> bool:
    """Measure and keep tonight's sizes. Never raises: the backup it follows
    must not fail over a count."""
    from services.data.stores import log_store
    try:
        sizes = measure(data_dir)
        day = day or datetime.now(IST).date().isoformat()
        return bool(sizes) and log_store.log_store_sizes(day, sizes)
    except Exception as exc:
        logger.warning("[store_sizes] tonight's sizes were not kept (non-fatal): %s", exc)
        return False


@dataclass
class Growth:
    days: int = 0                           # between the first and the last night read
    bytes_per_day: float | None = None      # None: not known yet
    days_left: int | None = None            # until the line; None: not known, or not growing
    full_on: str | None = None
    fastest: list[tuple[str, int]] = field(default_factory=list)   # store, bytes a day
    doubled: list[str] = field(default_factory=list)
    text: str = "How fast it grows is not known yet."

    def as_dict(self) -> dict:
        return asdict(self)


def _mb(size: float) -> str:
    return f"{size / 1_000_000:.0f} MB" if size >= 10_000_000 else f"{size / 1_000_000:.1f} MB"


def growth(rows: list[dict], *, room_bytes: int, today: date) -> Growth:
    """The volume's pace from the nightly rows, and the day `room_bytes` are used up.

    Each store's growth is its last size less its first, and one that shrank
    counts as 0, never as room gained: a clean-up happens once, and taking it off
    would hide what still grows. So the day named is early rather than late."""
    nights: dict[str, dict[str, int]] = {}
    for row in rows:
        nights.setdefault(row["day"], {})[row["store"]] = int(row["bytes"])
    found = Growth()
    if len(nights) < 2:
        return found
    days = sorted(nights)
    before, last = nights[days[-2]], nights[days[-1]]
    for store, size in sorted(last.items()):
        was = before.get(store, 0)
        # The backups grow by whole copies; what is in them is named by its own store.
        if store != "backups" and was > 0 and size >= 2 * was and size - was >= DOUBLED_MIN_BYTES:
            found.doubled.append(f"data/{store} doubled in a night: {_mb(was)} on {days[-2]}, "
                                 f"{_mb(size)} on {days[-1]}")
    first = nights[days[0]]
    found.days = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days
    if found.days < MIN_DAYS:
        return found
    pace = {store: max(0, size - first.get(store, 0)) / found.days for store, size in last.items()}
    found.bytes_per_day = sum(pace.values())
    found.fastest = [(s, round(p)) for s, p in sorted(pace.items(), key=lambda i: -i[1])[:3] if p]
    if not found.bytes_per_day:
        found.text = f"It did not grow in the last {found.days} days."
        return found
    found.days_left = max(0, int(room_bytes // found.bytes_per_day))
    grows = f"It grows about {_mb(found.bytes_per_day * 30)} a month"
    names = ", ".join(f"{s} {_mb(p * 30)}" for s, p in found.fastest)
    if found.days_left > 3650:
        found.text = f"{grows} (most: {names}); the line is over ten years away."
        return found
    found.full_on = (today + timedelta(days=found.days_left)).isoformat()
    found.text = f"{grows} (most: {names}); at that pace the line is reached on {found.full_on}."
    return found
