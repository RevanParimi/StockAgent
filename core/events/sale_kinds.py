"""
FIX-092: which NSE announcements may sell a holding, by the filing's own words.

A model types every announcement from NSE's subject and one sentence
(core/events/classify.py). Its "negative" and "high" are needed for a sale and
are not enough: of the 22 it had called so by 26 Dec 2026, one named a thing
to sell on. `sale_kind` reads the words NSE printed and names one of:

- `auditor`: the statutory auditor resigned or was removed; not an internal,
  secretarial, cost or tax auditor;
- `chief`: the managing director or the chief executive resigned or was
  removed; not a deputy, a joint or a division's one, not a retirement or the
  end of a term, not a resignation taken back;
- `rating_cut`: the company's credit rating was lowered; not its outlook, a
  withdrawal, or a revision with no direction;
- `shares_sold`: 2% of the company or more was sold, as for a Regulation 29
  filing (core/events/disclosures.py). The filing's own percentage, else its
  count over the shares outstanding. A size that cannot be known is a gap
  with its reason, never "small";
- `default`: NSE's subject for a missed loan payment;
- `insolvency`: NSE's subject for insolvency, and words that say it has begun.
  The subject alone proves nothing: a petition gets it too, and Polycab, a
  healthy company, filed under it 7 times.

The same news about a subsidiary or another company is none of these, nor is a
question about a news item. Everything else, such as an order, a penalty or
bad results, is watched as a news article is: the next analysis reads it, and
its SELL sells.

**Example.** 30 Nov 2026, MOTILALOFS: "collectively sold an aggregate of
12,29,600 Equity Shares of the Company" is 0.20% of 60,35,39,748 shares:
watched. THYROCARE, 13 Aug: "sale of 1,57,69,696 Equity Shares of the Company
by Promoter" is 9.9%: it may sell.

NSE's words are used, not the model's sentence about them: on 30 Nov NSE's
text named no promoter, and the model's did. An event stored before the feed
kept NSE's text has only the model's sentence, which is then read. The
patterns were written against NSE's whole list of 1 Aug to 25 Dec 2026, 76,706
filings, and corrected once on the three months before it, 52,341 more. Pure:
the caller reads the share count (`needs_share_count`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# The sources whose events a model types. The disclosures are typed by rule.
MODEL_TYPED_SOURCES = ("nse_announcement", "nse_board_meeting")
SALE_MIN_PCT = 2.0                 # of the company, as a Regulation 29 filing's "high"

_I = re.IGNORECASE
# What a newspaper said, and the exchange's question about it: not what the company did.
_NEWS = re.compile(r"\bnews (?:item|report|article|verification)|\bmedia report|\brumou?r", _I)

# -- Who left ----------------------------------------------------------------------------
_HONORIFIC = r"(?:mr|ms|mrs|dr|shri|smt|m/s)\b"
_CHIEF_WORDS = r"(?:managing director|chief executive(?: officer)?|ceo|cmd)"
_CHIEF = re.compile(rf"\b{_CHIEF_WORDS}\b", _I)
_AUDITOR = re.compile(r"\bauditors?\b", _I)
_LEFT = re.compile(
    r"\bresign(?:s|ed|ation|ations|ing)?\b|\bstep(?:s|ped|ping)? down\b"
    r"|\b(?:removed|terminated|dismissed|sacked)\b(?=[^.;]{0,60}\b(?:as|from)\b)"
    rf"|\b(?:removal|termination|dismissal) of (?:the )?(?={_HONORIFIC}|statutory|auditor|"
    rf"{_CHIEF_WORDS})", _I)
_TAKEN_BACK = re.compile(
    r"\b(?:withdraw\w*|recall\w*|revo(?:ked?|cation)|rescind\w*)\b[^.;]{0,40}\bresign"
    r"|\bresign\w*\b[^.;]{0,60}\b(?:withdrawn|recalled|revoked|rescinded|not (?:been )?accepted)\b",
    _I)
_TERM_ENDED = re.compile(r"\b(?:retire\w*|superannuat\w*|rotation)\b"
                         r"|\b(?:completion|expiry|end) of (?:\w+ ){0,3}(?:term|tenure)\b", _I)
# Posts that are not the ones that sell, taken out before the ones that are looked for.
_LESSER = re.compile(
    r"\b(?:internal|secretarial|cost|tax|concurrent|branch|gst)(?: (?:and|&) \w+)? auditors?\b"
    r"|\b(?:deputy|dy\.?|joint|jt\.?|co|additional|assistant|associate|former|erstwhile|business"
    rf"|divisional|regional|zonal)[ -]{_CHIEF_WORDS}\b"
    # Whoever the letter went to, or the post somebody moves up to or works for.
    rf"|\bto (?:the |our )?(?:chairman (?:and|&|cum) )?{_CHIEF_WORDS}\b"
    rf"|\b{_CHIEF_WORDS}['’]s office\b"
    # A rank, not the head: "Managing Director - Institutional Equities".
    rf"|\b{_CHIEF_WORDS}\s*[-–]\s*(?!disclosure|intimation|key |kmp|{_CHIEF_WORDS})[a-z]"
    # "Chief Executive Officer Paints Division", "CEO - India Business".
    rf"|\b{_CHIEF_WORDS}\s*[-–,(]?\s*(?:(?:of|for) )?(?:the )?"
    r"(?:(?!company\b|with\b|w\.|effective\b|close\b)[\w&-]+ ){0,3}"
    r"(?:business(?! hours)|division|vertical|unit|segment|region)\b", _I)
_SENIOR_ONLY = re.compile(r"\bsenior management\b", _I)
_KEY = re.compile(r"\bkey managerial\b|\bkmp\b", _I)
_THIS_COMPANY = re.compile(r"\b(?:of|in|from) (?:the|our) company\b", _I)
# A role named after the resignation: then a post named before it is not the one given up.
_OTHER_ROLE = re.compile(r"\b(?:director|directorship|secretary|officer|president|head|cfo|coo|cto"
                         r"|chro|partner|manager|member|auditors?)\b", _I)

# -- A sale, a rating, a default -------------------------------------------------------------
# "Release of Non Disposal Undertaking" is a promise not to sell that ended.
_SOLD = re.compile(r"\b(?:sold|sales?|sell(?:s|ing)?|(?<!non[ -])dispos(?:ed|al|ing)|divest\w*"
                   r"|offload\w*)\b", _I)
# From one promoter to another: the promoters keep the shares (FIX-081).
_INTER_SE = re.compile(r"\binter[ -]?se\b", _I)
_COUNT = re.compile(r"(\d[\d,]{2,})\s*(?:\([^)]{0,60}\)\s*)?(?:fully |paid[- ]?up |equity |ordinary )*"
                    r"shares?\b", _I)
# A percentage of the company, never of the seller's own holding, nor a level before or after.
_PERCENT = re.compile(
    r"(?<![\d.])(\d{1,3}(?:\.\d+)?)\s*(?:%|per ?cent\b)(?:\s*\)|\s*(?:of )?(?:the )?"
    r"(?:(?:total|issued|paid[- ]?up|equity|share|voting) )*"
    r"(?:stake|shareholding|capital|shares?|equity|company)\b)", _I)
_A_LEVEL = re.compile(r"(?:\bfrom|\bhold\w*(?: only)?|\bheld|(?<!up )\bto|\bat|\bis|\bnow"
                      r"|\bremains)\s*$", _I)
_OWN_SHARES = re.compile(
    r"\b(?:shares?|stake|shareholding|capital)\s*(?:\([^)]{0,60}\)\s*)?"
    r"(?:of face value\b[^.;]{0,40}\beach,? (?:fully paid[- ]?up )?)?"
    r"(?:of|in) (?:the|our) company\b(?!\s*'|\s+in\b)", _I)
_PROMOTER = re.compile(r"\bpromoters?\b", _I)
_OTHERS_SHARES = re.compile(r"\bsubsidiar|\bjoint venture|\bassociate compan"
                            r"|\bheld by the company\b", _I)
_CUT = re.compile(r"\b(?:downgrad(?:e|ed|es|ing)|lowered|revised downwards?)\b", _I)
_NOT_A_CUT = re.compile(
    r"\besg\b|\boutlook (?:\w+ ){0,3}(?:downgraded|lowered|revised downwards?)\b"
    r"|\b(?:downgrad\w+|lowered) (?:the |its )?(?:rating )?outlook\b", _I)
_BEGUN = re.compile(r"\bcommittee of creditors\b|\bcoc\b|\bresolution professional\b|\badmi(?:tt|ss)"
                    r"|\bcommence|\bliquidat|\bmoratorium\b|\bcorporate debtor\b", _I)

OFFER_FOR_SALE = "offer for sale"                               # NSE's own subjects
DEFAULT = "defaults on payment of interest/principal"
INSOLVENCY = "corporate insolvency resolution process"


@dataclass(frozen=True)
class SaleKind:
    """What a filing says that may sell; `kind` "" when nothing does. For
    `shares_sold`, its size as the filing gives it: a percentage of the
    company, or a count of shares, or neither."""
    kind: str = ""
    percent: float | None = None
    shares: float | None = None


def _plain(words) -> str:
    return " ".join(str(words or "").split())


_NUMBERED = re.compile(r"(?<=[.\s:])\d{1,2}\.\s*(?=[A-Z])")          # "...2026.3. Resignation of"
_APPOINTED = re.compile(r"\b(?:re-?)?appoint\w*|\bre-?designat\w*", _I)
_STOP = re.compile(r"([^\s.]+)\.\s+(?=[A-Z])")
_ABBREVIATIONS = {"mrs", "smt", "shri", "prof", "col", "capt", "adv", "gen", "ltd", "pvt", "nos",
                  "inc"}


def _ends_a_sentence(word: str) -> bool:
    """Whether the full stop after `word` ends a sentence: not after an
    initial or a short form ("B.", "Dr.", "Co.", "w.e.f.", "Prof.")."""
    return len(re.sub(r"\W", "", word)) > 2 and word.lower() not in _ABBREVIATIONS


def _clauses(text: str) -> list[str]:
    """`text` cut where another person or thing begins: a sentence, a numbered
    item, a semicolon, or an appointment beside a resignation."""
    cuts = {0, len(text)}
    cuts.update(m.end() for m in _STOP.finditer(text) if _ends_a_sentence(m.group(1)))
    cuts.update(m.end() for m in re.finditer(";", text))
    cuts.update(m.start() for m in _NUMBERED.finditer(text))
    cuts.update(m.start() for m in _APPOINTED.finditer(text))
    edges = sorted(cuts)
    return [text[a:b] for a, b in zip(edges, edges[1:])]


def _company(name: str) -> str:
    return re.sub(r"[^a-z0-9]|\b(?:limited|ltd|the)\b", "", name.lower())


def _filer(text: str) -> str:
    """The company NSE's set phrase names: "X Limited has informed the Exchange"."""
    m = re.match(r"(.{3,90}?) (?:has|have|had) (?:informed|submitted|filed|intimated)\b", text)
    return _company(m.group(1)) if m else ""


def _same(name: str, filer: str) -> bool:
    other = _company(name)
    return other in filer or filer in other


_NAMED = re.compile(r"\b(?i:of|in) (?:M/s\.? )?([A-Z][\w&.()' -]{1,80}?"
                    r"\b(?:Limited|LIMITED|Ltd|LTD|PLC|Plc|LLP|LLC|Inc|GmbH))\b")


def _of_this_company(after: str, filer: str) -> bool:
    """Whether the post or rating whose words end where `after` starts is the
    filing company's own, not a subsidiary's or another company's."""
    owner = re.split(r"\b(?:of|in) (?:the|our) company\b", after[:140], maxsplit=1, flags=_I)[0]
    if re.search(r"\bsubsidiar", owner, _I):
        return False
    named = _NAMED.search(owner)
    return named is None or not filer or _same(named.group(1), filer)


def _post(words: str, filer: str) -> str:
    """`auditor` or `chief` when `words` name that post of this company."""
    words = _LESSER.sub(" ", words)
    for kind, pattern in (("auditor", _AUDITOR), ("chief", _CHIEF)):
        if any(_of_this_company(words[m.end():], filer) for m in pattern.finditer(words)):
            return kind
    return ""


def _heads_another(person: str, filer: str) -> bool:
    """Whether `person` ("Mr. X, Managing Director of Y Limited, a subsidiary")
    is named by a post of another company and by none of this one."""
    words = _LESSER.sub(" ", person)
    return bool(_CHIEF.search(words) or _AUDITOR.search(words)) and not _post(person, filer)


def _who_left(text: str, filer: str) -> str:
    for clause in _clauses(text):
        if _TERM_ENDED.search(clause) or _TAKEN_BACK.search(clause):
            continue
        for m in _LEFT.finditer(clause):
            before, after = clause[:m.start()], clause[m.end():]
            # "Mr. X, Managing Director, has resigned": from the last person named on.
            people = list(re.finditer(rf"\b{_HONORIFIC}", before, _I))
            person = before[people[-1].start():] if people else before
            who = _post(after, filer)
            if who and _heads_another(person, filer) and not _THIS_COMPANY.search(after):
                continue                    # "... has resigned as Managing Director in Ascent"
            if not who and not _OTHER_ROLE.search(after):
                who = _post(person if _OTHER_ROLE.search(person) or _CHIEF.search(person)
                            else before, filer)
            if who == "chief" and _SENIOR_ONLY.search(clause) and not _KEY.search(clause):
                continue                    # filed as "senior management" only
            if who:
                return who
    return ""


def _names_no_other(clause: str, filer: str) -> bool:
    """Whether the shares of `clause` are of no company but the filer: "shares
    of X Limited (the Company)" is the filer too."""
    named = _NAMED.search(clause)
    if named is None or re.match(r"\W*(?:the )?company\b", clause[named.end():], _I):
        return True
    return bool(filer) and _same(named.group(1), filer)


def _shares_sold(subject: str, text: str, filer: str) -> SaleKind | None:
    for clause in _clauses(text):
        sold = _SOLD.search(clause)
        if sold is None or _OTHERS_SHARES.search(clause) or _INTER_SE.search(clause):
            continue
        # The company's own shares: said so, offered under NSE's own subject, or a
        # promoter's with no other company named ("100% stake in XYZ Limited").
        if not (_OWN_SHARES.search(clause) or subject == OFFER_FOR_SALE
                or _PROMOTER.search(clause) and _names_no_other(clause, filer)):
            continue
        percents = [m for m in _PERCENT.finditer(clause)
                    if not _A_LEVEL.search(clause[:m.start()])]
        counts = list(_COUNT.finditer(clause))

        def first(found):               # the figure after "sold", else the one before it
            return next((m for m in found if m.start() >= sold.start()), found[0])
        percent = float(first(percents).group(1)) if percents else None
        shares = float(first(counts).group(1).replace(",", "")) if counts else None
        return SaleKind("shares_sold", percent, shares)
    return None


def sale_kind(title: str, text: str) -> SaleKind:
    """What NSE's subject `title` and its `text` say that may sell a holding."""
    title, text = _plain(title), _plain(text)
    subject, both = title.lower(), f"{title}. {text}"
    if _NEWS.search(both):
        return SaleKind()
    filer = _filer(text)
    # NSE's subject alone only when its text names no departure: the text says whose it was.
    left = text if _LEFT.search(text) else both
    if not _TERM_ENDED.search(title):
        who = _who_left(left, filer)
        if who:
            return SaleKind(who)
    rating = re.search(r"\bratings?\b", both, _I)
    if (rating and _CUT.search(both) and not _NOT_A_CUT.search(both)
            and _of_this_company(both[rating.end():], filer)):
        return SaleKind("rating_cut")
    sale = _shares_sold(subject, text, filer)
    if sale is not None:
        return sale
    if re.search(r"\bsubsidiar", both, _I):
        return SaleKind()
    if subject == DEFAULT:
        return SaleKind("default")
    if subject == INSOLVENCY and _BEGUN.search(text):
        return SaleKind("insolvency")
    return SaleKind()


def _kind_of(event) -> SaleKind:
    # An event stored before FIX-092 has no text: the model's sentence is all there is.
    return sale_kind(event.title, event.text or event.what)


def needs_share_count(event) -> bool:
    """Whether the size of the sale `event` announces can only be known from
    the company's share count."""
    if event.source not in MODEL_TYPED_SOURCES:
        return False
    found = _kind_of(event)
    return found.kind == "shares_sold" and found.percent is None and found.shares is not None


def may_sell(event, outstanding: float | None = None, unknown: str = "") -> tuple[str, str]:
    """(the kind an announcement may sell a holding for, "" for none; the gap
    to name when a sale's size is not known). `outstanding`: the company's
    share count, None when it could not be read, and `unknown` says why."""
    found = _kind_of(event)
    if found.kind != "shares_sold":
        return found.kind, ""
    percent = found.percent
    if percent is None and found.shares is not None and outstanding:
        percent = 100.0 * found.shares / outstanding
    if percent is None:
        why = ("the filing gives no figure" if found.shares is None
               else unknown or "the company's share count was not read")
        return "", (f"announcement of {str(event.published_at or '')[:10]}: shares of the company "
                    f"were sold and the size is not known ({why}), so it does not sell")
    return (found.kind if percent >= SALE_MIN_PCT else ""), ""
