# PR-008 — implementation receipt

**Story:** [PR-008](../stories/PR-008.md): "Your stocks overnight" at the top of the morning brief.
Source: section 6 of the product results review of 11 Oct 2026. Profit-path step: **hold** (what
happened to the companies the account holds, read beside each holding's own case, every
morning). Nothing here is read by a buy, sell, size or grade.

**Lane: decision path** (the card's own lane, named 28 Nov by autopilot `1128-0121-p6`): it ranks
an account's own holdings and watchlist into that account's brief, so it decides what one account
can read of its data and of no other's (AGENTS.md step 4). **Status after this phase:
`review_required`.** The next fresh conversation performs the hard review from `REVIEW.md`; this
phase's self-review does not count as it.

## Phase

- **Implementation** (autopilot `1128-1646-p1`, code-server, Opus 5.5 at xhigh, Sat 28 Nov 2026
  from about 16:46 IST, outside a push window). Selected as the owner's order of 28 Nov names it
  (CLAUDE.md section 9, item 5: PR-008 and the planned queue until `PR-043-W2` is read);
  dependencies PR-003 and PR-006 done.
- **Baseline `48b2727`** (`main`: the records commit that marked PR-008 in progress, on
  `4bd57fc`). **Revision for review: `b4367a1`** on `story/PR-008`, one commit. Only a fresh
  review's acceptance merges it into `main`.
- Production: nothing read, pushed, deployed, run or sent. The records commit on `main` is
  documentation only.

## What changed

**The section** (`core/delivery/brief.py::_your_stocks`, called by `build_morning_brief`):

- Which stocks: the account's holdings (its own `portfolio.json`), then its watchlist, then the
  shelf's active ideas (shared market facts). A stock in two groups counts in the first.
- Which events: the company events (PR-006, `data/events/<SYMBOL>.jsonl`) published on or after
  the PR-003 floor (the previous brief's day; the previous trading day for a first brief; never
  more than 4 days back) and not after the brief's day. An event with no publication date, a
  routine one (`low`, below `delivery.brief_company_min_materiality: medium`) or one filed in
  another company's file (its `symbol` is not the file's) takes no line and is counted.
- Not again: an event shown in one of the account's last 5 briefs is not shown again. The key is
  the event's identity, never its words (PR-003 review, finding R1): its id, or, for a news
  article, the (company, type, day) of a shown line. A filing is never hidden by another one; a
  later stage worded alike has another id and another day, so it is shown.
- One line per company, type and day, led by the most material, a filing before news, the
  newest; `related` counts the others and `event_key.ids` keeps every id the line stands for.
- Order: holdings, watchlist, shelf; within each, materiality (high, medium), then the holding's
  share of the book (shares x the digest's close, else cost), then the newest. At most
  `delivery.brief_max_company_items: 8` lines; the rest are counted ("2 more company items are
  not shown.").
- The case clause, holdings only, written by code from the account's own newest case of its
  latest-bought lot (PR-005): "Against the case: <pillar>" when the case records the event as
  challenging that pillar, or the event is negative, medium or high, and in a category the pillar
  watches (results test every pillar); "Bears on the case: <pillar>" for any other event in such
  a category; nothing otherwise. A pillar with a banned word gives no clause.
- The notes: "No news on your other 7 holdings." (holdings with no line, unread ones excluded),
  the lines over the cap, the stocks whose file could not be read, a partial feed run.
- Unavailable, and why, never "no news": the feed off (`events.enabled`), its store unreadable,
  no feed run since the previous brief, or every run since it failed. A run counts only when it
  started after the previous brief was built (`generated_at`) and on or after the floor.
- The results due (`earnings_soon`, unchanged: calendar days <= 3) follow the notes, inside the
  section.

**The headline and the narration.** The headline opens with the top company line, written by
code (`_lead_sentence`), so no model can drop or move it. One call to `advisor.narrate_model`
(PR-007's tier; it was `LLM_MODEL_BULK`) writes the rest and the market-news notes, from
`_narration_facts`: the account's portfolio line, flags and company lines, the market mood in
plain words (never the code), the market news, results due and new ideas. `_check_narration`
applies PR-007's checks (`banned_in`, `ungrounded`, `ungrounded_words`) plus at most 3
sentences, 600 characters and no "advice". A failing summary gives way to the fallback text,
which now names the mood in plain words ("Market mood: Cautious."); a failing note is blanked.
`brief["narration"]` records the model and any rejection.

**One order** (`SECTION_ORDER`): headline and portfolio, Your stocks, Needs attention, Before
the open, Market news (was "Overnight — high-impact news"), Market conditions, ideas, IPOs,
lock-ins. Text and HTML moved Market conditions after the market news; the in-app view
(`brief-view.jsx`) gained the open "Your stocks" card, lost its "Earnings this week" fold and
moved Market conditions before the ideas. `enrich_brief_for_api` sends each line's `head` and
the `notes`, the server's sentences, so the view translates nothing. Service worker `v14`.

**Settings:** `delivery.brief_max_company_items: 8` (0 removes the lines, keeps the results
due) and `delivery.brief_company_min_materiality: medium`, in `config.yaml` and `base.py`.

## Acceptance criteria

| Criterion | Result | Test |
|---|---|---|
| 10 holdings, 3 with events: those 3 first in materiality order, then "No news on your other 7 holdings" | met: H05 (high, 17% of the book), H07 (high, 8%), H03 (medium, 25%), then the note, in the text and the HTML | `test_ten_holdings_three_with_news_lists_them_first_then_the_other_seven` |
| An event shown in yesterday's brief is not shown again | met: the shown filing and another outlet's copy are not shown; a new filing on the same results is | `test_an_event_shown_yesterday_is_not_shown_again_but_a_new_filing_is` |
| R1: a later stage worded alike is shown | met: "proposes" Monday, "declares" Wednesday; the test first proves PR-003's headline rule would call it a repeat | `test_a_later_stage_worded_alike_is_shown` |
| Only that user's holdings and watchlist (FIX-005); shelf ideas shared | met: two users, each brief, its HTML, its API copy and its narration prompt hold no stock or case of the other | `test_a_user_sees_only_their_own_holdings_watchlist_and_case`, `test_the_0850_job_end_to_end_for_two_users` |
| Event store empty or failing: the brief builds, the section said unavailable | met: empty, raising, feed off, every run failed, only a run before the last brief; one unreadable stock named | `test_with_the_event_store_empty_or_failing_...` (5 cases), `test_one_unreadable_stock_is_named_...` |
| Text, HTML and the view show the same order | met: one fixture file (`tests/fixtures/pr008_brief.json`) rendered as text and HTML in Python and as the view in Chromium | `test_text_and_html_show_every_section_in_one_order`, `test_the_view_fixture_is_what_the_server_sends`, browser test `the brief opens with "Your stocks", then the market, ...` |
| The headline names the most material company item first; narrate tier, grounding check, banned words | met: 7 answers, 1 kept, 6 rejected (a code, "market regime", an ungrounded 12%, "seven", "advice", 4 sentences); the call goes to `advisor.narrate_model`; a note with an ungrounded figure is blanked | `test_the_narration_is_checked_...` (7 cases), `test_the_narration_runs_on_the_narrate_model_with_the_facts` |
| The 08:50 job end to end, transports blocked | met: two users delivered, each its own stocks and the shelf's; the next day nothing repeats and "No news on your 1 holding." | `test_the_0850_job_end_to_end_for_two_users` |

**The card's hard-review questions, as built.** *Can a member see another member's holdings
through the ranking or the headline?* The symbols come only from `store.load()` of the account's
own `PortfolioStore` and the shared shelf; the weights from that account's digest; the cases
from `CaseStore(store.user_id)` in the same folder, with a `case.user_id` check; the headline's
lead is the account's own first line, and the narration's facts are built from that brief only.
The browser and API copies are that account's stored brief (`GET /delivery/brief/latest` reads
the caller's own). *Can an event appear under the wrong company?* An event is read only from its
symbol's file and shown only when its own `symbol` equals the file's (`foreign` counts the
rest), the store refuses to write another company's event into a file (PR-006), and a line's
head, words and key come from one event.

## Tests and checks

Environment: code-server, `.stockai` Python 3.13.5, hermetic suite (no network, no `.env`),
Node with Playwright's Chromium.

- New: `tests/unit/test_brief_your_stocks_pr008.py`, 28 tests, expected results worked out by
  hand from the fixtures (`.stockai/bin/python -m pytest -q -p no:cacheprovider
  tests/unit/test_brief_your_stocks_pr008.py`: 28 passed).
- Mutants (each applied to `brief.py` alone, the file restored after): 12 of 12 caught: no
  repeat check; filings hidden like news; weight ascending; groups not first; no feed check;
  stale events kept; a foreign event kept; no lead sentence; no narration check; routine events
  shown; any negative event "against" whatever its materiality; the cap ignored.
- Updated deliberately: `tests/unit/test_delivery_brief.py`'s two title tests (the new names,
  the order, the old names gone).
- Existing brief tests: `test_delivery_brief.py`, `test_overnight_freshness_pr003.py`,
  `test_brief_earnings_watch_fix004.py`, `test_sold_stock_leaves_review_fix028.py`,
  `test_delivery_api.py`: 217 passed, 1 xfailed (unchanged).
- Browser: `node --test --test-name-pattern="Your stocks|Before the open|overnight market figure"
  tests/frontend/no_invented_figures.test.mjs`: 3 passed. Against the old view
  (`SA_FRONTEND_ROOT` = `48b2727`'s `src/frontend/prototypes`): the new test fails ("/Your
  stocks/i missing").
- Guards: `scripts/docs/check_kt_docs.py` errors `[]` (the PDF older than its source, not
  required, AGENTS.md); `tools/architecture_map/model/check.py` match;
  `scripts/ci/check_broad_except.py` OK (two old silent swallows in `brief.py` removed, the
  baseline down to 136).
- Full suite: **`b4367a1`: PASS** through the memory guard (`scripts/ci/guarded_suite.py`, `.stockai`
  Python 3.13.5, hermetic, 17:11-17:30 IST): main step 8,157 passed, 5 skipped, 1 xfailed, 0
  failed (6m29s, peak anon 1,410 MB); browser step 61 passed (12m55s, peak 1,994 MB); no process
  left behind.

## Documentation

- KT section 10, "Delivery": the section, the repeat key, the unavailable rule, the narration and
  its checks, the one order; the "Planned" line removed. Section 4: the brief reads the feed, and
  several outlets' copies are one line. `docs/PRODUCT_MAP.md`'s brief row.
- `docs/TEAM_TESTING_GUIDE.md` HT-10, new case **10-J** (five trading days, two accounts).
- The architecture map: M9.1's logic and settings, the events and cases stores read by M9.1, the
  flow M7 to M9; `model.json`, `TREES.md` and the page rebuilt.
- Not regenerated: `docs/StockAgent-Three-Loops.pdf` (AGENTS.md).

## Open limitations (for the review)

- A news article on the same company, type and day as a shown line is hidden even when it
  reports a later stage that no filing carries that day (a plan in the morning, its completion
  in the evening, both only in news). Filings show every stage.
- Two different filings of one company, type and day share one line; the line shows the lead's
  words and "+N related", not the others'.
- The grounding check proves each number is a fact's, not that the sentence uses it truthfully;
  the market news numbering ("1.") is among the facts.
- Results due keep the existing calendar-day rule (within 3 days), not "3 sessions" as the card
  writes it; a pre-existing rule, unchanged here.
- The narration moves from the bulk tier to the reasoning tier: one call per account per trading
  day, as the card asks; its cost and latency in production are not measured.
- A holding's weight uses the last digest's close (the previous 16:30 review), else its cost.

## Rollout and rollback

Visible from the first 08:50 brief after the merge's deploy. Proposed production check
(`PR-008-W1`, read-only, from the first five trading days after the deploy): each brief's
`your_stocks` lines against `GET /events/{symbol}`, no line repeated, the owner's and a member's
briefs apart, `narration.source` and its rejections; the owner compares a week of briefs (guide
10-J). Rollback: revert the merge, or `delivery.brief_max_company_items: 0` for the lines alone.

## Review input

- `git diff 48b2727 b4367a1 | sha256sum` =
  `59018ebdb78529d96dcf27c9661d4fbc93fdd3e43ba8deac52eb2c7ac96b47f7`
- Manifest [PR-008-manifest.json](PR-008-manifest.json) (19 files; `kt_manifest.py verify
  --rev b4367a1`: mismatches `[]`), its digest
  `b87f66f9f423c852021f084e21a6606bc3bc2b52d1c7300f7eb492e68037d53d`.
