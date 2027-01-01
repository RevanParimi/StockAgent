"""Watchdog checks — named, individually testable state probes.

Every check answers one question: is this thing done / broken / blocked?
A check must never raise to its caller; run_check converts any exception into
state="unknown", which NOTIFIES. That inverts the codebase's usual
"swallow and stay quiet" default on purpose: a watchdog that fails silently
is worse than no watchdog.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Literal
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

_GITHUB_REPO = "RevanParimi/StockAgent"     # verified via `git remote get-url origin`
_IST = ZoneInfo("Asia/Kolkata")

# "failed" is a production watch's violation (PR-034, watches.py).
CheckState = Literal["satisfied", "pending", "blocked", "unknown", "failed"]

# Patched in tests; prod cwd is /app so data/ is the mounted volume.
_DATA_DIR = Path("data")


@dataclass(frozen=True)
class CheckResult:
    state: CheckState
    detail: str
    evidence: dict = field(default_factory=dict)
    # While the entry stays pending/blocked, notify at most once every this
    # many days. 1 (the default) is the usual daily warning; a check raises it
    # only for a state the owner has knowingly deferred.
    repeat_days: int = 1
    # With repeat_days above 1: a fault that follows a satisfied run is told
    # at once, not held until the earlier notice is repeat_days old (FIX-057).
    speak_when_new: bool = False
    # With speak_when_new: what is at fault (job ids, sources, symbols). One
    # not yet told is told at once, though the entry already stands (SA-034).
    subjects: tuple[str, ...] = ()
    # With `satisfied`: closes with no "now satisfied" notice, for an entry
    # whose faults end by ageing rather than by being fixed (SA-034).
    quiet: bool = False


CHECKS: dict[str, Callable[[], CheckResult]] = {}


def check(name: str):
    """Register a check under `name` for reference from milestones.yaml."""
    def _wrap(fn: Callable[[], CheckResult]) -> Callable[[], CheckResult]:
        if name in CHECKS:
            raise ValueError(f"check {name!r} already registered")
        CHECKS[name] = fn
        return fn
    return _wrap


def run_check(name: str) -> CheckResult:
    """Run a check by name. Never raises."""
    fn = CHECKS.get(name)
    if fn is None:
        return CheckResult("unknown", f"check {name!r} is not registered")
    try:
        return fn()
    except Exception as exc:
        logger.warning("[watchdog] check %s raised: %s", name, exc, exc_info=True)
        return CheckResult("unknown", f"check {name!r} raised: {exc}")


# ---------------------------------------------------------------------------
# Atlas C11
# ---------------------------------------------------------------------------

def _data_dir() -> Path:
    """Resolved at call time so tests patching _DATA_DIR affect prep too."""
    return _DATA_DIR


def _atlas_prep_marker() -> Path:
    """Written by atlas_cutover_prep once the ETL has run successfully."""
    return _data_dir() / "atlas_prep_done.json"


def _atlas_prep_record() -> dict | None:
    try:
        return json.loads(_atlas_prep_marker().read_text(encoding="utf-8"))
    except Exception:
        return None


def _atlas_enabled() -> bool:
    """Resolve the atlas flag through the SAME call the running code uses —
    `cfg("atlas.enabled", env="ATLAS_ENABLED", fallback=False)`, i.e. env
    override > config.yaml > False.

    `atlas_cutover_pending` used to read `os.getenv("ATLAS_ENABLED")` directly,
    which made the documented cutover invisible to the watchdog: the flip is one
    line in config.yaml and prod does NOT set the env var, so doing it correctly
    left the milestone nagging forever. Calling `enabled()` reads config only —
    it opens no connection, so it cannot create atlas.db and trip the pre-flight.
    """
    from services.data.stores import atlas_store
    return bool(atlas_store.enabled())


@check("atlas_cutover_pending")
def atlas_cutover_pending() -> CheckResult:
    """Satisfied once the atlas flag RESOLVES true (config.yaml or the env
    override). Until then, report whether the documented pre-flight is still
    clean (atlas.db absent, portfolio/ holding only the primary user) — a dirty
    pre-flight means the human's next step is investigation, not the cutover.

    The flag is consulted FIRST, before the pre-flight, because the cutover
    necessarily leaves atlas.db behind: checking the pre-flight first would
    report a finished cutover as "DIRTY, investigate".
    """
    if _atlas_enabled():
        return CheckResult(
            "satisfied", "atlas.enabled resolves true — cutover done.",
            {"atlas_enabled": True,
             "via_env": bool((os.getenv("ATLAS_ENABLED") or "").strip())})

    atlas_db = _DATA_DIR / "atlas.db"
    portfolio = _DATA_DIR / "portfolio"
    dirs = sorted(p.name for p in portfolio.iterdir() if p.is_dir()) \
        if portfolio.is_dir() else []
    unexpected = [d for d in dirs if d != "primary"]
    prepared = _atlas_prep_record()
    evidence = {"atlas_enabled": False,
                "atlas_db_present": atlas_db.exists(),
                "portfolio_dirs": dirs,
                "prepared_at": (prepared or {}).get("at")}

    if atlas_db.exists():
        # Our OWN prep creates atlas.db. Without distinguishing that from an
        # unexplained one, Saturday's prep would make Sunday — the last day of
        # the window — report "pre-flight DIRTY, investigate", talking the user
        # out of the very cutover this milestone exists to land.
        if prepared and prepared.get("validated"):
            return CheckResult(
                "pending",
                f"ETL already run and VALIDATED by the watchdog at "
                f"{prepared.get('at')} ({prepared.get('result')}). "
                "Ready to flip — the flag is still off.", evidence)
        if prepared:
            fails = "; ".join(prepared.get("failures") or []) or "see logs"
            return CheckResult(
                "blocked",
                f"ETL ran at {prepared.get('at')} but its validation FAILED "
                f"({fails[:180]}). Do NOT flip the flag until this is "
                "resolved.", evidence)
        return CheckResult(
            "blocked",
            "Pre-flight DIRTY: data/atlas.db already exists and the watchdog "
            "did not create it — investigate before cutting over.", evidence)
    if unexpected:
        return CheckResult(
            "blocked",
            f"Pre-flight DIRTY: unexpected portfolio dirs {unexpected} "
            "(expected only 'primary').", evidence)
    return CheckResult(
        "pending",
        "Pre-flight clean (atlas.db absent, portfolio/ = only 'primary'). "
        "atlas.enabled is still false.", evidence)


# ---------------------------------------------------------------------------
# Standing invariants
# ---------------------------------------------------------------------------

def _today() -> date:
    return datetime.now(_IST).date()


_REGISTRY_RELPATH = "config/milestones.yaml"


def _github_registry_text() -> str | None:
    """config/milestones.yaml as it stands on origin/main. None if unavailable."""
    import base64
    token = os.getenv("GITHUB_TOKEN") or ""
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        f"https://api.github.com/repos/{_GITHUB_REPO}/contents/"
        f"{_REGISTRY_RELPATH}?ref=main", headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read())
    raw = payload.get("content")
    if not raw:
        return None
    return base64.b64decode(raw).decode("utf-8")


def _local_registry_text() -> str | None:
    try:
        return Path(_REGISTRY_RELPATH).read_text(encoding="utf-8")
    except Exception:
        return None


def _normalise(text: str) -> str:
    """Compare content, not line endings or trailing whitespace."""
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


@check("registry_is_current")
def registry_is_current() -> CheckResult:
    """Is the DEPLOYED registry the same as the one on origin/main?

    This deliberately compares the registry file rather than the commit SHA.
    Holding unrelated commits back is normal working practice here, so a
    SHA comparison would warn every day and get ignored. What actually
    matters is narrower: a milestone added but never deployed leaves the
    watchdog blind to it — the one way this design silently goes stale.
    """
    local = _local_registry_text()
    if local is None:
        return CheckResult("unknown",
                           f"Could not read the deployed {_REGISTRY_RELPATH}.")
    remote = _github_registry_text()
    if remote is None:
        return CheckResult("unknown",
                           "Could not read the registry from origin/main.")
    if _normalise(local) == _normalise(remote):
        return CheckResult("satisfied",
                           "Deployed registry matches origin/main.")
    return CheckResult(
        "pending",
        "The registry on origin/main differs from the deployed one — a "
        "milestone has been added or changed but not deployed, so the "
        "watchdog is blind to it. Redeploy.")


def _api_usage() -> dict:
    from services.data.stores.api_usage import get_usage
    return get_usage()


@check("serper_counter_current_month")
def serper_counter_current_month() -> CheckResult:
    usage = _api_usage()
    month = str(usage.get("month") or "")
    expected = _today().strftime("%Y-%m")
    if month == expected:
        return CheckResult("satisfied", f"Counter is on {month}.",
                           {"month": month})
    return CheckResult(
        "pending",
        f"API usage counter still reads {month!r}, expected {expected!r} — "
        "the monthly rollover did not happen.", {"month": month})


def _scorecard_dir() -> Path:
    from core.config import settings
    return Path(settings.SCORECARD_DIR)


@check("monthly_scorecard_written")
def monthly_scorecard_written() -> CheckResult:
    """The scorecard file is named for the COMPLETED month, so on any day in
    September the file to look for is 2026-08_scorecard.json. CLEAN-003: with
    the learning diagnostics off no scorecard is written, so none is awaited."""
    from core.config import settings
    if not settings.RL_LEARNING_DIAGNOSTICS_ENABLED:
        return CheckResult("satisfied", "The monthly scorecard is switched off "
                           "(rl.learning_diagnostics_enabled).")
    today = _today()
    prev = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    path = _scorecard_dir() / f"{prev}_scorecard.json"
    if path.exists():
        return CheckResult("satisfied", f"{prev} scorecard present.",
                           {"path": str(path)})
    return CheckResult("pending", f"{prev} scorecard is missing at {path}.",
                       {"path": str(path)})


_AUDIT_RUN_PATH = _DATA_DIR / "audit_last_run.json"


def _audit_counts() -> dict:
    """Last nightly grading summary, persisted by the audit job."""
    return json.loads(_AUDIT_RUN_PATH.read_text(encoding="utf-8"))


@check("audit_graded_when_due")
def audit_graded_when_due() -> CheckResult:
    """Closes the hole in alert_job_partial_output, which returns early when
    expected <= 0. On 2026-08-07 graded=0 AND skipped_unpriceable=0, so
    expected was 0 and NO alert fired for a 0/119 grading run.

    Two failure modes, both invisible before this: the nightly stopped running
    at all, and the nightly ran but produced nothing while having work to do.
    """
    try:
        run = _audit_counts()
    except FileNotFoundError:
        return CheckResult("pending",
                           "No audit run summary yet — the nightly has not "
                           "completed since the watchdog was deployed.")

    last = date.fromisoformat(str(run["date"]))
    age = (_today() - last).days
    if age > 2:
        return CheckResult(
            "pending",
            f"Last audit run was {last} ({age} days ago) — the nightly has "
            "stopped running.", run)

    graded = int(run.get("graded") or 0)
    present = int(run.get("already_present") or 0)
    pending_rows = int(run.get("pending_rows") or 0)
    if graded == 0 and present == 0 and pending_rows > 0:
        return CheckResult(
            "pending",
            f"The auditor graded 0 and carried 0 forward while {pending_rows} "
            "advice row(s) exist — the 0/119 signature. Check the ^NSEI "
            "benchmark fetch.", run)
    return CheckResult(
        "satisfied",
        f"Last run {last}: graded={graded}, already_present={present}.", run)


def _identity_counts() -> tuple[int, int]:
    """(accounts in users.db, mirrored rows in atlas.db). Called only once the
    flag is on — `user_ids()` opens atlas.db, which CREATES it, and a
    pre-cutover atlas.db reads as a dirty pre-flight."""
    from services.data.stores import atlas_store, user_store
    return user_store.count_users(), len(atlas_store.user_ids())


@check("users_mirrored")
def users_mirrored() -> CheckResult:
    """Does every users.db account have its atlas.db mirror row?

    Signup writes users.db; `atlas_store.user_ids()` — the set the brief and
    autopilot fan out over — reads atlas.db. The mirror between them is written
    non-fatally, and unlike the user_instruments index there is no nightly
    rebuild to quietly repair it. A dropped mirror is therefore a person who
    authenticates fine and receives nothing: exactly the class of silent
    failure this watchdog exists to end.
    """
    if not _atlas_enabled():
        return CheckResult(
            "satisfied",
            "Atlas plane is off — users.db is the sole identity store.",
            {"atlas_enabled": False})
    n_users, n_mirrored = _identity_counts()
    evidence = {"atlas_enabled": True, "users_db": n_users,
                "atlas_db": n_mirrored}
    if n_users == n_mirrored:
        return CheckResult("satisfied",
                           f"{n_users} user(s), all mirrored into atlas.db.",
                           evidence)
    if n_mirrored < n_users:
        return CheckResult(
            "pending",
            f"{n_users - n_mirrored} of {n_users} account(s) are missing from "
            "atlas.db — they can log in but receive no brief and no autopilot. "
            "Re-run scripts/atlas_etl.py (idempotent).", evidence)
    return CheckResult(
        "pending",
        f"atlas.db holds {n_mirrored - n_users} user row(s) that users.db does "
        "not — a delete cascade half-failed. Reconcile before trusting the "
        "fan-out set.", evidence)


_BACKUP_STALE_HOURS = 36      # the backup is nightly; older means a run was missed


def _backup_status() -> dict | None:
    """data/backups/backup_status.json, written by every nightly backup run."""
    try:
        return json.loads((_data_dir() / "backups" / "backup_status.json")
                          .read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def _hours_since(stamp: object) -> float | None:
    try:
        when = datetime.fromisoformat(str(stamp))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - when).total_seconds() / 3600.0


@check("backup_recoverable")
def backup_recoverable() -> CheckResult:
    """SA-007. Is last night's archive restorable, and is a copy of it
    confirmed somewhere the app volume does not host?

    A zip beside the data it protects is not a recovery strategy (audit F17),
    and before SA-007 its absence only reached a log line. Every miss is
    reported: the job not running, the restore drill failing, a file the
    backup could not copy (SA-036 step C: a bad database, named every
    morning until it is repaired), no confirmed off-site copy, and data the
    drill flagged (a rewritten ledger).
    """
    status = _backup_status()
    if status is None:
        return CheckResult("pending", "No backup status yet — the nightly backup "
                           "(23:30 IST) has not completed since this check was deployed.")
    drill = status.get("drill") or {}
    offsite = status.get("offsite") or {}
    run_age = _hours_since(status.get("last_run_at"))
    copy_age = _hours_since(status.get("last_offsite_confirmed_at"))
    reason = offsite.get("reason") or "no reason recorded"
    left_out = [e for e in (status.get("not_archived") or []) if isinstance(e, dict)]
    evidence = {"archive": status.get("archive"),
                "run_age_hours": None if run_age is None else round(run_age, 1),
                "drill_ok": drill.get("ok"), "drill_warnings": len(drill.get("warnings") or []),
                "not_archived": [e.get("path") for e in left_out],
                "offsite_target": offsite.get("target"),
                "offsite_age_hours": None if copy_age is None else round(copy_age, 1),
                "offsite_reason": offsite.get("reason")}
    if run_age is None or run_age > _BACKUP_STALE_HOURS:
        # SA-007 review F2: a run that raises writes no status either.
        return CheckResult("pending", f"The nightly backup last wrote its status at "
                           f"{status.get('last_run_at')}: the job has stopped, or every run "
                           "since failed before it could write one.", evidence)
    if not drill.get("ok"):
        first = (drill.get("errors") or ["no error recorded"])[0]
        return CheckResult("pending", f"{status.get('archive')} FAILED its restore drill "
                           f"({first}), so it was not sent off-site.", evidence)
    if left_out:
        more = f" (and {len(left_out) - 1} more)" if len(left_out) > 1 else ""
        if offsite.get("confirmed"):
            where = "its encrypted copy is confirmed off-site"
        elif not offsite.get("target"):
            where = "no off-site target is configured"
        else:
            where = f"its off-site copy was not confirmed ({reason})"
        return CheckResult("pending", f"{left_out[0].get('path')} could not be archived last "
                           f"night ({left_out[0].get('error')}){more}. Every other file was "
                           f"archived and passed the restore drill; {where}. Local rotation "
                           "keeps the newest archive that passed its drill with every file "
                           "in it.", evidence)
    if copy_age is None:
        if not offsite.get("target"):
            # No target configured: the owner deferred the bucket (2026-09-29),
            # so remind weekly. Data the drill flagged still warns daily.
            if drill.get("warnings"):
                return CheckResult("pending", f"The backup's drill flagged: "
                                   f"{drill['warnings'][0]} (and no off-site target is "
                                   "configured).", evidence)
            return CheckResult("pending", f"No off-site copy has ever been confirmed ({reason}). "
                               "Every backup sits on the volume it protects. This reminder "
                               "repeats weekly until a target is configured.", evidence,
                               repeat_days=7)
        return CheckResult("pending", f"No off-site copy has ever been confirmed ({reason}). "
                           "Every backup sits on the volume it protects.", evidence)
    if not offsite.get("confirmed"):
        return CheckResult("pending", f"Last night's off-site copy was not confirmed "
                           f"({reason}); the newest confirmed copy is {copy_age:.0f}h old.",
                           evidence)
    if drill.get("warnings"):
        return CheckResult("pending", f"The backup is off-site, but its drill flagged: "
                           f"{drill['warnings'][0]}", evidence)
    return CheckResult("satisfied", f"{status.get('archive')} passed its restore drill; "
                       f"its encrypted copy is confirmed off-site.", evidence)


# LOG-1: the folders of the log archive under data/logs.
_LOG_ARCHIVE_FOLDERS = ("console", "llm_log")


def _folder_bytes(folder: Path) -> int:
    """The size of every file under `folder`; 0 when it does not exist. A file
    that goes while it is being counted (a day being gzipped) is skipped; any
    other error raises, so the check reads unknown, never small."""
    if not folder.exists():
        return 0
    total = 0
    for path in folder.rglob("*"):
        try:
            if path.is_file():
                total += path.stat().st_size
        except FileNotFoundError:
            continue
    return total


LOW_DAYS_NAMED = 30  # a day read too little is named this long; it stays open for good


@check("metrics_current")
def metrics_current() -> CheckResult:
    """DATA-2. Names last night's faults of the logs-to-figures bridge: it did
    not run, a source failed (counted again the next night), a recent day was
    read too little to be believed."""
    from core.config import settings
    from services.data.stores import metrics_store
    from services.data.stores.metrics_cards import CARDS

    if not settings.METRICS_ENABLED:
        return CheckResult("satisfied", "The metrics bridge is switched off.", quiet=True)
    now = _now_ist()
    runs = metrics_store.runs()
    if not runs:
        return CheckResult("unknown", "The metrics bridge has not run yet.")
    yesterday = (now.date() - timedelta(days=1)).isoformat()
    due = now.date().isoformat() if (now.hour, now.minute) >= (6, 30) else yesterday
    last = max(r["ran_on"] for r in runs.values())
    if last < due:
        return CheckResult("pending", f"The metrics bridge has not run since {last}.",
                           {"last_run": last}, subjects=("bridge",))
    # A source's subject says what is wrong with it, so that a failure is said at
    # once even while the source is already named for a day read too little.
    faults: dict[str, str] = {}
    subjects: list[str] = []
    empty: list[str] = []
    recent = (now.date() - timedelta(days=LOW_DAYS_NAMED)).isoformat()
    for source in sorted(card.source for card in CARDS):
        run = runs.get(source)
        if run is None or run["ran_on"] < due:      # a night that stopped part way
            faults[source] = "never counted" if run is None else f"not counted since {run['ran_on']}"
            subjects.append(source)
            continue
        days = metrics_store.days_of(source)
        if not days:
            empty.append(source)
        low = sorted(d for d, v in days.items() if d >= recent and v["read"]
                     and v["understood"] < metrics_store.UNDERSTOOD_MIN * v["read"])
        if run["error"]:
            faults[source] = f"not counted ({run['error']})"
            subjects.append(source)
        elif low:
            faults[source] = (f"{len(low)} day(s) read too little, the last {low[-1]}: "
                              f"{metrics_store.not_known(days, low[-1])}")
            subjects.append(f"{source}:low")
        elif yesterday in days and "usually" in (why := metrics_store.not_known(days, yesterday) or ""):
            faults[source] = f"{yesterday}: {why}"
            subjects.append(f"{source}:usual")
    evidence = {"last_run": last, "faults": faults, "empty": empty}
    if faults:
        said = "; ".join(f"{s}: {why}" for s, why in faults.items())
        return CheckResult("pending", f"Last night's figures are not complete. {said}.", evidence,
                           repeat_days=7, speak_when_new=True, subjects=tuple(subjects))
    nothing = f" Nothing yet in: {', '.join(empty)}." if empty else ""
    return CheckResult("satisfied", f"{len(CARDS) - len(empty)} sources counted up to {yesterday}.{nothing}",
                       evidence, quiet=True)


@check("history_archive")
def history_archive() -> CheckResult:
    """DATA-3. Names last night's faults of the history archive (closed months
    of the run logs to the bucket): it did not run, a month failed, a month
    that should have left the volume waits, a store is in no class."""
    from core.config import settings
    from services.data.stores import history

    if not settings.HISTORY_ENABLED:
        return CheckResult("satisfied", "The history archive is switched off.", quiet=True)
    last = history.last_run(_DATA_DIR)
    if last is None:
        return CheckResult("unknown", "The history archive has not run yet.")
    yesterday = (_now_ist().date() - timedelta(days=1)).isoformat()
    if last["ran_on"] < yesterday:
        return CheckResult("pending", f"The history archive has not run since {last['ran_on']}.",
                           {"last_run": last["ran_on"]}, subjects=("run",))
    said = [f"{what}: {why}" for what, why in last["faults"].items()]
    said += [f"{what} stays on the volume: {why}" for what, why in last["waiting"].items()]
    if last["unclassed"]:
        said.append(f"in no class (store_classes.py): {', '.join(last['unclassed'])}")
    evidence = {key: last[key] for key in ("ran_on", "state", "archived", "rolled", "left", "freed_bytes")}
    if said:
        return CheckResult("pending", f"Nothing was removed where in doubt. {'; '.join(said)}.", evidence,
                           repeat_days=7, speak_when_new=True,
                           subjects=(*last["faults"], *last["waiting"], *last["unclassed"]))
    if last["state"] != "ran":
        return CheckResult("satisfied", "No bucket is set: no month is archived and none leaves.",
                           evidence, quiet=True)
    return CheckResult("satisfied", f"{len(last['archived'])} month(s) archived and {len(last['left'])} "
                       f"left the volume in the night of {last['ran_on']}.", evidence, quiet=True)


@check("log_archive_size")
def log_archive_size() -> CheckResult:
    """LOG-1. The console and model-call log archive is never pruned, so say
    when it passes `logging.console_archive.warn_above_mb`. At the measured
    rate that takes years: passing it sooner means something writes far more
    than it did, such as a repeating error. The owner decides what then."""
    from core.config import settings
    from services.data.stores.console_archive import logs_dir

    root = logs_dir()
    sizes = {name: _folder_bytes(root / name) for name in _LOG_ARCHIVE_FOLDERS}
    total, limit_mb = sum(sizes.values()), int(settings.LOG_ARCHIVE_WARN_MB)
    evidence = {"bytes": total, "limit_mb": limit_mb, **sizes}
    held = ", ".join(f"{name} {size / 1_000_000:.1f} MB" for name, size in sizes.items())
    if total > limit_mb * 1_000_000:
        return CheckResult("pending", f"The log archive holds {total / 1_000_000:.0f} MB, "
                           f"above the {limit_mb} MB line ({held}). Nothing deletes it.",
                           evidence)
    return CheckResult("satisfied", f"The log archive holds {total / 1_000_000:.1f} MB of "
                       f"the {limit_mb} MB line ({held}).", evidence)


def _store_size_rows() -> list[dict]:
    from services.data.stores import log_store
    from services.data.stores.store_sizes import WINDOW_DAYS
    since = _now_ist().date() - timedelta(days=WINDOW_DAYS)
    return log_store.store_size_rows(since.isoformat())


@check("volume_free_space")
def volume_free_space() -> CheckResult:
    """LOG-2 step B. Records that retention rules used to delete are archived
    on the volume, so the volume only grows: say when its free space falls
    below `watchdog.volume_free_warn_mb`. A volume that cannot be read raises,
    so the check reads unknown, never full or empty.

    DATA-1: the nightly sizes say how fast it grows, which stores grow most and
    the day that line is reached. It warns `watchdog.volume_warn_days_ahead`
    days before that day (weekly), and names a store that doubled in a night."""
    import shutil
    from core.config import settings
    from services.data.stores.store_sizes import growth

    usage = shutil.disk_usage(_data_dir())
    limit_mb = int(settings.VOLUME_FREE_WARN_MB)
    free_mb, total_mb = usage.free / 1_000_000, usage.total / 1_000_000
    evidence = {"free_bytes": usage.free, "total_bytes": usage.total,
                "used_bytes": usage.used, "limit_mb": limit_mb}
    pace = growth(_store_size_rows(), room_bytes=usage.free - limit_mb * 1_000_000,
                  today=_now_ist().date())
    evidence["growth"] = pace.as_dict()
    if usage.free < limit_mb * 1_000_000:
        return CheckResult("pending", f"The data volume has {free_mb:.0f} MB free of "
                           f"{total_mb:.0f} MB, below the {limit_mb} MB line. Nothing is "
                           "deleted to make room: grow the volume, or copy the archives "
                           "(data/archive, data/logs) off it.", evidence)
    if pace.doubled:
        return CheckResult("pending", f"{'; '.join(pace.doubled)}. The data volume has "
                           f"{free_mb:.0f} MB free of {total_mb:.0f} MB. {pace.text}", evidence)
    if pace.days_left is not None and pace.days_left <= int(settings.VOLUME_WARN_DAYS_AHEAD):
        return CheckResult("pending", f"The data volume reaches its {limit_mb} MB line in about "
                           f"{pace.days_left} days: {free_mb:.0f} MB free now. {pace.text}",
                           evidence, repeat_days=7)
    return CheckResult("satisfied", f"The data volume has {free_mb:.0f} MB free of "
                       f"{total_mb:.0f} MB (warns below {limit_mb} MB). {pace.text}", evidence)


def _openrouter_key_expiry() -> dict:
    from core.ops.expiry import read_openrouter_key_expiry
    return read_openrouter_key_expiry()


_NEW_OPENROUTER_KEY = ("Make a new key at openrouter.ai/settings/keys and put it in Railway "
                       "as OPENROUTER_API_KEY.")
_KEY_REFUSED = ("http_401", "http_403")


@check("expiries_ahead")
def expiries_ahead() -> CheckResult:
    """EXPIRY-1. Pending while anything in config/expiries.yaml, or the
    OpenRouter key (its end date read live), ends within the calendar's
    `warn_days` or has ended, or while OpenRouter refuses the key. A calendar
    that cannot be read raises, and a key date that cannot be read leaves the
    check unknown: neither passes."""
    from core.ops import expiry

    warn_days, items = expiry.load()
    today = _today()
    key = _openrouter_key_expiry()
    listed = {i.id for i in items}
    if key["expires"] is not None:
        items = items + [expiry.Expiry(
            "openrouter_key", "The OpenRouter key", key["expires"], _NEW_OPENROUTER_KEY)]
    soon = expiry.due(items, today, warn_days)
    evidence = {"warn_days": warn_days, "due": [i.id for i in soon],
                "openrouter_key": key["status"]}
    said = [f"{expiry.when(i, today)}. {i.action}" for i in soon]
    if any(i.id in listed for i in soon):       # the key read live has no line there
        said.append("After renewing, set the new date in config/expiries.yaml.")
    unread = ""
    if key["error_type"] in _KEY_REFUSED:
        said.append(f"OpenRouter refused the key ({key['error_type']}): it may have ended "
                    f"or been revoked. {_NEW_OPENROUTER_KEY}")
    elif key["status"] == "dark":
        unread = f"The OpenRouter key's end date could not be read ({key['error_type']})."
    if said:
        return CheckResult("pending", " ".join(said + ([unread] if unread else [])), evidence)
    if unread:
        return CheckResult("unknown", unread, evidence)
    following = min(items, key=lambda i: i.expires)
    return CheckResult("satisfied", f"Nothing ends within {warn_days} days. Next: "
                       f"{expiry.when(following, today)}.", evidence)


@check("manual_confirmation")
def manual_confirmation() -> CheckResult:
    """No programmatic signal exists; stays pending until the entry is removed
    from the registry. Deliberately dumb — a date-only reminder."""
    return CheckResult("pending", "Awaiting manual confirmation.")


# ---------------------------------------------------------------------------
# PI Prospect — IPO feed liveness
# ---------------------------------------------------------------------------

@check("ipo_cache_fresh")
def ipo_cache_fresh() -> CheckResult:
    """The IPO cache is refreshed twice daily by the ipo_refresh jobs.
    `fetched_at` is when NSE's lists were last read (FIX-064), so a stale one
    means the jobs are not running or cannot read NSE. The brief keeps
    rendering the old issues either way, with no error on it."""
    from core.config import settings

    max_age = float(getattr(settings, "IPO_CACHE_MAX_AGE_HOURS", 48))
    path = _data_dir() / "market_cache" / "ipo.json"
    if not path.exists():
        return CheckResult("pending", f"IPO cache absent at {path}",
                           {"path": str(path)})
    try:
        stamp = json.loads(path.read_text(encoding="utf-8")).get("fetched_at") or ""
        if not stamp:
            return CheckResult(
                "pending", "NSE's IPO lists have never been read: the cache holds "
                "no good read.", {"path": str(path)})
        fetched = datetime.fromisoformat(stamp)
    except Exception as exc:
        return CheckResult("pending", f"IPO cache timestamp unreadable: {exc}",
                           {"path": str(path)})
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    age_h = (datetime.now(timezone.utc) - fetched).total_seconds() / 3600.0
    evidence = {"fetched_at": stamp, "age_hours": round(age_h, 1),
                "max_age_hours": max_age}
    if age_h > max_age:
        return CheckResult(
            "pending",
            f"IPO cache is stale — NSE's IPO lists were last read {age_h:.1f}h "
            f"ago (limit {max_age:.0f}h). The twice-daily ipo_refresh job is not "
            f"running, or cannot read NSE.",
            evidence)
    return CheckResult("satisfied", f"IPO cache {age_h:.1f}h old.", evidence)


def _capture_not_due_yet(rec: dict, now: datetime, refresh_hour: int) -> bool:
    """True when no scheduled capture can yet have run for this open issue.

    The day's first capture is `ipo.refresh_hour` (08:00 IST); this watchdog
    runs at 06:30. So an issue whose window opens today legitimately has no
    snapshot until 08:00, and flagging it before then reports normal operation
    as a fault.

    An issue that opened on an earlier day HAS had at least one refresh since,
    so a missing snapshot there is real. An unparseable start date is treated
    as due — better a false alarm than silently excusing a genuine hole.
    """
    try:
        start = date.fromisoformat(str(rec.get("issue_start") or ""))
    except ValueError:
        return False
    if start < now.date():
        return False
    return now.hour < refresh_hour


@check("ipo_signals_accruing")
def ipo_signals_accruing() -> CheckResult:
    """An OPEN issue with no capture snapshot means the P2 ledger has stopped
    accruing. Silent by nature: a dead ledger and a quiet IPO month look
    identical until P3 needs the data and finds a hole in it.

    Two things it deliberately does NOT flag:

    * A month with no open IPO window. A quiet month is not a fault.
    * An issue whose window opened TODAY, before the day's first capture is
      due. This watchdog runs at 06:30 IST and the first capture runs at
      `ipo.refresh_hour` (08:00), so without this guard every new IPO window
      would raise an alarm on its first morning — roughly 90 minutes before
      capture was ever scheduled to happen. Observed live on 2026-08-18 with
      LALITHAA/HORIZONIND open; an alarm that fires on normal operation is the
      cry-wolf failure this check exists to avoid.
    """
    from core.config import settings
    from core.ipo.calendar import issue_state
    from core.ipo.signals import IpoSignalStore

    path = _data_dir() / "market_cache" / "ipo.json"
    if not path.exists():
        return CheckResult("satisfied", "No IPO cache yet — nothing to capture.",
                           {"path": str(path)})
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
        now = datetime.now(_IST)
        today = now.date()
        refresh_hour = int(getattr(settings, "IPO_REFRESH_HOUR", 8))
        rows = (cache.get("current") or []) + (cache.get("upcoming") or [])
        open_symbols: list[str] = []
        awaiting_first: list[str] = []
        for r in rows:
            if not isinstance(r, dict) or issue_state(r, today) != "open":
                continue
            symbol = r.get("symbol", "")
            # NSE lists an open issue in BOTH `current` and `upcoming`, so the
            # raw concatenation repeats every symbol. Without this the operator
            # alert reads "LALITHAA, HORIZONIND, LALITHAA, HORIZONIND".
            if not symbol or symbol in open_symbols or symbol in awaiting_first:
                continue
            if _capture_not_due_yet(r, now, refresh_hour):
                awaiting_first.append(symbol)
            else:
                open_symbols.append(symbol)
    except Exception as exc:
        # Covers a bad parse AND a malformed shape (top-level JSON not a dict,
        # or current/upcoming not lists) — either way the cache is corrupt,
        # not quiet, so this is a real "pending", not a crash.
        return CheckResult("pending", f"IPO cache unreadable: {exc}",
                           {"path": str(path)})

    if not open_symbols:
        if awaiting_first:
            return CheckResult(
                "satisfied",
                f"{len(awaiting_first)} window(s) opened today; the first capture "
                f"is not due until {refresh_hour:02d}:00 IST.",
                {"open_issues": 0, "awaiting_first_capture": awaiting_first})
        return CheckResult("satisfied", "No open IPO window — nothing to capture.",
                           {"open_issues": 0})

    try:
        store = IpoSignalStore(base_dir=str(_data_dir() / "ipo"))
        missing = [s for s in open_symbols if not store.load_symbol(s)]
    except Exception as exc:
        # A permission error or unreadable ledger means capture cannot be
        # confirmed for issue(s) that are open right now — that is itself
        # worth surfacing, not something to let bubble up and rely on
        # run_check's outer net to catch.
        return CheckResult(
            "pending",
            f"IPO capture ledger unreadable: {exc}. Cannot confirm capture is "
            f"landing for open issue(s): {', '.join(open_symbols)}.",
            {"open_issues": len(open_symbols), "error": str(exc)})

    evidence = {"open_issues": len(open_symbols), "missing": missing,
                "awaiting_first_capture": awaiting_first}
    if missing:
        return CheckResult(
            "pending",
            f"IPO capture ledger has no snapshot for open issue(s): "
            f"{', '.join(missing)}. The refresh job is running but capture is "
            f"not landing — check ipo.signals_enabled and the ledger path.",
            evidence)
    return CheckResult(
        "satisfied",
        f"Capture ledger has snapshots for all {len(open_symbols)} open issue(s).",
        evidence)


def _switch_report() -> dict:
    """Seam for tests — the real graded-outcome report."""
    from core.audit.report import build_report
    return build_report()


@check("switch_lane_has_sample")
def switch_lane_has_sample() -> CheckResult:
    """Satisfied once the switch lane has enough NON-OVERLAPPING pairs to say
    anything at all.

    Until then the question "do switch ideas actually work out?" has no answer,
    and this reports how far off it is rather than going quiet. It reads
    n_effective, never raw n: daily capture of the same pair produces many rows
    and almost no additional information, so gating on raw n would declare the
    question answerable while the evidence is one observation repeated.
    """
    report = _switch_report()
    block = report.get("switch_rule") or {}
    floor = int(report.get("min_n") or 30)
    n_eff = int(block.get("n_effective") or 0)
    evidence = {"n_effective": n_eff, "n_raw": block.get("n"), "floor": floor}
    if n_eff >= floor:
        return CheckResult(
            "satisfied",
            f"Switch lane has {n_eff} independent pairs (floor {floor}) — "
            f"verdict {block.get('verdict')}.", evidence)
    return CheckResult(
        "pending",
        f"Switch lane has {n_eff} independent pair(s) of {floor} needed "
        f"({block.get('n')} raw rows). Still accruing.", evidence)


# ---------------------------------------------------------------------------
# SA-011 — the durable-error backlog
# ---------------------------------------------------------------------------

def _error_backlog_report() -> dict:
    """Seam for tests — refresh the backlog and return what needs attention."""
    from core.ops.error_backlog import report
    return report(include="attention", limit=5)


@check("error_backlog")
def error_backlog() -> CheckResult:
    """Pending while an issue in the durable-error backlog is new, regressed
    or spiking and nobody has triaged it (GET /ops/errors).

    The detail names counts, loggers and fingerprints, never a template: a
    notice travels by push and email, and a log line's text stays behind the
    owner-only endpoint. The `error_backlog_triaged` invariant in
    milestones.yaml uses this check; its notices reach only the owner
    (FIX-008)."""
    rep = _error_backlog_report()
    issues = rep.get("issues") or []
    n = int((rep.get("counts") or {}).get("attention") or 0)
    evidence = {"attention": n, "total": (rep.get("counts") or {}).get("total"),
                "coverage": rep.get("coverage"),
                "caught_up": (rep.get("refresh") or {}).get("caught_up")}
    if n == 0:
        return CheckResult("satisfied", "No new, regressed or spiking issue is untriaged.",
                           evidence)
    states: dict[str, int] = {}
    for i in issues:
        key = i["state"] + (" spiking" if i.get("spiking") else "")
        states[key] = states.get(key, 0) + 1
    top = "; ".join(f"{i['max_level']} {i['logger']} (fp {i['fingerprint']})"
                    for i in issues[:3])
    return CheckResult(
        "pending",
        f"{n} backlog issue(s) need triage ({', '.join(f'{v} {k}' for k, v in sorted(states.items()))}"
        f"{' among the top 5' if n > len(issues) else ''}). Top: {top}. "
        "Triage at GET /ops/errors; mark acknowledged, fixed or wontfix.",
        evidence)


# ---------------------------------------------------------------------------
# FIX-011 — the sources behind the discovery screen's guards
# ---------------------------------------------------------------------------

_GUARD_DARK_DAYS = 7
_GUARD_DARK_EFFECT = {
    "surveillance": "the ASM/GSM and suspension gates pass every symbol",
    "float_mcap": "the free-float market-cap floor passes every symbol",
    "promoter_pledge": "the promoter-pledge gate passes every symbol",
}


def _read_screens() -> list[dict]:
    """Every persisted screen that can be read, oldest first."""
    from core.config import settings
    out = []
    for path in (Path(settings.DISCOVERY_DATA_DIR) / "screens").glob("*_screen.json"):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("[watchdog] screen %s unreadable: %s", path.name, exc)
            continue
        if isinstance(rec, dict) and rec.get("screen_date"):
            out.append(rec)
    return sorted(out, key=lambda r: str(r["screen_date"]))


def _screen_records() -> list[dict]:
    """The screens that ran the guards (a non-empty shortlist), oldest first."""
    return [r for r in _read_screens() if r.get("shortlist_size")]


@check("discovery_guard_sources")
def discovery_guard_sources() -> CheckResult:
    """Pending while a source of the screen's per-symbol guards (NSE's
    surveillance report, Yahoo's float mcap, NSE's pledge rows) has answered
    for no symbol in every screen for 7 days or more: two weekly screens in a
    row. The screen records such a source as one check (`surveillance`,
    `float_mcap`, `promoter_pledge`), keeps every symbol and says so; this
    makes the outage loud before it lasts for months, as NSE's per-symbol meta
    API's did (every cached answer degraded from 11 Jul 2026; found on 20 Oct).
    The pledge source is not judged while `discovery.pledge_guard` is off.
    Example: `surveillance` in the screens of 23 and 30 Oct is pending; in
    the screen of 30 Oct only, it is not yet."""
    from core.config import settings
    from core.discovery.guards import GUARD_SOURCES

    screens = _screen_records()
    if not screens:
        return CheckResult("satisfied", "No screen has run the guards yet.")
    latest = screens[-1]["screen_date"]
    dark_since: dict[str, str] = {}
    for source in GUARD_SOURCES:
        if source == "promoter_pledge" and not settings.DISCOVERY_PLEDGE_GUARD:
            continue
        for rec in reversed(screens):
            if source not in (rec.get("degraded_checks") or []):
                break
            dark_since[source] = str(rec["screen_date"])
    evidence = {"latest_screen": latest, "screens": len(screens), "dark_since": dark_since}
    long_dark = {s: d for s, d in dark_since.items()
                 if (date.fromisoformat(latest) - date.fromisoformat(d)).days >= _GUARD_DARK_DAYS}
    if not long_dark:
        if not dark_since:
            return CheckResult("satisfied",
                               f"Every guard source answered in the screen of {latest}.", evidence)
        return CheckResult(
            "satisfied",
            f"{', '.join(sorted(dark_since))} dark in the screen of {latest}, for under "
            f"{_GUARD_DARK_DAYS} days so far.", evidence)
    return CheckResult(
        "pending",
        "; ".join(f"{s} dark in every screen from {d} to {latest}: {_GUARD_DARK_EFFECT[s]}"
                  for s, d in sorted(long_dark.items())) + ".",
        evidence)


# ---------------------------------------------------------------------------
# FIX-070 — the discovery screen ranks on every signal it is built for
# ---------------------------------------------------------------------------

# Longer than the week between two screens: each dark screen is a new subject
# and is told at once, so the reminder is only for one that nothing replaced.
_SIGNAL_REPEAT_DAYS = 14


@check("discovery_signals_lit")
def discovery_signals_lit() -> CheckResult:
    """Pending while the newest screen ranked without one of its signals: the
    other signals took its weight, so the week's picks differ and nothing else
    says why. Each dark signal is named with its reason and the first screen
    of its dark run. It runs right after the weekly discovery job (config.yaml
    `watchdog.degradation.after_job`); every dark screen is told once and the
    first full one closes it. A screen of an empty price store
    (`universe_size` 0) ranked nothing and names no signal: the one before it
    is judged. Example: NSE's insider list was unreadable on 12 and 19 Dec
    2026; the screens of 11 and 18 Dec are each told on their Saturday."""
    from core.discovery.signals import dark_lines

    screens = [r for r in _read_screens() if r.get("universe_size")]
    if not screens:
        return CheckResult("satisfied", "No screen has ranked a stock yet.")
    newest = screens[-1]
    day = str(newest["screen_date"])
    dark = list(newest.get("dark_signals") or [])
    if not dark:
        return CheckResult("satisfied", f"The screen of {day} ranked on every signal.",
                           {"latest_screen": day})
    dark_since: dict[str, str] = {}
    for name in dark:
        for rec in reversed(screens):
            if name not in (rec.get("dark_signals") or []):
                break
            dark_since[name] = str(rec["screen_date"])
    named = "; ".join(
        line + (f", as in every screen since {dark_since[name]}" if dark_since[name] != day else "")
        for name, line in zip(dark, dark_lines(dark, newest.get("degraded_checks"))))
    if newest.get("shortlist_size"):
        detail = (f"The screen of {day} ranked without {named}. The other signals took "
                  f"{'its' if len(dark) == 1 else 'their'} weight.")
    else:
        detail = f"The screen of {day} ranked no stock, every signal was dark: {named}."
    return CheckResult("pending", detail, {"latest_screen": day, "dark_since": dark_since},
                       repeat_days=_SIGNAL_REPEAT_DAYS, speak_when_new=True,
                       subjects=tuple(f"{name} {day}" for name in dark))


# ---------------------------------------------------------------------------
# FIX-093 — NSE's pledge table answers the discovery screen
# ---------------------------------------------------------------------------

# The filings stand in for an empty table, so one that stays empty is told
# once and then only once in four screens.
_PLEDGE_REPEAT_DAYS = 28


@check("discovery_pledge_table")
def discovery_pledge_table() -> CheckResult:
    """Pending while NSE's pledge table gave no row for the whole shortlist of
    the newest screen. It runs right after the weekly discovery job, like
    `discovery_signals_lit`. A table that stays empty is told on its first
    Saturday and repeated after 28 days; a screen in which no stock at all
    could be checked is told each time. Not judged while
    `discovery.pledge_guard` is off. Example: the table was empty on 24 Dec
    2026 and nothing was used instead: told. Empty again on 1 Jan, with the
    filings read instead: told, since it is another fault. On 8 Jan the same:
    not told again."""
    from core.config import settings
    from core.discovery.pledges import NOBODY_JUDGED, table_fault

    screens = _screen_records()
    if not screens or not settings.DISCOVERY_PLEDGE_GUARD:
        return CheckResult("satisfied", "No screen has asked for pledged shares yet." if not screens
                           else "The pledge rule is switched off (discovery.pledge_guard).")
    newest = screens[-1]
    day = str(newest["screen_date"])
    fault = table_fault(newest.get("degraded_checks"))
    if not fault:
        return CheckResult("satisfied", f"NSE's pledge table answered in the screen of {day}.",
                           {"latest_screen": day})
    since = day
    for rec in reversed(screens):
        if not table_fault(rec.get("degraded_checks")):
            break
        since = str(rec["screen_date"])
    nobody = NOBODY_JUDGED in (newest.get("degraded_checks") or [])
    return CheckResult(
        "pending",
        f"In the screen of {day}, {fault}."
        + (f" The table has been empty in every screen since {since}." if since != day else ""),
        {"latest_screen": day, "dark_since": since},
        repeat_days=_PLEDGE_REPEAT_DAYS, speak_when_new=True,
        subjects=(f"no stock checked {day}" if nobody else f"table empty since {since}",))


# ---------------------------------------------------------------------------
# FIX-026 — every shelf idea and holding has a named sector key
# ---------------------------------------------------------------------------

# Discovery runs weekly, and a holding's key changes only by hand: a weekly
# reminder repeats nothing the owner has not seen. The first notice is not
# delayed unless one went out in the last week.
_SECTOR_REPEAT_DAYS = 7


def _active_shelf_ideas() -> list:
    """Seam for tests — the discovery shelf's active ideas."""
    from core.discovery.shelf import ShelfStore
    return [i for i in ShelfStore().load().ideas if i.status == "active"]


def _held_positions() -> list:
    """Seam for tests — every holding of the portfolios the scheduler runs."""
    from core.portfolio.store import PortfolioStore, active_user_ids
    return [h for user_id in active_user_ids()
            for h in PortfolioStore(user_id=user_id).load().holdings]


@check("sector_keys")
def sector_keys() -> CheckResult:
    """Pending while an active shelf idea or a holding has no configured
    sector key, or "generic": SA-050's sector cap and the shelf's cap cannot
    be checked for it, or count it with unrelated stocks. Also pending while
    an active idea's latest analysis said Yahoo's labels do not fit, or Yahoo
    gave none: its key is named, but worth one look. Each stock is named with
    what its analysis answered (core/discovery/sector_naming.py, FIX-026);
    reminded weekly. Example: ACME shelved with the answer "Pharmaceuticals"
    is pending until a re-dive names "pharma"; a holding filed as "generic"
    stays pending until its key is set."""
    from core.discovery.sector_naming import GENERIC, configured_sectors, describe, status

    keys = configured_sectors()
    urgent: list[str] = []
    look: list[str] = []
    ideas = _active_shelf_ideas()
    for idea in ideas:
        line = f"shelf {describe(idea, keys)}"
        reading = getattr(idea, "sector_reading", None)
        if status(idea, keys) != "named":
            urgent.append(line)
        elif reading is not None and (reading.yahoo_fits is False or reading.yahoo_gap):
            look.append(line)
    held: dict[str, str] = {}
    for h in _held_positions():
        key = str(h.sector or "").strip().lower()
        if key not in keys:
            held[h.symbol] = ("generic" if key == GENERIC
                              else f'"{h.sector}", which is not one of our keys')
    urgent += [f"holding {sym} {what}" for sym, what in sorted(held.items())]
    evidence = {"ideas": len(ideas), "keyless_or_generic": len(urgent), "to_look_at": len(look)}
    if not urgent and not look:
        return CheckResult("satisfied",
                           "Every active shelf idea and holding has a named sector key.",
                           evidence)
    detail = "; ".join(urgent + look) + "."
    return CheckResult("pending", detail, evidence, repeat_days=_SECTOR_REPEAT_DAYS)


# ---------------------------------------------------------------------------
# FIX-057 — a dead channel, a stuck queue, a brief or review that did not run
# ---------------------------------------------------------------------------

_DELIVERY_REMIND_DAYS = 7
# When the scheduler runs the two jobs (IST); a test holds these to its triggers.
_BRIEF_AT = (8, 50)
_REVIEW_AT = (18, 0)
_LOOK_BACK_DAYS = 14


def _now_ist() -> datetime:
    """Seam for tests."""
    return datetime.now(_IST)


def _ist_stamp(iso: str) -> str:
    """'2026-11-26T12:46:00+00:00' -> '26 Nov 18:16 IST'."""
    at = datetime.fromisoformat(iso).astimezone(_IST)
    return f"{at.day} {at:%b %H:%M} IST"


def _outbox_in_use() -> bool:
    from core.config import settings
    from services.data.stores import atlas_store
    return bool(settings.DELIVERY_ENABLED) and atlas_store.enabled()


def _channel_on(channel: str) -> bool:
    from core.config import settings
    return bool(getattr(settings, f"DELIVERY_{channel.upper()}_ENABLED", False))


def _channel_fault(channel: str) -> tuple[str, dict, str]:
    """(the fault in words, or "" when the channel has none; its health; when
    the trouble named began, or "")."""
    from core.config import settings
    from core.delivery.outbox import channel_health

    health = channel_health(channel)
    name = channel.capitalize()
    last = health["last_sent_at"]
    went_out = (f"the last one that went out was {_ist_stamp(last)}" if last
                else "none is on record as sent")
    parts: list[str] = []
    began: list[str] = []
    if health["failed"] >= int(settings.OUTBOX_DEAD_WARN_ROWS):
        began.append(health["first_failed_at"])
        parts.append(f"{name} is failing: {health['failed']} messages could not be sent "
                     f"since {_ist_stamp(health['first_failed_at'])}; {went_out}.")
    oldest = health["oldest_waiting_at"]
    limit = int(settings.OUTBOX_WAITING_WARN_MINUTES)
    if oldest and _now_ist() - datetime.fromisoformat(oldest) > timedelta(minutes=limit):
        began.append(oldest)
        parts.append(f"{name} is stuck: a message has been waiting to be sent since "
                     f"{_ist_stamp(oldest)}, longer than {limit} minutes.")
    return " ".join(parts), health, min(began, default="")


def _channel_check(channel: str, other: str) -> CheckResult:
    name = channel.capitalize()
    if not _outbox_in_use() or not _channel_on(channel):
        return CheckResult("satisfied", f"{name} messages are not queued: the channel, "
                           "delivery or the outbox is switched off.")
    fault, health, began = _channel_fault(channel)
    if not fault:
        last = health["last_sent_at"]
        return CheckResult("satisfied", f"{name} shows no fault" + (
            f"; the last message went out {_ist_stamp(last)}." if last else "."), health)
    if _channel_on(other):
        other_fault, other_health, _ = _channel_fault(other)
        if other_fault:
            how = ("is failing" if other_fault.startswith(f"{other.capitalize()} is failing")
                   else "is stuck")
            fault += f" {other.capitalize()} {how} too."
        # Said only on proof: it sent something after this trouble began.
        elif (other_health["last_sent_at"] or "") > began and not other_health["failed"]:
            fault += f" {other.capitalize()} still works."
    return CheckResult("pending", fault, health, repeat_days=_DELIVERY_REMIND_DAYS,
                       speak_when_new=True)


@check("delivery_email")
def delivery_email() -> CheckResult:
    """FIX-057. Pending while at least `watchdog.outbox_dead_rows` email rows
    have died since the last one the mail server accepted, or one has waited
    longer than `watchdog.outbox_waiting_minutes`. Told the first morning,
    then weekly; resolved once email goes out again."""
    return _channel_check("email", "push")


@check("delivery_push")
def delivery_push() -> CheckResult:
    """FIX-057. As `delivery_email`, for web push."""
    return _channel_check("push", "email")


def _job_history(job_id: str) -> list[dict]:
    """The job's recorded runs, newest first. Raises when no run of any job
    can be read: an unreadable history must not read as a missed job."""
    from services.data.stores.log_store import job_run_rows
    rows = job_run_rows(job_id, limit=30)
    if not rows and not job_run_rows(limit=1):
        raise RuntimeError("the job history could not be read, or holds no run")
    return rows


def _last_due_day(now: datetime, at: tuple[int, int], is_due_day) -> date | None:
    """The newest day whose run should have been recorded by `now`."""
    from core.config import settings
    grace = timedelta(hours=float(settings.DELIVERY_JOB_GRACE_HOURS))
    for back in range(_LOOK_BACK_DAYS):
        day = now.date() - timedelta(days=back)
        due = datetime(day.year, day.month, day.day, at[0], at[1], tzinfo=_IST)
        if is_due_day(day) and due + grace <= now:
            return day
    return None


def _job_ran_check(job_id: str, what: str, at: tuple[int, int], is_due_day,
                   repeat_days: int) -> CheckResult:
    from core.config import settings
    if not settings.DELIVERY_ENABLED:
        return CheckResult("satisfied", "Delivery is switched off: the job is not scheduled.")
    day = _last_due_day(_now_ist(), at, is_due_day)
    if day is None:
        return CheckResult("satisfied", f"No {what} was due in the last {_LOOK_BACK_DAYS} days.")
    label = f"{day:%a} {day.day} {day:%b}"
    ran = {datetime.fromisoformat(r["started_at"]).astimezone(_IST).date()
           for r in _job_history(job_id)}
    evidence = {"job_id": job_id, "due_day": day.isoformat()}
    if day in ran:
        return CheckResult("satisfied", f"The {what} of {label} ran.", evidence)
    return CheckResult(
        "pending", f"The {what} did not run on {label} (job {job_id}, due "
        f"{at[0]:02d}:{at[1]:02d} IST): no run is recorded.", evidence,
        repeat_days=repeat_days, speak_when_new=True)


@check("morning_brief_ran")
def morning_brief_ran() -> CheckResult:
    """FIX-057. The newest trading day's 08:50 brief left a `job_runs` row,
    checked once `watchdog.delivery_job_grace_hours` have passed. It says the
    job ran, not that a message arrived: the channel checks say that."""
    from core.intelligence.rl.nse_calendar import is_trading_day
    return _job_ran_check("morning_brief", "morning brief", _BRIEF_AT, is_trading_day, 1)


@check("weekly_review_ran")
def weekly_review_ran() -> CheckResult:
    """FIX-057. The newest Sunday's 18:00 review left a `job_runs` row."""
    return _job_ran_check("weekly_review", "Sunday review", _REVIEW_AT,
                          lambda day: day.weekday() == 6, _DELIVERY_REMIND_DAYS)


# SA-034: the degradation checks live in their own module; importing it
# registers them. At the foot, since it imports the names above.
from core.ops.watchdog import degradation  # noqa: E402,F401
