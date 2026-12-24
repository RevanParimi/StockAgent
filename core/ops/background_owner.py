"""
core/ops/background_owner.py
============================
SA-029: which web worker runs the background work, and what happens when it dies.

uvicorn runs two workers and each starts the same code. One of them owns the
background work (the scheduled jobs, the self-heal, the outbox sender); the
other only answers web requests. The lock that decides it is a port on this
machine (`bind_lock`): the system gives it to one process and frees it when
that process is gone, however it went.

What each worker does, every `check_seconds`:

    standby   tries the lock again. The owner is gone when it gets it: it reads
              what the owner left behind, starts the work, and tells the owner
              of the product.
    owner     looks whether its scheduler still runs, and builds a new one in
              the same process when it does not (waits of RETRY_SECONDS between
              tries); writes its record every `beat_seconds`.

Rules, each with a test:

- **The lock is held until the process is gone.** It is never given back by a
  living process: its job threads or the self-heal may still be working, and a
  second owner beside them could run the 16:30 review, which buys and sells,
  twice.
- **Nothing is taken over while the app stops.** A stop reaches both workers at
  once, but a worker with an open connection goes on after the owner is gone.
  The stop signals are therefore noted here before uvicorn's own handler runs.
- **One due time starts once** (SA-037). Each job says so here before it does
  anything (`job_started`), and is refused when that due time has started
  before, in this process or in an earlier owner's. So a run that was cut is
  never repeated: it may have traded.
- **Nothing starts once the app was asked to stop.** It would be cut within a
  second and could never run again; refused, it is a missed run, which the next
  owner starts or tells (services/scheduler/python/catch_up.py).
- **A gap that is not known for sure is no gap** (`gap`): no record, one that
  cannot be read whole, or our own not written. Then nothing is caught up.
- **After a second death in one deployment the self-heal is left out**, so a
  stock whose analysis kills the process cannot kill the workers in turn.

Runs that no due time starts (by hand, the self-heal) are not in the record;
each keeps a small file of its own while it goes (`manual_run`), which the push
check reads.

The record (`RECORD_PATH`) says who owns the work, when it last gave a sign of
life, what runs now, what was lost, when each job last started (`started`) and
until when the scheduler was seen well (`well_until`). It is how the other
worker, `GET /ready` and `GET /ops/status` know, and what the catch-up decides
from. A heartbeat alone takes nothing over: only the lock does.

One container only. The port is this machine's, so a second container would run
every job a second time. That is detected (`second_owner_at`), not prevented.
"""
from __future__ import annotations

import json
import logging
import os
import signal
import socket
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from core.utils.atomic_io import atomic_write_json

logger = logging.getLogger(__name__)

RECORD_PATH = Path("data") / "ops" / "background_owner.json"

CHECK_SECONDS = 5.0                     # how often a worker looks
BEAT_SECONDS = 30.0                     # how often the owner writes its record
STALE_SECONDS = 120.0                   # a record older than this shows no living owner
RETRY_SECONDS = (5.0, 30.0, 60.0, 300.0)    # waits between tries to restart the scheduler
SETTLED_SECONDS = 300.0                 # a scheduler that ran this long is well again
KEEP_LOSSES = 20
# What was due this shortly before a good look may not have started yet.
START_MARGIN = timedelta(seconds=60)

# What a scheduler can be, as the server tells it.
RUNNING, STOPPED, OFF = "running", "stopped", "off"
# What the background work can be, as `state_of` tells it.
STARTING, FAILED, STALE = "starting", "failed", "stale"
# What can be lost.
OWNER_DIED, SCHEDULER_STOPPED = "owner_died", "scheduler_stopped"

_process_started = time.monotonic()
_here: "BackgroundOwner | None" = None      # this process's, once it owns the work


def bind_lock(port: int) -> socket.socket | None:
    """The lock: this machine's `port`, or None when another process holds it.
    The caller keeps the socket for as long as the process lives."""
    held = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        held.bind(("127.0.0.1", port))
        held.listen(1)
        return held
    except OSError:
        held.close()
        return None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def time_of(value: object) -> datetime | None:
    try:
        at = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# The record, for its readers
# ---------------------------------------------------------------------------

def read_record() -> dict | None:
    """The record, or None when there is none or it cannot be read."""
    try:
        record = json.loads(RECORD_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as exc:
        logger.warning("[background] the owner's record cannot be read: %s", type(exc).__name__)
        return None
    return record if isinstance(record, dict) else None


def booting() -> bool:
    """Has this process been up for less time than a silent owner is allowed?"""
    return time.monotonic() - _process_started < STALE_SECONDS


def state_of(record: dict | None, now: datetime, *, young: bool) -> str:
    """One word for the background work: running, starting, failed, stale or
    off. `young` says the asking process has just started: an owner that is not
    there yet is then starting, not lost."""
    beat = time_of((record or {}).get("beat_at"))
    if beat is None or (now - beat).total_seconds() > STALE_SECONDS:
        return STARTING if young else STALE
    if record.get("stopped_at"):
        return STARTING                     # stopped cleanly a moment ago; the next one follows
    scheduler = record.get("scheduler")
    return scheduler if scheduler in (RUNNING, STARTING, FAILED, OFF) else FAILED


def recent_losses(record: dict | None, now: datetime, within: timedelta) -> list[dict]:
    """What was lost in the last `within`, newest first."""
    losses = (record or {}).get("losses")
    dated = [(at, loss) for loss in (losses if isinstance(losses, list) else [])
             if isinstance(loss, dict) and (at := time_of(loss.get("at"))) and now - at <= within]
    return [loss for _, loss in sorted(dated, key=lambda pair: pair[0], reverse=True)]


# ---------------------------------------------------------------------------
# The jobs tell what runs (services/scheduler/python/job_runs.py)
# ---------------------------------------------------------------------------

def job_started(job_id: str, started_at: str, scheduled_for: str | None = None) -> bool:
    """May this run start? True notes its start in the record, at once; False
    when the due time it belongs to (`scheduled_for`; None: a run no due time
    explains) has started before, or the app is stopping. Always True in a
    process that does not own the background work. Never raises."""
    return _here is None or _here._may_start(job_id, started_at, scheduled_for)


def job_ended(job_id: str) -> None:
    """Note its end, however it ended. Never raises."""
    if _here is not None:
        _here._ended(job_id)


def job_running(*job_ids: str) -> bool:
    """Does one of these jobs run now, in this process?"""
    return _here is not None and _here._runs(job_ids)


def _born() -> int | None:
    """When this process started (Linux, in clock ticks since boot): it tells the process that wrote a
    mark from a later one given the same number. None where it cannot be read."""
    try:
        with open("/proc/self/stat", encoding="utf-8") as f:
            return int(f.read().rsplit(")", 1)[1].split()[19])
    except (OSError, ValueError, IndexError):
        return None


@contextmanager
def manual_run(kind: str):
    """Mark a run that no due time started (a run started by hand, the start-up
    self-heal) while it goes, so that a push waits for it (HARNESS-34; the check
    is scripts/ci/push_window.py --live). Also works as a decorator of a plain
    function. A mark left by a killed process is ignored by its reader. Never
    raises of its own."""
    mark = RECORD_PATH.parent / "manual_runs" / f"{os.getpid()}-{uuid.uuid4().hex[:8]}.json"
    try:
        atomic_write_json(mark, {"kind": kind, "started_at": _utc_now().isoformat(),
                                 "host": socket.gethostname(), "pid": os.getpid(),
                                 "born": _born()})
    except Exception as exc:
        logger.warning("[background] the %s run could not be marked: %s", kind, type(exc).__name__)
    try:
        yield
    finally:
        try:
            mark.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("[background] the %s run's mark stayed behind: %s", kind, type(exc).__name__)


# ---------------------------------------------------------------------------
# What was missed (services/scheduler/python/catch_up.py)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Gap:
    """The time in which no scheduler is known to have run, up to now."""
    since: datetime
    started: dict[str, datetime]        # job id: the start of its last run, whoever ran it
    cut: dict[str, datetime]            # job id: the start of a run that a stop cut


def gap() -> Gap | None:
    """The gap behind this process's scheduler, or None when it is not known
    for sure: then nothing may be caught up."""
    return None if _here is None else _here._gap()


# ---------------------------------------------------------------------------
# The owner
# ---------------------------------------------------------------------------

class BackgroundOwner:
    """One worker's part in the background work: owner or standby.

    What it runs is passed in, so this module knows no job and no service:

        acquire             tries the lock once; True when this process has it
        start_work(heal)    starts the background work; `heal`: the self-heal too
        stop_work()         stops it, when the app stops
        scheduler_state()   "running", "stopped" or "off" (switched off)
        restart_scheduler() builds and starts a new scheduler in this process
        tell(notice)        tells the product's owner of a loss (`_notice`)
    """

    def __init__(self, *, acquire: Callable[[], bool], start_work: Callable[[bool], None],
                 stop_work: Callable[[], None], scheduler_state: Callable[[], str],
                 restart_scheduler: Callable[[], None],
                 tell: Callable[[dict], None] | None = None, deploy: str | None = None,
                 check_seconds: float = CHECK_SECONDS, beat_seconds: float = BEAT_SECONDS,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._acquire, self._start_work, self._stop_work = acquire, start_work, stop_work
        self._scheduler_state, self._restart_scheduler = scheduler_state, restart_scheduler
        self._tell, self._deploy, self._host = tell, deploy, socket.gethostname()
        self._check_seconds, self._beat_seconds, self._clock = check_seconds, beat_seconds, clock

        self.is_owner = False
        self.stopping = False           # set by a stop signal, before uvicorn's own handler
        self._stopped = threading.Event()
        self._thread: threading.Thread | None = None
        self._handlers: dict[int, tuple[Any, Any]] = {}

        self._record_lock = threading.Lock()    # the record's fields below, and its file
        self._scheduler = STARTING
        self._since = self._beat_at = ""
        self._stopped_at: str | None = None
        self._second_owner_at: str | None = None
        self._jobs: dict[str, str] = {}
        self._started: dict[str, str] = {}      # each job's last start, from owner to owner
        self._well_until = _utc_now()
        self._gap_known = False
        self._cut: dict[str, str] = {}
        self._losses: list[dict] = []
        self._write_failed = False

        self._next_beat = 0.0
        self._down = False                      # the scheduler was found stopped, not yet back
        self._down_told = False                 # and the product's owner was told so
        self._tries = 0
        self._next_try = 0.0
        self._well_since: float | None = None
        self._failed_checks = 0

    # -- life ----------------------------------------------------------------

    def start(self) -> None:
        """Try the lock, run the work when it is ours, and keep looking."""
        self._note_stop_signals()
        if self._acquire():
            self._own()
        else:
            logger.info("[background] another worker runs the background work; this one answers "
                        "web requests and looks every %.0f s whether it is still there",
                        self._check_seconds)
        self._thread = threading.Thread(target=self._watch, name="background-owner", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """The app stops: no more looking, the work is stopped, the record says
        so. The lock stays with the process until it is gone."""
        self.stopping = True
        self._stopped.set()
        self._restore_signals()
        if self._thread is not None:
            self._thread.join(timeout=10)
        if self.is_owner:
            self._note_the_stop()
        try:
            self._stop_work()
        except Exception as exc:
            logger.warning("[background] the background work did not stop cleanly: %s", exc)

    def _note_stop_signals(self) -> None:
        """Know of a stop as early as uvicorn does. The app's own shutdown code
        runs only after every open connection has closed; the lock may be free
        long before that. Only the main thread can do this, and only a handler
        that is there is wrapped."""
        if threading.current_thread() is not threading.main_thread():
            return
        for number in (signal.SIGTERM, signal.SIGINT):
            before = signal.getsignal(number)
            if not callable(before):
                continue

            def handler(received, frame, _before=before):
                self.stopping = True            # a plain flag: a handler must take no lock
                return _before(received, frame)

            signal.signal(number, handler)
            self._handlers[number] = (before, handler)

    def _restore_signals(self) -> None:
        if threading.current_thread() is not threading.main_thread():
            return
        for number, (before, handler) in self._handlers.items():
            if signal.getsignal(number) is handler:
                signal.signal(number, before)
        self._handlers.clear()

    def _watch(self) -> None:
        while not self._stopped.wait(self._check_seconds):
            try:
                self.check()
                self._failed_checks = 0
            except Exception as exc:
                self._failed_checks += 1
                if self._failed_checks % 60 == 1:       # at once, then every 5 minutes
                    logger.error("[background] a check failed (%d in a row): %s",
                                 self._failed_checks, exc, exc_info=True)

    def check(self) -> None:
        """One look: a standby tries the lock, an owner looks after its work."""
        if not self.is_owner:
            if not self.stopping and self._acquire():
                self._own()
            return
        if self.stopping:
            self._note_the_stop()
        else:
            self._look_after_scheduler()
        if self._clock() >= self._next_beat:
            self._write()

    def _note_the_stop(self) -> None:
        """The record says the app was asked to stop, so that the next owner does
        not take this for a death. Said as soon as it is seen: an open
        connection can hold up the app's own shutdown until it is killed."""
        if self._stopped_at is None:
            self._stopped_at = _utc_now().isoformat()
            self._write()

    # -- becoming the owner ----------------------------------------------------

    def _own(self) -> None:
        """This process has the lock: read what the last owner left, start the
        work, then tell. The order matters: the jobs first, the news after."""
        global _here
        if self.stopping:
            return                          # the lock goes with the process, in a moment
        left = read_record() or {}
        loss = self._judge(left)
        kept = left.get("losses")
        self._losses = [x for x in kept if isinstance(x, dict)] if isinstance(kept, list) else []
        if loss:
            self._lost(loss)
        self._inherit(left, told=loss is not None)
        self._since = _utc_now().isoformat()
        self.is_owner, _here = True, self
        self._write()

        deaths = sum(x.get("kind") == OWNER_DIED and self._ours(x) for x in self._losses)
        heal = deaths <= 1
        if not heal:
            logger.warning("[background] the owner died %d times in this deployment: the self-heal "
                           "is left out until the next deploy", deaths)
        try:
            self._start_work(heal)
        except Exception as exc:
            logger.error("[background] the background work did not start: %s", exc, exc_info=True)
        self._scheduler = self._word()
        self._write()
        if loss:
            self._say({**self._notice(loss), "count": deaths})

    def _inherit(self, left: dict, *, told: bool) -> None:
        """Take over when each job last started and until when the scheduler was
        well: the gap this owner has behind it. When either cannot be read, the
        gap is unknown, and nothing before this moment may look missed later:
        the starts that would say otherwise are gone."""
        started, until = left.get("started"), time_of(left.get("well_until"))
        whole = until is not None and isinstance(started, dict) \
            and all(time_of(at) for at in started.values())
        if whole:
            self._well_until = until
            self._started = {str(job): str(at) for job, at in started.items()}
            if not told and isinstance(left.get("jobs"), dict):     # a death's message names them
                self._cut = {str(job): str(at) for job, at in left["jobs"].items() if time_of(at)}
        else:
            self._well_until = _utc_now()
            logger.log(logging.WARNING if left else logging.INFO,
                       "[background] no record says until when the jobs ran; what was due before "
                       "now is neither caught up nor told")
        self._gap_known = whole

    def _ours(self, record: dict) -> bool:
        """Was it written in this deployment? Off Railway: on this machine."""
        if self._deploy or record.get("deploy"):
            return record.get("deploy") == self._deploy
        return record.get("host") == self._host

    def _judge(self, left: dict) -> dict | None:
        """What the last owner's record says about how it went. A new deploy
        ends the old container, often without a word, so only a job it cut is
        worth a line there. An owner of this very deployment that never said it
        stopped was lost."""
        cut = {str(k): str(v) for k, v in left["jobs"].items()} \
            if isinstance(left.get("jobs"), dict) else {}
        if left and self._ours(left) and not left.get("stopped_at"):
            return {"kind": OWNER_DIED, "jobs": cut, "last_seen": left.get("beat_at")}
        if cut:
            logger.warning("[background] the app was stopped while %s ran; that run was cut and is "
                           "not repeated", ", ".join(sorted(cut)))
        return None

    # -- the owner's own scheduler -----------------------------------------------

    def _word(self) -> str:
        """The scheduler's state in the record's words."""
        state = self._scheduler_state()
        return FAILED if state == STOPPED else state

    def _look_after_scheduler(self) -> None:
        now, before, seen = self._clock(), self._scheduler, _utc_now()
        self._scheduler = self._word()
        if self._scheduler != FAILED:
            self._down = False
            self._seen_well(seen)
            if self._well_since is None:
                self._well_since = now
            elif self._tries and now - self._well_since >= SETTLED_SECONDS:
                self._tries, self._next_try = 0, 0.0
            if self._scheduler != before:
                self._write()
            return

        loss = {"kind": SCHEDULER_STOPPED, "jobs": dict(self._jobs), "last_seen": self._beat_at}
        if not self._down:
            self._down, self._well_since = True, None
            self._lost(loss)
            self._write()
        if now < self._next_try:
            return
        self._next_try = now + RETRY_SECONDS[min(self._tries, len(RETRY_SECONDS) - 1)]
        self._tries += 1
        try:
            self._restart_scheduler()
        except Exception as exc:
            logger.error("[background] the scheduler was not restarted (try %d): %s",
                         self._tries, exc, exc_info=True)
        self._scheduler = self._word()
        self._write()
        if self._scheduler == RUNNING:
            self._down, self._well_since = False, now
            logger.warning("[background] the scheduler runs again (try %d)", self._tries)
            self._say({**self._notice(loss), "back": True, "told_down": self._down_told})
            self._down_told = False
        elif self._tries >= 2 and not self._down_told:
            self._down_told = True
            self._say({**self._notice(loss), "back": False, "told_down": False})

    def _seen_well(self, seen: datetime) -> None:
        """At `seen` the scheduler ran, or was switched off: nothing that was
        due before is missed. It never goes back: into a time the switch was
        off, or into one whose starts are not known."""
        until = seen if self._scheduler == OFF else seen - START_MARGIN
        with self._record_lock:
            self._well_until = max(self._well_until, until)
            self._gap_known, self._cut = True, {}

    def _gap(self) -> Gap | None:
        with self._record_lock:
            if not self._gap_known or self._write_failed:
                return None
            return Gap(self._well_until, {job: time_of(at) for job, at in self._started.items()},
                       {job: time_of(at) for job, at in self._cut.items()})

    # -- the record ----------------------------------------------------------------

    def _lost(self, loss: dict) -> None:
        self._losses = [*self._losses, {
            "at": _utc_now().isoformat(), "kind": loss["kind"], "jobs": sorted(loss["jobs"]),
            "deploy": self._deploy, "host": self._host}][-KEEP_LOSSES:]
        what = ("the worker that ran the background work died; this one took it over"
                if loss["kind"] == OWNER_DIED else "the scheduler has stopped; no job is started")
        running = f"; running then: {', '.join(sorted(loss['jobs']))}" if loss["jobs"] else ""
        logger.error("[background] %s%s", what, running)

    @staticmethod
    def _notice(loss: dict) -> dict:
        """What the message to the product's owner is written from
        (core/delivery/ops_alerts.py, alert_background_lost)."""
        return {**loss, "at": _utc_now().isoformat()}

    def _say(self, notice: dict) -> None:
        if self._tell is None:
            return
        try:
            self._tell(notice)
        except Exception as exc:
            logger.warning("[background] the loss was not told (non-fatal): %s", exc)

    def _may_start(self, job_id: str, started_at: str, scheduled_for: str | None) -> bool:
        """Checked and noted under one lock: of two that ask for one due time,
        one starts."""
        due, refused = time_of(scheduled_for), ""
        with self._record_lock:
            last = time_of(self._started.get(job_id))
            if due is not None and last is not None and last >= due:
                refused = f"its run of {scheduled_for} started before, at {last.isoformat()}"
            elif self.stopping:
                refused = "the app is stopping"
            else:
                self._jobs[job_id] = self._started[job_id] = started_at
        if refused:
            logger.warning("[background] %s is not started: %s", job_id, refused)
            return False
        self._write(a_start=True)
        return True

    def _ended(self, job_id: str) -> None:
        with self._record_lock:
            self._jobs.pop(job_id, None)
        self._write()

    def _runs(self, job_ids: tuple[str, ...]) -> bool:
        with self._record_lock:
            return any(job in self._jobs for job in job_ids)

    def _write(self, *, a_start: bool = False) -> None:
        """Write the record. A failed write is said once and stops nothing. When
        it would have noted a job's start, the old record goes too: it would tell
        the next owner that the job is still due."""
        with self._record_lock:
            self._next_beat = self._clock() + self._beat_seconds
            try:
                if self._another_wrote() and self._stopped_at:
                    return                  # we stopped and the next owner is there: its record stands
                beat = _utc_now().isoformat()
                atomic_write_json(RECORD_PATH, {
                    "schema": 1, "pid": os.getpid(), "host": self._host, "deploy": self._deploy,
                    "since": self._since, "beat_at": beat, "scheduler": self._scheduler,
                    "jobs": dict(self._jobs), "losses": self._losses,
                    "started": dict(self._started), "well_until": self._well_until.isoformat(),
                    "second_owner_at": self._second_owner_at, "stopped_at": self._stopped_at})
                self._beat_at, self._write_failed = beat, False     # only now is the record ours
            except Exception as exc:
                if not self._write_failed:
                    logger.error("[background] the owner's record was not written: %s", exc)
                self._write_failed = True
                if a_start:
                    self._drop_record()

    @staticmethod
    def _drop_record() -> None:
        try:
            RECORD_PATH.unlink(missing_ok=True)
        except OSError as exc:
            logger.error("[background] nor could the old record be removed: %s", exc)

    def _another_wrote(self) -> bool:
        """Did someone else write the record after we did? On this machine the
        lock rules it out, so it is another container on the same volume."""
        if not self._beat_at:
            return False                    # our first write replaces the last owner's record
        now = read_record() or {}
        if not now or (now.get("pid"), now.get("host")) == (os.getpid(), self._host):
            return False
        if self._second_owner_at is None and not self._stopped_at:
            logger.error("[background] a second container writes the owner's record: the jobs may "
                         "run twice. Only one container may run this app")
        self._second_owner_at = _utc_now().isoformat()
        return True


__all__ = ["BEAT_SECONDS", "BackgroundOwner", "CHECK_SECONDS", "FAILED", "Gap", "OFF", "OWNER_DIED",
           "RECORD_PATH", "RUNNING", "SCHEDULER_STOPPED", "STALE", "STALE_SECONDS", "STARTING",
           "STOPPED", "bind_lock", "booting", "gap", "job_ended", "job_running", "job_started",
           "read_record", "recent_losses", "state_of", "time_of"]
