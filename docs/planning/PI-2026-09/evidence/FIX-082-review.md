# FIX-082: fresh-session review

**Verdict: accepted at `c07d12a1`, to be merged only together with FIX-092.** No finding blocks it, and no code or test was changed. One condition: FIX-092's final commit, which must hold
`c07d12a1`, is accepted by its own fresh review and passes the full suite. Until then this story is `blocked` in STATE and `main` does not hold it. Reviewed by autopilot
`1227-0534-p37` (Opus 5.6 at xhigh, 27 Dec 2026), a **fresh session** that built none of it. An earlier fresh review (`1227-0513-p36`) was cut off before its verdict, having run nothing; this one
read the change again, ran the checks that one had written, and answers its leads below. Lane: decision path (what is sold).

**Closed:** the condition was met and it was merged with FIX-092 as `1ab943da`, as the next lines ask. With FIX-092's acceptance: merge `story/FIX-092` into `main` (it brings this story in), then `.stockai/bin/python analysis_data/fix082/rev/acc082.py <merge hash>` writes this
story's records (STATE, the watch, the receipts); HANDOFF by hand. If FIX-092 is refused, this story waits for its next commit: alone it lets loose labels sell (lead 1).

## Input verified

- The story as built: `git diff b57e236c..7eeb8688`, 16 files, +295 −50, sha256 `1f900e3e257ebf80…`, as the receipt says.
- `main` with FIX-080, FIX-081 and FIX-093 was merged in as `c07d12a1`, the reviewed commit. Only the four generated map files conflicted; the map and both pages were made again. The story's lines
  under `core/` are the same before and after (compared by hash). `git diff main...story/FIX-082`: 16 files, +295 −50, sha256 `8ede40b724984ba5…`.
- Read in full: the diff but the generated files; `recent_negative_events`, `exit_evidence`, `EvidenceReader`, `case_broken_reasons`, `case_broken_fires`; the calendar's functions and `sessions_held`;
  every reader of stored events and of the two event lists; the screen's words; KT, M5, M7, the guide's case 07-AM and the Atlas texts. Not read: `model.json` and the two pages; their generator and
  guards were run.

## What was checked, and how

Own cases (`analysis_data/fix082/rev/`, git-ignored, not committed), written by p36 and first run here:

- **A holding's first three weeks, day by day,** through the real pipeline, autopilot, ledger and an event store on disk. Bought 5 Oct, the auditor resigns on 7 Oct (session 2). The branch holds on
  sessions 1 to 9 and sells all 10 shares on 19 Oct (session 10). `main`'s code stops counting the filing after 13 Oct and never sells.
- **What must sell nothing, does not:** a news article, a neutral transfer (FIX-081), a medium event, and filings from before the buy's close.
- **A first look on session 12** sells once. A stock sold and bought again does not carry the old holding's news. Lots merged on another day (FIX-077) keep one clock, the holding's own buy day.
- **3,000 random buys and filings over 11 months,** 99,000 reviews, seven lengths of the wait, weekend buys included, against the rule restated as session numbers: no difference.
- **The screen's words:** on session 9 the row names the news and says such reasons count only after 10 trading days; on session 10 the sale names it.
- **On `main`'s code** the five cases that need the kept news fail, and the two controls pass.
- **12 faults planted one at a time in copies,** chosen apart from the builder's 13: 11 caught by the story's own file; the twelfth (another company's event counts), not in this story's lines, by
  `test_exit_evidence_pr009.py`.

## The earlier review's leads

| # | Lead | Answer |
|---|---|---|
| 1 | It must not reach `main` before FIX-092 | Confirmed: it widens what may sell, and 21 of the 23 filings stored so far become watch items only under FIX-092. The runner pushes what `main` holds, so the two are merged as one |
| 2 | No full suite of its own | Decided so: the commit that reaches `main` is FIX-092's, and its suite runs both stories' code and tests. A suite here would test a state that is never live |
| 3 | A buy never reads stored filings | Confirmed by the list of readers: discovery and the autopilot's buys do not open the event store. So before this story too; low; BACKLOG B-387 |
| 4 | 5 closes from session 10, or session 10 alone | 5 is right: a missed review, or a day FIX-075 leaves the stock alone, would lose the news again. When session 10 is reviewed the two readings sell on the same day |

## Findings

| Severity | Finding | Disposition |
|---|---|---|
| Low | A stock can be bought on a day its bad news is already stored (the review buys at the previous session's close), and is now sold for it at session 10 | [BACKLOG](../BACKLOG.md) B-387 |
| Note | The resume file's watch looked for the filing in `event_ids`; under FIX-092 most are in `watch_event_ids` | The watch below reads both |

## Commands and results

`bash analysis_data/fix082/rev/go.sh`, 05:52 to 05:55 IST, on `c07d12a1`: own cases 7 passed; on `main`'s code 5 failed, as they must, and 2 passed; the story's file and the exit rule's, the events',
the cases', the brief's, FIX-075's, FIX-077's, FIX-081's and the map's tests 723 and 538 passed; the eight guards pass; proof: "1 fix(es) … 0 not proven" (fails without the fix, 28 passed with it).
M5's and M7's line references into `exit_shadow.py` point to the lines they name.

**Not exercised:** the full suite (lead 2); production (the builder's reads of 25 and 26 Dec stand).

## Production verification (once live)

Watch `FIX-082-W1`, read-only, first look Sun 31 Jan 2027, deadline Wed 31 Mar 2027 (5 such filings in the 45 positions held to session 10 up to 25 Dec): for the first holding of the main book with a
high negative NSE filing published in its sessions 1 to 5 after the deploy, the filing's id is in `event_ids` or `watch_event_ids` of every `exit_shadow.jsonl` row from then to session 10. If it is in
`event_ids` on session 10, that review, or the next one that could act, sells with `case_broken`. None by the deadline: close on the tests. Fail: a FIX card.
