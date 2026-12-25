# PR-008 — fresh review receipt

**Story:** [PR-008](../stories/PR-008.md): "Your stocks overnight" at the top of the morning brief.
Implementation receipt: [PR-008-implementation.md](PR-008-implementation.md).

**Review context: fresh session.** Autopilot session `1128-1733-p2` on the code-server, a new
conversation opened with "continue", Saturday 28 Nov 2026 from about 17:33 IST, outside the push
window. The implementing session (`1128-1646-p1`) had ended before this one started; its records
commit `13c43b7` was `main`'s newest commit. After a fetch, `origin/main` = `2b5cc4c` and `main` =
`13c43b7` (15 commits unpushed). Production was not read.

**Lane:** decision path, confirmed. Nothing here is read by a buy, sell, size or grade, but the
section ranks one account's holdings, watchlist and investment cases into that account's brief,
so it decides what each account can read of its own data and of no other's.

**Verdict: ACCEPTED** for `b4367a1`. Every acceptance criterion is met. No critical, high or
medium finding. Four low findings go to BACKLOG (B-73 to B-76). Merged into `main` as `1dcf716`.

## Review input, verified

| Check | Result |
| --- | --- |
| Branch | `story/PR-008` = `b4367a1`, one commit on `48b2727` |
| Diff digest | `git diff 48b2727 b4367a1 \| sha256sum` = `59018ebdb78529d9…`, the same as the implementation receipt |
| Manifest | `kt_manifest.py verify --rev b4367a1 PR-008-manifest.json`: 19 files, mismatches `[]`, review input `b87f66f9f423c852…` (the file on `main` hashes to the same) |
| Files | 19 files, +1,607 / −170, as the receipt says |
| Where it ran | the main checkout at `b4367a1` (code reading, focused tests, browser test, guards), then on `main` after the merge (reviewer cases, mutants, the full suite on the records) |
| Merge | `git merge-tree --write-tree main story/PR-008`: clean. `git diff b4367a1 1dcf716` touches only `docs/planning/` (PR-008's records from `48b2727` and `13c43b7`), so the merged code is byte-identical to the reviewed revision |

## Contract checked

**Who can read what, traced from the stores to every consumer.** For one account the section
reads: its own `portfolio.json` (`store.load()`, holdings and watchlist), its own last digest
(the weights' closes), its own last 5 briefs (`load_recent_briefs`, its own `briefs/` folder,
strictly before the day), and its own cases (`CaseStore(store.user_id)` in the same folder, then
`case.user_id == user_id`). Shared, by design: the event files (market facts, no user in them),
the feed's run log and the shelf's active ideas. The headline's lead is the account's own first
line; the narration's facts are built from that one brief (`_narration_facts`); the API route
reads the caller's own stored brief (`GET /delivery/brief/latest`, identity from the session);
`run_morning_brief` builds and delivers per account with that account's id. No path joins two
accounts.

**An event under the wrong company.** An event is read only from its symbol's file
(`EventStore.load`, the symbol checked by `valid_symbol`), kept only when its own `symbol` is the
file's (else counted `foreign`), and the store refuses to write another company's event into a
file (PR-006). A line's head, words, case clause and key all come from one event (the lead) of
one symbol. Whether the feed's classifier tagged a news article to the right company is PR-006's,
reviewed there.

**Freshness and repeats.** The floor is PR-003's (`_overnight_since`): the previous brief's day,
else the previous trading day, never more than 4 days back; an event dated after the brief's day
is left out. The feed runs Mon-Fri 08:15 and 18:30 IST on trading days and the brief Mon-Fri 08:50
on trading days, so between two briefs there is always one evening and one morning run. The
section is unavailable (and says why, never "no news") when the feed is off, its store cannot be
read, or no run started after the previous brief was built. The repeat key is the event's id, or
for a news article the (company, type, day) of a shown line, as R1 of the PR-003 review asked.

**Rendering.** Text, HTML and the in-app view follow `SECTION_ORDER`. Every event word reaches
the HTML through `_esc` (RV5: `<img src=x onerror=…>` is escaped) and the view through React text
nodes, with no raw-HTML sink in the new card. The narrate call has PR-007's own budget (400
tokens, 45 s, JSON mode, no retries), so its cost per call is PR-007's; its answer passes
PR-007's checks before it is shown.

## Independent adversarial cases

Reviewer cases: `analysis_data/pr008_review/test_rv_pr008.py` (ignored folder; how to run it is
in its docstring). Expected results worked out by hand from the fixtures.

| # | Case | Expected | Observed |
| --- | --- | --- | --- |
| RV1 | Two accounts hold the same stock, each with its own case; u2 also watches u1's larger holding | each sees its own clause and its own weights; u2's watched line has no clause; neither brief, HTML, API copy or headline holds the other's pillar or id | as expected |
| RV2 | A Monday 20:00 filing that the feed stores only at Tuesday 18:30 (NSE failed for it at 08:15) | shown on Wednesday, the first brief after it was stored | **never shown**: older than Wednesday's floor (`stale`). B-73 |
| RV3 | A filing shown Monday; a news article on the same results published Tuesday | not told again | **shown again** on Tuesday: another day is another key, as R1 asked. B-75 |
| RV4 | A holding the feed's run skipped (`identity_skipped`) | named as not read | **counted as "No news on your 2 holdings"**. B-74 |
| RV5 | An event whose words hold an HTML tag | escaped in the HTML brief | as expected |

**Reviewer mutants** (each applied to `brief.py` alone, the file restored after; `git diff` empty):

| Mutant | Story tests (28) | Reviewer cases |
| --- | --- | --- |
| M1: every account's cases read from u1's folder | pass | RV1 fails: u2 loses its own clause; the `case.user_id` check stops the leak |
| M2: M1, and the `case.user_id` check removed | **pass** | RV1 fails: u1's pillar and id in u2's brief |

So the code is right today, by two independent layers, but the story's tests do not pin the
case read where two accounts hold one stock (their two-account fixture holds different stocks).
B-76.

**The original defect.** Before PR-008 the brief had no company section at all (`your_stocks`
absent; the macro reviewer rates company news MEDIUM, so it never reached "Overnight"). Every
story test that reads `brief["your_stocks"]` fails on `48b2727`, and the browser test fails
against the old view (the implementation receipt ran it with `SA_FRONTEND_ROOT` at `48b2727`).

## Findings

| # | Severity | Where | Trigger | Observed / expected | Impact | Disposition |
| --- | --- | --- | --- | --- | --- | --- |
| L1 | low | `core/delivery/brief.py::_your_stocks`, the `day < floor` test | an event stored after the brief of the day after it was published (the morning run failed for that stock, or a news age read as an earlier day) | never shown / shown once, on the first brief after it was stored | the brief misses a company event; the exit rule and the case read the event store directly, so no buy, sell, size or grade misses it | BACKLOG B-73 |
| L2 | low | `_your_stocks`, `quiet` | a held stock the feed's run skipped (`identity_skipped`, `invalid_symbols`, over `events.max_symbols`) | counted in "No news on your N holdings" / named as not read | a "no news" sentence for a stock nobody looked at; the KT's "never no news when nothing was read" holds for the feed and the store, not for these | BACKLOG B-74 |
| L3 | low | `_company_repeat` | a news article on a shown line's company and type, published the next day | shown again / arguably the same story | a story can read twice on two mornings; R1's key, as the card asked; the owner's week of briefs (`PR-008-W1`) counts it | BACKLOG B-75 |
| L4 | low (tests) | `tests/unit/test_brief_your_stocks_pr008.py` | a change to `_case_store` or `_case_for` | mutant M2 passes the story's tests | none today (two layers hold); a later change could lose both unseen | BACKLOG B-76 |

Product readings, not findings: the headline's lead is the section's first line, so a holding's
medium item leads a shelf idea's high one (holdings first is the card's order); results due keep
the existing rule of 3 calendar days, not "3 sessions" as the card writes it (pre-existing, named
in the implementation receipt's limits; no wrong result is seen). The implementation receipt's
own limits (a news-only later stage the same day; one line for two filings of one type and day;
grounding checks a number, not its use; the narrate tier's cost unmeasured) stand as written.

## Commands and environment

Code-server, `.stockai` Python 3.13.5, hermetic suite (no network, no `.env`), Node with
Playwright's Chromium.

```
git diff 48b2727 b4367a1 | sha256sum
.stockai/bin/python scripts/docs/kt_manifest.py verify --rev b4367a1 <PR-008-manifest.json from main>
.stockai/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_brief_your_stocks_pr008.py \
  tests/unit/test_delivery_brief.py tests/unit/test_overnight_freshness_pr003.py \
  tests/unit/test_brief_earnings_watch_fix004.py tests/unit/test_sold_stock_leaves_review_fix028.py \
  tests/unit/test_delivery_api.py                      # 245 passed, 1 xfailed
node --test --test-name-pattern="Your stocks|Before the open|overnight market figure" \
  tests/frontend/no_invented_figures.test.mjs          # 3 passed (Chromium)
.stockai/bin/python scripts/docs/check_kt_docs.py      # errors []
.stockai/bin/python tools/architecture_map/model/check.py   # match
.stockai/bin/python scripts/ci/check_broad_except.py   # OK (136 grandfathered)
git merge-tree --write-tree main story/PR-008          # clean
# reviewer cases: copied into tests/unit/, run, removed   # 5 passed
.stockai/bin/python scripts/ci/guarded_suite.py        # the records, main checkout (below)
```

- **Full suite on the records** (the records commit's exact content in the main checkout before
  the commit; the memory guard): see "Full suite" below.

Not exercised: production (nothing read); a real narrate-model answer (the call is stubbed, as
the hermetic suite requires); a member's phone (guide 10-J is the owner's).

## Full suite

**PASS** on the records commit's exact content in the main checkout, before the commit (code
= `1dcf716` = `b4367a1`'s; the memory guard, `scripts/ci/guarded_suite.py`, `.stockai` Python
3.13.5, hermetic, 17:46-18:07 IST): main step 8,157 passed, 5 skipped, 1 xfailed, 0 failed (395 s,
peak anon 1,408 MB); browser step 61 passed (781 s, peak anon 1,948 MB); no process left behind;
anon back to 956 MB after it.

## Documentation

KT section 10 ("Delivery"), section 4's two lines, `PRODUCT_MAP.md`'s brief row and guide case
10-J describe the reviewed behaviour, read against the code. The architecture map's guard
matches. The PDF is not regenerated (AGENTS.md).

## Acceptance

| Criterion | Verdict |
| --- | --- |
| 10 holdings, 3 with events: those 3 first in materiality order, then "No news on your other 7 holdings" | met |
| An event shown in yesterday's brief is not shown again (R1: a later stage worded alike is shown) | met, on R1's key (L3 is its edge) |
| Only that user's holdings and watchlist (FIX-005); shelf ideas shared | met (RV1; L4 for the tests) |
| Event store empty or failing: the brief builds, the section said unavailable | met (L2 is its per-stock edge) |
| Text, HTML and the brief view show the same order | met (Python and Chromium on one fixture) |
| Headline leads with the top company item; narrate tier, grounding check, banned words | met |
| The 08:50 job end to end with transports blocked | met |

## Production

`production_verification`: **pending_deployment**. After the deploy: `PR-008-W1` (read-only, the
first five trading days of briefs after the deploy): each brief's `your_stocks` lines against
`GET /events/{symbol}`; no line repeated (and L3's count: a story told on two mornings); the
owner's and a member's briefs apart; `narration.source` and its rejections; any event stored
after its brief that no brief showed (L1); a held stock in the run's `identity_skipped` counted as
"no news" (L2). The owner's week of briefs is guide 10-J. Rollback: revert the merge, or
`delivery.brief_max_company_items: 0` for the lines alone.

## Decision

**Accepted** for `b4367a1`, merged as `1dcf716`. PR-008 is `done`; its production check
`PR-008-W1` is pending the deploy (the autopilot's push in the Sun 29 Nov 00:10 window, after its
suite). Follow-ups: BACKLOG B-73, B-74, B-75, B-76. Next ready card: PR-034.

## Production read, 25 Dec 2026 (B-307; read-only, CLAUDE.md section 9)

`PR-008-W1` **passed**, about 10:00 to 10:30 IST, autopilot 1225-0952-p15. The five briefs of 30 Nov to 4 Dec, both books: no event twice in a brief, no story on two mornings, the owner's lines are all holdings and the member's all shared shelf ideas, narration from the model with no rejection. Seen beside it, not a fail: of 76 medium or high events of held stocks stored in those five days, 44 were never a line in the owner's briefs to 10 Dec; a brief shows 8 and counted 36 more ('more') over the five. Which of the 44 are the cap and which are B-73 was not separated.
