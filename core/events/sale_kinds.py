"""
FIX-092: which NSE announcements may sell a holding, by the filing's own words.

A model types every announcement from NSE's subject and one sentence
(core/events/classify.py). Its "negative" and "high" are needed for a sale and
are not enough: of the 22 it had called so by 26 Dec 2026, one named a thing
to sell on. `sale_kind` reads the words NSE printed and names one of:

- `auditor`: the statutory auditor resigned or was removed; not an internal,
  secretarial, cost or tax auditor;
- `chief`: the managing director or the chief executive resigned or was
  removed; not a deputy, a joint, a division's or a region's one, not a
  retirement or the end of a term, not a resignation taken back, nor a
  "cessation", which gives no reason;
- `rating_cut`: the company's credit rating was lowered; not its outlook, a
  withdrawal, or a revision with no direction;
- `shares_sold`: 2% of the company or more was sold, as for a Regulation 29
  filing (core/events/disclosures.py). The filing's own percentage, else its
  count over the shares outstanding (a year is no count). A size that cannot
  be known is a gap with its reason, never "small";
- `default`: NSE's subject for a missed loan payment;
- `insolvency`: NSE's subject for insolvency, and words that say it has begun.
  The subject alone proves nothing: a petition gets it too, and Polycab, a
  healthy company, filed under it 7 times.

The same news about a subsidiary or another company, also one whose name only
contains the filer's, is none of these, nor is a question about a news item.
Everything else, such as an order, a penalty or bad results, is watched as a
news article is: the next analysis reads it, and its SELL sells.

**Example.** 30 Nov 2026, MOTILALOFS: "collectively sold an aggregate of
12,29,600 Equity Shares of the Company" is 0.20% of 60,35,39,748 shares:
watched. THYROCARE, 13 Aug: "sale of 1,57,69,696 Equity Shares of the Company
by Promoter" is 9.9%: it may sell.

NSE's words are used, not the model's sentence about them: on 30 Nov NSE's
text named no promoter, and the model's did. An event stored before the feed
kept NSE's text has only the model's sentence, which is then read. The
patterns were written against NSE's whole list of 1 Aug to 25 Dec 2026, 76,706
filings, and corrected twice: on the three months before it, 52,341 more, and
on all of 2026 to 25 Dec, 181,786 (FIX-095). Pure: the caller reads the share
count (`needs_share_count`).

**One event told twice** (`tellings`, FIX-097) is told once. It decides words only:
one filing that may sell is enough to sell, however many tell it. NSE lists a
resignation under two subjects, and one share sale as an insider filing, a
Regulation 29 filing and an announcement. Two filings are one event only when
they show it (`same_event`); in doubt they are two, and both are told.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

# The sources whose events a model types. The disclosures are typed by rule.
MODEL_TYPED_SOURCES = ("nse_announcement", "nse_board_meeting")
SALE_MIN_PCT = 2.0                 # of the company, as a Regulation 29 filing's "high"

_I = re.IGNORECASE
# "the Company's", which NSE's list also prints as "the Company''s" and "the Company s": what
# follows is a thing of the company's. Not so where a quotation closes after "the Company", nor
# before an initial ("the Company S. Ramesh").
_POSSESSIVE = r"(?:\s*['’`]{1,2}\s?s|\s+(?-i:s))\b(?!\.)"
_THE_COMPANY = r"(?:the|our) company\b"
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
_REGION = (r"(?:rest of (?:the )?world|row|india|asia(?:[ -]pacific)?|apac|emea|europe|africa|middle east"
           r"|(?:north |south |latin )?americas?|usa|uk|international|overseas)")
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
    r"(?:business(?! hours)|division|vertical|unit|segment|region)\b"
    # "Chief Executive Officer Rest of the World & ...", not "CEO of India Shelter Limited".
    rf"|\b{_CHIEF_WORDS}\s*[-–,(]?\s*(?:(?:of|for) )?(?:the )?{_REGION}"
    r"(?=\s*(?:[^\w\s]|$|(?:of|and|w|with|effective|has|had)\b))", _I)
_SENIOR_ONLY = re.compile(r"\bsenior manage(?:ment|rial)\b|\bsmp\b", _I)
_KEY = re.compile(r"\bkey managerial\b|\bkmp\b", _I)
_THIS_COMPANY = re.compile(rf"\b(?:of|in|from) {_THE_COMPANY}(?!{_POSSESSIVE})", _I)
# "Statutory Auditors of the Company's ...": of something of the company's.
_THE_COMPANYS = re.compile(rf"\W*(?:of|in|for) {_THE_COMPANY}{_POSSESSIVE}", _I)
# A role named after the resignation: then a post named before it is not the one given up.
_OTHER_ROLE = re.compile(r"\b(?:director|directorship|secretary|officer|president|head|cfo|coo|cto"
                         r"|chro|partner|manager|member|auditors?)\b", _I)

# -- A sale, a rating, a default -------------------------------------------------------------
# "Release of Non Disposal Undertaking" is a promise not to sell that ended, and "Euro Pratik
# Sales Limited" is a name.
_SOLD = re.compile(
    r"\b(?:sold|sale|sales(?!(?:\s+(?!(?:by|of|in|to|from|for|through|at|on)\b)(?:&|\(?\w[\w.)'-]*)){0,4}?"
    r"\s+(?:limited|ltd)\b)|sell(?:s|ing)?|(?<!non[ -])dispos(?:ed|al|ing)|divest\w*|offload\w*)\b", _I)
# From one promoter to another: the promoters keep the shares (FIX-081).
_INTER_SE = re.compile(r"\binter[ -]?se\b", _I)
# Three digits or more: "On December 10, shares were sold" gives no count.
_COUNT = re.compile(r"(\d[\d,]+\d),?\s*(?:\([^)]{0,60}\)\s*)?(?:fully |paid[- ]?up |equity |ordinary )*"
                    r"shares?\b", _I)
# A year that is said as one, which is no count: "On December 10, 2026 shares were sold", "under
# the Companies Act, 2013 shares were sold".
_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
          r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_YEAR = re.compile(rf"\b(?:{_MONTH}\b\.?[ ,'-]*(?:\d{{1,2}}(?:st|nd|rd|th)?[ ,-]+)?"
                   r"|\d{1,2}[./-]\d{1,2}[./-]|(?:in|during|since|year|fy)\s*"
                   r"|(?:regulations?|rules|act|scheme|plan)[ ,]+|(?=\d{4}\s*[-–/]\s*\d{4}))"
                   r"(?:19|20)\d\d(?:\s*[-–/]\s*(?:19|20)\d\d)?\b", _I)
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
    rf"(?:of|in) {_THE_COMPANY}(?!{_POSSESSIVE}|\s+in\b)", _I)
_PROMOTER = re.compile(r"\bpromoters?\b", _I)
_RELATED = r"\bsubsidiar|\bjoint venture|\bassociate compan"
_OTHERS_SHARES = re.compile(rf"{_RELATED}|\bheld by the company\b", _I)
_CUT = re.compile(r"\b(?:downgrad(?:e|ed|es|ing)|lowered|revised downwards?)\b", _I)
_NOT_A_CUT = re.compile(
    r"\besg\b|\boutlook (?:\w+ ){0,3}(?:downgraded|lowered|revised downwards?)\b"
    r"|\b(?:downgrad\w+|lowered) (?:the |its )?(?:rating )?outlook\b", _I)
_BEGUN = re.compile(r"\bcommittee of creditors\b|\bcoc\b|\bresolution professional\b|\badmi(?:tt|ss)"
                    r"|\bcommence|\bliquidat|\bmoratorium\b|\bcorporate debtor\b", _I)
# The company in insolvency is the debtor, and a subsidiary of the debtor is not in it.
_DEBTORS_SUBSIDIARY = re.compile(r"\bsubsidiar\w*\s+of\s+(?:the\s+)?(?:cd|corporate debtor)\b", _I)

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
_STOP = re.compile(r"([^\s.]+)\.(?:\s+(?=[A-Z])|(?=[A-Z][a-z]))")        # also "... 2026.This is"
_ABBREVIATIONS = {"mrs", "smt", "shri", "messrs", "prof", "col", "capt", "adv", "gen", "ltd", "pvt",
                  "nos", "inc"}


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


def _company(name: str) -> list[str]:
    """The words of a company's name that tell it from another's."""
    return [w for w in re.findall(r"[a-z0-9]+", name.lower())
            if w not in ("limited", "ltd", "the", "and")]


def _filer(text: str) -> list[str]:
    """The company NSE's set phrase names: "X Limited has informed the Exchange"."""
    m = re.match(r"(.{3,90}?) (?:has|have|had) (?:informed|submitted|filed|intimated)\b", text)
    return _company(m.group(1)) if m else []


# Where a name may begin among words in capitals: "Credit Rating - JSW Energy Limited".
_NAME_STARTS = re.compile(r"\b(?:of|in|by|for|from|to|the|ratings?|shares?|auditors?|directors?"
                          r"|officer)\b[^\w]*", _I)


def _same(name: str, filer: list[str]) -> bool:
    """Whether `name` is the filer: its name whole or in part ("Garware
    Hitech Limited" for Garware Hi-Tech Films), or whole after other words. A
    longer name is another company: Pricol Autotech is not Pricol."""
    part, whole = "".join(_company(name)), "".join(filer)
    if any("".join(filer[i:j]) == part for i in range(len(filer))
           for j in range(i + 1, len(filer) + 1)):
        return True
    return any("".join(_company(name[m.end():])) == whole for m in _NAME_STARTS.finditer(name))


_NAMED = re.compile(r"\b(?i:of|in) (?i:the )?(?:M/s\.? )?(?!(?i:company)\b)([A-Z][\w&.()' -]{1,80}?"
                    r"\b(?:Limited|LIMITED|Ltd|LTD|PLC|Plc|LLP|LLC|Inc|GmbH))\b")
# "of the Company" ends the words that say whose a post or a rating is, unless it goes on
# "'s wholly owned subsidiary".
_OF_THE_COMPANY = re.compile(rf"\b(?:of|in) {_THE_COMPANY}(?!{_POSSESSIVE} (?:[\w-]+[ ,]+){{0,4}}?"
                             r"(?:subsidiar|associate|joint venture))", _I)


def _of_this_company(after: str, filer: list[str]) -> bool:
    """Whether the post or rating whose words end where `after` starts is the
    filing company's own, not a subsidiary's or another company's."""
    owner = _OF_THE_COMPANY.split(after[:140], maxsplit=1)[0]
    if re.search(_RELATED, owner, _I):
        return False
    named = _NAMED.search(owner)
    return named is None or not filer or _same(named.group(1), filer)


def _post(words: str, filer: list[str]) -> str:
    """`auditor` or `chief` when `words` name that post of this company."""
    words = _LESSER.sub(" ", words)
    for kind, pattern in (("auditor", _AUDITOR), ("chief", _CHIEF)):
        if any(_of_this_company(words[m.end():], filer) and not _THE_COMPANYS.match(words, m.end())
               for m in pattern.finditer(words)):
            return kind
    return ""


def _heads_another(person: str, filer: list[str]) -> bool:
    """Whether `person` ("Mr. X, Managing Director of Y Limited, a subsidiary")
    is named by a post of another company and by none of this one."""
    words = _LESSER.sub(" ", person)
    return bool(_CHIEF.search(words) or _AUDITOR.search(words)) and not _post(person, filer)


def _who_left(text: str, filer: list[str]) -> str:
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


def _names_no_other(clause: str, filer: list[str]) -> bool:
    """Whether the shares of `clause` are of no company but the filer: "shares
    of X Limited (the Company)" is the filer too."""
    named = _NAMED.search(clause)
    if named is None or re.match(r"\W*(?:the )?company\b", clause[named.end():], _I):
        return True
    return bool(filer) and _same(named.group(1), filer)


def _shares_sold(subject: str, text: str, filer: list[str]) -> SaleKind | None:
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
        counts = list(_COUNT.finditer(_YEAR.sub(lambda m: "#" * len(m.group()), clause)))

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
    if re.search(r"\bsubsidiar", _DEBTORS_SUBSIDIARY.sub(" ", both), _I):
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


# -- One event told twice: words only, never a sale --------------------------------------------

RETOLD_DAYS = 14                   # two filings further apart are two events
_TITLES = {"mr", "ms", "mrs", "dr", "shri", "smt", "prof"}
# Every word a plain notice of a departure may hold beside one name. A filing with any other
# word is not read, so it is never called a second telling by its meaning.
_NOTICE_WORDS = set("""
    a about accountants accordance an and announced annexure are as at attached auditor
    auditors be been board business by ceo chairman chartered chief close closing cmd company compliance
    copy cum date dated details director directors directorship disclosure due effect effective enclosed
    enclosure equity exchange exchanges executive financial for from further given has have he held hereby his her
    hours immediate in inform information informed intimate intimated intimation is it kind kindly
    key kmp letter listing llp m managerial managing management member non note obligations of office officer
    on our pan para part personal personnel please position post pursuant read reason reasons received record
    regarding regulation regulations requirements resign resignation resigned s schedule sebi senior she
    smp statutory stating stepped down stock submitted take tendered that the their they this to under updates
    vide view w we whole whole-time wef which will wish with would you your e f time
    january february march april may june july august september october november december
    jan feb mar apr jun jul aug sep sept oct nov dec""".split()) | _TITLES
# What a name of somebody who left follows, when no "Mr." stands before it.
_LEAVER = re.compile(r"\b(?:resignation|removal|dismissal|termination|resigned)\s+(?:letter\s+)?"
                     r"(?:tendered\s+|submitted\s+|received\s+)?(?:of|by|from)\s+(?:the\s+)?$", _I)
_WHO_FILED = re.compile(r"^(.{3,90}?) (?:has |have |had )?(?:informed|submitted|filed|intimated|announced"
                        r"|disclosed|reported)\b(\s+(?:to )?(?:the )?(?:stock )?exchanges?\b)?", _I)
_SALE_WORDS = set("""a aggregate an and by company equity exchange has have in informed market of open our
    promoter promoters regarding sale share shares sold that the total""".split())
_SOLD_COUNT = re.compile(r"\b(?:sold|disposed of) (\d[\d,]*) shares\b", _I)


@dataclass(frozen=True)
class Departure:
    """What a plain notice that somebody left says: the posts that may sell
    (`chief executive`, `managing director`, `auditor`), the one name in it as
    its lower-case words, () when it names nobody, and its figures."""
    posts: frozenset
    name: tuple
    figures: frozenset


def _body(event) -> str:
    return _plain(event.text or event.what)


def _without_filer(event) -> str:
    """The filing's words without who filed it: "X Limited has informed the
    Exchange". A person who "has informed the Company" of leaving stays, since
    the name is what tells two such filings apart."""
    text = _body(event)
    m = _WHO_FILED.match(text)
    if m is None or _LEFT.search(m.group()) or re.search(rf"\b{_HONORIFIC}", m.group(), _I):
        return text
    words = re.findall(r"[A-Za-z]+", m.group(1))
    # A model's sentence names the company shortly: "Motilal Oswal Financial Services" (MOTILALOFS).
    named = len(words) > 1 and len(words[0]) > 3 and event.symbol.startswith(words[0].upper())
    company = m.group(2) or named or re.search(r"\b(?:limited|ltd)\b|^(?:the |our )?company$", m.group(1), _I)
    return text[m.end():] if company else text


def departure(event) -> Departure | None:
    """The departure `event` tells, or None unless every word of it is known:
    the set phrases of such a notice, and one name at most. Two names, an
    unknown word or a post not known here give None: the filing may tell more
    than was read. The name must follow "Mr." or "resignation of"."""
    text = _without_filer(event)
    if not _LEFT.search(text):
        text = _plain(f"{event.title}. {text}")
    if not _LEFT.search(text):
        return None
    names, last = [], None
    for m in re.finditer(r"[^\W\d_]+", text):
        word = m.group()
        if word.lower() in _NOTICE_WORDS and not (last and len(word) == 1 and word.isupper()):
            last = None
            continue
        if not word[0].isupper():
            return None
        if last is not None and re.fullmatch(r"[\s.&'’-]*", text[last:m.start()]):
            names[-1][1].append(word.lower())
            names[-1][2] = names[-1][2] or "&" in text[last:m.start()]
        else:
            names.append([m.start(), [word.lower()], False])
        last = m.end()
    if len(names) > 1:
        return None
    name = ()
    if names:
        start, words, firm = names[0]
        before = text[:start]
        # initials that are words of a notice too: "Mr. S. B. Garware", "Mr. A. Shah"
        initials = re.search(r"(?:\b[A-Z]\b[\s.&]*)+$", before)
        if initials:
            before = before[:initials.start()]
            words = [w.lower() for w in re.findall(r"[A-Z]", initials.group())] + words
            firm = firm or "&" in initials.group()
        if not (re.search(rf"\b{_HONORIFIC}\.?\s*$", before, _I) or _LEAVER.search(before)):
            return None
        name = (("&",) if firm else ()) + tuple(words)
    posts = {kind for kind, said in (("managing director", r"managing director|cmd"), ("auditor", r"auditors?"),
                                     ("chief executive", r"chief executive|ceo"))
             if re.search(rf"\b(?:{said})\b", text, _I)}
    return Departure(frozenset(posts), name, frozenset(re.findall(r"\d+", text)))


def _one_name(a: tuple, b: tuple, firm: bool) -> bool:
    """Whether two names are one. A firm's must be the same words: "S R
    Batliboi & Co" is not "S R Batliboi & Associates". A person's need the same
    surname and no other word against it, where "S." may stand for
    "Shashikant"; a surname alone names nobody."""
    if firm or "&" in a + b:
        return a == b
    if min(len(a), len(b)) < 2 or a[-1] != b[-1]:
        return False

    def fit(x, y) -> bool:
        return x == y or min(len(x), len(y)) == 1 and x[0] == y[0]
    return fit(a[0], b[0]) and (min(len(a), len(b)) == 2 or len(a) == len(b)
                                and all(map(fit, a, b)))


def _one_departure(a, b, one_day: bool) -> bool:
    """One post, and one name; a notice that names nobody is taken for another
    one of the same day only."""
    x, y = departure(a), departure(b)
    if x is None or y is None or x.posts != y.posts or not x.posts:
        return False
    if x.name and y.name:
        return _one_name(x.name, y.name, "auditor" in x.posts)
    return one_day and (x.figures == y.figures or not (x.figures and y.figures))


def _announced_count(event) -> int | None:
    """The number of shares an announcement of a sale gives, when it says
    nothing else: no name, no day, no second figure."""
    text = _without_filer(event)
    figures = re.findall(r"\d[\d,]*", text)
    if len(figures) != 1 or {w.lower() for w in re.findall(r"[^\W\d_]+", text)} - _SALE_WORDS:
        return None
    return int(figures[0].replace(",", ""))


def _one_sale(a, b, one_day: bool) -> bool:
    """One number of shares, and one seller and the same trade days as far as
    the two sources give them."""
    by = {e.source: e for e in (a, b)}
    sast, insider = by.get("nse_sast"), by.get("nse_insider")
    days = [(e.occurred_from, e.occurred_to) for e in (a, b)]
    if a.source == b.source == "nse_sast":
        said = [(str(e.facts.get("acquirer") or ""), e.facts.get("shares")) for e in (a, b)]
        return (all(said[0]) and said[0] == said[1] and all(days[0]) and days[0] == days[1]
                and a.facts.get("action") == b.facts.get("action") == "sale")
    if len(by) == 1:
        return False                          # two insider filings, or two announcements: no name is kept
    counts = []
    for e in (a, b):
        if e is sast:
            counts.append(int(e.facts.get("shares") or 0) if e.facts.get("action") == "sale" else 0)
        elif e is insider:
            sold = _SOLD_COUNT.findall(e.what)
            alone = len(sold) == 1 and e.what.startswith("The promoter group sold ")
            counts.append(int(sold[0].replace(",", "")) if alone else 0)
        else:
            counts.append(_announced_count(e) or 0)
    if not counts[0] or counts[0] != counts[1]:
        return False
    if sast and insider:
        return bool(sast.facts.get("promoter")) and all(days[0]) and days[0] == days[1]
    return one_day


def same_event(a, b) -> bool:
    """Whether the filings `a` and `b` show that they tell one event of one
    company, published at most RETOLD_DAYS apart:

    - two announcements of one kind (`sale_kind`), on one day and in the same words;
    - two notices of one departure: the same post and the same name (`departure`);
    - a share sale in two sources: the same number of shares, the same trade
      days or, for an announcement, the same day of filing, and no two sellers.

    In doubt they are two, so a second rating cut, default or departure is told
    beside the first. No sale rests on this (`exit_shadow.what_sells`).
    Example: "Resignation of Dr. Shashikant B. Garware as Managing Director",
    then "the resignation of Mr. S. B. Garware from the position of Managing
    Director" are one; CRISIL's cut and then ICRA's are two."""
    if a.symbol != b.symbol:
        return False
    if a.id == b.id:
        return True
    try:
        first, last = (date.fromisoformat(str(e.published_at)[:10]) for e in (a, b))
    except ValueError:
        return False
    apart = abs((last - first).days)
    if apart > RETOLD_DAYS:
        return False
    typed = [e.source in MODEL_TYPED_SOURCES for e in (a, b)]
    kinds = [_kind_of(e).kind if t else "shares_sold" if e.source in ("nse_insider", "nse_sast")
             else "" for e, t in zip((a, b), typed)]
    if not kinds[0] or kinds[0] != kinds[1]:
        return False
    if all(typed) and apart == 0 and _body(a).lower() == _body(b).lower():
        return True
    if kinds[0] in ("chief", "auditor"):
        return _one_departure(a, b, apart == 0)
    return kinds[0] == "shares_sold" and _one_sale(a, b, apart == 0)


def tellings(events, same=same_event) -> list[list]:
    """`events`, in their order, grouped by the event they tell. A filing joins
    a group only when it is one event with every filing in it: one insider
    filing cannot make two sellers' Regulation 29 filings one sale."""
    groups: list[list] = []
    for e in events:
        group = next((g for g in groups if all(same(e, told) for told in g)), None)
        if group is None:
            groups.append([e])
        else:
            group.append(e)
    return groups
