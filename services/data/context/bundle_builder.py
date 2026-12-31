"""
services/data/context/bundle_builder.py
========================================
Unified Sector Analyst (2026-06-12 redesign) — one shared data-fetch pass
that feeds a single reasoning-model call instead of 9 parallel per-agent
LLM calls, each with its own data fetch.

Public API
----------
SectorDataBundle           — dataclass: sections, has_real_data, api_calls_made,
                             section_status, section_provenance
build_sector_bundle(query, sector) -> SectorDataBundle

Design notes
------------
- Every `_fetch_<section>` is a module-level function so tests (and future
  callers) can patch them individually.
- SA-002: every `_fetch_<section>` returns a `FetchResult` (fetch_result.py):
  the prompt text plus a status, source, as-of date and reason decided by the
  producer from its structured data. `section_status` takes the status and
  `section_provenance` the rest. A producer that returns plain text is
  recorded `unverified` — a returned string is not proof of usable data.
- `build_sector_bundle` NEVER raises. Each fetcher is wrapped by `_safe`;
  on failure the section becomes the literal string "unavailable", a warning
  is logged, and `section_status[name]` records `failed:<ExceptionType>`.
- Each section is capped at `settings.UNIFIED_SECTION_MAX_CHARS`.
- `SectorDataBundle.to_prompt_text()` renders labelled `## SECTION_NAME`
  blocks in a fixed order. The nine before the dossier are capped together at
  `settings.UNIFIED_BUNDLE_MAX_CHARS`; the dossier's digest follows them,
  outside the cap (FIX-045).
- NSE data is NEVER refetched here — it comes from `query.nse_data`,
  populated once by the orchestrator's existing prefetch step.
- PR-032: on the general path ("generic") with `lenses.enabled` on, the four
  web searches are worded from the stock's industry lens
  (`services/data/context/lenses.py`), the lens is recorded in those four
  sections' provenance (`lens`), and `industry_block` tells the analyst the
  industry above the sections. The lens comes from the peers step's Yahoo
  label: one peer choice per bundle, shared, so no extra lookup. Off, or on
  a sector path, every query is today's.
- PR-044: a deep dive in the `read` half also reads a second search engine's
  dated excerpts (`services/data/fetchers/second_search.py`), placed right
  after the company section's text and outside every cap, so no other
  character moves. They are not a section: the company section's status stays
  Serper's.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, replace
from datetime import date

from core.config import settings
from core.schemas.pipeline import StockQuery
from services.data.context.buyback_check import check_buybacks
from services.data.context.fetch_result import (  # noqa: F401 — re-exported
    LIVE_STATUSES,
    STATUS_CACHE_HIT,
    STATUS_EMPTY,
    STATUS_FAILED_PREFIX,
    STATUS_FALLBACK,
    STATUS_NOT_APPLICABLE,
    STATUS_OK,
    STATUS_STALE,
    STATUS_UNVERIFIED,
    FetchResult,
    failed_status,
    join_reasons,
)

logger = logging.getLogger(__name__)

# Fixed section order — also the order rendered by to_prompt_text().
SECTION_ORDER: list[str] = [
    "company_news",
    "sector_policy_news",
    "macro_context",
    "policy_deep_dive",
    "fundamentals",
    "technicals",
    "commodities",
    "flows_sentiment",
    "peers_valuation",
    "dossier",
]
# FIX-045: the last section, rendered after the cap on the others.
DOSSIER_SECTION = "dossier"
# PR-044: the first section; the second search's excerpts follow its text.
COMPANY_SECTION = SECTION_ORDER[0]

UNAVAILABLE = "unavailable"
NOT_APPLICABLE = "not_applicable"

# ---------------------------------------------------------------------------
# Per-section fetch outcomes (B2, spec 2026-08-24 §6.2; SA-002)
# ---------------------------------------------------------------------------
# `sections` records WHAT a fetcher returned; `section_status` records HOW it
# went. B2 derived the status from the text, so a producer that wrapped its
# failure in a sentence ("Technical data unavailable for ...", "[No results
# for: ...]") read `ok`. Since SA-002 the producer states the status in its
# FetchResult. The STATUS_* names are defined in fetch_result.py and
# re-exported here, where B2's readers import them.


# ---------------------------------------------------------------------------
# Per-sector bundle configuration
# ---------------------------------------------------------------------------
#
# Drives sector-aware query wording (company_news, sector_policy_news,
# policy_deep_dive), whether the commodities section is fetched at all, and
# the macro_context cache-key alias. Peers are not per sector: one rule
# chooses them for every graph (SA-044, services/data/context/peers.py).
#
# - company_news_terms: appended to the company-name/ticker query.
# - sector_policy_news_query: full Serper query template
#   (`.format(today=..., year=...)`).
# - policy_deep_dive_query: Tavily query template
#   (`.format(company_name=..., ticker=..., year=...)`).
# - has_commodities: automobile only — other sectors' commodity/module-price
#   signals are covered by the news queries instead.
# ---------------------------------------------------------------------------

_SECTOR_BUNDLE_CFG: dict[str, dict] = {
    "automobile": {
        "company_news_terms": "results guidance",
        "sector_policy_news_query": (
            "India automobile sector demand policy regulation competitors news "
            "{month} {year}"
        ),
        "policy_deep_dive_query": (
            "India {company_name} sector policy regulation circular FAME PLI {year}"
        ),
        "has_commodities": True,
    },
    "banking_bfsi": {
        "company_news_terms": "quarterly results NPA NIM deposits",
        "sector_policy_news_query": (
            "India banking sector RBI policy credit growth banking regulation news "
            "{month} {year}"
        ),
        "policy_deep_dive_query": (
            "{company_name} RBI policy regulation impact banking {year}"
        ),
        "has_commodities": False,
    },
    "it_sector": {
        "company_news_terms": "results deal wins attrition guidance",
        "sector_policy_news_query": (
            "US tech spending H1B visa AI services disruption India IT sector news "
            "{month} {year}"
        ),
        "policy_deep_dive_query": (
            "{company_name} earnings call transcript guidance commentary {year}"
        ),
        "has_commodities": False,
    },
    "renewable_energy": {
        "company_news_terms": "results PPA commissioning capacity",
        "sector_policy_news_query": (
            "India MNRE solar wind auctions module prices DISCOM renewable energy news "
            "{month} {year}"
        ),
        "policy_deep_dive_query": (
            "India MNRE renewable auction policy {company_name} {year}"
        ),
        "has_commodities": False,
    },
    "generic": {
        # Compass Phase B: sector-agnostic wording — the ticker's industry is
        # inferred by the analyst from the bundle itself.
        "company_news_terms": "results guidance outlook",
        "sector_policy_news_query": (
            "India stock market {month} {year} sector news policy demand"
        ),
        "policy_deep_dive_query": (
            "{company_name} NSE {ticker} results outlook policy regulation {year}"
        ),
        "has_commodities": False,
    },
}

# Fallback config for an unregistered sector — mirrors automobile's shape so
# build_sector_bundle never raises on an unknown sector string.
_DEFAULT_BUNDLE_CFG = _SECTOR_BUNDLE_CFG["automobile"]


def _bundle_cfg(sector: str) -> dict:
    return _SECTOR_BUNDLE_CFG.get(sector, _DEFAULT_BUNDLE_CFG)


# ---------------------------------------------------------------------------
# SectorDataBundle
# ---------------------------------------------------------------------------

@dataclass
class SectorDataBundle:
    """One shared data bundle for the Unified Sector Analyst."""

    sections: dict[str, str] = field(default_factory=dict)
    has_real_data: bool = False
    api_calls_made: dict[str, int] = field(default_factory=dict)
    # B2: one outcome per section name — STATUS_* above, or failed:<Type>.
    section_status: dict[str, str] = field(default_factory=dict)
    # SA-002: per section {source, as_of, reason}, from the producer's FetchResult.
    section_provenance: dict[str, dict] = field(default_factory=dict)
    # PR-043: the company search as sent and Serper's raw results
    # ({query, source, results}), for the search shadow. Never in the prompt.
    company_search: dict = field(default_factory=dict)
    # PR-032: what the analyst is told about the stock's industry, above the
    # sections; "" off the lens path. Not a section: no status, no health
    # count, never essential. `lens` is the lens recorded ("" = not used).
    industry_block: str = ""
    lens: str = ""
    # PR-044: the second search's excerpts, "" when none was read, and what
    # was read and left out ({} when the run is not a `read` dive).
    company_excerpts: str = ""
    second_search: dict = field(default_factory=dict)

    def company_text(self) -> str:
        """The company section as the prompt holds it, excerpts included."""
        text = self.sections.get(COMPANY_SECTION, UNAVAILABLE)
        return f"{text}\n{self.company_excerpts}" if self.company_excerpts else text

    def to_prompt_text(self) -> str:
        """
        Render all sections as labelled `## SECTION_NAME` blocks in
        SECTION_ORDER. The sections before the dossier are capped together at
        settings.UNIFIED_BUNDLE_MAX_CHARS.

        FIX-045: the dossier's block follows them outside that cap (its text
        is its digest, at most `rl.dossier_agent_digest_chars`, and like every
        section at most `UNIFIED_SECTION_MAX_CHARS`), so full earlier sections
        cannot cut it. When they are under the cap the text is as before; when
        they fill it they are cut as before, and the dossier still follows.

        PR-032: an industry block goes above them as `## INDUSTRY`, outside
        the cap (it is at most `lenses.BLOCK_MAX_CHARS`), so the sections
        keep every character they had.

        PR-044: the second search's excerpts go in after the cut, right after
        the company section's text (`with_excerpts`), so they too push
        nothing out.
        """
        parts: list[str] = []
        for name in SECTION_ORDER:
            if name != DOSSIER_SECTION:
                parts.append(f"## {name.upper()}\n{self.sections.get(name, UNAVAILABLE)}")
        full_text = "\n\n".join(parts)

        max_chars = settings.UNIFIED_BUNDLE_MAX_CHARS
        if len(full_text) > max_chars:
            full_text = full_text[:max_chars]
        full_text = with_excerpts(full_text, self)
        dossier = self.sections.get(DOSSIER_SECTION, UNAVAILABLE)
        full_text += f"\n\n## {DOSSIER_SECTION.upper()}\n{dossier}"
        if self.industry_block:
            full_text = f"## INDUSTRY\n{self.industry_block}\n\n{full_text}"
        return full_text


def with_excerpts(text: str, bundle) -> str:
    """`text`, a rendering of the bundle that opens with the company section,
    with the second search's excerpts right after that section's text (PR-044).
    The prompt and the bare judge's evidence both go through here, so the two
    read the same. Unchanged when the bundle has none."""
    excerpts = getattr(bundle, "company_excerpts", "")
    if not excerpts:
        return text
    company = f"## {COMPANY_SECTION.upper()}\n{bundle.sections.get(COMPANY_SECTION, UNAVAILABLE)}"
    at = min(len(company), len(text))
    return f"{text[:at]}\n{excerpts}{text[at:]}"


# ---------------------------------------------------------------------------
# Per-section fetchers — each is module-level so tests can patch it directly.
# Each function returns a plain str and may raise; build_sector_bundle()
# wraps every call in try/except.
# ---------------------------------------------------------------------------

def _cap(text: str) -> str:
    """Cap a section's text at settings.UNIFIED_SECTION_MAX_CHARS."""
    max_chars = settings.UNIFIED_SECTION_MAX_CHARS
    if text is None:
        return ""
    if len(text) > max_chars:
        return text[:max_chars]
    return text


def _classify_section(text: str) -> str:
    """Map UNTYPED text (a producer that returned a plain str) to an outcome.

    B2's blank and exact-marker rules are kept: `n/a` is a deliberate skip,
    and "", whitespace or the literal UNAVAILABLE is `empty`. Any other text
    is `unverified`, not `ok` (SA-002): without a FetchResult nothing says
    whether it is data or a producer's apology for having none.
    """
    if text == NOT_APPLICABLE:
        return STATUS_NOT_APPLICABLE
    if text == UNAVAILABLE or not (text or "").strip():
        return STATUS_EMPTY
    return STATUS_UNVERIFIED


def _safe(
    sections: dict[str, str],
    status: dict[str, str],
    name: str,
    fetcher,
    *args,
    provenance: dict[str, dict] | None = None,
    **kwargs,
) -> None:
    """Run one section fetcher, recording its text, outcome and provenance.

    Never raises: a failing fetcher degrades that section to UNAVAILABLE and
    records `failed:<ExceptionType>`. A FetchResult's status is taken as the
    producer states it; plain text is classified by `_classify_section`.
    Keyword arguments go to the fetcher (PR-032's `lens` and `choice`).
    """
    if provenance is None:
        provenance = {}
    try:
        result = fetcher(*args, **kwargs)
    except Exception as exc:
        logger.warning("[bundle_builder] %s fetch failed: %s", name, exc,
                       exc_info=True)
        sections[name] = UNAVAILABLE
        status[name] = failed_status(exc)
        provenance[name] = {"source": None, "as_of": None,
                            "reason": f"raised {type(exc).__name__}: {exc}"[:300]}
        return
    if isinstance(result, FetchResult):
        sections[name] = _cap(result.text)
        status[name] = result.status
        provenance[name] = result.provenance()
        return
    text = _cap(result)
    sections[name] = text
    status[name] = _classify_section(text)
    provenance[name] = {"source": "untyped", "as_of": None,
                        "reason": "producer returned plain text; not verified"}


def _fetch_company_news(query: StockQuery, sector: str, serper_key: str,
                        capture: dict | None = None, lens=None) -> FetchResult:
    """Serper search #1 — company news, results, guidance, management commentary.

    PR-043: when `capture` is a dict it receives the query and Serper's raw
    results ({query, source, results}) for the search shadow; the section's
    text is the same either way.

    PR-032: a lens (`LensChoice`) with a written lens searches its
    `news_terms`; the default lens and no label keep the path's terms."""
    from services.data.fetchers.news import fetch_news_result

    today = date.today()
    terms = ((lens.company_news_terms() if lens is not None else None)
             or _bundle_cfg(sector)["company_news_terms"])
    queries = [
        f"{query.company_name} {query.ticker} latest news {terms} "
        f"{today.strftime('%B')} {today.year}"
    ]
    searches: list = []
    if capture is not None:
        capture["query"] = queries[0]
    result = fetch_news_result(queries, max_queries=1, api_key=serper_key, searches=searches)
    if capture is not None and searches:
        capture["source"] = searches[0]["source"]
        capture["results"] = searches[0]["results"]
    # FIX-098: a buyback in the news is this company's, and a possible one.
    heads = [r.get("title") or r.get("description", "") for s in searches for r in s["results"]]
    text, note = check_buybacks(result.text, query.ticker, query.nse_data, heads)
    return replace(result, text=text, reason=join_reasons([result.reason, note])) if note else result


def _fetch_sector_policy_news(query: StockQuery, sector: str, serper_key: str,
                              lens=None) -> FetchResult:
    """Serper search #2 — sector demand, policy/regulatory, and competitive moves.

    PR-032: a lens's `sector_query`, or the default lens's wording built from
    the Yahoo label; no label keeps the path's query."""
    from services.data.fetchers.news import fetch_news_result

    today = date.today()
    worded = lens.sector_query(today) if lens is not None else None
    if worded is None:
        template = _bundle_cfg(sector)["sector_policy_news_query"]
        worded = template.format(month=today.strftime("%B"), year=today.year)
    queries = [worded]
    return fetch_news_result(queries, max_queries=1, api_key=serper_key)


# FIX-040: macro statuses whose text is still usable (every core indicator
# came back; the repo rate is not told).
_MACRO_PARTIAL = frozenset({STATUS_STALE, STATUS_FALLBACK})


def _fetch_macro_context(sector: str, serper_key: str, lens=None) -> FetchResult:
    """
    yfinance INR/USD + crude + factor regime, plus Serper search #3.

    Status: the macro indicators decide it. With a core indicator missing the
    section is `unavailable` and no news is fetched, exactly as when
    `get_macro_context` raised here before SA-002. News that found nothing is
    named in `reason`. FIX-040: a repo rate that is not told keeps the text,
    and the section takes the macro result's `stale` or `fallback` status.

    PR-032: with a lens the news search names the lens's macro drivers, or
    the default lens's economy wording; it never names the graph.
    """
    from services.data.fetchers.macro import get_macro_result

    macro = get_macro_result()
    if macro.status not in LIVE_STATUSES and macro.status not in _MACRO_PARTIAL:
        return FetchResult(UNAVAILABLE, macro.status, macro.source, reason=macro.reason)

    from services.data.fetchers.news import fetch_news_result

    today = date.today()
    if lens is not None:
        queries = [lens.macro_query(today)]
    else:
        queries = [
            f"India {sector} sector macro economy INR USD crude oil RBI "
            f"{today.strftime('%B')} {today.year}"
        ]
    news = fetch_news_result(queries, max_queries=1, api_key=serper_key)
    return FetchResult(
        f"{macro.text}\n\n{news.text}",
        STATUS_OK if macro.status in LIVE_STATUSES else macro.status,
        "yfinance+serper", as_of=news.as_of,
        reason=join_reasons([
            macro.reason,
            "macro news: no results" if news.status not in LIVE_STATUSES else None,
        ]),
    )


def _fetch_policy_deep_dive(query: StockQuery, sector: str, lens=None) -> FetchResult:
    """1 Tavily page (down from 2) — existing month cache. Sector-specific query.

    PR-032: a written lens's `policy_query`; otherwise the path's query."""
    from services.clients.tavily_fetcher import fetch_tavily_result

    today = date.today()
    worded = (lens.policy_query(query.company_name, query.ticker, today)
              if lens is not None else None)
    if worded is None:
        template = _bundle_cfg(sector)["policy_deep_dive_query"]
        worded = template.format(company_name=query.company_name, ticker=query.ticker,
                                 year=today.year)
    queries = [worded]
    return fetch_tavily_result(queries, max_queries=1, max_results_per_query=1)


def _fetch_fundamentals(query: StockQuery) -> FetchResult:
    """yfinance fundamentals + NSE board/results dates (from prefetch, no refetch).

    Status is the yfinance statement's: the NSE dates are context from the
    orchestrator's prefetch, and do not make a missing statement usable.
    """
    from services.data.fetchers.fundamentals import get_fundamentals_result
    from services.data.fetchers.nse_announcements import format_nse_context

    fin = get_fundamentals_result(query.ticker)
    nse_ctx = format_nse_context(query.nse_data, agent_type="fundamentals")
    if nse_ctx:
        return FetchResult(f"{fin.text}\n\n{nse_ctx}", fin.status, fin.source,
                           as_of=fin.as_of, reason=fin.reason)
    return fin


def _fetch_technicals(query: StockQuery, sector: str) -> FetchResult:
    """Local RSI/MACD/BB + 10-yr history (yfinance, cached) — same as pattern_analysis builder.

    SA-010: correlation and beta are measured against `sector`'s benchmark
    index (`fetcher.sector_benchmark`), not the automobile index for all.
    """
    from core.intelligence.algorithms.indicators.fetcher import get_technical_result

    return get_technical_result(query.ticker, sector=sector)


def _fetch_commodities(sector: str) -> FetchResult:
    """
    yfinance 6 commodity tickers (existing daily cache) — same as raw_materials
    builder. Automobile only; other sectors' commodity/module-price signals
    are covered by the sector_policy_news query instead, so this returns
    NOT_APPLICABLE WITHOUT calling the fetcher.
    """
    if not _bundle_cfg(sector)["has_commodities"]:
        return FetchResult(NOT_APPLICABLE, STATUS_NOT_APPLICABLE, "config",
                           reason=f"no commodities section for sector {sector}")

    from services.data.fetchers.macro import get_raw_materials_result

    return get_raw_materials_result()


def _fetch_flows_sentiment(query: StockQuery, sector: str) -> FetchResult:
    """NSE bulk deals + FII/DII + MF herding — NO Serper here.

    `empty` when none of the three came back (the "" case B2 was built to
    catch); `ok` otherwise, naming any part that did not come back. The MF
    herding part reads `sector`'s own ETFs; a sector without a list (the
    generic graph) reads none, and `reason` says "MF herding: no sector ETFs
    for generic" (FIX-030), never another sector's funds.
    """
    parts: list[str] = []
    missing: list[str] = []

    try:
        from services.data.fetchers.nse_market import get_nse_market_data, format_nse_market_context
        bulk_ctx = format_nse_market_context(
            get_nse_market_data(), focus="bulk_deals", ticker=query.ticker
        )
        if bulk_ctx:
            parts.append(bulk_ctx)
        else:
            missing.append("bulk deals: no data")
    except Exception as exc:
        logger.debug("[bundle_builder] flows_sentiment: NSE bulk deals unavailable: %s", exc)
        missing.append(f"bulk deals: {type(exc).__name__}")

    try:
        from services.data.fetchers.nse_market import get_nse_market_data, format_nse_market_context
        fii_dii_ctx = format_nse_market_context(get_nse_market_data(), focus="fii_dii")
        if fii_dii_ctx:
            parts.append(fii_dii_ctx)
        else:
            missing.append("FII/DII: no data")
    except Exception as exc:
        logger.debug("[bundle_builder] flows_sentiment: NSE FII/DII unavailable: %s", exc)
        missing.append(f"FII/DII: {type(exc).__name__}")

    try:
        from services.data.fetchers.mf_herding import (
            NO_SECTOR_ETFS, format_mf_herding_context, get_sector_mf_herding)
        herding = get_sector_mf_herding(sector)
        mf_ctx = format_mf_herding_context(herding)
        if mf_ctx:
            parts.append(mf_ctx)
        elif (herding or {}).get("error") == NO_SECTOR_ETFS:
            # FIX-030: no other sector's funds stand in for this one's.
            missing.append(f"MF herding: no sector ETFs for {sector or 'this sector'}")
        else:
            missing.append("MF herding: no data")
    except Exception as exc:
        logger.debug("[bundle_builder] flows_sentiment: MF herding unavailable: %s", exc)
        missing.append(f"MF herding: {type(exc).__name__}")

    if not parts:
        return FetchResult("", STATUS_EMPTY, "nse", reason=join_reasons(missing))
    return FetchResult("\n\n".join(parts), STATUS_OK, "nse", reason=join_reasons(missing))


def _fetch_peers_valuation(query: StockQuery, sector: str, choice=None) -> FetchResult:
    """Peer P/E + NSE dividend/bonus/corporate actions (prefetch context).

    SA-044: one rule chooses the peers for every graph: the stock's Yahoo
    industry, nearest market cap first, at most five, and none when fewer
    than three qualify (services/data/context/peers.py). The section's first
    line states the choice, and so does its provenance (`peers`), which the
    data-health row records; with none, `reason` starts "peers unavailable".

    The status is the stock's own data's (`get_valuation_result`): a missing
    peer comparison does not make the section unusable. It is essential, and
    an abstaining gate drops a re-dived shelf idea and refuses a watchlist buy
    even in `record` mode, which would drop every stock whose industry has
    too few known symbols. The NSE corporate actions do not change it either.

    PR-032: `choice` is the bundle's one peer choice, made before the
    searches to find the stock's lens; None makes it here, as before.
    """
    from core.intelligence.algorithms.indicators.fetcher import get_valuation_result
    from services.data.context.peers import choose_peers
    from services.data.fetchers.nse_announcements import format_nse_context

    if choice is None:
        choice = choose_peers(query.ticker, sector=sector)
    valuation = get_valuation_result(query.ticker, peer_tickers=list(choice.symbols),
                                     peer_industry=choice.industry)
    header = choice.note()
    if not choice.available:
        header += (". No peer comparison: judge the valuation on the company's own "
                   "ratios and history only.")
    parts = [header, valuation.text]
    nse_ctx = format_nse_context(query.nse_data, agent_type="valuation_catalyst")
    if nse_ctx:
        parts.append(nse_ctx)
    reason = (valuation.reason if choice.available
              else join_reasons([choice.note(), valuation.reason]))
    return FetchResult("\n\n".join(parts), valuation.status, valuation.source,
                       as_of=valuation.as_of, reason=reason, peers=choice.note())


def _fetch_dossier(query: StockQuery, sector: str) -> FetchResult:
    """Ticker dossier digest — injected ONCE (replaces 9x repetition).

    Disabled, or no dossier stored for the ticker yet, is `n/a`: nothing was
    lost, there is nothing to fetch. The text stays "" in both cases, as before.
    """
    if not getattr(settings, "RL_DOSSIER_ENABLED", True):
        return FetchResult("", STATUS_NOT_APPLICABLE, "dossier",
                           reason="RL_DOSSIER_ENABLED is off")

    from core.intelligence.rl.stores.prediction_store import PredictionStore

    ps = PredictionStore(ticker=query.ticker, sector=sector or "automobile")
    dossier = ps.load_dossier()
    if dossier is None:
        return FetchResult("", STATUS_NOT_APPLICABLE, "dossier",
                           reason="no dossier stored for this ticker yet")
    digest = dossier.to_digest(settings.DOSSIER_AGENT_DIGEST_CHARS)
    as_of = getattr(dossier, "last_updated", None) or None
    if not (digest or "").strip():
        return FetchResult(digest, STATUS_EMPTY, "dossier", as_of=as_of,
                           reason="dossier digest is empty")
    return FetchResult(digest, STATUS_OK, "dossier", as_of=as_of)


# ---------------------------------------------------------------------------
# build_sector_bundle
# ---------------------------------------------------------------------------

# PR-032: the sections whose searches a lens words, and whose provenance
# records it.
LENS_SECTIONS: tuple[str, ...] = (
    "company_news", "sector_policy_news", "macro_context", "policy_deep_dive",
)
LENS_PATH = "generic"


def _lens_and_peers(query: StockQuery, sector: str):
    """(LensChoice, PeerChoice) for a general-path bundle with lenses on, else
    (None, None). The peer choice is the bundle's one industry lookup: it is
    handed to `_fetch_peers_valuation` too. Never raises: a failure keeps
    today's wording."""
    if sector != LENS_PATH:
        return None, None
    try:
        from services.data.context.lenses import active_lenses
        lens_set = active_lenses()
        if lens_set is None:
            return None, None
        from services.data.context.peers import choose_peers
        choice = choose_peers(query.ticker, sector=sector)
        return lens_set.lens_for(choice.industry), choice
    except Exception as exc:
        logger.warning("[bundle_builder] lens for %s not chosen, today's wording: %s",
                       query.ticker, exc, exc_info=True)
        return None, None


def _second_search(query: StockQuery, company_search: dict, prov: dict[str, dict],
                   on: date) -> tuple[str, dict]:
    """PR-044: (the excerpts' block, what was read) for the dive of `on`, from
    the query Serper was sent. The engine's answer goes into `company_search`
    for the search shadow, and a short record into the company section's
    provenance. Never raises: a failure leaves today's prompt."""
    try:
        from services.data.fetchers import second_search
        out = dict(second_search.read(company_search.get("query") or "",
                                      company=query.company_name, ticker=query.ticker, on=on))
        block, entry = out.pop("block"), out.pop("entry")
        if entry:
            company_search["engines"] = [entry]
    except Exception as exc:
        logger.warning("[bundle_builder] second search for %s failed, today's prompt: %s",
                       query.ticker, exc, exc_info=True)
        block, out = "", {"status": "failed", "engine": "", "items": [], "left_out": {},
                          "reason": f"{type(exc).__name__}: {exc}"[:200]}
    record = {"engine": out["engine"], "status": out["status"], "read": len(out["items"]),
              "left_out": out["left_out"]}
    if out.get("reason"):
        record["reason"] = out["reason"]
    heads = [f"{item.get('title')} ({item.get('url')})" for item in out["items"]]
    block, note = check_buybacks(block, query.ticker, query.nse_data, heads)      # FIX-098
    if note:
        record["buyback_check"] = note
    prov[COMPANY_SECTION] = {**(prov.get(COMPANY_SECTION) or {}), "second_search": record}
    return block, out


def build_sector_bundle(query: StockQuery, sector: str,
                        second_search_on: date | None = None) -> SectorDataBundle:
    """
    Build the one-pass SectorDataBundle for `sector`.

    `second_search_on` (PR-044) is the dive's day when this run is a deep dive
    that reads the second search's excerpts; None reads none.

    NEVER raises. Every fetcher failure degrades only that section to
    "unavailable"; the run continues.

    api_calls_made is an upper-bound estimate used for logging/tests:
      - serper: company_news (1) + sector_policy_news (1) + macro_context (<=1, skipped on cache hit)
      - tavily: policy_deep_dive (<=1)
    """
    serper_key = settings.get_serper_key(sector)

    sections: dict[str, str] = {}
    status: dict[str, str] = {}
    prov: dict[str, dict] = {}
    company_search: dict = {}

    # PR-032: off the lens path both are None and every call is as before.
    lens, peer_choice = _lens_and_peers(query, sector)
    by_lens = {"lens": lens} if lens is not None else {}
    shared = {"choice": peer_choice} if peer_choice is not None else {}

    _safe(sections, status, "company_news", _fetch_company_news, query, sector, serper_key,
          company_search, provenance=prov, **by_lens)
    excerpts, second = ("", {}) if second_search_on is None else _second_search(
        query, company_search, prov, second_search_on)
    _safe(sections, status, "sector_policy_news", _fetch_sector_policy_news, query, sector, serper_key,
          provenance=prov, **by_lens)
    _safe(sections, status, "macro_context", _fetch_macro_context, sector, serper_key,
          provenance=prov, **by_lens)
    _safe(sections, status, "policy_deep_dive", _fetch_policy_deep_dive, query, sector,
          provenance=prov, **by_lens)
    _safe(sections, status, "fundamentals", _fetch_fundamentals, query, provenance=prov)
    _safe(sections, status, "technicals", _fetch_technicals, query, sector, provenance=prov)
    _safe(sections, status, "commodities", _fetch_commodities, sector, provenance=prov)
    _safe(sections, status, "flows_sentiment", _fetch_flows_sentiment, query, sector, provenance=prov)
    _safe(sections, status, "peers_valuation", _fetch_peers_valuation, query, sector,
          provenance=prov, **shared)
    _safe(sections, status, "dossier", _fetch_dossier, query, sector, provenance=prov)

    if lens is not None:
        for name in LENS_SECTIONS:
            prov[name] = {**(prov.get(name) or {}), "lens": lens.record}

    # UNCHANGED BY B2 — deliberately not re-expressed in terms of
    # `section_status`, because the two do not agree. This rule counts a
    # `n/a` section (commodities outside automobile) as live; the health
    # record does not. B2 is additive, so the flag keeps its old meaning and
    # its one consumer (a log line at base_orchestrator.py:509); B5 gates on
    # the health record instead. See spec §2.3.
    live_count = sum(
        1 for name in SECTION_ORDER
        if sections.get(name, UNAVAILABLE) not in (UNAVAILABLE, "")
    )
    has_real_data = live_count >= 3

    api_calls_made = {
        "serper": 3,   # company_news + sector_policy_news + macro_context (upper bound)
        "tavily": 1,   # policy_deep_dive (upper bound)
    }

    return SectorDataBundle(
        sections=sections,
        has_real_data=has_real_data,
        api_calls_made=api_calls_made,
        section_status=status,
        section_provenance=prov,
        company_search=company_search,
        industry_block=lens.block() if lens is not None else "",
        lens=lens.record if lens is not None else "",
        company_excerpts=excerpts,
        second_search=second,
    )
