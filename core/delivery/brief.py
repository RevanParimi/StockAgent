"""
Compass Phase C — Morning Brief (spec §7): 08:50 IST, right after the 08:45
pre-open shock check. Deterministic assembly from existing artifacts plus the
overnight market figures from Yahoo (PR-003); ONE BULK-tier narration call for
the headline (fallback text on any failure). Research tone, never "advice"
(spec §2).
"""
from __future__ import annotations

import html as _htmlmod
import json
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from core.config import settings
from core.delivery.alerts import AlertEvent, emit_alerts
from core.delivery.channels import deliver
from core.discovery.ipo_tracker import upcoming_lockin_alerts
from core.intelligence.rl.nse_calendar import is_trading_day, trading_days_ago
from core.portfolio.parking import stock_trades
from core.portfolio.store import PortfolioStore, active_user_ids
from services.data.fetchers.corporate_events import (
    load_events_calendar,
    next_results_event,
)
from services.data.fetchers.ipo import load_ipo_cache

logger = logging.getLogger(__name__)

# -- plain-language maps + pure formatting helpers (redesign 2026-07-27) -----
# Regime label -> (plain word, one-line gloss). Unknown labels degrade to
# (label.title(), "") in the renderer.
_REGIME_PLAIN: dict[str, tuple[str, str]] = {
    "MACRO_CRISIS":      ("Crisis", "a volatile market and outflows together — the system is at its most defensive."),
    "RISK_OFF":          ("Cautious", "the system reads elevated risk right now and is trading defensively."),
    "MOMENTUM_EXTENDED": ("Overextended", "a strong run has left the market overbought, so mean-reversion risk is up."),
    "RISK_ON":           ("Constructive", "a calm market with inflows — the system is comfortable leaning in."),
    "OVERSOLD":          ("Oversold", "the market has sold off sharply; beaten-down names may be due a bounce."),
    "NORMAL":            ("Steady", "conditions are normal; the system is trading as usual."),
}



def regime_word(label) -> str:
    """The market mood's plain word: "Cautious" for RISK_OFF. A label with no
    word is "unknown", never the code (FIX-097)."""
    return _REGIME_PLAIN.get(str(label or ""), ("unknown", ""))[0]


# Holding verdicts are opaque to newcomers -> plain words (NEEDS ATTENTION only).
_VERDICT_PLAIN: dict[str, str] = {
    "EXIT": "Consider exiting", "TRIM": "Trim back", "ADD": "Add more",
    "HOLD": "Hold", "SWITCH": "Switch", "WAIT_FOR_LTCG": "Hold for tax",
    "NO_DATA": "Not reviewed",          # FIX-028 I-1
}

def verdict_words(code) -> str:
    """A holding's verdict in words; one with none reads "Not reviewed"."""
    return _VERDICT_PLAIN.get(str(code or ""), _VERDICT_PLAIN["NO_DATA"])


# Sentence end = punctuation followed by whitespace (decimal-safe: "547.86" has
# no space after the dot, so it is not treated as a sentence boundary).
_SENT_END = re.compile(r"[.!?]\s")

# -- HTML email renderer (clean-fintech, email-safe) — redesign 2026-07-30 -----
_FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"
_HTML = {
    "page": "#e9eef3", "card": "#ffffff", "ink": "#0f172a", "body": "#334155",
    "muted": "#64748b", "hair": "#e4e9f0", "hair_soft": "#eef2f7",
    "accent": "#0f766e", "accent_deep": "#115e59", "neg": "#b91c1c", "pos": "#15803d",
    "warn": "#b45309", "hi_bg": "#fdeceb", "hi_ink": "#b91c1c",
    "pill_bg": "#ecfdf5", "pill_bd": "#a7f3d0", "pill_ink": "#0f766e", "kpi": "#f4faf9",
}


def _esc(s) -> str:
    return _htmlmod.escape("" if s is None else str(s))


def _inr(v) -> str:
    """Indian-format rupee, e.g. 556826.57 -> '5,56,827' (no decimals)."""
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return "0"
    sign, n = ("-" if n < 0 else ""), abs(n)
    s = str(n)
    if len(s) <= 3:
        return sign + s
    head, tail = s[:-3], s[-3:]
    parts: list[str] = []
    while len(head) > 2:
        parts.insert(0, head[-2:]); head = head[:-2]
    parts.insert(0, head)
    return sign + ",".join(parts) + "," + tail


def _dark_css() -> str:
    """Progressive-enhancement dark overrides (clients honoring <style>+media)."""
    return ("@media (prefers-color-scheme:dark){"
            ".sa-page{background:#0a0f1a!important}"
            ".sa-card{background:#111a2b!important;border-color:#233149!important}"
            ".sa-ink{color:#f1f5f9!important}.sa-body{color:#cbd5e1!important}"
            ".sa-muted{color:#94a3b8!important}"
            ".sa-kpi{background:#0e1b22!important;border-color:#233149!important}"
            ".sa-foot{background:#0e1728!important}.sa-div{border-color:#233149!important}"
            ".sa-neg{color:#f87171!important}.sa-pos{color:#4ade80!important}}")


def _pct(conviction) -> str:
    """0.654 -> '65%'. Bad input -> ''."""
    try:
        return f"{round(float(conviction) * 100)}%"
    except (TypeError, ValueError):
        return ""


def _trim_words(text: str, maxlen: int) -> str:
    """Collapse whitespace; trim to <= maxlen at a word boundary + '…' if cut."""
    t = " ".join((text or "").split())
    if len(t) <= maxlen:
        return t
    return t[:maxlen].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _clean_headline(text: str, maxlen: int) -> str:
    """Length safety-net for an overnight headline (spec §4.2)."""
    return _trim_words(text, maxlen)


def _first_sentence(thesis: str, maxlen: int) -> str:
    """First sentence of a thesis (decimal-safe), capped at maxlen. '' if empty."""
    t = " ".join((thesis or "").split())
    if not t:
        return ""
    m = _SENT_END.search(t)
    sent = t[: m.start() + 1].strip() if m else t
    return _trim_words(sent, maxlen)


def _fmt_date(iso: str) -> str:
    try:
        return date.fromisoformat(iso).strftime("%a %d %b")
    except Exception:
        return iso


def _norm_text(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", (s or "").lower()).strip()


def _salient_tokens(headline: str, stopwords: frozenset) -> set[str]:
    """Distinctive-entity set for near-duplicate detection: slash-split (NRI/OCI ->
    two tokens), keep alnum, drop stopwords + short non-numeric tokens, crude
    singularise trailing 's'. Generic actors/verbs (rbi, boost, raise…) live in the
    stoplist so two stories don't cluster just for sharing them."""
    s = re.sub(r"[^a-z0-9 ]", " ", (headline or "").lower().replace("/", " "))
    out: set[str] = set()
    for t in s.split():
        if t.endswith("s") and len(t) > 3:
            t = t[:-1]
        if t in stopwords or (len(t) < 3 and not t.isdigit()):
            continue
        out.add(t)
    return out


def _dedup_overnight(items: list[dict], threshold: float, max_items: int,
                     min_shared: int = 0, stopwords: frozenset = frozenset()) -> list[dict]:
    """Collapse near-duplicate stories and keep the longest headline per cluster.
    Two items merge when they share a headline prefix, Jaccard>=threshold, OR (when
    min_shared>0) share >= min_shared salient entities. First-seen order, capped.
    Items carrying "urls" pass the whole cluster's URLs on to the kept one."""
    kept: list[dict] = []
    kept_norm: list[str] = []
    kept_tok: list[set] = []
    kept_sal: list[set] = []
    kept_urls: list[set] = []
    for it in items:
        norm = _norm_text(it["headline"])
        toks = set(norm.split())
        if not toks:
            continue
        sal = _salient_tokens(it["headline"], stopwords) if min_shared else set()
        urls = set(it.get("urls") or [])
        dup = None
        for i, kn in enumerate(kept_norm):
            inter = len(toks & kept_tok[i])
            union = len(toks | kept_tok[i]) or 1
            entity_hit = min_shared and len(sal & kept_sal[i]) >= min_shared
            if norm in kn or kn in norm or (inter / union) >= threshold or entity_hit:
                dup = i
                break
        if dup is None:
            kept.append(it); kept_norm.append(norm); kept_tok.append(toks); kept_sal.append(sal)
            kept_urls.append(urls)
            continue
        kept_urls[dup] |= urls
        if len(it["headline"]) > len(kept[dup]["headline"]):
            kept[dup] = it; kept_norm[dup] = norm; kept_tok[dup] = toks; kept_sal[dup] = sal
    out = [{**k, "urls": sorted(u)} if u else k for k, u in zip(kept, kept_urls)]
    return out[:max_items]


# -- PR-003: overnight = published since the previous brief, not shown lately --

def _norm_url(url: str) -> str:
    """Same-article key for a URL: no scheme, fragment or utm_* parameters, the
    host lower-cased without a leading www./m./amp., no trailing slash."""
    from urllib.parse import parse_qsl, urlencode, urlsplit
    u = (url or "").strip()
    if not u:
        return ""
    try:
        p = urlsplit(u)
    except ValueError:
        return u.lower()
    host = (p.hostname or "").lower()
    for prefix in ("www.", "m.", "amp."):
        if host.startswith(prefix):
            host = host[len(prefix):]
            break
    query = urlencode([(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
                       if not k.lower().startswith("utm_")])
    return host + p.path.rstrip("/") + (f"?{query}" if query else "")


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _headline_numbers(headline: str) -> set[str]:
    """The figures in a headline, canonical: "1,00,000" -> "100000",
    "6.0%" -> "6", "96.50" -> "96.5"."""
    out: set[str] = set()
    for raw in _NUMBER.findall(headline or ""):
        n = raw.replace(",", "")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        out.add(n)
    return out


def _story_key(headline: str, urls: list[str], stopwords: frozenset) -> dict:
    """What a shown overnight item is remembered by: its URLs, the salient
    entities of the headline the reader saw, and that headline's figures."""
    return {"urls": sorted({u for u in urls if u}),
            "tokens": sorted(_salient_tokens(headline, stopwords)),
            "numbers": sorted(_headline_numbers(headline))}


def _repeats(key: dict, shown: dict, min_shared: int, max_new_share: float) -> bool:
    """Is `key` a story `shown` already told? The same URL always is. A
    different URL is only when it shares >= min_shared salient entities, at
    most max_new_share of its own entities are new, and it carries no figure
    the shown one did not. A follow-up that names new entities (a rate cut
    after a hold, a notification after an announcement) or a new figure (the
    rupee at 97.2 after 96.5) is a new development and is shown."""
    if set(key.get("urls") or []) & set(shown.get("urls") or []):
        return True
    tokens, seen = set(key.get("tokens") or []), set(shown.get("tokens") or [])
    if not tokens or set(key.get("numbers") or []) - set(shown.get("numbers") or []):
        return False
    return (len(tokens & seen) >= min_shared
            and len(tokens - seen) / len(tokens) <= max_new_share)


def _shown_keys(brief: dict, stopwords: frozenset) -> list[dict]:
    """The story keys of the overnight items a stored brief showed. A brief
    stored before PR-003 has none; its headlines still give the entity part."""
    out: list[dict] = []
    for item in brief.get("overnight") or []:
        if not isinstance(item, dict):
            continue
        key = item.get("story_key")
        if isinstance(key, dict):
            out.append(key)
        elif item.get("headline"):
            out.append(_story_key(str(item["headline"]), [], stopwords))
    return out


def _overnight_since(on: date, recent: list[dict]) -> date:
    """The publish-date floor for `on`'s overnight news: the previous brief's
    date, else the previous trading day, and never more than
    DELIVERY_BRIEF_OVERNIGHT_MAX_LOOKBACK_DAYS before `on`."""
    floor = None
    if recent:
        try:
            floor = date.fromisoformat(str(recent[-1].get("date", ""))[:10])
        except ValueError:
            floor = None
    if floor is None or floor >= on:
        floor = trading_days_ago(on, 1)
    return max(floor, on - timedelta(days=settings.DELIVERY_BRIEF_OVERNIGHT_MAX_LOOKBACK_DAYS))


def _dedupe_notes(notes: list[str]) -> list[str]:
    """Blank a relevance note that near-duplicates an earlier one (Jaccard>=0.6 on
    normalized tokens) so 'why it matters' lines don't echo across items."""
    out: list[str] = []
    seen: list[set] = []
    for n in notes:
        toks = set(_norm_text(n).split())
        dup = any(toks and s and len(toks & s) / (len(toks | s) or 1) >= 0.6 for s in seen)
        out.append("" if dup else n)
        if not dup and toks:
            seen.append(toks)
    return out


def _dedup_ipos(rows: list[dict], max_items: int) -> list[dict]:
    """Dedup by symbol; a 'current' row beats 'upcoming'/'past'. First-seen order."""
    rank = {"current": 0, "upcoming": 1, "past": 2}
    best: dict[str, dict] = {}
    seq: list[str] = []
    for r in rows:
        sym = r.get("symbol", "")
        if not sym:
            continue
        if sym not in best:
            best[sym] = r; seq.append(sym)
        elif rank.get(r.get("status", ""), 9) < rank.get(best[sym].get("status", ""), 9):
            best[sym] = r
    return [best[s] for s in seq][:max_items]


def _ipo_window(row: dict, on: date) -> str:
    """Plain-English window line for one IPO row."""
    state = row.get("state", "unknown")
    if state == "open":
        try:
            days = (date.fromisoformat(row.get("issue_end", "")) - on).days
        except (TypeError, ValueError):
            return "open now"
        if days <= 0:
            return "closes today"
        if days == 1:
            return "closes tomorrow"
        return f"closes in {days} days"
    if state == "upcoming":
        try:
            opens = date.fromisoformat(row.get("issue_start", ""))
        except (TypeError, ValueError):
            return "opens soon"
        return f"opens {opens.day} {opens.strftime('%b')}"
    if state == "closed":
        return "bidding closed — awaiting listing"
    return ""


def _ipo_demand(w: dict) -> str:
    """Human-readable subscription demand line for one IPO row."""
    total, qib, retail = w.get("total_x"), w.get("qib_x"), w.get("retail_x")
    if total is None and qib is None and retail is None:
        return "demand data pending"
    parts: list[str] = []
    if total is not None:
        # noOfTime (the raw-feed fallback) is the NSE-only figure — under-
        # reporting vs the all-exchange number the market quotes, sometimes
        # by 50%+. Qualify it so the kill-switch degrades to an honestly
        # partial figure, not a wrong one shown as if it were complete.
        qualifier = " (NSE only)" if w.get("total_x_nse_only") else ""
        parts.append(f"{total:g}× overall{qualifier}")
    extra = []
    if qib is not None:
        extra.append(f"QIB {qib:g}×")
    if retail is not None:
        extra.append(f"retail {retail:g}×")
    if extra:
        parts.append("(" + ", ".join(extra) + ")")

    # P2: official froth measures. Both are captured facts, not scores — the
    # derived indices and verdicts stay dark until P3/P5.
    cutoff = w.get("cutoff_share")
    if cutoff is not None:
        parts.append(f"· {cutoff * 100:.0f}% at cut-off")
    delta = w.get("demand_delta")
    if delta is not None:
        # "since last update", not "today": the refresh runs twice daily, so
        # the previous reading may be this morning or yesterday evening.
        parts.append(f"· {delta:+g}× since last update")

    return " ".join(parts) if parts else "demand data pending"


def _ipo_lean(row: dict) -> tuple[str, str]:
    """The tool's OWN demand-based research view of an IPO -> (label, reason).

    Demand-only: the IPO feed carries no valuation/earnings data, so this never
    claims a fundamental/P-E view. Never personal advice (spec §1)."""
    # An issue that has not opened has no bids by definition. Calling that
    # "data pending" reads as a fault in the tool rather than a fact about
    # the calendar, which is exactly how the pre-P0 brief read.
    if row.get("state") == "upcoming":
        return ("not open yet", "Bidding has not started.")
    total, qib, retail = row.get("total_x"), row.get("qib_x"), row.get("retail_x")
    if total is None and qib is None and retail is None:
        return ("data pending", "subscription not yet reported")
    # Decide only on legs that are actually present. Defaulting an absent
    # leg to 0.0 (the old behaviour) reads as "SOFT DEMAND" on absence, not
    # on evidence — the dark-signal rule applies to this decision same as
    # to the fetch layer that produces total_x/qib_x/retail_x.
    legs = [x for x in (total, qib) if x is not None]
    if not legs:
        return ("data pending", "subscription not yet reported")
    soft_x, strong_total_x, strong_qib_x = _ipo_demand_band(row.get("issue_size_cr"))
    if ((total is not None and total >= strong_total_x)
            or (qib is not None and qib >= strong_qib_x)):
        return ("STRONG DEMAND",
                "Heavy demand — historically tends to list well, though never guaranteed.")
    if all(x < soft_x for x in legs):
        return ("SOFT DEMAND", "Light subscription so far — muted interest.")
    return ("MODERATE DEMAND", "Steady subscription interest.")


def _ipo_demand_band(issue_size_cr: float | None) -> tuple[float, float, float]:
    """(soft_x, strong_total_x, strong_qib_x) for an issue of this size.

    IPO-0b: a subscription multiple is scale-free, so one rule judged a
    ₹50,000cr issue and a ₹500cr one alike — the live 2026-09-21 brief called
    NSE at 1.16x overall "SOFT DEMAND", an enormous absolute rupee book. Bands
    come from delivery.brief_ipo_size_tiers, largest min_cr first. An unknown
    size takes the three scalar thresholds, NOT the largest tier: silently
    promoting "size not read" to "mega-issue" would relabel every small issue
    whose size failed to parse. Throwaway by design — P3 deletes _ipo_lean.
    """
    fallback = (settings.DELIVERY_BRIEF_IPO_SOFT_DEMAND_X,
                settings.DELIVERY_BRIEF_IPO_STRONG_DEMAND_X,
                settings.DELIVERY_BRIEF_IPO_STRONG_QIB_X)
    if issue_size_cr is None:
        return fallback
    try:
        size = float(issue_size_cr)
        tiers = sorted((t for t in settings.DELIVERY_BRIEF_IPO_SIZE_TIERS if isinstance(t, dict)),
                       key=lambda t: float(t.get("min_cr", 0)), reverse=True)
        for tier in tiers:
            if size >= float(tier.get("min_cr", 0)):
                return (float(tier["soft_x"]), float(tier["strong_total_x"]),
                        float(tier["strong_qib_x"]))
    except Exception as exc:
        logger.warning("[brief] ipo size tiers unusable (non-fatal): %s", exc)
    return fallback


def _resolve_sector(ticker: str) -> str:
    """Seam over SectorRegistry so tests can inject (ticker -> sector key)."""
    from backend.sectors.registry import SectorRegistry
    return SectorRegistry.resolve(ticker)


def _load_ticker_dossier(ticker: str, sector: str):
    """Seam over PredictionStore.load_dossier so tests can inject."""
    from core.intelligence.rl.stores.prediction_store import PredictionStore
    return PredictionStore(ticker, sector=sector).load_dossier()


def _earnings_watch(symbol: str, on: date) -> str:
    """Latest open-guidance one-liner from the ticker's dossier, else ''.

    Only guidance dated before `on` (the brief's date) counts (FIX-004 change 1).
    The brief goes out at 08:50, before any weekday dossier writer runs, so a
    row dated `on` itself can only be one that event ingestion stamped with a
    board meeting's future date before FIX-004: on the meeting's morning it
    would describe results that are not out yet.
    Best-effort — any failure (no sector/dossier/guidance) yields ''. Never raises."""
    try:
        sector = _resolve_sector(symbol)
        dossier = _load_ticker_dossier(symbol, sector)
        if dossier is None:
            return ""
        open_g = dossier.open_guidance((on - timedelta(days=1)).isoformat())
        if not open_g:
            return ""
        return _trim_words(open_g[-1].guidance or "",
                           settings.DELIVERY_BRIEF_EARNINGS_WATCH_MAXLEN)
    except Exception as exc:
        logger.debug("[brief] earnings watch failed for %s (non-fatal): %s", symbol, exc)
        return ""


def _whole_book(portfolio: dict) -> bool:
    """FIX-088: whether the total is the whole book against the money put in
    (digest.py `basis`); one stored before had no `basis` and counted the open
    holdings only."""
    return portfolio.get("basis") == "equity"


def _portfolio_extras(digest: dict) -> dict:
    """Best/worst holding, count, all-below-cost, and the day's last realized exit,
    computed from the digest. Every key is optional — an empty/partial digest yields
    a subset (or {}) and the renderers degrade cleanly."""
    out: dict = {}
    rows = [h for h in (digest.get("holdings") or [])
            if isinstance(h.get("pnl_pct"), (int, float))]
    if rows:
        best = max(rows, key=lambda h: h["pnl_pct"])
        worst = min(rows, key=lambda h: h["pnl_pct"])
        out["holdings_count"] = len(rows)
        out["best"] = {"symbol": best.get("symbol", ""), "pnl_pct": best["pnl_pct"]}
        out["worst"] = {"symbol": worst.get("symbol", ""), "pnl_pct": worst["pnl_pct"]}
        out["all_below_cost"] = all(h["pnl_pct"] < 0 for h in rows)
    # FIX-046: a sale of index-fund units pays for a buy; it is never the exit.
    sells = [t for t in stock_trades(digest.get("trades") or [])
             if t.get("side") == "SELL" and isinstance(t.get("pnl_pct"), (int, float))]
    if sells:
        last = sells[-1]
        out["last_exit"] = {"symbol": last.get("symbol", ""), "pnl_pct": last["pnl_pct"]}
    return out


def _indent(text: str, width: int = 2) -> str:
    """Wrap prose to ~74 cols with a fixed left indent (email/push friendly)."""
    import textwrap
    pad = " " * width
    return textwrap.fill(" ".join((text or "").split()), width=74,
                         initial_indent=pad, subsequent_indent=pad)


# PR-008: the narration runs on advisor.narrate_model (PR-007's model) and its
# answer is checked as PR-007 checks a company sentence: no banned word, and
# every number, in digits or in words, one of the facts' (`_check_narration`).
# The facts are the user's own records and shared market facts only.
_PROMPT = """You are the narration layer of a personal stock-research tool.
Write a 1-3 sentence morning summary for one investor: the single overarching THEME
of today's news and the portfolio's posture.{lead_rule} Do NOT enumerate or restate
the individual items: they are listed separately. Research tone; never the word
"advice". Use only the facts below, and copy any number exactly as they write it,
or leave it out. Plain words only: no codes in capitals or with underscores, and
never these words: envelope, ATR, market regime, agent, data gate, reversion prior,
conviction streak.

FACTS
{facts}

Also produce "overnight_notes": one short line (at most twelve words) per MARKET
NEWS item, in the SAME numbered order, each stating a DISTINCT, portfolio-relevant
consequence for an Indian-equity investor. Do not repeat wording across notes. An
empty list if there is no market news.

Respond with JSON: {{"headline": "<the summary>", "overnight_notes": ["<line>", ...]}}"""

_LEAD_RULE = (" The summary will open with the first of YOUR STOCKS, written for you:"
              " do not repeat it; start with the theme.")
_HEADLINE_MAX_SENTENCES = 3
_HEADLINE_MAXLEN = 600
_ADVICE = re.compile(r"(?i)\badvi[cs]e\b")


# -- section collectors (each non-fatal, monkeypatchable) -------------------

def _read_regime() -> dict | None:
    try:
        path = Path(settings.PREDICTION_DATA_DIR) / "_regime_state.json"
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            return {"label": raw.get("label", "NORMAL"),
                    "calm_streak": raw.get("calm_streak", 0)}
    except Exception as exc:
        logger.warning("[brief] regime read failed (non-fatal): %s", exc)
    return None


def _overnight_items(on: date, recent: list[dict],
                     max_items: int | None = None) -> tuple[list[dict], dict]:
    """HIGH macro items PUBLISHED on or after the previous brief's date (PR-003)
    that none of `recent` — the user's last briefs, oldest first — showed.
    Newest first, near-duplicates merged, capped. An item with no readable
    publish date, or one dated after `on`, is never shown.

    Returns (items, counts). Each item carries the story_key later briefs
    compare against; counts records the floor and why candidates were dropped
    (candidates - undated - stale - repeats - shown = merged or over the cap).
    """
    stop = frozenset(settings.DELIVERY_BRIEF_OVERNIGHT_STOPWORDS)
    counts = {"since": "", "candidates": 0, "undated": 0, "stale": 0,
              "repeats": 0, "shown": 0}
    try:
        from services.background.macro_news_cache import MacroNewsCache, published_on
        mi = max_items if max_items is not None else settings.DELIVERY_BRIEF_MAX_OVERNIGHT
        since = _overnight_since(on, recent)
        counts["since"] = since.isoformat()
        shown = [k for b in recent for k in _shown_keys(b, stop)]
        fresh: list[dict] = []
        # Files are named by fetch day: one before the floor can hold an item
        # published on it. Nothing fetched after `on` is read.
        for i in MacroNewsCache().entries_fetched(since - timedelta(days=1), on, ("HIGH",)):
            # Prefer the clean one-sentence LLM summary; the raw title is often
            # a source-truncated snippet ("…Middle East con"). Title is fallback.
            text = (i.get("summary") or i.get("title") or "").strip()
            if not text:
                continue
            counts["candidates"] += 1
            published = published_on(i)
            if published is None or published > on:
                counts["undated"] += 1
                continue
            if published < since:
                counts["stale"] += 1
                continue
            headline = _clean_headline(text, settings.DELIVERY_BRIEF_OVERNIGHT_MAXLEN)
            key = _story_key(headline, [_norm_url(i.get("url", ""))], stop)
            if any(_repeats(key, s, settings.DELIVERY_BRIEF_OVERNIGHT_REPEAT_MIN_SHARED,
                            settings.DELIVERY_BRIEF_OVERNIGHT_REPEAT_MAX_NEW_SHARE)
                   for s in shown):
                counts["repeats"] += 1
                continue
            fresh.append({"headline": headline, "severity": i.get("severity", "HIGH"),
                          "published_date": published.isoformat(), "urls": key["urls"]})
        fresh.sort(key=lambda it: it["published_date"], reverse=True)   # stable
        merged = _dedup_overnight(
            fresh, settings.DELIVERY_BRIEF_OVERNIGHT_DEDUP_THRESHOLD, mi,
            min_shared=settings.DELIVERY_BRIEF_OVERNIGHT_DEDUP_MIN_SHARED,
            stopwords=stop)
        items = [{"headline": it["headline"], "severity": it["severity"],
                  "published_date": it["published_date"],
                  "story_key": _story_key(it["headline"], it.get("urls") or [], stop)}
                 for it in merged]
        counts["shown"] = len(items)
        return items, counts
    except Exception as exc:
        logger.warning("[brief] macro feed read failed (non-fatal): %s", exc)
        return [], counts


def _before_the_open(on: date) -> list[dict]:
    """The overnight market figures (PR-003). Never raises: if the fetch as a
    whole fails, every configured figure is named unavailable."""
    if not settings.DELIVERY_BRIEF_MARKETS:
        return []
    try:
        from services.data.fetchers.macro import get_overnight_markets
        return get_overnight_markets(on)
    except Exception as exc:
        logger.warning("[brief] overnight market figures failed (non-fatal): %s", exc)
        return [{"label": m.get("label", ""), "ticker": m.get("ticker", ""),
                 "status": "unavailable", "reason": "fetch failed"}
                for m in settings.DELIVERY_BRIEF_MARKETS if isinstance(m, dict)]


def _market_lines(rows) -> tuple[list[str], list[str]]:
    """(one sentence per available figure, the labels that are unavailable).
    A market that is simply closed today is neither."""
    lines: list[str] = []
    missing: list[str] = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        if r.get("status") == "unavailable":
            missing.append(str(r.get("label", "")))
            continue
        if r.get("status") != "ok":
            continue
        try:
            v = float(r["value"])
            if r.get("unit") == "yield":
                value, change = f"{v:.2f}%", f"{float(r['change_bp']):+.0f} bp"
            else:
                prefix = "$" if r.get("unit") == "usd" else ""
                value, change = f"{prefix}{v:,.2f}", f"{float(r['change_pct']):+.2f}%"
            lines.append(f"{r['label']} {value} ({change}), as of {_fmt_date(r['as_of'])}")
        except (KeyError, TypeError, ValueError):
            missing.append(str(r.get("label", "")))
    return lines, missing


# -- PR-008: "Your stocks" — what happened to the user's own companies --------
#
# The company events (PR-006, data/events/<SYMBOL>.jsonl: market facts, no user
# in them) published since the previous brief, for the stocks THIS user holds,
# then watches, then the shelf's active ideas. Holdings and watchlist come from
# the user's own portfolio and the case clause from the user's own cases
# (FIX-005); shelf ideas and events are shared market facts. Nothing here is
# read by any buy, sell, size or grade.

_MATERIALITY_RANK = {"high": 0, "medium": 1, "low": 2}
_GROUPS = ("holding", "watchlist", "shelf")
_GROUP_PLAIN = {"holding": "", "watchlist": "watchlist", "shelf": "shelf idea"}
_CATEGORY_PLAIN = {
    "results": "Results", "guidance": "Outlook", "order": "Order", "rating": "Rating",
    "management": "Management", "regulatory": "Regulator",
    "corporate_action": "Corporate action", "deal": "Deal", "other": "Other",
    "insider": "Insider trade", "pledge": "Pledge", "ownership": "Ownership",
}
_AGAINST = ("high", "medium")      # the materialities that challenge a pillar (PR-005)
_WHAT_MAXLEN = 240
_CLAIM_MAXLEN = 140


def _event_store():
    """Seam over EventStore() so tests point the feed's store at a tmp dir."""
    from core.events.store import EventStore
    return EventStore()


def _case_store(store: PortfolioStore):
    """The user's own investment cases (PR-005), in the same portfolio folder."""
    from core.portfolio.cases import CaseStore
    return CaseStore(store.user_id, base_dir=str(store._dir.parent))


def _active_shelf_symbols() -> list[str]:
    """The shelf's active ideas: shared market facts, the same for every user."""
    from core.discovery.shelf import ShelfStore
    return sorted({str(i.symbol).strip().upper() for i in ShelfStore().load().ideas
                   if i.status == "active" and i.symbol})


def _aware(stamp) -> datetime | None:
    """An ISO date-time as an aware datetime (a naive one is read as IST)."""
    from core.intelligence.rl.nse_calendar import IST
    try:
        at = datetime.fromisoformat(str(stamp or ""))
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=IST)


def _event_time(event) -> datetime | None:
    """When `event` was published; a date-only stamp counts as that day's
    15:30 close (the decision clock's convention, FIX-031). Ordering only."""
    from core.intelligence.rl.nse_calendar import session_close_at
    stamp = str(event.published_at or "")
    if len(stamp) == 10:
        try:
            return session_close_at(date.fromisoformat(stamp))
        except ValueError:
            return None
    return _aware(stamp)


def _holding_weights(portfolio, digest: dict | None) -> list[tuple[str, float]]:
    """(symbol, share of the book) per held stock, largest first: the
    holding's shares at the digest's close, else at its cost."""
    closes = {str(r.get("symbol", "")).strip().upper(): r.get("close")
              for r in ((digest or {}).get("holdings") or []) if isinstance(r, dict)}
    value: dict[str, float] = {}
    for h in (portfolio.holdings if portfolio is not None else []):
        symbol = str(h.symbol or "").strip().upper()
        if not symbol:
            continue
        close = closes.get(symbol)
        price = close if isinstance(close, (int, float)) and close > 0 else h.adj_avg_price
        value[symbol] = value.get(symbol, 0.0) + max(0.0, float(h.adj_qty) * float(price))
    total = sum(value.values())
    return sorted(((s, v / total if total > 0 else 0.0) for s, v in value.items()),
                  key=lambda p: (-p[1], p[0]))


def _feed_since(runs: list[dict], recent: list[dict], since: date) -> tuple[dict | None, str]:
    """The newest company-event feed run that started after the previous brief
    was built (and on or after `since`), as ({"started_at", "status"}, "").
    Without one, (None, why): then "no news" cannot be told from "not
    looked". A run that failed as a whole does not count; a partial one
    does, and the section says so."""
    from core.intelligence.rl.nse_calendar import IST
    after = datetime.combine(since, datetime.min.time(), IST)
    previous = _aware(recent[-1].get("generated_at")) if recent else None
    if previous is not None and previous > after:
        after = previous
    best, failed = None, 0
    for run in runs or []:
        at = _aware(run.get("started_at")) if isinstance(run, dict) else None
        if at is None or at < after:
            continue
        if run.get("status") not in ("ok", "partial"):
            failed += 1
        elif best is None or at > best[0]:
            best = (at, run)
    if best is not None:
        return ({"started_at": str(best[1].get("started_at")),
                 "status": str(best[1].get("status"))}, "")
    if failed:
        return None, "the company-event feed failed in every run since the last brief"
    return None, "the company-event feed has not run since the last brief"


def _shown_company(recent: list[dict]) -> tuple[set[str], set[tuple[str, str, str]]]:
    """The event ids, and the (company, event type, publication day) of each
    line, that the user's recent briefs showed under "Your stocks"."""
    ids: set[str] = set()
    triples: set[tuple[str, str, str]] = set()
    for b in recent or []:
        ys = b.get("your_stocks") if isinstance(b, dict) else None
        for item in (ys.get("items") or []) if isinstance(ys, dict) else []:
            key = item.get("event_key") if isinstance(item, dict) else None
            if not isinstance(key, dict):
                continue
            ids |= {str(i) for i in key.get("ids") or []}
            triples.add((str(key.get("symbol", "")), str(key.get("category", "")),
                         str(key.get("day", ""))))
    return ids, triples


def _company_repeat(event, shown_ids: set[str], shown_triples: set) -> bool:
    """Was `event` told in a recent brief? Keyed on the event's own identity,
    never on its words (PR-003 review, R1): the same stored event always was;
    a news article was when a line on the same company, event type and
    publication day was shown (another outlet's copy of that story). A filing
    is the company's own record and is never hidden by another one, and a
    later stage worded alike ("proposes" a dividend on Monday, "declares" it
    on Wednesday) has another id and another day, so it is shown."""
    if event.id in shown_ids:
        return True
    return (event.source == "news"
            and (event.symbol, event.category, event.published_day()) in shown_triples)


def _case_for(cases, portfolio, symbol: str, user_id: str):
    """The newest case of the user's latest-bought lot of `symbol`, or None."""
    if cases is None or portfolio is None:
        return None
    best = None
    for h in sorted((h for h in portfolio.holdings
                     if str(h.symbol or "").strip().upper() == symbol),
                    key=lambda h: str(h.buy_date)):
        try:
            case = cases.latest(symbol, str(h.buy_date)[:10])
        except Exception as exc:
            logger.debug("[brief] case unreadable for %s (non-fatal): %s", symbol, exc)
            continue
        if case is not None and case.user_id == user_id:      # FIX-005, belt and braces
            best = case
    return best


def _case_clause(case, event) -> str:
    """One clause on why `event` matters to the holding's case, in the case's
    own words; code writes it, never a model. "Against the case: <pillar>"
    when the case records this event as challenging the pillar, or the event
    is negative, of medium or high materiality and in a category the pillar
    watches (results test every pillar); "Bears on the case: <pillar>" for
    any other event in such a category; "" otherwise or with no case."""
    from core.portfolio.plain_words import banned_in
    pillars = list(getattr(case, "pillars", None) or [])
    if not pillars:
        return ""
    label, pillar = "", None
    for p in pillars:
        if any(ch.event_id == event.id for ch in p.challenges):
            label, pillar = "Against the case", p
            break
    if pillar is None:
        touched = [p for p in pillars
                   if event.category == "results" or event.category in p.watch_categories]
        if not touched:
            return ""
        pillar = touched[0]
        against = event.direction == "negative" and event.materiality in _AGAINST
        label = "Against the case" if against else "Bears on the case"
    claim = _trim_words(pillar.claim, _CLAIM_MAXLEN)
    if not claim or banned_in(claim):
        return ""
    return f"{label}: {claim}"


def _your_stocks(store: PortfolioStore, on: date, recent: list[dict],
                 digest: dict | None, portfolio) -> dict:
    """PR-008: the company events published since the previous brief (the
    PR-003 floor) that no recent brief showed, holdings first (by
    materiality, then the holding's weight), then the watchlist, then the
    shelf, at most DELIVERY_BRIEF_MAX_COMPANY_ITEMS lines. Events of one
    company, type and day share one line ("related" counts the others).
    Holdings with nothing new are counted ("quiet"). With the feed off,
    its store unreadable or no feed run since the previous brief, the
    section is unavailable and says why. Never raises."""
    from core.events.disclosures import beside_other_promoters
    from core.events.store import valid_symbol
    since = _overnight_since(on, recent)
    counts = {"events": 0, "undated": 0, "ahead": 0, "stale": 0, "routine": 0,
              "repeats": 0, "foreign": 0, "merged": 0, "shown": 0}
    held = _holding_weights(portfolio, digest)
    out = {"available": False, "unavailable": "", "since": since.isoformat(), "items": [],
           "holdings": len(held), "quiet": 0, "more": 0, "unread": [], "feed": {},
           "counts": counts}
    if not settings.EVENTS_ENABLED:
        out["unavailable"] = "the company-event feed is off"
        return out
    try:
        events = _event_store()
        feed, why = _feed_since(events.load_runs(limit=20), recent, since)
    except Exception as exc:
        logger.warning("[brief] company-event store unreadable (non-fatal): %s", exc)
        out["unavailable"] = "the company-event store could not be read"
        return out
    if feed is None:
        out["unavailable"] = why
        return out
    out["feed"] = feed

    weight = dict(held)
    groups: list[list[str]] = [[s for s, _ in held]]
    seen = set(groups[0])
    watch = sorted({str(w.symbol).strip().upper() for w in
                    (portfolio.watchlist if portfolio is not None else []) if w.symbol} - seen)
    groups.append(watch)
    seen |= set(watch)
    try:
        groups.append([s for s in _active_shelf_symbols() if s not in seen])
    except Exception as exc:
        logger.warning("[brief] shelf unreadable, its ideas skipped (non-fatal): %s", exc)
        groups.append([])

    floor, today = since.isoformat(), on.isoformat()
    min_rank = _MATERIALITY_RANK.get(str(settings.DELIVERY_BRIEF_COMPANY_MIN_MATERIALITY).lower(), 1)
    shown_ids, shown_triples = _shown_company(recent)
    lines: dict[tuple, list] = {}
    for rank, symbols in enumerate(groups):
        for symbol in symbols:
            try:
                if not valid_symbol(symbol):
                    raise ValueError("not a stock symbol")
                stored = beside_other_promoters(events.load(symbol))
            except Exception as exc:
                logger.warning("[brief] %s: company events unreadable (non-fatal): %s",
                               symbol[:30], exc)
                out["unread"].append(symbol[:30])
                continue
            for e in stored:
                counts["events"] += 1
                day = e.published_day()
                if e.symbol != symbol:
                    counts["foreign"] += 1
                elif day is None:
                    counts["undated"] += 1
                elif day > today:
                    counts["ahead"] += 1
                elif day < floor:
                    counts["stale"] += 1
                elif _MATERIALITY_RANK.get(e.materiality, 2) > min_rank:
                    counts["routine"] += 1
                elif _company_repeat(e, shown_ids, shown_triples):
                    counts["repeats"] += 1
                else:
                    lines.setdefault((rank, symbol, e.category, day), []).append(e)

    def _stamp(e) -> float:
        at = _event_time(e)
        return at.timestamp() if at is not None else 0.0

    ranked = []
    for (rank, symbol, _category, _day), evs in lines.items():
        # The line's own event: the most material, a filing before news, the newest.
        evs.sort(key=lambda e: (_MATERIALITY_RANK.get(e.materiality, 2), e.source == "news",
                                -_stamp(e), e.id))
        counts["merged"] += len(evs) - 1
        ranked.append((rank, evs))
    ranked.sort(key=lambda p: (p[0], _MATERIALITY_RANK.get(p[1][0].materiality, 2),
                               -weight.get(p[1][0].symbol, 0.0), -_stamp(p[1][0]),
                               p[1][0].symbol, p[1][0].id))

    cap = max(0, settings.DELIVERY_BRIEF_MAX_COMPANY_ITEMS)
    cases = None
    if any(rank == 0 for rank, _ in ranked[:cap]):
        try:
            cases = _case_store(store)
        except Exception as exc:
            logger.warning("[brief] cases unreadable, no case clauses (non-fatal): %s", exc)
    for rank, evs in ranked[:cap]:
        lead = evs[0]
        out["items"].append({
            "symbol": lead.symbol, "group": _GROUPS[rank], "category": lead.category,
            "direction": lead.direction, "materiality": lead.materiality,
            "source": lead.source,
            "what": _trim_words(lead.what or lead.title, _WHAT_MAXLEN),
            "published_at": lead.published_at, "date": lead.published_day(),
            "related": len(evs) - 1,
            "case": (_case_clause(_case_for(cases, portfolio, lead.symbol, store.user_id), lead)
                     if rank == 0 else ""),
            "event_key": {"ids": sorted(e.id for e in evs), "symbol": lead.symbol,
                          "category": lead.category, "day": lead.published_day()},
        })
    with_news = {evs[0].symbol for _, evs in ranked}
    unread = set(out["unread"])
    out["more"] = max(0, len(ranked) - cap)
    out["quiet"] = sum(1 for s, _ in held if s not in with_news and s not in unread)
    counts["shown"] = len(out["items"])
    out["available"] = True
    return out


def _your_stocks_notes(ys) -> list[str]:
    """The section's plain sentences after its lines, the same in every
    renderer: unavailable and why; the quiet holdings; lines over the cap;
    stocks not read; a partial feed run."""
    if not isinstance(ys, dict):
        return []
    if ys.get("unavailable"):
        return [f"Company news is unavailable today: {ys['unavailable']}."]
    notes: list[str] = []
    holdings, quiet = int(ys.get("holdings") or 0), int(ys.get("quiet") or 0)
    if holdings and quiet:
        if quiet == holdings:
            notes.append(f"No news on your {quiet} holding{'s' if quiet != 1 else ''}.")
        elif quiet == 1:
            notes.append("No news on your other holding.")
        else:
            notes.append(f"No news on your other {quiet} holdings.")
    more = int(ys.get("more") or 0)
    if more:
        notes.append(f"{more} more company item{' is' if more == 1 else 's are'} not shown.")
    if ys.get("unread"):
        notes.append(f"Not read today: {', '.join(ys['unread'])}.")
    if (ys.get("feed") or {}).get("status") == "partial":
        notes.append("Some company sources did not answer in the last check.")
    return notes


def _your_stocks_head(item: dict) -> str:
    """"TCS — Results · Tue 13 Oct" (with the group for a watched or shelf
    stock, and how many related items the line stands for)."""
    group = _GROUP_PLAIN.get(item.get("group", ""), "")
    head = str(item.get("symbol", "")) + (f" ({group})" if group else "")
    head += f" — {_CATEGORY_PLAIN.get(item.get('category', ''), 'Other')}"
    if item.get("date"):
        head += f" · {_fmt_date(item['date'])}"
    related = int(item.get("related") or 0)
    if related:
        head += f" (+{related} related)"
    return head


def _lead_sentence(ys) -> str:
    """The headline's opening: the most material company item, written by code."""
    items = (ys.get("items") or []) if isinstance(ys, dict) else []
    if not items:
        return ""
    what = " ".join(str(items[0].get("what") or "").split()).rstrip(" ,;:")
    if not what:
        return ""
    if what[-1] not in ".!?…":
        what += "."
    return f"{items[0].get('symbol', '')}: {what}"


def _shelf_events_since(since_iso: str) -> list[dict]:
    try:
        path = Path(settings.DISCOVERY_DATA_DIR) / "shelf_events.jsonl"
        if not path.exists():
            return []
        out = []
        for line in path.read_text(encoding="utf-8").splitlines()[-200:]:
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get("ts", "") >= since_iso and rec.get("event") in ("added", "promoted"):
                out.append({"event": rec["event"], "symbol": rec.get("symbol", ""),
                            "detail": rec.get("detail", "")})
        return out[-5:]
    except Exception as exc:
        logger.warning("[brief] shelf events read failed (non-fatal): %s", exc)
        return []


def _enrich_discovery_adds(adds: list[dict]) -> list[dict]:
    """Join each discovery add to its shelf idea, attaching the tool's own
    verdict/conviction + a one-line reason from the idea's thesis. Non-fatal:
    an unknown symbol stays a bare row (renders as a plain bullet)."""
    if not adds:
        return adds
    ideas: dict[str, object] = {}
    try:
        from core.discovery.shelf import ShelfStore
        for idea in ShelfStore().load().ideas:
            ideas[str(getattr(idea, "symbol", "")).upper()] = idea
    except Exception as exc:
        logger.debug("[brief] shelf read for idea enrichment failed (non-fatal): %s", exc)
    out: list[dict] = []
    for a in adds:
        row = dict(a)
        idea = ideas.get(str(a.get("symbol", "")).upper())
        if idea is not None:
            row["verdict"] = getattr(idea, "verdict", None)
            row["conviction"] = getattr(idea, "conviction", None)
            row["reason"] = _first_sentence(
                getattr(idea, "thesis", "") or "", settings.DELIVERY_BRIEF_IDEA_REASON_MAXLEN)
        out.append(row)
    return out


def _earnings_soon(symbols: list[str], on: date) -> list[dict]:
    try:
        calendar = load_events_calendar()
        out = []
        for sym in symbols:
            ev = next_results_event(sym, on, calendar)
            if ev is not None and (date.fromisoformat(ev.date) - on).days <= 3:
                out.append({"symbol": sym, "date": ev.date})
        return out
    except Exception as exc:
        logger.warning("[brief] earnings scan failed (non-fatal): %s", exc)
        return []


def _ipo_signal_store():
    """Seam over IpoSignalStore() so tests can point the ledger at a tmp_dir
    instead of the repo's real data/ipo/ (IpoSignalStore.__init__ mkdirs)."""
    from core.ipo.signals import IpoSignalStore
    return IpoSignalStore()


def _ipo_ledger_snapshots() -> dict:
    """All captured IPO signal snapshots, grouped by symbol. {} on any
    failure — the ledger is a P2 addition and the brief predates it, so an
    unreadable ledger degrades every row's demand_delta rather than dropping
    the IPO section.

    Loaded ONCE per _ipo_watch() call rather than once per row: the ledger
    grows to hundreds of rows over the retention window, and re-parsing the
    whole file per row (the pre-fix shape of this code) turned an O(rows)
    render into O(rows * ledger size).
    """
    try:
        by_symbol: dict = {}
        for snap in _ipo_signal_store().load_all():
            by_symbol.setdefault(snap.symbol, []).append(snap)
        return by_symbol
    except Exception as exc:
        logger.debug("[brief] ipo ledger unavailable: %s", exc)
        return {}


def _demand_delta_for(symbol: str, ledger: dict | None = None) -> float | None:
    """Change in subscription × since the previous capture, or None.

    `ledger` is the {symbol: [snapshots]} map built once by
    _ipo_ledger_snapshots() — this function does no I/O of its own. Non-fatal
    by construction: any failure degrades this one clause, never the section.
    """
    if not symbol:
        return None
    try:
        from core.ipo.velocity import demand_delta
        return demand_delta((ledger or {}).get(symbol, []))
    except Exception as exc:
        logger.debug("[brief] demand delta unavailable for %s: %s", symbol, exc)
        return None


def _with_final_book(row: dict, ledger: dict) -> dict:
    """A closed issue's cache row with the figures of its final book, when the
    capture ledger holds one; otherwise the row as it is.

    The cache row carries whatever the last good refresh read. When the close
    day's refresh failed, that is an earlier day's book, and the final one the
    evening sweep reads again goes to the ledger only (FIX-064). Every figure
    comes from that one reading: one it lacks stays empty rather than being
    filled from the older row.
    """
    try:
        from core.ipo.final_book import is_final_at
        from core.ipo.velocity import final_demand_snapshot
        last = final_demand_snapshot(ledger.get(row.get("symbol", ""), []))
        if last is None or not is_final_at(last.captured_at, row.get("issue_end", "")):
            return row
        book = last.combined
        return {**row, "qib_x": book.get("qib"), "retail_x": book.get("retail"),
                "total_x": book.get("total"), "total_x_nse_only": False,
                "cutoff_share": last.cutoff_share, "bid_ladder": {"combined": book}}
    except Exception as exc:
        logger.warning("[brief] final ipo book unavailable for %s: %s",
                       row.get("symbol", ""), exc)
        return row


def _ipo_watch(max_items: int | None = None, on: date | None = None) -> list[dict]:
    try:
        from core.ipo.calendar import issue_state
        on = on or date.today()
        cache = load_ipo_cache()
        mi = max_items if max_items is not None else settings.DELIVERY_BRIEF_MAX_IPOS
        rows = cache.get("current", []) + cache.get("upcoming", [])
        ledger = _ipo_ledger_snapshots()
        out = []
        for r in rows:
            state = issue_state(r, on)
            if state == "listed":
                continue          # it has a tape now; the tracker owns it
            if state == "closed":
                r = _with_final_book(r, ledger)
            out.append({
                "symbol": r.get("symbol", ""), "company": r.get("company", ""),
                "status": r.get("status", ""), "state": state,
                "issue_start": r.get("issue_start", ""),
                "issue_end": r.get("issue_end", ""),
                "qib_x": r.get("qib_x"), "retail_x": r.get("retail_x"),
                "total_x": r.get("total_x"), "issue_price": r.get("issue_price"),
                "cutoff_share": r.get("cutoff_share"),
                "issue_size_cr": r.get("issue_size_cr"),   # IPO-0b: sizes the demand band
                "total_x_nse_only": r.get("total_x_nse_only", False),
                "dom_fi_x": (r.get("bid_ladder") or {}).get("combined", {}).get("dom_fi"),
                "fii_x": (r.get("bid_ladder") or {}).get("combined", {}).get("fii"),
                "mutual_fund_x": (r.get("bid_ladder") or {}).get("combined", {}).get("mutual_fund"),
                # I4/I5: a delta is only meaningful while the issue is still
                # taking bids and while it sits beside a total on the same
                # scale. A closed issue's ladder is carry-forward-frozen, so
                # its delta would print the SAME stale "+34.2x since last
                # update" every morning next to "bidding closed" forever —
                # a frozen number dressed as a live one. And when total_x is
                # the NSE-only figure (total_x_nse_only True) but the delta
                # itself is always computed from the all-exchange `combined`
                # ledger rows, showing both together mixes two different
                # scales in one clause. Both are a WRONG number beside the
                # total, not an honestly absent one, so suppress to None.
                "demand_delta": (
                    _demand_delta_for(r.get("symbol", ""), ledger)
                    if state == "open" and not r.get("total_x_nse_only", False)
                    else None
                ),
            })
        # Open issues first — they are the ones with a deadline attached — then
        # by SOONEST CLOSE, then by strongest book.
        #
        # State alone was not enough. The cap (delivery.brief_max_ipos, 3) then
        # fell back on Python's stable sort, i.e. NSE's feed order, which is
        # arbitrary with respect to significance: on 2026-08-18 four issues were
        # open and the brief dropped LALITHAA (3.07x, closing the NEXT DAY) while
        # keeping SHANKESH (0.36x, two days out) purely because NSE listed it
        # later. Deadline leads because it is the part the reader cannot act on
        # tomorrow; demand breaks ties within a closing date.
        #
        # Both tiebreakers are absence-safe, and neither treats absent as early
        # or as zero: a missing issue_end would otherwise sort as "closes first"
        # (an empty string precedes every real ISO date), and a missing total_x
        # would sort level with a genuine 0.0.
        order = {"open": 0, "closed": 1, "upcoming": 2, "unknown": 3}

        def _rank(r: dict) -> tuple:
            end = r.get("issue_end") or ""
            total = r.get("total_x")
            return (order.get(r["state"], 9),
                    end == "", end,                 # undated last
                    total is None, -(total or 0.0))  # unknown demand last

        out.sort(key=_rank)
        return _dedup_ipos(out, mi)
    except Exception as exc:
        logger.warning("[brief] ipo watch failed (non-fatal): %s", exc)
        return []


def _narration_facts(brief: dict) -> str:
    """The facts the narration is given, and checked against: the user's own
    portfolio line, flags and company items, and shared market facts."""
    p = brief.get("portfolio") or {}
    label = (brief.get("regime") or {}).get("label")
    mood = _REGIME_PLAIN.get(label, (str(label).title(), ""))[0] if label else "unknown"
    items = ((brief.get("your_stocks") or {}).get("items") or []
             if isinstance(brief.get("your_stocks"), dict) else [])
    companies = "\n".join(f"- {i.get('symbol', '')}: {i.get('what', '')}" for i in items) or "none"
    overnight = "\n".join(f"{n}. {i['headline']}"
                          for n, i in enumerate(brief.get("overnight") or [], 1)) or "none"
    total = "empty"
    if p:
        what, since = (("value", "since inception") if _whole_book(p)
                       else ("open holdings", "on their cost"))
        total = (f"{what} ₹{p.get('portfolio_value', 0):,.0f} "
                 f"({p.get('total_pnl_pct', 0.0):+.1f}% {since})")
    return "\n".join([
        "Portfolio: " + total,
        "Holdings flagged in yesterday's review: "
        + (", ".join(f["symbol"] for f in brief.get("advisor_flags") or []) or "none"),
        f"Market mood: {mood}",
        "YOUR STOCKS (company news since the last brief, most material first):",
        companies,
        "MARKET NEWS (numbered):",
        overnight,
        "Results due soon: " + (", ".join(f"{e['symbol']} {e['date']}"
                                         for e in brief.get("earnings_soon") or []) or "none"),
        "New discovery-shelf ideas: "
        + (", ".join(a["symbol"] for a in brief.get("discovery_adds") or []) or "none"),
    ])


def _check_narration(text, facts: str, *, max_sentences: int = _HEADLINE_MAX_SENTENCES,
                     where: str = "the summary") -> str:
    """"" when the model's `text` may be shown, else the first broken rule:
    PR-007's checks (no banned word; every number, in digits or in words,
    one of the facts') plus a length and sentence limit and no "advice". It
    proves a number is the facts', not that the sentence uses it truthfully."""
    from core.portfolio.cases import ungrounded
    from core.portfolio.plain_words import banned_in, sentences, ungrounded_words
    if not isinstance(text, str) or not text.strip():
        return f"{where} is missing"
    text = " ".join(text.split())
    if len(sentences(text)) > max_sentences:
        return f"{where} is more than {max_sentences} sentences"
    if len(text) > _HEADLINE_MAXLEN:
        return f"{where} is too long"
    bad = banned_in(text)
    if bad:
        return f"{where} uses a banned word: {bad[0]}"
    if _ADVICE.search(text):
        return f"{where} uses the word advice"
    missing = ungrounded(text, facts) or ungrounded_words(text, facts)
    if missing:
        return f"{where} has a figure no input has: {missing[0]}"
    return ""


def _call_narrator(prompt: str) -> str:
    """One advisor.narrate_model JSON call (PR-007's model), recorded either way."""
    from services.clients.llm_client import JSON_MODE_EXTRA_BODY, get_llm_client, record_llm_call
    model = settings.ADVISOR_NARRATE_MODEL
    client = get_llm_client()
    if hasattr(client, "with_options"):
        client = client.with_options(max_retries=0)        # a slow provider costs one timeout
    started = time.time()
    try:
        resp = client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": prompt}],
            temperature=settings.LLM_TEMPERATURE, max_tokens=400, timeout=45,
            response_format={"type": "json_object"}, extra_body=JSON_MODE_EXTRA_BODY)
    except Exception:
        record_llm_call("morning_brief", model, 0, 0, int((time.time() - started) * 1000), False)
        raise
    usage = getattr(resp, "usage", None)
    record_llm_call("morning_brief", model, getattr(usage, "prompt_tokens", 0) or 0,
                    getattr(usage, "completion_tokens", 0) or 0,
                    int((time.time() - started) * 1000), True)
    return resp.choices[0].message.content or ""


def _narrate_brief(brief: dict) -> tuple[str, list[str]]:
    """ONE advisor.narrate_model call. Returns (summary, overnight_notes):
    the model's summary when it passes `_check_narration`, else the
    deterministic fallback; each note that fails the same checks is blanked.
    The call, its model and any rejection are recorded in brief["narration"].
    No extra LLM calls: the overnight notes ride the same request."""
    fallback = _fallback_headline(brief)
    record = {"model": settings.ADVISOR_NARRATE_MODEL, "source": "fallback", "rejected": ""}
    brief["narration"] = record
    try:
        from services.clients.llm_client import salvage_truncated_json
        facts = _narration_facts(brief)
        has_items = bool(_lead_sentence(brief.get("your_stocks")))
        raw = _call_narrator(_PROMPT.format(lead_rule=_LEAD_RULE if has_items else "",
                                            facts=facts))
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, ValueError):
            data = salvage_truncated_json(raw)
        if not isinstance(data, dict):
            data = {}
        raw_notes = data.get("overnight_notes", [])
        notes = []
        for n in (raw_notes if isinstance(raw_notes, list) else []):
            note = " ".join(str(n).split())
            notes.append("" if _check_narration(note, facts, max_sentences=1, where="a note")
                         else note)
        headline = " ".join(str(data.get("headline", "")).split())
        why = _check_narration(headline, facts)
        if why:
            record["rejected"] = why
            logger.info("[brief] narration rejected, fallback headline: %s", why)
            return (fallback, notes)
        record["source"] = "model"
        return (headline, notes)
    except Exception as exc:
        logger.warning("[brief] narration failed (non-fatal): %s", exc)
        record["rejected"] = f"the call failed ({type(exc).__name__})"
        return (fallback, [])


def _fallback_headline(brief: dict) -> str:
    p = brief.get("portfolio") or {}
    parts = []
    if p:
        what, over = (("Portfolio", "overall") if _whole_book(p)
                      else ("Open holdings", "on their cost"))
        parts.append(f"{what} ₹{p.get('portfolio_value', 0):,.0f} "
                     f"({p.get('total_pnl_pct', 0.0):+.1f}% {over}).")
    esc = [f["symbol"] for f in brief.get("advisor_flags", [])]
    if esc:
        parts.append(f"Flags to review: {', '.join(esc)}.")
    regime = (brief.get("regime") or {}).get("label")
    if regime and regime != "NORMAL":
        # PR-008: the plain word, never the code (the banned-word rule).
        parts.append(f"Market mood: {_REGIME_PLAIN.get(regime, (regime.title(), ''))[0]}.")
    return " ".join(parts) or "No portfolio activity to report."


def _plain_why(row: dict) -> str:
    """PR-007: a digest row's plain why; "" with the rollback switch off."""
    if not settings.ADVISOR_PLAIN_REASONS:
        return ""
    return str((row.get("plain") or {}).get("why") or "")


# -- builder + renderer + runner --------------------------------------------

# PR-008: the order every renderer shows (text, HTML, the in-app brief view):
# the headline and the portfolio, the user's companies, then the market.
SECTION_ORDER = ("summary", "portfolio", "your_stocks", "needs_attention",
                 "before_the_open", "market_news", "market_conditions", "ideas",
                 "ipo_watch", "lockin")

def build_morning_brief(
    user_id: str, on: date, store: PortfolioStore | None = None,
    markets: list[dict] | None = None,
) -> dict:
    """`markets` is the "Before the open" rows, fetched once per run by
    run_morning_brief; None fetches them here."""
    store = store or PortfolioStore(user_id=user_id)
    digest = store.load_latest_digest()
    portfolio = None
    advisor_flags: list[dict] = []
    held: list[str] = []
    if digest:
        portfolio = {k: digest.get(k) for k in
                     ("date", "portfolio_value", "total_pnl_pct", "basis", "escalations")}
        portfolio["portfolio_value"] = digest.get("portfolio_value", 0.0)
        portfolio.update(_portfolio_extras(digest))
        held = [r["symbol"] for r in digest.get("holdings", [])]
        advisor_flags = [
            {"symbol": r["symbol"], "verdict": r["verdict"],
             # PR-007: the row's plain words, which say why no shares were
             # bought or why there was no review; else the audit reason with
             # FIX-025's and FIX-028's own sentences.
             "reason": _plain_why(r) or " ".join(p for p in (
                 r.get("reason", ""),
                 *(f"({r[k]})" for k in ("top_up_skipped", "not_reviewed") if r.get(k)))
                 if p).strip(),
             "notes": r.get("notes", []),
             "switch_candidate": r.get("switch_candidate", "")}
            for r in digest.get("holdings", [])
            if r.get("verdict") not in ("HOLD", "NO_DATA") or r.get("not_reviewed")
        ]

    prev = store.load_latest_brief()
    since = prev.get("generated_at", "") if prev else ""

    # The user's own portfolio: "Your stocks" (PR-008) and the lock-in scan.
    try:
        own = store.load()
    except Exception as exc:
        logger.warning("[brief] portfolio unreadable (non-fatal): %s", exc)
        own = None

    # Lock-in flags cover held + watchlist + active shelf names (spec §7:
    # "lock-in expiry on shelf name").
    watched: set[str] = set(held)
    if own is not None:
        watched |= {w.symbol for w in own.watchlist}
    try:
        from core.discovery.shelf import ShelfStore
        watched |= {i.symbol for i in ShelfStore().load().ideas if i.status == "active"}
    except Exception as exc:
        logger.debug("[brief] shelf read for lock-in scan failed (non-fatal): %s", exc)

    # PR-003: what the user's last briefs showed, and so what not to repeat.
    try:
        recent = store.load_recent_briefs(
            on, settings.DELIVERY_BRIEF_OVERNIGHT_REPEAT_LOOKBACK_BRIEFS)
    except Exception as exc:
        logger.warning("[brief] recent briefs unreadable, no repeat check (non-fatal): %s", exc)
        recent = []
    overnight, overnight_filter = _overnight_items(on, recent)
    try:
        your_stocks = _your_stocks(store, on, recent, digest, own)
    except Exception as exc:                  # defence in depth: it never raises
        logger.warning("[brief] your stocks failed (non-fatal): %s", exc)
        your_stocks = {"available": False, "items": [],
                       "unavailable": "the company news could not be assembled"}

    brief = {
        "date": on.isoformat(),
        "user_id": user_id,
        "kind": "morning_brief",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "portfolio": portfolio,
        "your_stocks": your_stocks,
        "advisor_flags": advisor_flags,
        "regime": _read_regime(),
        "before_the_open": _before_the_open(on) if markets is None else markets,
        "overnight": overnight,
        "overnight_filter": overnight_filter,
        "earnings_soon": _earnings_soon(held, on),
        "discovery_adds": _enrich_discovery_adds(_shelf_events_since(since)),
        "ipo_watch": _ipo_watch(on=on),
        "lockin_flags": [
            e.model_dump() for e in upcoming_lockin_alerts(on, symbols=watched or None)
        ],
    }
    # Earnings "why": attach a best-effort dossier watch-line per held earnings.
    for e in brief["earnings_soon"]:
        e["watch"] = _earnings_watch(e.get("symbol", ""), on)

    # Headline + overnight relevance notes ride one narration call. Tolerate a
    # plain-str return (older monkeypatched callers/tests) as headline-only.
    narrated = _narrate_brief(brief)
    if isinstance(narrated, tuple):
        summary, overnight_notes = narrated
    else:
        summary, overnight_notes = narrated, []
    # PR-008: the headline names the most material company item first; code
    # writes that opening, so no model can drop it or move it.
    brief["headline"] = " ".join(p for p in (_lead_sentence(your_stocks), str(summary or "").strip())
                                 if p)
    overnight_notes = _dedupe_notes(overnight_notes)
    for idx, item in enumerate(brief["overnight"]):
        if idx < len(overnight_notes) and overnight_notes[idx]:
            item["note"] = overnight_notes[idx]
    return brief


def render_brief_text(brief: dict) -> str:
    """Sectioned, plain-English plain-text brief (redesign 2026-07-27).

    Renders identically in email, web-push, and the in-app Inbox. Each section
    auto-hides when empty. Never raises.
    """
    # The IPO section renders window state ("closes tomorrow"), which is
    # relative to the day the brief is FOR, not the day it is rendered.
    # Guarded like the `hdr` parse below it: this function documents "never
    # raises", and render_brief_html's except-fallback calls it — an
    # unguarded parse here would make the fallback itself raise.
    try:
        on = date.fromisoformat(brief["date"]) if brief.get("date") else date.today()
    except (TypeError, ValueError):
        on = date.today()
    bar = "═" * 42
    L: list[str] = []
    try:
        hdr = date.fromisoformat(brief.get("date", "")).strftime("%d %b %Y")
    except Exception:
        hdr = brief.get("date", "")
    L += [bar, f"  MORNING BRIEF · {hdr}", bar, ""]

    headline = (brief.get("headline") or "").strip()
    if headline:
        L += ["SUMMARY", _indent(headline), ""]

    p = brief.get("portfolio")
    if p:
        pnl = p.get("total_pnl_pct", 0.0) or 0.0
        direction = "up" if pnl >= 0 else "down"
        flags = brief.get("advisor_flags", []) or []
        note = ("Nothing needs your attention today." if not flags
                else f"{len(flags)} holding(s) flagged — see below.")
        held, since = (("", "since inception") if _whole_book(p)
                       else (" in open holdings", "on their cost"))
        L += ["YOUR PORTFOLIO",
              f"  ₹{p.get('portfolio_value', 0):,.0f}{held} — {direction} {abs(pnl):.1f}% {since}.",
              f"  {note}", ""]

    # PR-008: the user's companies first, then the market (SECTION_ORDER).
    ys = brief.get("your_stocks") if isinstance(brief.get("your_stocks"), dict) else {}
    ys_items = ys.get("items") or []
    ys_notes = _your_stocks_notes(ys)
    earnings = brief.get("earnings_soon", []) or []
    if ys_items or ys_notes or earnings:
        since = (f"   (company news since {_fmt_date(ys['since'])})"
                 if ys.get("available") and ys.get("since") else "")
        L.append("YOUR STOCKS" + since)
        for it in ys_items:
            L.append(f"  • {_your_stocks_head(it)}")
            if it.get("what"):
                L.append(f"      {it['what']}")
            if it.get("case"):
                L.append(f"      {it['case']}")
        L += [f"  {n}" for n in ys_notes]
        if earnings:
            L.append("  Results due:")
            for e in earnings:
                L.append(f"  • {e['symbol']}  — {_fmt_date(e['date'])}")
                watch = (e.get("watch") or "").strip()
                tail = f"watch: {watch}" if watch else "results & guidance are the next catalyst."
                L.append(f"      You hold this — {tail}")
        L.append("")

    flags = brief.get("advisor_flags", []) or []
    if flags:
        L.append("NEEDS ATTENTION")
        for f in flags:
            verb = _VERDICT_PLAIN.get(f.get("verdict", ""), f.get("verdict", ""))
            reason = f.get("reason", "")
            # A SWITCH with no destination is a verdict with no object.
            into = f.get("switch_candidate", "")
            head = f"  • {f['symbol']}  {verb}" + (f" → {into}" if into else "")
            L.append(head + (f" — {reason}" if reason else ""))
        L.append("")

    lines, missing = _market_lines(brief.get("before_the_open"))
    if lines or missing:
        L.append("BEFORE THE OPEN   (latest level; change on the previous session)")
        L += [f"  • {s}" for s in lines]
        if missing:
            L.append(f"  Unavailable: {', '.join(missing)}.")
        L.append("")

    overnight = brief.get("overnight", []) or []
    if overnight:
        L.append("MARKET NEWS — HIGH-IMPACT")
        for i in overnight:
            L.append(f"  • {i['headline']}")
            note = (i.get("note") or "").strip()
            if note:
                L.append(f"      Why it matters: {note}")
        L.append("")

    regime = (brief.get("regime") or {}).get("label")
    if regime:
        word, gloss = _REGIME_PLAIN.get(regime, (regime.title(), ""))
        L += ["MARKET CONDITIONS",
              f"  {word}" + (f" — {gloss}" if gloss else ""), ""]

    adds = (brief.get("discovery_adds", []) or [])[: settings.DELIVERY_BRIEF_MAX_IDEAS]
    if adds:
        L += ["IDEAS THE TOOL IS RESEARCHING   (its own view — not personal advice)",
              "  The scanner flagged these; the tool rated each and is paper-testing the",
              "  thesis. Confidence = how strongly it backs its own call."]
        for a in adds:
            verdict, pct = a.get("verdict"), _pct(a.get("conviction"))
            head = f"  • {a['symbol']}"
            if verdict and pct:
                head += f"   {verdict} · {pct}"
            elif verdict:
                head += f"   {verdict}"
            L.append(head)
            if a.get("reason"):
                L.append(f"      {a['reason']}")
        L.append("")

    ipos = brief.get("ipo_watch", []) or []
    if ipos:
        L += ["IPO WATCH   (the tool's research view — not advice)",
              "  × = times the issue was subscribed; high QIB/overall = institutional interest."]
        for w in ipos:
            lean, reason = _ipo_lean(w)
            window = _ipo_window(w, on)
            head = f"  • {w['symbol']}  {w.get('company', '')}"
            if window:
                head += f"  ·  {window}"
            L.append(head)
            if lean in ("data pending", "not open yet"):
                L.append(f"      {reason}")
            else:
                L.append(f"      Lean: {lean} · {_ipo_demand(w)}")
                L.append(f"      {reason}")
        L.append("")

    lockin = brief.get("lockin_flags", []) or []
    if lockin:
        L.append("LOCK-IN EXPIRIES")
        L += [f"  • {lf['symbol']} {lf['kind']} on {lf['expiry']} — supply risk, not a signal"
              for lf in lockin]
        L.append("")

    L += ["─" * 42, "Research tool — information only, never personal advice."]
    return "\n".join(L).strip()


def enrich_brief_for_api(brief: dict) -> dict:
    """Add plain-English strings for JSON clients (the in-app Inbox).

    The stored brief is the source of truth for RL grading and replay, so this
    returns a shallow copy with only the derived keys added — the argument is
    never mutated. Unknown enum values fall through to the raw string, matching
    render_brief_text(). A malformed brief whose advisor_flags is a list of
    non-dicts raises TypeError, the same way render_brief_text() does — the
    stored brief is written by us, so a shape that wrong is a bug worth
    surfacing rather than papering over.
    """
    out = dict(brief)
    flags = brief.get("advisor_flags") or []
    if flags:
        out["advisor_flags"] = [
            {**f, "verdict_plain": _VERDICT_PLAIN.get(f.get("verdict", ""),
                                                      f.get("verdict", ""))}
            for f in flags
        ]
    regime = brief.get("regime")
    if isinstance(regime, dict) and regime.get("label"):
        word, gloss = _REGIME_PLAIN.get(regime["label"],
                                        (str(regime["label"]).title(), ""))
        out["regime"] = {**regime, "label_plain": word, "gloss": gloss}
    if brief.get("before_the_open"):
        out["before_the_open_lines"], out["before_the_open_unavailable"] = \
            _market_lines(brief["before_the_open"])
    ys = brief.get("your_stocks")
    if isinstance(ys, dict):
        # PR-008: the same head line and notes as the text and HTML renderers.
        out["your_stocks"] = {
            **ys,
            "items": [{**it, "head": _your_stocks_head(it)}
                      for it in ys.get("items") or [] if isinstance(it, dict)],
            "notes": _your_stocks_notes(ys),
            "since_plain": _fmt_date(ys["since"]) if ys.get("available") and ys.get("since") else "",
        }
    return out


def render_brief_html(brief: dict) -> str:
    """Styled, email-safe HTML brief (redesign 2026-07-30). Full standalone
    document; tables + inline styles + system fonts, dark via <style> media.
    Mirrors render_brief_text section-for-section; never raises."""
    try:
        return _render_brief_html_inner(brief, _HTML)
    except Exception as exc:
        logger.warning("[brief] html render failed (non-fatal): %s", exc)
        safe = _esc(render_brief_text(brief)).replace("\n", "<br>")
        return ("<!doctype html><html><body style=\"font-family:%s\">"
                "<pre style=\"font-family:%s\">%s</pre></body></html>" % (_FONT, _FONT, safe))


def _section(title: str, inner_html: str, H: dict) -> str:
    return (
        '<tr><td style="padding:20px 26px">'
        f'<div class="sa-ink" style="font:700 11.5px {_FONT};letter-spacing:.13em;'
        f'text-transform:uppercase;color:{H["accent"]};margin:0 0 12px">{_esc(title)}'
        f'<div style="height:2px;width:26px;background:{H["accent"]};border-radius:2px;'
        'margin:7px 0 0;opacity:.55"></div></div>'
        f'{inner_html}</td></tr>'
        f'<tr><td style="padding:0 26px"><div class="sa-div" '
        f'style="height:1px;background:{H["hair"]}"></div></td></tr>'
    )


def _html_rows(trs: str) -> str:
    return f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{trs}</table>'


def _render_brief_html_inner(brief: dict, H: dict) -> str:
    try:
        on = date.fromisoformat(brief["date"]) if brief.get("date") else date.today()
    except (TypeError, ValueError):
        on = date.today()
    try:
        hdr = date.fromisoformat(brief.get("date", "")).strftime("%A, %d %B %Y")
    except Exception:
        hdr = brief.get("date", "")

    rows: list[str] = []

    # SUMMARY
    headline = (brief.get("headline") or "").strip()
    if headline:
        rows.append(
            '<tr><td style="padding:22px 26px">'
            f'<p class="sa-body" style="margin:0;font:400 15px/1.6 {_FONT};color:{H["body"]}">'
            f'{_esc(headline)}</p></td></tr>'
            f'<tr><td style="padding:0 26px"><div class="sa-div" style="height:1px;background:{H["hair"]}"></div></td></tr>')

    # YOUR PORTFOLIO (KPI card)
    p = brief.get("portfolio")
    if p:
        pnl = p.get("total_pnl_pct", 0.0) or 0.0
        arrow = "▲" if pnl >= 0 else "▼"
        chip_cls, chip_ink = ("sa-pos", H["pos"]) if pnl >= 0 else ("sa-neg", H["neg"])
        chip_bg = H["pill_bg"] if pnl >= 0 else H["hi_bg"]
        meta_bits = []
        if p.get("holdings_count"):
            cost = "all currently below cost" if p.get("all_below_cost") else "mixed vs cost"
            meta_bits.append(f'<b style="color:{H["body"]}">{p["holdings_count"]} holdings</b>, {cost}.')
        if p.get("best"):
            meta_bits.append(f'Best <b style="color:{H["body"]}">{_esc(p["best"]["symbol"])} {p["best"]["pnl_pct"]:+.1f}%</b>')
        if p.get("worst"):
            meta_bits.append(f'Worst <b style="color:{H["body"]}">{_esc(p["worst"]["symbol"])} {p["worst"]["pnl_pct"]:+.1f}%</b>')
        meta = (' <span style="color:%s">·</span> ' % H["hair"]).join(meta_bits)
        exit_line = ""
        if p.get("last_exit"):
            le = p["last_exit"]
            exit_line = (f'<p class="sa-muted" style="margin:12px 0 0;font:400 13px/1.5 {_FONT};color:{H["muted"]}">'
                         f'Yesterday: autopilot exited <b style="color:{H["body"]}">{_esc(le["symbol"])} {le["pnl_pct"]:+.1f}%</b> on a thesis break.</p>')
        inner = (
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="sa-kpi" '
            f'style="background:{H["kpi"]};border:1px solid {H["hair"]};border-radius:12px"><tr><td style="padding:18px 20px">'
            f'<div class="sa-ink" style="font:700 34px {_FONT};color:{H["ink"]};letter-spacing:-.02em">₹{_inr(p.get("portfolio_value", 0))}</div>'
            f'<div style="margin:12px 0 0"><span class="{chip_cls}" style="display:inline-block;font:600 12.5px {_FONT};'
            f'color:{chip_ink};background:{chip_bg};padding:4px 10px;border-radius:999px">'
            f'{arrow} {abs(pnl):.1f}% {"since inception" if _whole_book(p) else "on open holdings"}</span></div>'
            + (f'<p class="sa-muted" style="margin:14px 0 0;font:400 13.5px/1.55 {_FONT};color:{H["muted"]}">{meta}</p>' if meta else "")
            + exit_line
            + '</td></tr></table>')
        rows.append(_section("Your portfolio", inner, H))

    # YOUR STOCKS (PR-008): company news since the last brief, then results due
    ys = brief.get("your_stocks") if isinstance(brief.get("your_stocks"), dict) else {}
    ys_items = ys.get("items") or []
    ys_notes = _your_stocks_notes(ys)
    earnings = brief.get("earnings_soon", []) or []
    if ys_items or ys_notes or earnings:
        trs = []
        for it in ys_items:
            chip = str(it.get("materiality", "")).upper()
            case = (f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:4px 0 0">'
                    f'{_esc(it["case"])}</div>' if it.get("case") else "")
            trs.append(
                f'<tr><td style="padding:12px 0;border-top:1px solid {H["hair_soft"]};vertical-align:top">'
                f'<div class="sa-ink" style="font:600 14.5px/1.45 {_FONT};color:{H["ink"]}">{_esc(_your_stocks_head(it))}</div>'
                + (f'<div class="sa-body" style="font:400 13.5px/1.5 {_FONT};color:{H["body"]};margin:4px 0 0">{_esc(it["what"])}</div>'
                   if it.get("what") else "")
                + f'{case}</td>'
                f'<td style="padding:12px 0 12px 12px;text-align:right;width:64px;vertical-align:top">'
                f'<span style="display:inline-block;font:700 10.5px {_FONT};letter-spacing:.06em;padding:3px 8px;'
                f'border-radius:6px;background:{H["hi_bg"]};color:{H["hi_ink"]}">{_esc(chip)}</span></td></tr>')
        for n in ys_notes:
            trs.append(f'<tr><td colspan="2" class="sa-muted" style="padding:8px 0;border-top:1px solid {H["hair_soft"]};'
                       f'font:400 13px/1.5 {_FONT};color:{H["muted"]}">{_esc(n)}</td></tr>')
        for e in earnings:
            watch = (e.get("watch") or "").strip()
            tail = f"watch: {watch}" if watch else "results & guidance are the next catalyst."
            trs.append(
                f'<tr><td style="padding:12px 0;border-top:1px solid {H["hair_soft"]};vertical-align:top">'
                f'<div class="sa-ink" style="font:600 14.5px {_FONT};color:{H["ink"]}">Results due · {_esc(e["symbol"])}</div>'
                f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:4px 0 0">You hold this — {_esc(tail)}</div></td>'
                f'<td class="sa-ink" style="padding:12px 0;text-align:right;white-space:nowrap;width:96px;color:{H["ink"]};font:600 14px {_FONT}">{_esc(_fmt_date(e["date"]))}</td></tr>')
        title = ("Your stocks · company news since " + _fmt_date(ys["since"])
                 if ys.get("available") and ys.get("since") else "Your stocks")
        rows.append(_section(title, _html_rows("".join(trs)), H))

    # NEEDS ATTENTION
    flags = brief.get("advisor_flags", []) or []
    if flags:
        items = []
        for f in flags:
            verb = _VERDICT_PLAIN.get(f.get("verdict", ""), f.get("verdict", ""))
            reason = f.get("reason", "")
            into = f.get("switch_candidate", "")
            items.append(
                f'<div style="padding:8px 0"><span class="sa-ink" style="font:600 14.5px {_FONT};color:{H["ink"]}">'
                f'{_esc(f["symbol"])}</span> <span style="color:{H["warn"]};font:600 13px {_FONT}">{_esc(verb)}</span>'
                + (f' <span class="sa-ink" style="font:600 14.5px {_FONT};color:{H["ink"]}">&rarr; {_esc(into)}</span>' if into else "")
                + (f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:3px 0 0">{_esc(reason)}</div>' if reason else "")
                + '</div>')
        rows.append(_section("Needs attention", "".join(items), H))

    # BEFORE THE OPEN (overnight market figures, PR-003)
    lines, missing = _market_lines(brief.get("before_the_open"))
    if lines or missing:
        trs = [f'<tr><td class="sa-ink" style="padding:8px 0;border-top:1px solid {H["hair_soft"]};'
               f'font:500 14px/1.45 {_FONT};color:{H["ink"]}">{_esc(s)}</td></tr>' for s in lines]
        if missing:
            trs.append(f'<tr><td class="sa-muted" style="padding:8px 0;border-top:1px solid {H["hair_soft"]};'
                       f'font:400 13px/1.5 {_FONT};color:{H["muted"]}">'
                       f'Unavailable: {_esc(", ".join(missing))}.</td></tr>')
        rows.append(_section("Before the open · change on the previous session",
                             _html_rows("".join(trs)), H))

    # MARKET NEWS (PR-003's overnight items; table with severity chip)
    overnight = brief.get("overnight", []) or []
    if overnight:
        trs = []
        for i in overnight:
            note = (i.get("note") or "").strip()
            why = (f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:4px 0 0">'
                   f'<span style="color:{H["accent"]};font-weight:600">Why it matters:</span> {_esc(note)}</div>') if note else ""
            trs.append(
                f'<tr><td style="padding:12px 0;border-top:1px solid {H["hair_soft"]};vertical-align:top">'
                f'<div class="sa-ink" style="font:600 14.5px/1.45 {_FONT};color:{H["ink"]}">{_esc(i["headline"])}</div>{why}</td>'
                f'<td style="padding:12px 0 12px 12px;text-align:right;width:54px;vertical-align:top">'
                f'<span style="display:inline-block;font:700 10.5px {_FONT};letter-spacing:.06em;padding:3px 8px;'
                f'border-radius:6px;background:{H["hi_bg"]};color:{H["hi_ink"]}">{_esc(i.get("severity", "HIGH"))}</span></td></tr>')
        rows.append(_section("Market news · high-impact", _html_rows("".join(trs)), H))

    # MARKET CONDITIONS
    regime = (brief.get("regime") or {}).get("label")
    if regime:
        word, gloss = _REGIME_PLAIN.get(regime, (regime.title(), ""))
        inner = (
            f'<span style="display:inline-block;background:{H["pill_bg"]};border:1px solid {H["pill_bd"]};'
            f'color:{H["pill_ink"]};font:700 13px {_FONT};padding:6px 12px;border-radius:999px">{_esc(word)}</span>'
            + (f'<p class="sa-muted" style="margin:10px 0 0;font:400 13.5px/1.5 {_FONT};color:{H["muted"]}">{_esc(gloss)}</p>' if gloss else ""))
        rows.append(_section("Market conditions", inner, H))

    # IDEAS
    adds = (brief.get("discovery_adds", []) or [])[: settings.DELIVERY_BRIEF_MAX_IDEAS]
    if adds:
        trs = []
        for a in adds:
            verdict, pct = a.get("verdict"), _pct(a.get("conviction"))
            tag = (f'<span style="color:{H["accent"]};font:600 12.5px {_FONT}">{_esc(verdict)}'
                   + (f' · {pct}' if pct else "") + '</span>') if verdict else ""
            reason = a.get("reason", "")
            trs.append(
                f'<tr><td style="padding:12px 0;border-top:1px solid {H["hair_soft"]};vertical-align:top">'
                f'<div class="sa-ink" style="font:600 14.5px {_FONT};color:{H["ink"]}">{_esc(a["symbol"])} &nbsp;{tag}</div>'
                + (f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:4px 0 0">{_esc(reason)}</div>' if reason else "")
                + '</td></tr>')
        rows.append(_section("Ideas the tool is researching · its own view, not advice", _html_rows("".join(trs)), H))

    # IPOs
    ipos = brief.get("ipo_watch", []) or []
    if ipos:
        trs = []
        for w in ipos:
            lean, reason = _ipo_lean(w)
            window = _ipo_window(w, on)
            demand = _ipo_demand(w) if lean not in ("data pending", "not open yet") else reason
            price = f'₹{_inr(w.get("issue_price"))}' if w.get("issue_price") else ""
            lean_color = H["warn"] if lean in ("data pending", "not open yet", "SOFT DEMAND") else H["accent"]
            leancol = f'<span style="color:{lean_color};font-weight:600">{_esc(lean)}</span>'
            # Keep border-top + vertical-align:top — every sibling section
            # in this email has them, and dropping them here would make the
            # IPO block the only one with no divider hairline.
            trs.append(
                f'<tr><td style="padding:12px 0;border-top:1px solid {H["hair_soft"]};vertical-align:top">'
                f'<div class="sa-ink" style="font:600 14.5px {_FONT};color:{H["ink"]}">{_esc(w["symbol"])} '
                f'<span class="sa-muted" style="color:{H["muted"]};font-weight:600;font-size:12.5px">{_esc(w.get("company", ""))}</span></div>'
                f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:4px 0 0">{_esc(window)}</div>'
                f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:2px 0 0">Lean: {leancol} — {_esc(demand)}</div></td>'
                f'<td class="sa-ink" style="padding:12px 0;text-align:right;white-space:nowrap;width:96px;color:{H["ink"]};font:600 14px {_FONT}">{price}</td></tr>')
        rows.append(_section("IPO watch · research view, not advice", _html_rows("".join(trs)), H))

    # LOCK-IN
    lockin = brief.get("lockin_flags", []) or []
    if lockin:
        trs = []
        for lf in lockin:
            trs.append(
                f'<tr><td style="padding:12px 0;border-top:1px solid {H["hair_soft"]};vertical-align:top">'
                f'<div class="sa-ink" style="font:600 14.5px {_FONT};color:{H["ink"]}">{_esc(lf["symbol"])} '
                f'<span class="sa-muted" style="color:{H["muted"]};font-weight:600;font-size:12.5px">{_esc(lf.get("kind", ""))}</span></div>'
                f'<div class="sa-muted" style="font:400 13px/1.5 {_FONT};color:{H["muted"]};margin:4px 0 0">Supply risk as shares free up — context, not a signal.</div></td>'
                f'<td class="sa-ink" style="padding:12px 0;text-align:right;white-space:nowrap;width:96px;color:{H["ink"]};font:600 14px {_FONT}">{_esc(_fmt_date(lf.get("expiry", "")))}</td></tr>')
        rows.append(_section("Lock-in expiries", _html_rows("".join(trs)), H))

    body_rows = "".join(rows)

    button = ""
    url = (getattr(settings, "APP_PUBLIC_URL", "") or "").rstrip("/")
    if url:
        button = (f'<a href="{_esc(url)}/" style="display:inline-block;background:{H["accent_deep"]};'
                  f'color:#ffffff;text-decoration:none;font:600 14px {_FONT};padding:11px 20px;border-radius:9px">Open StockAgent →</a>')

    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        f'<style>{_dark_css()}</style></head>'
        f'<body class="sa-page" style="margin:0;background:{H["page"]};-webkit-text-size-adjust:100%">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" class="sa-page" '
        f'style="background:{H["page"]}"><tr><td align="center" style="padding:22px 12px 40px">'
        '<table role="presentation" width="600" cellpadding="0" cellspacing="0" class="sa-card" '
        f'style="max-width:600px;width:100%;background:{H["card"]};border:1px solid {H["hair"]};'
        'border-radius:14px;overflow:hidden">'
        f'<tr><td style="background:{H["accent_deep"]};padding:20px 26px">'
        f'<div style="font:600 11px {_FONT};letter-spacing:.16em;text-transform:uppercase;color:#c7f2ea">StockAgent · Personal research</div>'
        f'<div style="font:700 22px {_FONT};color:#ffffff;margin:4px 0 0;letter-spacing:-.01em">Morning Brief</div>'
        f'<div style="font:500 13px {_FONT};color:#a9e5db;margin:6px 0 0">{_esc(hdr)}</div></td></tr>'
        f'{body_rows}'
        f'<tr><td class="sa-foot" style="background:{H["hair_soft"]};padding:20px 26px 24px">'
        f'<p class="sa-muted" style="margin:0 0 14px;font:400 12px/1.5 {_FONT};color:{H["muted"]}">'
        'Research tool — information only, <b>never personal advice</b>. '
        'Figures are model estimates from your paper portfolio and public sources.</p>'
        f'{button}'
        f'<p class="sa-muted" style="margin:16px 0 0;font:400 11px {_FONT};color:{H["muted"]};letter-spacing:.04em">StockAgent · morning brief</p>'
        '</td></tr>'
        '</table></td></tr></table></body></html>')


def run_morning_brief(on: date | None = None) -> dict:
    """Scheduler Job 13 / POST /delivery/run-brief entry point. Never raises."""
    on = on or date.today()
    if not is_trading_day(on):
        return {"status": "not_trading_day"}
    users = active_user_ids() or [settings.PORTFOLIO_DEFAULT_USER_ID]
    markets = _before_the_open(on)          # market-wide: fetched once per run
    built = queued = 0
    for user_id in users:
        try:
            store = PortfolioStore(user_id=user_id)
            brief = build_morning_brief(user_id, on, store=store, markets=markets)
            store.save_brief(brief)
            text = render_brief_text(brief)
            html_body = None
            if settings.DELIVERY_BRIEF_HTML_ENABLED:
                try:
                    html_body = render_brief_html(brief)
                except Exception as exc:      # defence in depth (renderer already guards)
                    logger.warning("[brief] html render failed, sending text-only (non-fatal): %s", exc)
            sent = deliver(f"Morning brief — {on}", text, url="/#/inbox/brief",
                           user_id=user_id, kind="brief", html_body=html_body)
            queued += bool(sent and sent.get("queued"))
            if brief["lockin_flags"]:
                emit_alerts(
                    [AlertEvent(date=on.isoformat(), kind="lockin_expiry",
                                symbol=lf["symbol"],
                                message=f"{lf['kind']} lock-in expires {lf['expiry']} "
                                        "— supply risk, not a signal",
                                severity="warning")
                     for lf in brief["lockin_flags"]],
                    user_id=user_id, title=f"Lock-in expiries — {on}",
                )
            built += 1
        except Exception as exc:
            logger.warning("[brief] build failed for %s (non-fatal): %s", user_id, exc)
    # FIX-058: "users" counts briefs built; "queued", present when the outbox
    # only queued some, how many of them wait there.
    return {"status": "completed", "users": built, "users_due": len(users),
            "date": on.isoformat(), **({"queued": queued} if queued else {})}
