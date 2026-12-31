"""
services/data/context/buyback_check.py
======================================
FIX-098: a buyback in the company's news is checked before the analyst reads it.

Two buys of 23 Dec 2026 and the day before rested on one the company never
made: a headline's misprint (₹2,800 Cr for ₹280 Cr) and a namesake's buyback
in a post about the company. Two checks, on each sentence that tells of a
buyback:

- **Whose it is.** A listed company tells NSE before its board considers a
  buyback. When NSE's list for this company (`nse_data["buyback"]`, set by the
  prefetch) was read and names none in WINDOW_DAYS, the sentence is taken out;
  the result's others stay. No answer from NSE takes nothing out.
- **How large it is.** The law allows a buyback of a quarter of the company's
  capital and free reserves (Companies Act 2013, section 68). An amount over
  the limit below is taken out of the line.

The company's own news must stay. A result's headline, its link and its text are
judged apart, and words that name no share buyback under way are left: a stake
bought back from a fund, an assured buyback of a car, "dividends or buybacks",
"no plans for a buyback" (`_tells_of_one`).

What stands in their place gives no reason and says nothing unchecked: told that
NSE has no buyback, the analyst scored the missing buyback as a risk.

Still passes: a misprint under the limit, a sentence that goes on about another
company's buyback without the word, and any other wrong figure in the news.
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Iterable

logger = logging.getLogger(__name__)

BUYBACK = re.compile(r"\bbuy[\s-]?backs?\b|\bshare repurchase", re.I)      # any mention

# One share buyback. The plural is a policy or a history ("dividends or
# buybacks"). "Buy back" in two words is a verb after "to" or "and", and then
# counts only with shares as its object. A stake, a bond or a product taken
# back never counts, nor does a promise or a contract to take one back.
_THING = (r"(?:stakes?|holdings?|bonds?|debentures?|ncds?|debt|loans?|land|gold|vehicles?|cars?|"
          r"scooters?|batter(?:y|ies)|phones?|output|produce|power)\b")
_SHARES = r"(?:shares?|securities|(?:equity|stock)\b(?!\s+(?:stakes?|holdings?)\b))\b"
_WORD = rf"(?!{_SHARES})[^\s;:|•]*[^\s,;:|•]\s+"             # a word of the same clause, before the shares
_NO_PRODUCT = r"(?<!\bassured )(?<!\bguaranteed )(?<!\bgold )"
_NO_CONTRACT = r"(?!\s+(?:guarantee|assurance|agreement|arrangement)s?\b)"
_ONE = re.compile(
    rf"{_NO_PRODUCT}\b(?:buy-?back|share repurchase)\b{_NO_CONTRACT}"
    rf"(?!\s+of\s+(?:{_WORD}){{0,3}}{_THING})"
    rf"|\bbuy back\s+(?:{_WORD}){{0,6}}{_SHARES}"
    rf"|{_NO_PRODUCT}(?<!\bto )(?<!\band )(?<!\bwill )(?<!\bwould )(?<!\bcan )(?<!\bcould )(?<!\bmay )"
    rf"\bbuy back\b{_NO_CONTRACT}(?!\s+(?:{_WORD}){{0,6}}{_THING})", re.I)
# What stands right before it when none is meant: "or buyback", "no plans for a buyback".
_NONE_MEANT = re.compile(r"(?:\bor|/|\b(?:no|not|never|without)\b(?:\s+(?!only\b)[\w']+){0,4})"
                         r"\s*(?:\b(?:an?|share|equity)\s+)*$", re.I)
WINDOW_DAYS = 365
# The limit is the larger of two shares. Half the book value: twice what the
# law allows, because a finished buyback has already left the book. A tenth of
# the market value: Yahoo's book value has been in dollars for companies that
# report in them, and is then far too small.
BOOK_SHARE, MARKET_SHARE = 0.50, 0.10

_AMOUNT = (r"(?:(?:₹|\brs\b\.?|\binr\b)\s*)?\b(?P<n>\d[\d,]*(?:\.\d+)?)\s*-?\s*"
           r"(?P<unit>lakh\s+crores?|crores?|crs?|billion|bn)\b\.?")
_IN_CRORE = {"b": 100.0, "c": 1.0, "l": 100_000.0}       # by the unit's first letter
# Only an amount said of the buyback itself: right before the word, or after it
# with no other subject, clause or sentence between.
_BEFORE = re.compile(_AMOUNT + r"(?=[\s-]*(?:(?:share|equity|stock|tender|open[\s-]market|offer|"
                     r"worth of|of)[\s-]+){0,4}(?:buy[\s-]?back|share repurchase))", re.I)
_OTHER = (r"\b(?:and|as|after|while|with|revenue|sales|income|profit|pat|ebitda|capex|orders?|debt|"
          r"dividend|turnover|market)\b")
_AFTER = re.compile(r"(?P<lead>(?:buy[\s-]?backs?|share repurchase)\b"
                    rf"(?:(?!{_OTHER}|{_AMOUNT.replace('?P<n>', '').replace('?P<unit>', '')})"
                    r"(?:[^,;.|•]|[,.](?=\d))){0,60}?)" + _AMOUNT, re.I)
_LEFT_OUT = "[amount unclear]"

# A sentence ends at . ! ? or an ellipsis before a space, not at "Rs. 700",
# "Bharat Ltd. approves" or "Dec. 1"; also before a bullet, a heading or a table
# row (a web page's text comes on one line) and before a headline's link.
_MONTH = "|".join(rf"(?<=\b{m}\.)" for m in
                  "jan feb mar apr jun jul aug sep sept oct nov dec".split())
_SENTENCE_END = re.compile(
    r"((?<!\brs)(?<!\bltd)(?<!\bco)(?<!\bno)(?<!\bcr)(?<!\bapprox)"
    rf"[.!?…]+(?!(?:{_MONTH})\s+\d)[:)\"']*\s+"
    r"|\s+(?=(?:[•*]|#{1,6}|\|\s+\|)\s)|\s+(?=\(https?://))", re.I)
_DATE_TAG = re.compile(r"• (?:\[Date: [^\]]*\] )?")
_RESULT = re.compile(r"\n(?=• )")                         # each result starts with a bullet
_LEFT_OUT_SENTENCE = "[left out]"


def _tells_of_one(sentence: str) -> bool:
    """True when the sentence tells of a share buyback, not of buybacks in
    general nor of a purchase from somebody else. One with its amount counts."""
    return any(not _NONE_MEANT.search(sentence[:one.start()]) or _AFTER.match(sentence, one.start())
               for one in _ONE.finditer(sentence))


def _limit_crore(ticker: str) -> float | None:
    """The largest amount a buyback of this company can have, or None when its
    book value is not known."""
    from services.data.fetchers.fundamentals import get_company_info
    info = get_company_info(ticker) or {}
    market, pb = float(info.get("market_cap_cr") or 0), float(info.get("pb_ratio") or 0)
    return max(BOOK_SHARE * market / pb, MARKET_SHARE * market) if market > 0 and pb > 0 else None


def _crore(match: re.Match) -> float:
    return float(match["n"].replace(",", "")) * _IN_CRORE[match["unit"][0].lower()]


def _drop_impossible(sentence: str, ticker: str, limits: list) -> tuple[str, int]:
    """(the sentence without amounts over the limit, how many were taken out).
    The limit is asked for once, and only when a sentence names an amount."""
    if not (_BEFORE.search(sentence) or _AFTER.search(sentence)):
        return sentence, 0
    if not limits:
        limits.append(_limit_crore(ticker))
    if limits[0] is None:
        return sentence, 0
    dropped = 0

    def judge(match: re.Match) -> str:
        nonlocal dropped
        if _crore(match) <= limits[0]:
            return match[0]
        dropped += 1
        return match.groupdict().get("lead", "") + _LEFT_OUT

    return _AFTER.sub(judge, _BEFORE.sub(judge, sentence)), dropped


def _judge(text: str, none_filed: bool, ticker: str, limits: list) -> tuple[str, int]:
    """(a headline or a result's text after the check, how many sentences, or
    amounts when the company did file a buyback, were taken out)."""
    parts = _SENTENCE_END.split(text)                    # sentence, its end, sentence, ...
    kept, dropped = [], 0
    for sentence, end in zip(parts[::2], parts[1::2] + [""]):
        if not _tells_of_one(sentence):
            kept.append(sentence + end)
        elif none_filed:
            dropped += 1
            if not (kept and kept[-1].startswith(_LEFT_OUT_SENTENCE)):
                kept.append(_LEFT_OUT_SENTENCE + " ")
        else:
            sentence, n = _drop_impossible(sentence, ticker, limits)
            dropped += n
            kept.append(sentence + end)
    return ("".join(kept).rstrip() if dropped and none_filed else "".join(kept)), dropped


def _filed_none(nse_data: dict, today: date) -> bool:
    """True only when NSE's list was read and has no buyback in the window."""
    seen = (nse_data or {}).get("buyback") or {}
    if not seen.get("filings_read"):
        return False
    oldest = (today - timedelta(days=WINDOW_DAYS)).isoformat()
    return (seen.get("newest") or "") < oldest


def _plural(n: int, what: str) -> str:
    return f"{n} buyback {what}{'s' if n > 1 else ''}"


def check_buybacks(text: str, ticker: str, nse_data: dict, heads: Iterable[str] = (), *,
                   today: date | None = None) -> tuple[str, str | None]:
    """(the news text with its buybacks checked, what was done or None). Each
    result starts on a new line with a bullet; `heads` are the results'
    headlines (with their links), as printed before the ": " of their texts.
    Never raises: a failure returns the text as it came."""
    if not text or not BUYBACK.search(text):
        return text, None
    try:
        none_filed = _filed_none(nse_data, today or date.today())
        heads = sorted({h for h in heads if h}, key=len, reverse=True)
        limits: list = []
        results, dropped = _RESULT.split(text), 0
        for i, result in enumerate(results):
            if not result.startswith("• ") or not BUYBACK.search(result):
                continue
            start = _DATE_TAG.match(result).end()
            head = next((h for h in heads if result.startswith(h + ": ", start)), None)
            pieces = [result[start:]] if head is None else [head, result[start + len(head) + 2:]]
            judged = [_judge(piece, none_filed, ticker, limits) for piece in pieces]
            results[i] = result[:start] + ": ".join(piece for piece, _ in judged)
            dropped += sum(n for _, n in judged)
    except Exception as exc:
        logger.warning("[buyback_check] %s: the news is read unchecked: %s", ticker, exc, exc_info=True)
        return text, None
    if not dropped:
        return text, None
    note = (_plural(dropped, "sentence") + " left out: no NSE filing by this company" if none_filed
            else _plural(dropped, "amount") + " left out as impossible")
    logger.info("[buyback_check] %s: %s", ticker, note)
    return "\n".join(results), note
