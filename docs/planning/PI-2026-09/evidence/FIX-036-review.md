# FIX-036 — fresh-session review receipt

**Story:** [FIX-036](../stories/FIX-036.md): the screen reads insider buying again, and keeps why
a filing could not be read. Lane: **decision path** (the screen's cut decides what is dived and
bought). Implementation receipt: [FIX-036-implementation.md](FIX-036-implementation.md).

**Verdict: ACCEPTED** for revision `407d8e5`, merged into `main` as `92b50d6`. No critical, high
or medium finding; two low edges of the new failure texts go to BACKLOG **B-79**.

## Review context

- **Fresh session:** autopilot `1128-2048-p6`, code-server, Opus 5.5 at xhigh, Sat 28 Nov 2026
  from about 20:48 IST (outside a push window). It did not write the code; it read the card, the
  implementation receipt and the diff, not the implementing chat.
- **Production:** nothing read, pushed, deployed, run or sent. No NSE call was made (the cause
  is the implementer's public read; this review checks the code and the recorded fixture).

## Input verified

| What | Expected (implementation receipt) | Found |
|---|---|---|
| `story/FIX-036` | `407d8e5`, one commit on `f9af8d1` | `407d8e54892f…`, one commit |
| `git diff f9af8d1 407d8e5 \| sha256sum` | `49bb5066c1ab…ceb9` (12 files, +486 −25) | same |
| `kt_manifest.py verify FIX-036-manifest.json --rev 407d8e5` | review input `908c622d…`, 0 mismatches | 12 files, mismatches [], `908c622d…` |
| Drift since | `main` = `804c911` (records only) | the merge's diff from `804c911` is byte-identical to the reviewed diff |

## The contract checked

1. A document NSE lists on `https://nsearchives.nseindia.in/` is fetched at its listed address;
   one on `.com` still is; **no other host is ever asked** (the card: only NSE's own hosts).
2. A document not read is counted by kind (refused, too large, request failed) with its first
   texts, which name its file and host and nothing else of the account or the environment; the
   run logs one warning; the dark reason names the counts.
3. **A window with any unread filing never ranks** (the decision-path invariant): no
   `net_inr`, `insider_buying` in `dark_signals`, the composite without it.
4. Nothing else of the screen or the event feed changes.

## Adversarial trace: one listed filing from NSE's list to every consumer

**Input:** the recorded STUDDS row of 28 Nov (`appId` 4766, `xmlFileName` on `.in`) and its
document (a promoter's market purchase, 18,501 shares for Rs 75,77,632, 25-26 Nov).

1. `refresh_insider_trades` lists it (`insider_id` = `nsepit:4766`, by `appId`, so the host does
   not change a filing's identity) → `fetch_document`: `url.startswith(_ARCHIVES)`, each prefix
   ending at the host's `/` → `nse._req(url)` (the `nse` package over `requests`; a non-2xx raises
   `ConnectionError("<url> <code>: <reason>")`, which the new text strips of the URL).
2. `_entry` → `parse_pit_xml` → the cache line (no name kept); `counted_trades` (window by the
   last trade day) → `_nets` → `net_inr` STUDDS 7,577,632 → `net_by_symbol` 0.7577632 crore.
3. `usable_insider_trades` (complete, window at most 7 days old, not after the screen day) →
   `compute_signals` → `run_screen`'s composite → the screen's cut → the deep dives and the shelf.
   Worked independently in the implementer's test and re-derived here: with momentum (0.30) and
   insider buying (0.10) renormalised to 0.75/0.25 and both filings read, AAA .84375, BBB .65625,
   CCC .59375, DDD .40625; with CCC's document failing in any of the three ways, the composite is
   momentum alone (1, .75, .5, .25) and `insider_buying: 1 of 2 filings unread (1 <kind>)` is named.
4. **The second consumer, the daily event feed** (`core/events/feed.py:454` insider documents,
   `:506` shareholding XBRL): the same `fetch_document`, so from the deploy it reads held, watched
   and shelf stocks' insider and ownership documents again (it has refused every `.in` address
   since NSE moved; [inference from the code], production's feed records not read). Events are
   dated by NSE's dissemination time (`insider_event`, `published_at`). The first runs may store
   up to a week of them at once (`events.lookback_days` 7, at most 10 documents per stock a run).
   With `advisor.exit_rule: evidence` (config.yaml's default; production's value not read), a
   high-materiality negative one published within 5 sessions counts for `case_broken`
   (`exit_shadow.recent_negative_events`, `CASE_EVENT_SESSIONS` 5), as it would have if read on
   time; older ones count nothing. That is the design's own window, not a defect of this story;
   `FIX-036-W1` names any such late-stored event the exit review counted.
5. The discovery cycle's `insider_trades` line (log and job record only) gains `failures` and
   `failure_examples`; no screen, message or user reads them. The feed's `disclosures_failed`
   texts change form; no code matches on the old texts (`git grep`).

## Tests: would they fail for the original defect?

- **Run against the baseline code** (`f9af8d1`'s `nse_disclosures.py` and `insider.py` in a
  detached worktree, with a stub `document_error_kind`): 20 of the new file's tests fail,
  including the new-host read and the end-to-end net (the defect itself), the kind counts and
  the partial-read texts. The 13 foreign-host cases fail there on the text only: the baseline
  already refused them.
- **Expected values are independent:** the composites are worked by hand in the test's text
  (checked above); the end-to-end net is the fixture's own rupees; texts are written out.
- **Mocked boundary:** one fake NSE client behind the real fetchers (`_req` only), raising as the
  `nse` package does; transports are blocked by `tests/hermetic.py`. No real NSE, model, SMTP or
  push call.
- **Fixtures** (`nse_pit_list_20261128.json`, `pit_studds_20261127.xml`): the list row has no
  person; the document's person ("Promoter A"), signatory ("Signatory A") and director number
  (`00000000`) are replaced. The rest is the company's public filing.

## Reviewer cases (`analysis_data/fix036/review/test_rv_fix036.py`, ignored; 19 passed on `407d8e5`)

| Case | What | Result |
|---|---|---|
| RV1 | Upper-case scheme or host, `:443`, a user part, no trailing `/` | refused, never asked; **the kept text names the allowed host "is not NSE's archive"** (L1) |
| RV2 | `.in` with a query and fragment | asked as listed; a 503's text keeps neither |
| RV3 | A `requests`-style error quoting only the path | keeps NSE's public folder and file, no account or environment value, under 200 characters (as the old text did) |
| RV4 | One list mixing both hosts | both read; AAA 0.7577632, BBB 0.1 crore |
| RV5 | A revision on `.in` of an original read earlier from `.com` | the original is not asked again (same `appId`); the revision replaces its trade: 0.8 crore once, not the sum |
| RV6 | Shareholding quarters, one on each host | both asked |
| RV7 | Cap 3, five new filings, one refused among the first three | 2 read, 1 failed, 3 unread; dark, "3 of 5 filings unread (1 refused)" |
| RV8 | Hostile strings (bad IPv6, NUL, 10,000 characters, bytes, backslash, `#@`, zero-width space) | never raises; texts at most 200 characters; only the NUL address is on the prefix, asked, and fails as `request failed` |
| RV9 | `/@evil.com`, `//evil.com`, `/\@evil.com` after the host's `/` | `urllib3` parses the host as `nsearchives.nseindia.in` |

RV8's first run had one wrong expectation of mine (the NUL address passes the prefix, so it is
asked and fails as a request, not refused); corrected, the code unchanged.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | Low | `services/data/fetchers/nse_disclosures.py:111-128` (`_where`, the refusal) | `_where` keeps the host lower-cased and drops port and user (by design, for privacy). So an address refused for its **form** on an allowed host reads as if the host were foreign: `HTTPS://NSEARCHIVES.NSEINDIA.IN/…/IT_1.xml` or `https://nsearchives.nseindia.in:443/…` gives "refused: IT_1.xml on https://nsearchives.nseindia.in is not NSE's archive" (RV1). If NSE changes its address form again, the kept cause, the story's step 1, misleads. The signal stays dark and named either way. | BACKLOG **B-79** (1) |
| L2 | Low | `core/discovery/insider.py:226` (the run's warning) | "N of M new filing documents not read" counts only the documents asked this run: over `insider_max_documents` (600), "10 of 600" while 110 are unread. The summary's `unread` and the dark reason ("110 of … filings unread (10 refused)") are right. | BACKLOG **B-79** (2) |
| O1 | Observation | `nse_disclosures.py:136` | The receipt's "the address removed" holds for the `nse` client's own `ConnectionError` (it embeds the whole URL); a `requests` error (DNS, refused connection) quotes the path, which stays (RV3). NSE's public folder and file only; the old text kept the same and more. | none |

Neither finding changes a buy, sell, size or grade: both are words of a diagnostic.

## Commands and environment

- Detached worktree of `407d8e5` (scratchpad), `.stockai` Python 3.13.5, hermetic.
- `pytest -q tests/unit/test_insider_fetch_fix036.py tests/unit/test_disclosures_pr011.py`:
  **137 passed**. The same file on the baseline code: 20 failed (above). Reviewer cases: **19
  passed**.
- On the merge `92b50d6`: `tools/architecture_map/model/check.py` match;
  `scripts/docs/check_kt_docs.py` errors []; `scripts/ci/check_broad_except.py` OK;
  `scripts/ci/check_watches.py` with `FIX-036-W1` added: 39 open, each with its row.
- **Full suite** on the merge with these records (the records commit's tree), through the memory
  guard (`scripts/ci/guarded_suite.py`, hermetic), 20:57 to 21:18 IST: **PASS**. Main step 8,268
  passed, 5 skipped, 1 xfailed, 0 failed (420 s, peak anon 1,403 MB); browser step 61 passed
  (804 s, peak anon 1,881 MB); no process left behind. Anon 983 MB at the start.
- **Not exercised:** a real NSE request (the implementer's public read of 28 Nov stands); the
  event feed's ownership path end to end on `.in` (its fetch gate is RV6; the rest of the path is
  unchanged); production's `advisor.exit_rule` value.

## Acceptance checklist

- [x] A failed fetch's kind and first texts are kept (refused, raising, oversized; each counted
  and named).
- [x] A foreign host is still refused, and never asked.
- [x] A window with any unread filing leaves the signal dark (independent `run_screen` test, RV7).
- [x] The new address form is tested from a real list, saved as a fixture without private data.
- [x] Fresh-session review (this receipt).
- [ ] The card's step 3, the next Saturday screen: **`FIX-036-W1`**, after the deploy.

## Production

`production_verification`: **pending_deployment** (not deployed; `main` waits for a push window).
`FIX-036-W1` (STATE row and `config/milestones.yaml` entry, added with this acceptance): the first
Saturday discovery run after the deploy shows `insider_trades.failed` 0 and `complete` true and
`insider_buying` not dark, or, if any failed, its `failures` and `failure_examples` name each
kind (a refused address on an allowed host is B-79's trigger); and on the first weekday after the
deploy, the event feed's `disclosures_failed` names no `refused` NSE archive document, and any
insider or ownership event stored more than a day after its `published_at` that the exit review
counted is named.

BACKLOG B-69 is closed by this acceptance.

**`FIX-036-W1` passed.** Read 22 Dec 2026 (autopilot 1222-0702-p7, read-only): the run of 5 Dec listed 629 filings, read 102 now, 0 unread, 0 failed, complete; the screens of 1 and 4 Dec do not name insider_buying as dark. Event feed 30 Nov to 11 Dec, 20 runs: disclosures_failed empty, 0 documents failed. Late-stored insider events: KPITTECH, SOUTHBANK, ASAHIINDIA (low, neutral), DIVISLAB (medium, negative): none counted by the exit review. The screens of 11 and 18 Dec are dark for another reason: NSE's list itself was
unreadable ([FIX-070](FIX-070.md)).
