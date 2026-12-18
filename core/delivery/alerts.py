"""
Compass Phase C — event alerts (spec §7): shock reforecast on a holding,
advisor escalations, shelf adds, lock-in expiry, index reconstitution.

Dedupe: one JSONL sent-log (data/delivery/alerts_sent.jsonl), key
"{user_id}|{date}|{kind}|{symbol}" — re-running a pipeline the same day
never re-notifies, and the same event for two different users each still
delivers (emits are per-user; see brief.py / pipeline.py). Records written
before this field existed have no "user_id" key and are treated as the
default user (""). Emission failures are telemetry, never pipeline errors.

Each record carries "delivered" (AUD-085): false means no channel accepted
the batch — such records are ignored by dedupe so the alert retries on the
next emit; records written before this field existed are treated as
delivered. A batch the durable outbox only queued (FIX-058) is recorded
`delivered: null, queued: true` with its rows' ids: whether it was delivered is
those rows' final state. While one is queued, sending or sent the alert is not
emitted again; when every row died unsent, the next emit of the same key tries
it once more, marked `retry`, and then no more.

Presentation (2026-08-20): an event may also carry title/headline/status/
next_step/docs. The Inbox renders those as a card and the email body is
rendered to HTML (`render_alerts_html`, kill-switch delivery.alert_html_
enabled); push stays plain text, and so does every row written before the
fields existed — both fall back to `message`. None of them affect key().

Audiences (FIX-008): an OPERATOR notice — the system's own health — goes to
the owner alone (`emit_owner_alerts`); a MARKET notice goes to everyone with
a push subscription plus the default user (`emit_alerts_broadcast`); an
account's own alert goes to that account (`emit_alerts`). The Inbox reads
only the caller's own records (`load_recent_alerts(user_id=...)`).
tests/unit/test_operator_notices_owner_only_fix008.py classifies
every caller, so a new one fails until it is placed in one of these.

LOG-2 step C: the rotation keeps what it cuts. The older lines are first
appended to data/archive/delivery/alerts_sent.jsonl; when that fails, the log
is not cut. The lines name accounts, so `erase_user` (called by
`delete_user_completely`) removes an account's lines from both files.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from core.config import settings
from core.delivery.channels import deliver

logger = logging.getLogger(__name__)

_SEVERITY_TAG = {"info": "[INFO]", "warning": "[WARN]", "critical": "[ALERT]"}


class AlertEvent(BaseModel):
    date: str                              # ISO date the event refers to
    kind: str                              # advisor_exit | shelf_add | lockin_expiry | ...
    symbol: str = ""
    message: str
    severity: Literal["info", "warning", "critical"] = "info"
    # Verification layer (2026-08-07): links an alert back to the advice row
    # that produced it, so the auditor grades them as one event. Deliberately
    # NOT part of key() — dedupe behaviour must be unchanged by provenance.
    advice_ref: str = ""

    # Presentation (2026-08-20): the Inbox renders alerts as a card like every
    # other tab, so it needs the parts separately rather than one prose blob.
    # All optional — every existing producer passes `message` alone and keeps
    # working, and rows written before this existed simply lack the keys.
    # Like advice_ref, NOT part of key(): how an alert looks must never change
    # what dedupes.
    title: str = ""          # what this is about, e.g. "Atlas C11 live cutover"
    headline: str = ""       # what happened, WITHOUT restating the title
    status: str = ""         # the check's current reading
    next_step: str = ""      # remediation — omitted when nothing is actionable
    docs: str = ""           # spec/doc path for the full story

    def key(self) -> str:
        return f"{self.date}|{self.kind}|{self.symbol}"


# -- HTML email body (2026-08-20) -------------------------------------------
# Severity -> (chip background, chip ink). Kept in step with the Inbox card's
# SEV_COLOR in src/frontend/prototypes/inbox.jsx.
_SEV_CHIP = {"critical": ("#fdeceb", "#b91c1c"),
             "warning": ("#fff7ed", "#b45309"),
             "info": ("#f1f5f9", "#475569")}


def _html_enabled() -> bool:
    from backend.shared.config.settings.loader import cfg
    return bool(cfg("delivery.alert_html_enabled", fallback=True))


def _alert_card_html(e: "AlertEvent", H: dict, font: str, esc) -> str:
    """One alert as an email-safe card. Rows predating the structured fields
    render their `message` verbatim (pre-wrap), which is all they have."""
    bg, ink = _SEV_CHIP.get(e.severity, _SEV_CHIP["info"])
    head = (
        f'<tr><td style="padding:0 0 10px">'
        f'<span style="display:inline-block;font:800 10px {font};letter-spacing:.09em;'
        f'text-transform:uppercase;padding:3px 9px;border-radius:999px;'
        f'background:{bg};color:{ink}">{esc(e.severity)}</span>'
        + (f'<span style="font:700 12px {font};color:{H["ink"]};margin-left:8px">'
           f'{esc(e.symbol)}</span>' if e.symbol else "")
        + f'<span style="float:right;font:600 11px {font};color:{H["muted"]}">'
          f'{esc(e.date)}</span></td></tr>'
    )
    body: list[str] = []
    if not (e.title or e.headline or e.status):
        body.append(
            f'<tr><td style="font:400 13px/1.55 {font};color:{H["body"]};'
            f'white-space:pre-wrap">{esc(e.message)}</td></tr>')
    else:
        if e.title:
            body.append(f'<tr><td style="font:800 14px {font};color:{H["ink"]};'
                        f'padding:0 0 4px">{esc(e.title)}</td></tr>')
        if e.headline:
            body.append(f'<tr><td style="font:400 13px/1.55 {font};'
                        f'color:{H["body"]}">{esc(e.headline)}</td></tr>')
        if e.status:
            body.append(
                f'<tr><td style="padding:9px 0 0;font:400 12.5px/1.5 {font};'
                f'color:{H["body"]};white-space:pre-wrap">'
                f'<span style="font:700 10px {font};letter-spacing:.09em;'
                f'text-transform:uppercase;color:{H["muted"]}">Status </span>'
                f'{esc(e.status)}</td></tr>')
        if e.next_step:
            body.append(
                f'<tr><td style="padding:11px 0 0">'
                f'<div style="font:700 10px {font};letter-spacing:.09em;'
                f'text-transform:uppercase;color:{H["accent"]};padding:0 0 5px">'
                f'Next step</div>'
                f'<div style="font:400 12.5px/1.55 {font};color:{H["body"]};'
                f'white-space:pre-wrap;border-left:2px solid {H["hair"]};'
                f'padding-left:10px">{esc(e.next_step)}</div></td></tr>')
        if e.docs:
            body.append(f'<tr><td style="padding:10px 0 0;font:400 11.5px {font};'
                        f'color:{H["muted"]};word-break:break-all">'
                        f'<span style="font:700 10px {font};letter-spacing:.09em;'
                        f'text-transform:uppercase">Docs </span>'
                        f'{esc(e.docs)}</td></tr>')
    return (
        f'<tr><td style="padding:0 0 12px">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="background:{H["card"]};border:1px solid {H["hair"]};'
        f'border-radius:14px;padding:16px 18px">{head}{"".join(body)}</table>'
        f'</td></tr>')


def render_alerts_html(events: list["AlertEvent"], title: str) -> str:
    """Styled, email-safe HTML for one alert batch. Standalone document, in the
    same visual language as the morning brief — the palette and escaper are
    imported from brief.py rather than copied so the two never drift apart.

    Raises nothing the caller must handle beyond the usual: `emit_alerts`
    wraps this and falls back to the plain-text body.
    """
    from core.delivery.brief import _FONT as font
    from core.delivery.brief import _HTML as H
    from core.delivery.brief import _esc as esc
    cards = "".join(_alert_card_html(e, H, font, esc) for e in events)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{esc(title)}</title></head>'
        f'<body style="margin:0;padding:22px 12px;background:{H["page"]}">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:640px;margin:0 auto">'
        f'<tr><td style="font:800 12px {font};letter-spacing:.13em;'
        f'text-transform:uppercase;color:{H["accent"]};padding:0 0 14px">'
        f'{esc(title)}</td></tr>'
        f'{cards}</table></body></html>')


def _sent_log_path(sent_log: str | None) -> Path:
    if sent_log:
        p = Path(sent_log)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    base = Path(settings.DELIVERY_DATA_DIR)
    base.mkdir(parents=True, exist_ok=True)
    return base / "alerts_sent.jsonl"


_ROTATE_AT_LINES = 4000   # rotate when the sent-log grows past this
_ROTATE_KEEP = 2000       # keep-window; matches the _seen_keys tail


def _sent_archive_path(path: Path) -> Path:
    """data/delivery/alerts_sent.jsonl -> data/archive/delivery/alerts_sent.jsonl."""
    from services.data.stores.record_archive import archive_dir_for
    return archive_dir_for(path.parent) / path.name


def _rotate_sent_log(path: Path) -> None:
    """AUD-013: cap unbounded sent-log growth (~10 lines/day on the volume).
    Rewrites the newest _ROTATE_KEEP lines atomically; dedupe already only
    looks at that same tail window, so rotation never changes behavior.
    LOG-2 step C: the lines cut are appended to the archive first; when that
    fails the log is left whole and the next emit tries again."""
    try:
        if not path.exists():
            return
        lines = path.read_text(encoding="utf-8").splitlines()
        if len(lines) <= _ROTATE_AT_LINES:
            return
        from core.utils.atomic_io import atomic_write_text
        from services.data.stores.record_archive import append_lines
        append_lines(_sent_archive_path(path),
                     [line for line in lines[:-_ROTATE_KEEP] if line.strip()])
        atomic_write_text(path, "\n".join(lines[-_ROTATE_KEEP:]) + "\n")
        logger.info("[alerts] sent-log rotated: %d -> %d lines",
                    len(lines), _ROTATE_KEEP)
    except Exception as exc:
        logger.warning("[alerts] sent-log rotation failed (non-fatal): %s", exc)


def erase_user(user_id: str, sent_log: str | None = None) -> int:
    """DPDP erasure (LOG-2 step C): rewrite the sent-log and its archive
    without the lines whose "user_id" is `user_id`. A line that cannot be
    read is kept (it cannot be attributed). Returns the lines removed. An
    empty id (the default user's legacy rows) erases nothing. Raises OSError
    when a file cannot be rewritten; the caller logs it."""
    if not user_id:
        return 0
    from core.utils.atomic_io import atomic_write_text
    path = _sent_log_path(sent_log)
    removed = 0
    for target in (path, _sent_archive_path(path)):
        if not target.exists():
            continue
        lines = target.read_text(encoding="utf-8").splitlines()
        kept = []
        for line in lines:
            try:
                rec = json.loads(line)
            except ValueError:
                rec = None
            if isinstance(rec, dict) and rec.get("user_id") == user_id:
                continue
            kept.append(line)
        if len(kept) < len(lines):
            atomic_write_text(target, "".join(line + "\n" for line in kept))
            removed += len(lines) - len(kept)
    return removed


def _all_failed(row_ids: list) -> bool:
    from core.delivery.outbox import all_failed
    return all_failed(row_ids)


def _seen_keys(path: Path, tail: int = 2000, wanted: set[str] | None = None,
               retrying: set[str] | None = None) -> set[str]:
    """The keys not to emit again. A key in `wanted` whose only queued message
    died on every row (FIX-058) is left out and added to `retrying`."""
    if not path.exists():
        return set()
    keys: set[str] = set()
    queued: dict[str, list] = {}       # key -> the row ids of each queued try
    try:
        for line in path.read_text(encoding="utf-8").splitlines()[-tail:]:
            try:
                rec = json.loads(line)
                if rec.get("delivered") is False:   # AUD-085: undelivered → retryable
                    continue
                key = (f"{rec.get('user_id', '')}|{rec.get('date')}|"
                       f"{rec.get('kind')}|{rec.get('symbol')}")
                if (rec.get("delivered") is None and rec.get("queued")
                        and rec.get("outbox_ids")):
                    queued.setdefault(key, []).append(rec["outbox_ids"])
                else:
                    keys.add(key)
            except Exception:
                continue
    except Exception as exc:
        logger.warning("[alerts] sent-log unreadable (non-fatal): %s", exc)
    for key, tries in queued.items():
        if (key not in keys and wanted and key in wanted and len(tries) == 1
                and _all_failed(tries[0])):
            if retrying is not None:
                retrying.add(key)
        else:
            keys.add(key)
    return keys


def _record_user(rec: dict) -> str:
    """The account a sent-log record belongs to. A record written without a
    user id ("" or no key at all) belongs to the default user."""
    return rec.get("user_id") or settings.PORTFOLIO_DEFAULT_USER_ID


def load_recent_alerts(limit: int = 50, sent_log: str | None = None,
                       user_id: str | None = None) -> list[dict]:
    """The newest `limit` alerts, NEWEST FIRST.

    The sent-log is append-only, so the file's own order is oldest-first. The
    Inbox renders this list top-to-bottom and a notification feed reads newest
    at the top, so the reversal belongs here rather than in every caller.

    `user_id` keeps only that account's records (FIX-008). The log is shared:
    without it, one account would read another's advisor alerts and the
    owner's operator notices. Rotation keeps the file near 2,000 lines, so
    filtering reads it whole. An alert tried again (FIX-058) is listed once,
    as its newest record.
    """
    path = _sent_log_path(sent_log)
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    out: list[dict] = []
    tried_again: set[tuple] = set()
    for line in reversed(lines if user_id is not None else lines[-limit:]):
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if user_id is not None and (not isinstance(rec, dict)
                                    or _record_user(rec) != user_id):
            continue
        if isinstance(rec, dict):
            key = (_record_user(rec), rec.get("date"), rec.get("kind"), rec.get("symbol"))
            if key in tried_again:
                continue
            if rec.get("retry"):
                tried_again.add(key)
        out.append(rec)
        if len(out) >= limit:
            break
    return out


def emit_alerts(
    events: list[AlertEvent],
    user_id: str | None = None,
    title: str = "StockAgent alerts",
    sent_log: str | None = None,
) -> dict:
    """Dedupe, persist, and deliver a batch as ONE bundled message. Never raises.

    Dedupe is user-aware — the sent-log is global but emits are per-user
    (brief.py, pipeline.py), so the key includes user_id to avoid one
    user's alert silently suppressing everyone else's identical event.
    """
    try:
        uid = user_id or ""
        path = _sent_log_path(sent_log)
        _rotate_sent_log(path)   # AUD-013
        retrying: set[str] = set()
        seen = _seen_keys(path, wanted={f"{uid}|{e.key()}" for e in events},
                          retrying=retrying)
        new = [e for e in events if f"{uid}|{e.key()}" not in seen]
        # in-batch dedupe too
        uniq: list[AlertEvent] = []
        batch_keys: set[str] = set()
        for e in new:
            bk = f"{uid}|{e.key()}"
            if bk not in batch_keys:
                batch_keys.add(bk)
                uniq.append(e)
        if not uniq:
            return {"emitted": 0}
        body = "\n".join(
            f"{_SEVERITY_TAG[e.severity]} {e.symbol + ' — ' if e.symbol else ''}{e.message}"
            for e in uniq
        )
        # The HTML body is a presentation nicety: a render failure must cost
        # the reader styling, never the alert itself.
        html_body = None
        if _html_enabled():
            try:
                html_body = render_alerts_html(uniq, title)
            except Exception as exc:
                logger.warning("[alerts] html render failed, sending text-only "
                               "(non-fatal): %s", exc)
        # AUD-085 rider: deliver FIRST, then record the outcome — a record with
        # delivered=false does not dedupe, so the same-day batch retries once a
        # transport (push sub / SMTP) appears. Legacy records lack the key and
        # are treated as delivered. Queued is not delivered (FIX-058).
        delivered = False
        outcome: dict = {}
        again = {f"{uid}|{e.key()}" for e in uniq} & retrying
        if again:
            logger.warning("[alerts] %d alert(s) tried once more: the first message "
                           "died on every channel", len(again))
        try:
            outcome = deliver(title, body, url="/#/inbox/alerts", user_id=user_id,
                              html_body=html_body,
                              **({"retry": True} if again else {})) or {}
            delivered = bool(outcome.get("delivered"))
        except Exception as exc:
            logger.warning("[alerts] delivery failed (non-fatal): %s", exc)
        queued = not delivered and bool(outcome.get("queued"))
        if not delivered and not queued:
            logger.warning(
                "[alerts] %d alert(s) NOT delivered (%s) — recorded delivered=false, "
                "will retry on next emit (AUD-085)",
                len(uniq), outcome.get("reason") or "no channel delivered")
        with open(path, "a", encoding="utf-8") as fh:
            for e in uniq:
                rec = e.model_dump()
                rec["user_id"] = uid
                rec["delivered"] = None if queued else delivered
                if queued:
                    rec["queued"] = True
                    rec["outbox_ids"] = list(outcome.get("row_ids") or [])
                if f"{uid}|{e.key()}" in again:
                    rec["retry"] = True
                fh.write(json.dumps(rec) + "\n")
        return {"emitted": len(uniq), "delivered": delivered, "queued": queued,
                "kinds": sorted({e.kind for e in uniq}),
                **({"outbox_ids": list(outcome.get("row_ids") or [])} if queued else {})}
    except Exception as exc:
        logger.warning("[alerts] emit failed (non-fatal): %s", exc)
        return {"emitted": 0, "error": str(exc)}


def _audience_push_store():
    """Seam for tests — the default PushStore."""
    from core.delivery.channels import PushStore
    return PushStore()


def alert_audience() -> list[str]:
    """Every user who receives MARKET notices (AUD-015): all users with a push
    subscription, plus the default portfolio user. Operator notices use
    owner_audience() instead."""
    uids: set[str] = set()
    try:
        uids.update(_audience_push_store().user_ids())
    except Exception as exc:
        logger.warning("[alerts] audience lookup failed (non-fatal): %s", exc)
    uids.add(settings.PORTFOLIO_DEFAULT_USER_ID)
    return sorted(uids)


def _owner_account_ids() -> list[str]:
    """Seam for tests — the users.db accounts whose role is 'owner'."""
    from services.data.stores import user_store
    return user_store.owner_ids()


def owner_audience() -> list[str]:
    """Who receives OPERATOR notices (FIX-008): the owner account(s), never a
    member, whatever push subscriptions exist.

    The owner signs up with the operator's one-time code under
    PORTFOLIO_DEFAULT_USER_ID (auth_api.signup), so this is normally that one
    id: a push to the owner's devices and one email to the owner's address
    (resolve_recipient: the account's own, or DELIVERY_EMAIL_TO when no account
    exists). With no owner account (AUTH off, before the owner signs up) the
    default user is the owner.
    A failed lookup falls back to the default user too: it narrows to the
    owner, never widens to everyone."""
    try:
        owners = sorted(set(_owner_account_ids()))
    except Exception as exc:
        logger.warning("[alerts] owner lookup failed, notifying the default "
                       "user only (non-fatal): %s", exc)
        owners = []
    return owners or [settings.PORTFOLIO_DEFAULT_USER_ID]


def _emit_to(audience: list[str], events: list[AlertEvent], title: str,
             sent_log: str | None) -> dict:
    """One emit_alerts per audience user: each gets its own push, email and
    sent-log record. Never raises (emit_alerts does not)."""
    results: dict[str, dict] = {}
    for uid in audience:
        results[uid] = emit_alerts(events, user_id=uid, title=title,
                                   sent_log=sent_log)
    return {"users": results,
            "emitted": sum(r.get("emitted", 0) for r in results.values())}


def emit_owner_alerts(
    events: list[AlertEvent],
    title: str = "StockAgent ops alert",
    sent_log: str | None = None,
) -> dict:
    """OPERATOR notices — the system's own health: the watchdog, job and LLM
    failures, audit breaches, ledger drift, a quarantined portfolio, the
    universe budget, Atlas ETL — to owner_audience() only (FIX-008). Some name
    a user's id, and none is a member's business. Never raises."""
    return _emit_to(owner_audience(), events, title, sent_log)


def emit_alerts_broadcast(
    events: list[AlertEvent],
    title: str = "StockAgent alerts",
    sent_log: str | None = None,
) -> dict:
    """MARKET notices — discovery shelf adds, an index change to a shelf
    idea, the pre-open re-forecast — to every alert_audience() user (AUD-015).
    Each account's email goes to its own address (resolve_recipient). Never
    raises.
    """
    return _emit_to(alert_audience(), events, title, sent_log)
