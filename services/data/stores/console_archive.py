"""
services/data/stores/console_archive.py
=======================================
The console log archive on the volume (LOG-1).

Railway keeps a deployment's console for about 30 days and the container's own
files not at all. This keeps the console on data/, the Railway volume:

  data/logs/console/YYYY-MM-DD.log       the IST day being written
  data/logs/console/YYYY-MM-DD.log.gz    a finished day

Every log record at INFO and above goes in, uvicorn's own loggers and access
log included, and every Python warning (they go to stderr, not through
logging). print() and the uvicorn supervisor's lines do not: the second
process of `--workers 2` never imports the application.

Nothing here deletes a log. A finished day's plain file is removed only after
its gzipped copy has been read back and matched byte for byte. A line that
turns up for a day already gzipped starts a second part (YYYY-MM-DD.2.log.gz):
an existing archive is never rewritten.

Secrets are masked before a line is written (`mask`): the configured keys,
tokens and passwords by value, and the shapes of keys, bearer tokens, secret
query parameters, passwords in URLs, push endpoints and cookies. Email
addresses are masked too, because this archive is kept for good and an account
can be erased. Only this archive is masked; the console and telemetry.db are
as they were.

A volume that is nearly full stops the archive, not the ledgers beside it
(DATA-1): under `logging.console_archive.stop_below_free_mb` free it writes one
marker line and then nothing, until there is room again; a second marker says
how many records were not kept. The console and telemetry.db go on.

Rules: never raise into the code that logs, and never log from inside the
handler on the thread that is logging (it may hold a lock another handler
needs); two uvicorn workers may write at once (each record is one append); a
failure of the archive is itself logged, at most once an hour; and a record
logged on one of the archive's own threads never starts another of them.
"""

from __future__ import annotations

import gzip
import hashlib
import logging
import os
import re
import shutil
import sys
import threading
import time
import warnings
import zlib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
# A day is gzipped this long after it ends: a line is written as it is logged,
# so by then nothing is still writing to it.
GRACE = timedelta(minutes=15)
SWEEP_EVERY_S = 600.0
COMPLAIN_EVERY_S = 3600.0
SPACE_EVERY_S = 5.0          # how often the volume's free space is read, at most
SPACE_MARGIN = 50_000_000    # writing goes on this far above the line, not at it
LOCK_NAME = ".gzip.lock"
SWEEP_THREAD = "console-archive-gzip"
COMPLAINT_THREAD = "console-archive-complaint"
# What these threads log is itself a record for this handler. It is written like
# any other, but it starts neither a sweep nor a complaint: otherwise a failing
# archive complains about its own complaint, and only the hourly throttle stops
# the chain of threads. With that throttle at 0 the chain reached the box's
# 1,000-thread cap (30 Nov 2026).
_OWN_THREADS = (SWEEP_THREAD, COMPLAINT_THREAD)
# uvicorn's loggers do not pass their records to the root logger.
UVICORN_LOGGERS = ("uvicorn", "uvicorn.access")

_DAY_FILE = re.compile(r"(\d{4}-\d{2}-\d{2})\.log")


def logs_dir() -> Path:
    """data/logs, on the volume in production (LOGS_DIR overrides, as for the
    other stores there). Relative on purpose: the working directory is /app."""
    return Path(os.getenv("LOGS_DIR", "data/logs"))


def console_dir() -> Path:
    return logs_dir() / "console"


def ist_day(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=IST).date().isoformat()


# ---------------------------------------------------------------------------
# Masking
# ---------------------------------------------------------------------------

MASK = "***"
_SHORTEST_SECRET = 8     # a shorter configured value would mask ordinary words

# Names of the settings and environment variables whose value is a secret.
# TOKEN(?!S): LLM_MAX_TOKENS is a number, not a secret.
_SECRET_NAME = re.compile(
    r"API_?KEY|PRIVATE_KEY|ENCRYPTION_KEY|ACCESS_KEY|SCHEDULER_KEY|SECRET"
    r"|PASSWORD|PASSWD|TOKEN(?!S)|WEBHOOK|CREDENTIAL|DSN")

# This pattern, _EMAIL and the JWT shape may start only at the start of a run of
# their own characters: tried at every position, one long unbroken string (a dumped blob)
# would take time with the square of its length and stall the code that logs it.
_URL_USERINFO = re.compile(
    r"(?i)(?<![a-z0-9+.\-])([a-z][a-z0-9+.\-]*://)[^/\s:@'\"]*:[^/\s@'\"]+@")
# A push endpoint's path is the right to send to that browser.
_PUSH_ENDPOINT = re.compile(
    r"(?i)(https://(?:fcm\.googleapis\.com|android\.googleapis\.com|jmt17\.google\.com"
    r"|[\w.\-]*push\.services\.mozilla\.com|[\w.\-]*notify\.windows\.com"
    r"|[\w.\-]*push\.apple\.com)(?::443)?/)[^\s'\"]+")
_QUERY_SECRET = re.compile(
    # `endpoint`: the app unsubscribes a browser with its push endpoint,
    # percent-encoded, in the query.
    r"(?i)([?&](?:api[_\-]?key|key|[a-z_\-]*token|code|sig|[a-z\-]*signature"
    r"|[a-z\-]*credential|auth|password|secret|session|sid|endpoint)=)[^&\s\"'#]+")
_COOKIE = re.compile(r"(?i)\b((?:set-)?cookie['\"]?\s*[:=]\s*)\S.*")
# Also the WebSocket form: ['sa.bearer', '<token>']. A value is a token when it
# holds a digit or is long, so "basic information" stays as written.
_BEARER = re.compile(
    r"(?i)\b(bearer|basic)(['\"]?[\s,]+['\"]?)"
    r"(?:(?=[A-Za-z._~+/\-]*\d)[A-Za-z0-9._~+/\-=]{8,}|[A-Za-z0-9._~+/\-=]{20,})")
# name=value, name: value and "name": "value". The name is matched at its end,
# so OPENROUTER_API_KEY and x-scheduler-key are covered; "max_tokens" is not.
_NAMED_SECRET = re.compile(
    r"(?i)((?:api[_\-]?key|access[_\-]?key(?:[_\-]?id)?|private[_\-]?key"
    r"|encryption[_\-]?key|scheduler[_\-]?key|token|secret|password|passwd|pwd"
    r"|authorization)['\"]?[ \t]*)"
    r"(?:(=[ \t]*)(\"[^\"]*\"|'[^']*'|[^\s,;&}\)\]\"']+)"
    r"|(:[ \t]*)(\"[^\"]*\"|'[^']*'"
    r"|(?=[^\s,;&}\)\]\"']*\d)[^\s,;&}\)\]\"']{6,}|[^\s,;&}\)\]\"']{16,}))")
_TOKEN_SHAPES = re.compile(
    r"\bsk-[A-Za-z0-9_\-]{8,}"                        # OpenRouter, OpenAI
    r"|\btvly-[A-Za-z0-9_\-]{8,}"                     # Tavily
    r"|\bgh[pousr]_[A-Za-z0-9]{20,}"                  # GitHub
    r"|\bgithub_pat_[A-Za-z0-9_]{20,}"
    r"|\bre_(?=[A-Za-z_]*\d)[A-Za-z0-9_]{16,}"        # Resend
    # JWT: only at the start of a run, as _URL_USERINFO below says; \b would
    # also start one after every "-" inside it, and a long URL of "eyJ-" took
    # seconds.
    r"|(?<![A-Za-z0-9_\-])eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{5,}"
    r"|\bAKIA[0-9A-Z]{16}\b"                          # AWS access key id
    r"|\bAIza[0-9A-Za-z_\-]{30,}"                     # Google API key
    r"|(?<!\d)\d{8,10}:[A-Za-z0-9_\-]{35}(?![A-Za-z0-9_\-])")   # Telegram bot token
_EMAIL = re.compile(r"(?<![\w.+\-])[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)*\.[A-Za-z]{2,}")


def configured_secrets() -> list[str]:
    """The values of the secret-named settings and environment variables,
    longest first, so a secret that contains another is masked whole."""
    found: set[str] = set()
    try:
        from core.config import settings
        sources = [(name, getattr(settings, name, None)) for name in dir(settings)
                   if name.isupper()]
    except Exception:  # swallow-ok: the environment and the shape rules still mask
        sources = []
    sources += list(os.environ.items())
    for name, value in sources:
        if isinstance(value, str) and len(value.strip()) >= _SHORTEST_SECRET \
                and _SECRET_NAME.search(name.upper()):
            found.add(value.strip())
    return sorted(found, key=len, reverse=True)


def _named(match: re.Match) -> str:
    separator = match.group(2) or match.group(4)
    value = match.group(3) or match.group(5)
    quote = value[0] if value[0] in "\"'" else ""
    return f"{match.group(1)}{separator}{quote}{MASK}{quote}"


def mask(text: str) -> str:
    """`text` with every secret and email address replaced."""
    for secret in configured_secrets():
        text = text.replace(secret, MASK)
    text = _URL_USERINFO.sub(rf"\1{MASK}@", text)
    text = _PUSH_ENDPOINT.sub(rf"\1{MASK}", text)
    text = _QUERY_SECRET.sub(rf"\1{MASK}", text)
    text = _COOKIE.sub(rf"\1{MASK}", text)
    text = _BEARER.sub(rf"\1\2{MASK}", text)
    text = _NAMED_SECRET.sub(_named, text)
    text = _TOKEN_SHAPES.sub(MASK, text)
    return _EMAIL.sub("<email>", text)


# ---------------------------------------------------------------------------
# Gzipping finished days
# ---------------------------------------------------------------------------

def _digest(stream) -> tuple[int, str]:
    sha, size = hashlib.sha256(), 0
    while chunk := stream.read(1024 * 1024):
        sha.update(chunk)
        size += len(chunk)
    return size, sha.hexdigest()


def _gzip_digest(path: Path) -> tuple[int, str] | None:
    """Size and hash of what a gzipped part holds; None when it cannot be read."""
    try:
        with gzip.open(path, "rb") as stream:
            return _digest(stream)
    except (OSError, EOFError, zlib.error):
        return None


def _part_path(directory: Path, day: str, number: int) -> Path:
    return directory / (f"{day}.log.gz" if number == 1 else f"{day}.{number}.log.gz")


def _gzip_day(source: Path) -> str | None:
    """Gzip one day file. Returns the part written, or None when nothing was
    (already archived, or it grew while it was read: the next sweep retries).
    The plain file goes only after the gzipped copy is read back and matches."""
    day = source.name[: -len(".log")]
    number = 1
    while _part_path(source.parent, day, number).exists():
        number += 1
    with open(source, "rb") as stream:
        facts = _digest(stream)
    if number > 1 and _gzip_digest(_part_path(source.parent, day, number - 1)) == facts:
        source.unlink()          # archived already; only this removal was cut short
        return None
    target = _part_path(source.parent, day, number)
    unfinished = target.with_name(target.name + ".part")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(unfinished, flags, 0o600), "wb") as raw:
        with gzip.GzipFile(filename=source.name, mode="wb", fileobj=raw) as packed, \
                open(source, "rb") as stream:
            shutil.copyfileobj(stream, packed)
        raw.flush()
        os.fsync(raw.fileno())
    if _gzip_digest(unfinished) != facts or source.stat().st_size != facts[0]:
        unfinished.unlink()      # the half-made copy, never a log
        return None
    os.replace(unfinished, target)
    source.unlink()
    return target.name


def compress_finished_days(directory: Path, now: datetime) -> list[str]:
    """Gzip every day file whose IST day ended at least GRACE before `now`.
    Returns the parts written. One process at a time (a lock file); a second
    one returns at once. One bad file is logged and does not stop the rest."""
    from filelock import FileLock, Timeout

    directory = Path(directory)
    if not directory.is_dir():
        return []
    written: list[str] = []
    try:
        with FileLock(str(directory / LOCK_NAME), timeout=0):
            for path in sorted(directory.iterdir()):
                match = _DAY_FILE.fullmatch(path.name)
                if not match:
                    continue
                try:
                    ended = datetime.combine(date.fromisoformat(match[1]) + timedelta(days=1),
                                             datetime.min.time(), tzinfo=IST)
                    if now < ended + GRACE:
                        continue
                    made = _gzip_day(path)
                except (OSError, ValueError) as exc:
                    logger.warning("[console_archive] could not gzip %s (kept as it is): %s",
                                   path.name, type(exc).__name__)
                    continue
                if made:
                    written.append(made)
    except Timeout:
        return []                # another worker is gzipping
    return written


def _free_bytes(directory: Path) -> int:
    """Free space on the volume that holds `directory`, which may not exist yet."""
    folder = Path(directory).absolute()
    while not folder.exists():
        folder = folder.parent
    return shutil.disk_usage(folder).free


# ---------------------------------------------------------------------------
# The handler
# ---------------------------------------------------------------------------

class _ArchiveFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)-8s [pid %(process)d] [%(name)s] %(message)s")

    def formatTime(self, record, datefmt=None):
        when = datetime.fromtimestamp(record.created, tz=IST)
        return f"{when:%Y-%m-%d %H:%M:%S}.{when.microsecond // 1000:03d} IST"


class ConsoleArchiveHandler(logging.Handler):
    """Appends every record at INFO and above to its IST day's file, masked,
    and gzips finished days: at the first record, then at most every
    SWEEP_EVERY_S. `directory`, `clock` and `background` are for tests."""

    def __init__(self, directory: Path | None = None, *,
                 clock: Callable[[], float] = time.time, background: bool = True) -> None:
        super().__init__(level=logging.INFO)
        self.setFormatter(_ArchiveFormatter())
        self._directory = directory
        self._clock = clock
        self._background = background
        self._local = threading.local()
        self._next_sweep = float("-inf")
        self._next_complaint = float("-inf")
        self._next_space_look = float("-inf")
        self._stopped = False       # the brake is on: the volume is nearly full
        self._not_kept = 0

    @property
    def directory(self) -> Path:
        return Path(self._directory) if self._directory is not None else console_dir()

    def emit(self, record: logging.LogRecord) -> None:
        if getattr(self._local, "busy", False):
            return      # logged from inside a write or an in-line sweep on this thread
        self._local.busy = True
        own = threading.current_thread().name in _OWN_THREADS
        try:
            try:
                try:
                    text = self.format(record)
                except Exception:  # swallow-ok: kept unformatted, below
                    text = f"[unformattable record] [{record.name}] {record.msg!s}"
                if self._out_of_room(record.created):
                    self._not_kept += 1
                    return
                line = mask(text) + "\n"
                self._append(ist_day(record.created),
                             line.encode("utf-8", errors="backslashreplace"))
            except Exception as exc:  # a log call must never raise
                if not own:     # else the console and telemetry.db still have it
                    self._complain("write", exc)
            if not own:
                try:
                    self._sweep_if_due()
                except Exception as exc:  # a log call must never raise
                    self._complain("gzip", exc)
        finally:
            self._local.busy = False

    def _out_of_room(self, created: float) -> bool:
        """Whether the brake is on. The volume is read at most every
        SPACE_EVERY_S; one that cannot be read does not stop the archive."""
        now = self._clock()
        if now < self._next_space_look:
            return self._stopped
        self._next_space_look = now + SPACE_EVERY_S
        try:
            from core.config import settings
            limit = int(settings.LOG_ARCHIVE_STOP_FREE_MB) * 1_000_000
            free = _free_bytes(self.directory)
        except Exception:  # swallow-ok: unknown is not full; keep the records
            return self._stopped
        if not self._stopped and free < limit:
            self._stopped, self._not_kept = True, 0
            text = (f"STOPPED: the volume has {free / 1_000_000:.0f} MB free, under the "
                    f"{limit / 1_000_000:.0f} MB line. Records from here on are not kept; "
                    "nothing is deleted.")
            self._warn("[console_archive] %s", text)
            self._mark(created, text)
        elif self._stopped and (limit <= 0 or free >= limit + SPACE_MARGIN):
            self._stopped = False
            self._mark(created, f"GOES ON: the volume has {free / 1_000_000:.0f} MB free. "
                                f"{self._not_kept} record(s) of this process were not kept.")
        return self._stopped

    def _mark(self, created: float, text: str) -> None:
        when = datetime.fromtimestamp(created, tz=IST)
        self._append(ist_day(created), f"{when:%Y-%m-%d %H:%M:%S}.000 IST WARNING  [pid "
                                       f"{os.getpid()}] [console_archive] {text}\n".encode())

    def _append(self, day: str, data: bytes) -> None:
        path = self.directory / f"{day}.log"
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)
        try:
            handle = os.open(path, flags, 0o600)
        except FileNotFoundError:
            path.parent.mkdir(parents=True, exist_ok=True)
            handle = os.open(path, flags, 0o600)
        try:
            view = memoryview(data)
            while view:
                view = view[os.write(handle, view):]
        finally:
            os.close(handle)

    def _sweep_if_due(self) -> None:
        now = self._clock()
        if now < self._next_sweep:
            return
        self._next_sweep = now + SWEEP_EVERY_S
        if self._background:
            threading.Thread(target=self._sweep, name=SWEEP_THREAD,
                             daemon=True).start()
        else:
            self._sweep()

    def _sweep(self) -> None:
        try:
            compress_finished_days(self.directory,
                                   datetime.fromtimestamp(self._clock(), tz=IST))
        except Exception as exc:  # the next sweep tries again
            self._complain("gzip", exc)

    def _complain(self, step: str, exc: BaseException) -> None:
        """Say the archive failed, at most once an hour, so that it reaches the
        console and telemetry.db. On a thread of its own: the record being
        written may have been logged by code holding a lock another handler
        needs (telemetry.db's, while it failed to open), and a warning logged
        on that thread would wait on it forever. That thread is one of
        _OWN_THREADS, so a complaint that cannot be written here either stops
        there."""
        now = self._clock()
        if now < self._next_complaint:
            return
        self._next_complaint = now + COMPLAIN_EVERY_S
        self._warn("[console_archive] %s failed (the console is unaffected): %s",
                   step, type(exc).__name__)

    @staticmethod
    def _warn(message: str, *what: str) -> None:
        try:
            threading.Thread(target=logger.warning, args=(message, *what),
                             name=COMPLAINT_THREAD, daemon=True).start()
        except RuntimeError:     # no new thread while the interpreter shuts down
            sys.stderr.write(message % what + "\n")

    def write_warning(self, message, category, filename, lineno, line=None) -> None:
        """One Python warning, as a WARNING record of logger py.warnings."""
        text = warnings.formatwarning(message, category, filename, lineno, line).rstrip()
        self.handle(logging.LogRecord("py.warnings", logging.WARNING, filename, lineno,
                                      "%s", (text,), None))


def _hook_warnings(handler: ConsoleArchiveHandler) -> None:
    """Python warnings go to stderr without passing through logging. Copy each
    one into the archive, and leave the console and telemetry.db as they were
    (logging.captureWarnings would put thousands a day into app_logs)."""
    current = warnings.showwarning
    if getattr(current, "_console_archive", None) is handler:
        return
    # Re-hooking for a new handler wraps the first original, never our wrapper.
    original = getattr(current, "_console_original", current)

    def show(message, category, filename, lineno, file=None, line=None):
        original(message, category, filename, lineno, file, line)
        if file is None:
            try:
                handler.write_warning(message, category, filename, lineno, line)
            except Exception:  # swallow-ok: the warning already reached stderr
                pass

    show._console_archive = handler
    show._console_original = original
    warnings.showwarning = show


def attach(root: logging.Logger | None = None) -> ConsoleArchiveHandler:
    """Put one archive handler on the root logger, and the same one on the
    uvicorn loggers that do not pass their records to it. Safe to call again."""
    root = root if root is not None else logging.getLogger()
    handler = next((h for h in root.handlers if isinstance(h, ConsoleArchiveHandler)), None)
    if handler is None:
        handler = ConsoleArchiveHandler()
        root.addHandler(handler)
    for name in UVICORN_LOGGERS:
        other = logging.getLogger(name)
        if not other.propagate and \
                not any(isinstance(h, ConsoleArchiveHandler) for h in other.handlers):
            other.addHandler(handler)
    _hook_warnings(handler)
    return handler
