# FIX-036 — implementation receipt

**Story:** [FIX-036](../stories/FIX-036.md): the screen reads insider buying again, and keeps why
a filing could not be read. From BACKLOG B-69, whose trigger was seen on 28 Nov 2026
([CLEAN-003's receipt](CLEAN-003.md), "Seen on the way"). Profit-path step: **invest** (the
screen's cut chooses what is dived and bought).

**Lane: decision path** (the card's). Reason: `insider_buying` carries 0.10 of the screen's score,
and the screen's cut decides what is dived and bought. **Status after this phase:
`review_required`.** The next fresh conversation performs the hard review from `REVIEW.md`; this
phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1128-1946-p5`, code-server, Opus 5.5 at xhigh, Sat 28 Nov 2026
  from about 19:47 IST, outside a push window). Baseline **`f9af8d1`** (`main` with the
  in-progress record). **Revision for review: `407d8e5`** on `story/FIX-036` (local only, one
  commit). Only a fresh review's acceptance merges it into `main`.
- **Production:** nothing read, pushed, deployed, run or sent. The reads below are NSE's public
  list and documents from the code-server (the card's step 2: "a free public read; no model or
  search call"); no model, search or paid call was made.
- **Estimate:** stays 2 points after step 2 (the cause is one allow-list line; most of the work is
  step 1 and the tests).

## Step 2 first: the cause, read from NSE [measured, public reads]

Read on Sat 28 Nov from about 19:55 IST through the product's own NSE client and fetchers
(`make_nse`, `insider_filings`, `fetch_document`'s client call), from the code-server. Scripts in
`analysis_data/fix036/` and this session's scratchpad (ignored); raw list and documents in
`analysis_data/fix036/raw/` (ignored).

- **The list** (`corporates-pit-gg`, 21 to 28 Nov): 155 rows, no error. **Every** row's
  `xmlFileName` is on `https://nsearchives.nseindia.in/corporate/xbrl/…xml` (155 of 155); the
  `ixbrl` addresses too. The fetcher allowed only `https://nsearchives.nseindia.com/`, and its
  refusal ("not an NSE archive URL") logs nothing: the quiet path the card named as likelier.
- **The host is NSE's own:** its TLS certificate (DigiCert, OV) is issued to "National Stock
  Exchange of India Ltd.", Mumbai, CN `nseindia.in`, with `nsearchives.nseindia.in` among its
  names. Both hosts resolve to Akamai edges.
- **The documents:** two listed documents fetched at their listed `.in` address and at the same
  path on `.com`: HTTP 200 and the same bytes on both (8,029 and 5,114); both parse with the
  parser as it was, with the right symbol. Twelve originals of 27 and 28 Nov (those two among
  them) all parse:
  no format change, only the host.
- **The shareholding patterns moved too:** NSE's shareholding list for one large company gives
  its last three quarters' XBRL on `nsearchives.nseindia.in`. The company-event feed reads those
  (ownership events) and the insider documents (insider events) through the same
  `fetch_document`, so **by the code** it has been refusing them as well since NSE moved; its run
  records name it in `disclosures_failed` ("insider: not an NSE archive URL"). [inference from the
  code; production's event-feed records were not read]
- **Not proven:** that production's 341 failures of 28 Nov were this refusal (the run kept no
  cause, which is step 1). Every address NSE lists now fails that check, which gives exactly "0
  read, all failed, nothing logged". When NSE moved is not known; between the last full read and
  the run of 21 Nov.

**Fix by cause:** `https://nsearchives.nseindia.in/` is added to the allow-list. The certificate
also names `nsearchives.nse.in`; no list gives it, so it stays refused (the card: only NSE's own
hosts, and only as needed). Rewriting `.in` addresses to `.com` was the other option; not taken,
since the card asks for the allow-list and the listed address is what NSE serves.

## Step 1: the cause is kept [code]

- `services/data/fetchers/nse_disclosures.py`: `_ARCHIVES` holds the two hosts, each prefix
  ending at the host's `/`, so `https://nsearchives.nseindia.in.evil.com/`, `…in@evil.com/`,
  `…in:8443/` and `http://…` stay refused. `fetch_document`'s error now starts with its kind,
  then `: `: `refused` (not a string, or not on the two hosts; nothing is asked), `too large`
  (over 5,000,000 bytes), `request failed` (the client raised: its class and message, with the
  address removed). Each text names the document's file and the scheme and host (`_where`:
  `urlsplit(...).hostname`, so no user, password, port, folder or query). `document_error_kind`
  reads the kind back; any other text is `other`. A raising request still logs its own warning,
  as before.
- `core/discovery/insider.py`: `refresh_insider_trades` counts each document not read by kind
  (`failures`, e.g. `{"refused": 341}`) and keeps the first two texts of each kind
  (`failure_examples`); after the loop, **one** warning carries both. The summary is stored with
  the cache as before. `usable_insider_trades`'s reason names the counts when the cache has them:
  "insider_buying: 341 of 567 filings unread (341 refused)". A cache written before (no
  `failures`) keeps its old text. Nothing else changed: the signal is used only when every listed
  filing was read, as before.
- `core/discovery/__init__.py`: the weekly cycle's `insider_trades` line adds `failures` and
  `failure_examples`.
- **Documents:** KT section 4 (the two hosts) and section 8 (the failure counts and the reason);
  `CODEBASE.md` (both modules); the testing guide's new **06-U**, and FIX-036 in the section's
  related list. The architecture map's model and trees regenerated (`check.py`: match); no job,
  route, module or store was added, so the page is not rebuilt.

## Tests

`tests/unit/test_insider_fetch_fix036.py` (29 tests, with the parametrized cases). The expected
values are worked by hand from the card and the recorded fixture, not read back from the code:

- **The fixture** `tests/fixtures/company_events/nse_pit_list_20261128.json` is one real row of
  NSE's list of 28 Nov (STUDDS, appId 4766, as NSE sent it; no person in a list row), and
  `pit_studds_20261127.xml` its document with the person's name, the signatory's and the director
  identification number replaced. The row's address is on `.in`; the document parses to one
  promoter market purchase of 18,501 shares for Rs 75,77,632 on 25-26 Nov.
- **New host:** the document is fetched at its listed address, unchanged; one on `.com` still is;
  the real row read end to end nets STUDDS at +0.7577632 crore with nothing failed and no
  shareholding read (no promoter sale).
- **Foreign hosts refused, never asked** (15 addresses): another host, `.in`/`.com` followed by
  another domain, a user part, a port, a sub-domain of `nseindia.in`, `nsearchives.nse.in`,
  `nseindia.co`, `http://` on both hosts, a scheme-relative address, `file://`, empty, `None`, 7.
- **Each kind counted and named** (a fake NSE client: a refused address, a raising request, an
  oversized document): exact texts; a hostile address with a password, port, folder and query
  keeps only the file and host; a run of four filings gives `failed` 3, `{"refused": 1,
  "request failed": 1, "too large": 1}`, the three texts, one run warning ("3 of 4 new filing
  documents not read…"), the counts in the stored cache and the reason "insider_buying: 3 of 4
  filings unread (1 refused, 1 request failed, 1 too large)". Five refusals keep the first two
  texts. A capped read (over `insider_max_documents`) is unread but names no kind.
- **A partial read never ranks** (independent, through `run_screen`): with both filings read the
  composite is AAA .84375, BBB .65625, CCC .59375, DDD .40625 (worked in the test); with CCC's
  document failing in each of the three ways, `insider_buying` is in `dark_signals`, the reason
  names the kind, no net is stored and the composite is momentum alone (1, .75, .5, .25).
- `tests/unit/test_disclosures_pr011.py`: two assertions on the old texts now read the new ones
  (the feed's failed document: the exact `request failed` text; the PR-011 refusal test: kind
  `refused`).
- **Mutants** (each run against the two files, then restored; `cmp` against the saved copies):
  nine of nine caught: the old one-host allow-list; a loose "contains nsearchives.nseindia"
  check; prefixes without the trailing `/`; `netloc` in place of `hostname`; a partial read
  allowed to rank; no cap on examples; every failure counted as `refused`; no run warning; the
  address left in a request's text.

- Focused, on the final code: the new file and `test_disclosures_pr011.py`, with the event-feed,
  price-view and discovery-cycle files: 298 passed.
- Guards: `tools/architecture_map/model/check.py` match; `scripts/docs/check_kt_docs.py` errors
  []; `scripts/ci/check_watches.py` 38 open, each with its row; `check_broad_except.py` OK.
- **Full suite on `407d8e5`: PASS** through the memory guard (`scripts/ci/guarded_suite.py`,
  `.stockai` Python 3.13.5, hermetic), 20:25 to 20:46 IST: main step 8,268 passed, 5 skipped,
  1 xfailed, 0 failed (6m19s, peak anon 1,374 MB); browser step 61 passed (13m28s, peak anon
  2,003 MB); no process left behind. Anon 948 MB at the start.

## Self-review [code inspection; not the fresh review]

- **The next run's size.** The cache holds the filings read before 21 Nov that are still in the
  window. NSE listed 155 filings in the week to 28 Nov, so the first run after the deploy should
  find about 450 to 500 new ones (three weeks since the last full read), under
  `discovery.insider_max_documents` (600). If more, the rest wait a week and the signal stays dark
  one more Saturday, named as unread with no failure kind. About 0.5 s of NSE throttle a document:
  a few minutes, as PR-011's first run.
- **Per-document warnings stay.** A raising request still logs one warning each in
  `nse_disclosures`, as before; a run where NSE refuses every request would log up to 600 of them
  plus the run's one. Unchanged behaviour, left as it is; the run's warning is the one the card
  asks for.
- **What the texts can carry.** A refused address keeps only its file name (80 characters), scheme
  and host. A request's text is the client's message with the address removed; for NSE's client
  that is "503: Service Unavailable" or a timeout's text. No account, key or environment value
  enters either.
- **The event feed** gets the same allow-list: from the deploy it reads the held stocks' insider
  and shareholding documents again; nothing else of it changed. Its texts in
  `disclosures_failed` change form (`insider: refused: …`); no code reads them.
- **The 75% rule's shareholding read** uses NSE's API host, not the archive: unaffected.

## Review input

- Baseline `f9af8d1`, revision `407d8e5` (`story/FIX-036`, local only, one commit).
- `git diff f9af8d1 407d8e5 | sha256sum` =
  `49bb5066c1abb8c38602e5a03b5d4da1b294593df44e3b48f4a21aef0612ceb9` (12 files, +486 −25).
- Manifest [FIX-036-manifest.json](FIX-036-manifest.json) (12 files, git blob and SHA-256 per
  file): review-input SHA-256 `908c622de1249658374785bbfe75ba243ef92d5b989b447a2f76a2f7bf7579d4`;
  `kt_manifest.py verify … --rev 407d8e5`: mismatches [].

## Limits and what the reviewer should look at

- **The cause is measured on NSE's public list today, not on production's failed runs** (they kept
  no cause). The watch below confirms it on the first run after the deploy.
- **Adversarial checks suggested:** a listed address with different case (`HTTPS://`, upper-case
  host: refused today, as before); a `.in` address with a query or fragment; a list mixing the two
  hosts; a revision filing on `.in` whose original was read from `.com` (ids are NSE's `appId`,
  so the host does not change a filing's id); the feed's ownership event with one quarter on each
  host; a run capped at 600 with failures in the first 600.

## Production watch (proposed, added with acceptance)

`FIX-036-W1` (read-only): the first Saturday run after the deploy reads the new filings and does
not mark `insider_buying` dark (its cycle line: `failed` 0, `complete` true); or, if any failed,
its summary names the kind and first texts of each. Also read the event feed's `documents_failed`
on the first weekday after the deploy: no `refused` for an NSE archive document.
