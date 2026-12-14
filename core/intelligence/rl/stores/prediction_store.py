"""
tools/prediction_store.py
=========================
JSON-backed persistence layer for the RL Feedback / Adaptive Prediction Loop.

Manages four file types per ticker:
  - prediction_envelope      (per cycle, e.g. MARUTI_2026-04)
  - daily_feedback_log       (per cycle)
  - agent_weight_memory      (permanent, persists across cycles)
  - learning_ledger          (permanent, persists across cycles)

Directory layout (with sector):
  data/predictions/
    _market_ledger.json                       ← P2: scope=market_wide across all sectors
    automobile/
      _shared_ledger.json                     ← P2: scope=sector_wide for this sector
      MARUTI/
        MARUTI_2026-04_prediction_envelope.json
        MARUTI_2026-04_daily_feedback_log.json
        MARUTI_agent_weight_memory.json
        MARUTI_learning_ledger.json

Directory layout (legacy, no sector):
  data/predictions/
    MARUTI/
      MARUTI_2026-04_prediction_envelope.json
      ...

Public API
----------
PredictionStore(ticker, sector=None)
  .save_envelope(env)
  .load_envelope(cycle_id)                  → PredictionEnvelope | None
  .save_feedback_log(log)
  .load_feedback_log(cycle_id)              → DailyFeedbackLog
  .append_feedback_entry(cycle_id, entry)
  .save_weight_memory(wm)
  .load_weight_memory()                     → WeightMemory | None
  .record_weight_observation(record)        [SA-039 observe mode]
  .load_weight_observations()               → list[dict]
  .save_learning_ledger(ll)
  .load_learning_ledger()                   → LearningLedger
  .load_sector_ledger()                     → LearningLedger  [P2]
  .save_sector_ledger(ll)                               [P2]
  .load_market_ledger()                     → LearningLedger  [P2]
  .save_market_ledger(ll)                               [P2]
  .load_all_ledgers()   → tuple[LearningLedger, LearningLedger, LearningLedger]  [P2]
  .current_cycle_id()                       → str  e.g. "MARUTI_2026-04"

LOG-2 step C: before the dossier, a learning ledger (ticker, sector or
market) or the weight observations are rewritten, what the new version no
longer holds is appended to data/archive/predictions/<same path>/<file
stem>.dropped.jsonl (services/data/stores/record_archive.py): the dossier's
capped and folded observations and replaced texts, a ledger's miss events
beyond 12 and lesson evidence beyond its cap, the observations beyond 260
and a re-run's replaced one. A file there that cannot be read is moved into
that archive folder first. When the archive cannot be written the file is
not rewritten (RuntimeError, as for a failed write). Readers never open the
archive, so what they read is unchanged.

LOG-2 step C2: every other save here that writes over a file keeps the same
way what the old version held: an envelope's revised rows (compared row by
row, by date), a feedback log's replaced entry, a control log, the weight
memory, a day's off-market signals; and a ledger now keeps everything a save
changes (a lesson's confidence and counters, a lesson moved to the cold
store, the miss counters), compared lesson by lesson, by lesson id.
"""

from __future__ import annotations

import json
import logging
import threading
from datetime import date
from pathlib import Path

from core.config import settings
from services.data.stores import guest_lane, record_archive

# A dossier save changes these without dropping knowledge: the save stamp,
# two counters and the event-ingestion watermark (working memory, kept out of
# the archive; docs/modules/DELETIONS.md).
_DOSSIER_BOOKKEEPING = ("last_updated", "version", "next_signature_id", "ingested_event_keys")


# A ledger save changes its date stamp without dropping knowledge.
_LEDGER_BOOKKEEPING = ("last_updated",)
# The weight memory's save stamp.
_WEIGHT_MEMORY_BOOKKEEPING = ("last_updated",)


def _keyed_list(data, field: str, key: str):
    """`data` with its list `field` as a dict by `key` (record_archive.keyed),
    so a record that changed keeps only its changed fields."""
    if not isinstance(data, dict):
        return data
    return {**data, field: record_archive.keyed(data.get(field) or [], key)}


def _ledger_keyed(old, new) -> tuple:
    """LOG-2 step C2: a whole ledger, its lessons compared by lesson id (a
    second lesson with the same id is `<id>#2`). Within a lesson, evidence
    lines are compared as a multiset, so the lines its cap cuts are kept, as
    in step C1; each factor's miss events too."""
    return (_keyed_list(old, "lessons", "lesson_id"),
            _keyed_list(new, "lessons", "lesson_id"))


def _envelope_keyed(old, new) -> tuple:
    """LOG-2 step C2: an envelope, its daily rows compared by date, so a daily
    review's revision keeps each row's replaced values (confidence, agent
    scores, assumptions, counts), not each whole row."""
    return (_keyed_list(old, "daily_forecasts", "date"),
            _keyed_list(new, "daily_forecasts", "date"))

# ---------------------------------------------------------------------------
# Module-level per-path locks — protect shared ledger files from concurrent
# reads/writes when the scheduler runs multiple tickers in parallel.
# Per-ticker files don't need this (each ticker has its own directory).
# ---------------------------------------------------------------------------
_SHARED_LOCKS: dict[str, threading.Lock] = {}
_SHARED_LOCKS_META = threading.Lock()


def _get_shared_lock(path: Path) -> threading.Lock:
    key = str(path.resolve())
    with _SHARED_LOCKS_META:
        if key not in _SHARED_LOCKS:
            _SHARED_LOCKS[key] = threading.Lock()
        return _SHARED_LOCKS[key]
from core.schemas.feedback import (
    DailyFeedbackLog,
    FeedbackEntry,
    LearningLedger,
    PredictionEnvelope,
    WeightMemory,
)

logger = logging.getLogger(__name__)


class PredictionStore:
    """
    File-system JSON store for all RL feedback data for one ticker.

    All methods are synchronous. Files are written atomically by writing to a
    temp file then renaming, so a crash mid-write never leaves a corrupt file.

    Parameters
    ----------
    ticker : str
        NSE ticker symbol (e.g. "MARUTI").
    sector : str | None
        Sector name (e.g. "automobile"). When provided, the ticker directory is
        placed under {base_dir}/{sector}/{ticker}/ and shared/market ledger
        methods become available. When None, uses flat {base_dir}/{ticker}/ for
        backward compatibility.
    base_dir : str | None
        Override the predictions root directory (default: settings.PREDICTION_DATA_DIR;
        inside a guest book's review, the guest's: services/data/stores/guest_lane.py).
    """

    def __init__(
        self,
        ticker: str,
        sector: str | None = None,
        base_dir: str | None = None,
    ) -> None:
        self.ticker   = ticker.strip().upper()
        self._sector  = sector
        self._base_dir = Path(base_dir or (guest_lane.predictions_root() if guest_lane.active()
                                           else settings.PREDICTION_DATA_DIR))

        if sector:
            self._dir = self._base_dir / sector / self.ticker
        else:
            self._dir = self._base_dir / self.ticker
        self._dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Cycle ID helpers
    # ------------------------------------------------------------------

    def current_cycle_id(self) -> str:
        """Returns e.g. 'MARUTI_2026-04' for the current calendar month."""
        return self.cycle_id_for(date.today())

    def cycle_id_for(self, target: date) -> str:
        """Cycle id for the calendar month containing target — lets backfill
        review a June date against the June cycle even when today is July."""
        return f"{self.ticker}_{target.year}-{target.month:02d}"

    def _cycle_prefix(self, cycle_id: str) -> str:
        return cycle_id  # already includes ticker

    def _own_sector(self) -> dict:
        """SA-009: objects this store creates carry its sector. Before, a new
        feedback log, weight memory or ledger took the schema default
        "automobile" in every sector's store. A flat store (no sector) still
        leaves the default."""
        return {"sector": self._sector} if self._sector else {}

    # ------------------------------------------------------------------
    # File path helpers
    # ------------------------------------------------------------------

    def _envelope_path(self, cycle_id: str) -> Path:
        return self._dir / f"{cycle_id}_prediction_envelope.json"

    def _feedback_log_path(self, cycle_id: str) -> Path:
        return self._dir / f"{cycle_id}_daily_feedback_log.json"

    def _control_log_path(self, cycle_id: str) -> Path:
        return self._dir / f"{cycle_id}_control_log.json"

    def _weight_memory_path(self) -> Path:
        return self._dir / f"{self.ticker}_agent_weight_memory.json"

    def _learning_ledger_path(self) -> Path:
        return self._dir / f"{self.ticker}_learning_ledger.json"

    # ------------------------------------------------------------------
    # Atomic write helper
    # ------------------------------------------------------------------

    def _write_json(self, path: Path, data: dict) -> None:
        """Write JSON atomically via a temp file to avoid partial writes."""
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
            logger.debug("[PredictionStore] Wrote %s", path.name)
        except OSError as exc:
            logger.error("[PredictionStore] Write failed for %s: %s", path.name, exc,
                         exc_info=True)
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            raise RuntimeError(f"Write failed for {path.name}: {exc}") from exc

    def _keep_dropped(self, path: Path, data: dict, *, what: str,
                      ignore: tuple = (), project=None) -> None:
        """LOG-2 step C: keep what rewriting `path` with `data` drops, before
        the write. Raises RuntimeError (nothing written) when it cannot."""
        try:
            record_archive.keep_before_rewrite(
                path, record_archive.dropped_log_for(path, self._base_dir), data,
                what=what, reason="dropped_by_save", ignore=ignore, project=project)
        except (OSError, ValueError) as exc:
            logger.error("[PredictionStore] Archive failed for %s; not written: %s",
                         path.name, exc, exc_info=True)
            raise RuntimeError(f"Archive failed for {path.name}; not written: {exc}") from exc

    def _read_json(self, path: Path) -> dict | None:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            logger.error("[PredictionStore] Failed to read %s: %s", path.name, exc,
                         exc_info=True)
            return None

    # ------------------------------------------------------------------
    # Prediction Envelope
    # ------------------------------------------------------------------

    def save_envelope(self, envelope: PredictionEnvelope) -> None:
        path, data = self._envelope_path(envelope.cycle_id), envelope.model_dump()
        self._keep_dropped(path, data, what="envelope", project=_envelope_keyed)
        self._write_json(path, data)
        logger.info("[PredictionStore] Saved envelope for cycle %s", envelope.cycle_id)

    def load_envelope(self, cycle_id: str | None = None) -> PredictionEnvelope | None:
        cid = cycle_id or self.current_cycle_id()
        data = self._read_json(self._envelope_path(cid))
        if data is None:
            logger.info("[PredictionStore] No envelope found for cycle %s", cid)
            return None
        return PredictionEnvelope(**data)

    # ------------------------------------------------------------------
    # Living Envelope (RL Phase 2.5, Component 2) — archive before re-forecast
    # ------------------------------------------------------------------

    def _archived_envelopes_dir(self) -> Path:
        return self._dir / "archived_envelopes"

    def load_archived_envelope(self, path: str) -> PredictionEnvelope | None:
        """FIX-027: the envelope archived at `path` (ReforecastEvent.archived_file),
        as it stood before that re-forecast. None when the file is not in this
        ticker's archive folder or cannot be read."""
        try:
            target = Path(path).resolve()
            if target.parent != self._archived_envelopes_dir().resolve():
                return None
            data = self._read_json(target)
            return PredictionEnvelope(**data) if data is not None else None
        except Exception as exc:
            logger.warning("[PredictionStore] archived envelope unreadable (%s): %s", path, exc,
                           exc_info=True)
            return None

    def archive_envelope(self, cycle_id: str | None = None) -> str | None:
        """
        Copy the current envelope file to
        {ticker_dir}/archived_envelopes/{month}_v{n}.json, where {month} is
        the "YYYY-MM" portion of the cycle_id and {n} = 1 + the number of
        existing archives for that month.

        Returns the archived path (str) on success, or None on any failure
        (missing envelope, write error, etc.) — logged, never raises.
        """
        try:
            cid = cycle_id or self.current_cycle_id()
            src = self._envelope_path(cid)
            if not src.exists():
                logger.info(
                    "[PredictionStore] archive_envelope: no envelope to archive for cycle %s", cid,
                )
                return None

            # cycle_id is "{TICKER}_{YYYY-MM}" — month is everything after the
            # first underscore-delimited ticker prefix.
            month = cid[len(self.ticker) + 1:] if cid.startswith(f"{self.ticker}_") else cid

            archive_dir = self._archived_envelopes_dir()
            archive_dir.mkdir(parents=True, exist_ok=True)

            existing = list(archive_dir.glob(f"{month}_v*.json"))
            next_n = len(existing) + 1
            dest = archive_dir / f"{month}_v{next_n}.json"

            data = self._read_json(src)
            if data is None:
                logger.error(
                    "[PredictionStore] archive_envelope: failed to read envelope for cycle %s", cid,
                )
                return None

            self._write_json(dest, data)
            logger.info(
                "[PredictionStore] Archived envelope for cycle %s -> %s", cid, dest,
            )
            return str(dest)
        except Exception as exc:
            logger.error("[PredictionStore] archive_envelope failed: %s", exc,
                         exc_info=True)
            return None

    # ------------------------------------------------------------------
    # Daily Feedback Log
    # ------------------------------------------------------------------

    def save_feedback_log(self, log: DailyFeedbackLog) -> None:
        path, data = self._feedback_log_path(log.cycle_id), log.model_dump()
        self._keep_dropped(path, data, what="feedback_log")
        self._write_json(path, data)
        logger.info(
            "[PredictionStore] Saved feedback log for %s (%d entries)",
            log.cycle_id, len(log.entries),
        )

    def load_feedback_log(self, cycle_id: str | None = None) -> DailyFeedbackLog:
        cid = cycle_id or self.current_cycle_id()
        data = self._read_json(self._feedback_log_path(cid))
        if data is None:
            return DailyFeedbackLog(ticker=self.ticker, cycle_id=cid, **self._own_sector())
        return DailyFeedbackLog(**data)

    def load_recent_feedback_entries(self, n_cycles: int = 6, recency_weighted: bool = False) -> list:
        """
        Aggregate FeedbackEntry objects from the last n_cycles completed logs.
        Returns a flat list — most recent cycle first.
        Silently skips unreadable files.

        recency_weighted (RL Intelligence Phase, Component 3):
          When False (default), behavior is byte-identical to before — returns
          a flat list of FeedbackEntry.
          When True, returns list[tuple[FeedbackEntry, float]] where
          weight = exp(-cycle_age_months / settings.FEEDBACK_HALFLIFE_MONTHS),
          cycle_age_months = 0 for the most recent cycle, 1 for the next, etc.
          (each monthly log file = one cycle).
        """
        from core.schemas.feedback import DailyFeedbackLog
        pattern = f"{self.ticker}_*_daily_feedback_log.json"
        log_files = sorted(self._dir.glob(pattern), reverse=True)[:n_cycles]

        if not recency_weighted:
            entries = []
            for path in log_files:
                try:
                    log = DailyFeedbackLog.model_validate_json(path.read_text(encoding="utf-8"))
                    entries.extend(log.entries)
                except Exception as exc:
                    logger.debug("[PredictionStore] Skipping unreadable log %s: %s", path.name, exc)
            return entries

        import math as _math
        halflife = getattr(settings, "FEEDBACK_HALFLIFE_MONTHS", 3)

        weighted_entries: list[tuple] = []
        for cycle_age_months, path in enumerate(log_files):
            try:
                log = DailyFeedbackLog.model_validate_json(path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.debug("[PredictionStore] Skipping unreadable log %s: %s", path.name, exc)
                continue
            weight = _math.exp(-cycle_age_months / halflife) if halflife > 0 else 1.0
            for entry in log.entries:
                weighted_entries.append((entry, weight))
        return weighted_entries

    def append_feedback_entry(self, entry: FeedbackEntry, cycle_id: str | None = None) -> None:
        """
        Add one FeedbackEntry to the log for the given cycle.
        Replaces any existing entry for the same date (idempotent re-runs).
        """
        cid = cycle_id or self.current_cycle_id()
        log = self.load_feedback_log(cid)
        log.entries = [e for e in log.entries if e.date != entry.date]
        log.entries.append(entry)
        log.entries.sort(key=lambda e: e.date)
        self.save_feedback_log(log)

    # ------------------------------------------------------------------
    # Control Log  (RL Phase 1 — Monthly Scorecard + Baseline Duel)
    # ------------------------------------------------------------------

    def save_control_log(self, log) -> None:
        path, data = self._control_log_path(log.cycle_id), log.model_dump()
        self._keep_dropped(path, data, what="control_log")
        self._write_json(path, data)
        logger.info(
            "[PredictionStore] Saved control log for %s (%d entries)",
            log.cycle_id, len(log.entries),
        )

    def load_control_log(self, cycle_id: str | None = None):
        from backend.shared.schemas.scorecard import ControlLog
        cid = cycle_id or self.current_cycle_id()
        data = self._read_json(self._control_log_path(cid))
        if data is None:
            return ControlLog(ticker=self.ticker, sector=self._sector or "automobile", cycle_id=cid)
        return ControlLog(**data)

    # ------------------------------------------------------------------
    # Weight Memory  (permanent across cycles)
    # ------------------------------------------------------------------

    def save_weight_memory(self, wm: WeightMemory) -> None:
        path, data = self._weight_memory_path(), wm.model_dump()
        self._keep_dropped(path, data, what="weight_memory",
                           ignore=_WEIGHT_MEMORY_BOOKKEEPING)
        self._write_json(path, data)
        logger.info(
            "[PredictionStore] Saved weight memory v%d for %s",
            wm.weight_version, self.ticker,
        )

    def load_weight_memory(self) -> WeightMemory | None:
        data = self._read_json(self._weight_memory_path())
        if data is None:
            return None
        return WeightMemory(**data)

    def init_weight_memory(self, base_weights: dict[str, float]) -> WeightMemory:
        """
        Bootstrap a fresh WeightMemory from the config base weights.
        Only called when no prior weight_memory file exists for this ticker.
        """
        from datetime import date as _date
        wm = WeightMemory(
            ticker=self.ticker,
            last_updated=_date.today().isoformat(),
            weight_version=0,
            current_weights=base_weights.copy(),
            base_weights=base_weights.copy(),
            adjustment_bounds={
                "max_single_step": settings.WEIGHT_MAX_STEP,
                "max_total_drift_from_base": settings.WEIGHT_MAX_DRIFT,
            },
            **self._own_sector(),
        )
        self.save_weight_memory(wm)
        logger.info("[PredictionStore] Initialised fresh WeightMemory for %s", self.ticker)
        return wm

    def get_or_init_weight_memory(self, base_weights: dict[str, float]) -> WeightMemory:
        """Load existing memory or create a fresh one from base_weights."""
        existing = self.load_weight_memory()
        if existing is not None:
            return existing
        return self.init_weight_memory(base_weights)

    # ------------------------------------------------------------------
    # SA-039 weight observations ({ticker}_weight_observations.json)
    # Observe mode records what the adapter would have written here, and
    # never touches the weight memory file above.
    # ------------------------------------------------------------------

    WEIGHT_OBSERVATIONS_KEEP = 260   # about a year of trading days

    def _weight_observations_path(self) -> Path:
        return self._dir / f"{self.ticker}_weight_observations.json"

    def record_weight_observation(self, record: dict) -> None:
        """Upsert one record per review_date (a re-run replaces it); keep the newest."""
        path = self._weight_observations_path()
        data = self._read_json(path) or {}
        records = [r for r in data.get("records", [])
                   if r.get("review_date") != record.get("review_date")]
        records.append(record)
        records.sort(key=lambda r: r.get("review_date", ""))
        doc = {"ticker": self.ticker, "records": records[-self.WEIGHT_OBSERVATIONS_KEEP:]}
        self._keep_dropped(path, doc, what="weight_observations")
        self._write_json(path, doc)

    def load_weight_observations(self) -> list[dict]:
        data = self._read_json(self._weight_observations_path())
        return list(data.get("records", [])) if data else []

    # ------------------------------------------------------------------
    # Learning Ledger  (permanent across cycles)
    # ------------------------------------------------------------------

    def save_learning_ledger(self, ledger: LearningLedger) -> None:
        path, data = self._learning_ledger_path(), ledger.model_dump()
        self._keep_dropped(path, data, what="learning_ledger", project=_ledger_keyed,
                           ignore=_LEDGER_BOOKKEEPING)
        self._write_json(path, data)
        logger.info(
            "[PredictionStore] Saved learning ledger for %s (%d lessons)",
            self.ticker, len(ledger.lessons),
        )

    def load_learning_ledger(self) -> LearningLedger:
        data = self._read_json(self._learning_ledger_path())
        if data is None:
            return LearningLedger(
                ticker=self.ticker,
                last_updated=date.today().isoformat(),
                **self._own_sector(),
            )
        return LearningLedger(**data)

    # ------------------------------------------------------------------
    # P2: Shared sector ledger  (_shared_ledger.json in sector folder)
    # ------------------------------------------------------------------

    def _shared_ledger_path(self) -> Path:
        if not self._sector:
            raise ValueError(
                "PredictionStore must be initialised with a sector= argument "
                "to use shared sector ledger methods."
            )
        return self._base_dir / self._sector / "_shared_ledger.json"

    def _market_ledger_path(self) -> Path:
        return self._base_dir / "_market_ledger.json"

    def load_sector_ledger(self) -> LearningLedger:
        """
        Load the sector-wide shared ledger from {base_dir}/{sector}/_shared_ledger.json.
        Returns an empty LearningLedger if the file does not yet exist.
        Requires the store to be initialised with sector=.
        Thread-safe: acquires a per-path lock before reading.
        """
        path = self._shared_ledger_path()
        with _get_shared_lock(path):
            data = self._read_json(path)
        if data is None:
            return LearningLedger(
                ticker=f"_shared_{self._sector}",
                sector=self._sector or "unknown",
                last_updated=date.today().isoformat(),
            )
        return LearningLedger(**data)

    def save_sector_ledger(self, ledger: LearningLedger) -> None:
        """Atomically write the sector shared ledger. Thread-safe."""
        if not self._sector:
            logger.warning(
                "[PredictionStore] save_sector_ledger called without a sector — skipped."
            )
            return
        ledger.last_updated = date.today().isoformat()
        path = self._shared_ledger_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with _get_shared_lock(path):
            data = ledger.model_dump()
            self._keep_dropped(path, data, what="sector_ledger", project=_ledger_keyed,
                               ignore=_LEDGER_BOOKKEEPING)
            self._write_json(path, data)
        logger.info(
            "[PredictionStore] Saved sector ledger for '%s' (%d lessons)",
            self._sector, len(ledger.lessons),
        )

    def load_market_ledger(self) -> LearningLedger:
        """
        Load the market-wide shared ledger from {base_dir}/_market_ledger.json.
        Returns an empty LearningLedger if the file does not yet exist.
        Thread-safe: acquires a per-path lock before reading.
        """
        path = self._market_ledger_path()
        with _get_shared_lock(path):
            data = self._read_json(path)
        if data is None:
            return LearningLedger(
                ticker="_market",
                sector="all",
                last_updated=date.today().isoformat(),
            )
        return LearningLedger(**data)

    def save_market_ledger(self, ledger: LearningLedger) -> None:
        """Atomically write the market-wide ledger. Thread-safe."""
        ledger.last_updated = date.today().isoformat()
        path = self._market_ledger_path()
        with _get_shared_lock(path):
            data = ledger.model_dump()
            self._keep_dropped(path, data, what="market_ledger", project=_ledger_keyed,
                               ignore=_LEDGER_BOOKKEEPING)
            self._write_json(path, data)
        logger.info(
            "[PredictionStore] Saved market ledger (%d lessons)", len(ledger.lessons)
        )

    def load_all_ledgers(
        self,
    ) -> tuple[LearningLedger, LearningLedger, LearningLedger]:
        """
        Load all three ledger tiers in one call.

        Returns
        -------
        (ticker_ledger, sector_ledger, market_ledger)
          - ticker_ledger  : stock-specific lessons for this ticker
          - sector_ledger  : sector-wide lessons from all tickers in this sector
                             (empty if store was created without sector=)
          - market_ledger  : market-wide cross-sector lessons
        """
        ticker_ledger = self.load_learning_ledger()
        if self._sector:
            sector_ledger = self.load_sector_ledger()
        else:
            sector_ledger = LearningLedger(
                ticker="_empty_sector",
                sector="unknown",
                last_updated=date.today().isoformat(),
            )
        market_ledger = self.load_market_ledger()
        return ticker_ledger, sector_ledger, market_ledger

    # ------------------------------------------------------------------
    # P4: Prompt Enhancements  (*_{cycle_id}_prompt_enhancements.json)
    # ------------------------------------------------------------------

    def _enhancements_path(self, cycle_id: str) -> Path:
        return self._dir / f"{cycle_id}_prompt_enhancements.json"

    def load_enhancements(self, cycle_id: str | None = None) -> dict[str, list[str]]:
        """
        Load the prompt_enhancements.json for the given cycle.
        Returns {} when the file does not exist (first cycle — no miss history yet).
        """
        cid  = cycle_id or self.current_cycle_id()
        data = self._read_json(self._enhancements_path(cid))
        if data is None:
            return {}
        return data.get("agent_enhancements", {})

    # ------------------------------------------------------------------
    # G4: Off-market signals  ({ticker}_{date}_offmarket.json)
    # ------------------------------------------------------------------

    def save_offmarket_signals(self, signals) -> None:
        from core.schemas.feedback import OffMarketSignals
        path, data = self._dir / f"{self.ticker}_{signals.date}_offmarket.json", signals.model_dump()
        self._keep_dropped(path, data, what="offmarket_signals")
        self._write_json(path, data)
        logger.debug("[PredictionStore] Saved offmarket signals for %s on %s", self.ticker, signals.date)

    def load_offmarket_signals(self, date_str: str):
        from core.schemas.feedback import OffMarketSignals
        path = self._dir / f"{self.ticker}_{date_str}_offmarket.json"
        data = self._read_json(path)
        if data is None:
            return None
        try:
            return OffMarketSignals(**data)
        except Exception:
            return None

    # ------------------------------------------------------------------
    # RL Intelligence Phase, Component 3 — Archived lessons (cold store)
    # ({ticker}_archived_lessons.json)
    # ------------------------------------------------------------------

    def _archived_lessons_path(self) -> Path:
        # Cold-store I/O (read/write of this file) lives in
        # ledger_propagator (archive_stale_lessons / resurrect_lesson);
        # this helper only supplies the canonical path.
        return self._dir / f"{self.ticker}_archived_lessons.json"

    # ------------------------------------------------------------------
    # Ticker dossier (PERMANENT — RL knowledge layer)
    # ------------------------------------------------------------------

    def _dossier_path(self) -> Path:
        return self._learning_ledger_path().parent / f"{self.ticker}_dossier.json"

    def load_dossier(self):
        from backend.shared.schemas.dossier import TickerDossier
        data = self._read_json(self._dossier_path())
        if not data:
            return None
        try:
            return TickerDossier(**data)
        except Exception as exc:
            logger.error("[PredictionStore] Corrupt dossier for %s: %s", self.ticker, exc,
                         exc_info=True)
            return None

    def save_dossier(self, dossier) -> None:
        # NOTE: mutates dossier.last_updated in place (intentional stamp-on-save).
        dossier.last_updated = date.today().isoformat()
        path, data = self._dossier_path(), dossier.model_dump()
        self._keep_dropped(path, data, what="dossier", ignore=_DOSSIER_BOOKKEEPING)
        self._write_json(path, data)

    # ------------------------------------------------------------------
    # Convenience: list all cycle IDs for this ticker
    # ------------------------------------------------------------------

    def list_cycles(self) -> list[str]:
        """Return all cycle IDs for which an envelope file exists."""
        cycles = []
        for p in self._dir.glob(f"{self.ticker}_*_prediction_envelope.json"):
            # Extract cycle_id from filename
            cycle_id = p.stem.replace("_prediction_envelope", "")
            cycles.append(cycle_id)
        return sorted(cycles)
