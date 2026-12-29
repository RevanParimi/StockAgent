# PR-010 receipt: four member screens, plain words, written cases

Autopilot phase `1207-0038-p4` (Sonnet, code-server, from 00:38 IST Mon 7 Dec 2026), handed over
at its context budget (TOKEN-2) with the code **uncommitted on `main`'s working tree**. Base
`3249b65`. **Lane: light** (screens; no route, guard, setting or stored file changes; the only
Python edit is one chat-seed string in `ui_data.py`). Profit-path step: **measure**.

## Built (all in the tree, nothing committed)

- **Ideas screen** (`ideas.jsx`, new): reads `GET /discovery/shelf`; lists active ideas whose
  band and model verdict are both BUY or STRONG BUY (the rule every buy door applies), most
  confident first: "Our view: Buy · confidence N%", the thesis (cut mid-word ends with "…"),
  "Price we would pay: up to ₹entry_high (the planned range ...)" or "not set yet", "We drop it
  if it closes at or below ₹invalidation" or "no price line set yet", "Last researched", "Ask
  why" (opens the chat). An answer with no `ideas` list or a failed request says "Ideas are
  unavailable right now" (never "no ideas"); `?demo=1` shows the same. Display only: no write.
  Wired in `index.html` (`saShownScreen`, render, script tag), `home.jsx` nav (Today, Portfolio,
  Ideas, Ask; phone bottom bar and menu follow), `sw.js` (v15, `/ideas.jsx` in the shell list).
- **Plain words:** `window.saPlainWords` (`data.jsx`) rewords stored audit text on screen
  (verdict to view, "analysis verdict" to "our view", conviction to confidence, regime to market
  mood, shelf to ideas); used for reasons, rule notes, deployment record lines, learnings cards
  and theses. Fixed labels: "Our view" (holdings column, Today table), "Confidence drivers",
  "Recent changes of view", "No changes of view since ...", "most confident first", "market mood:
  Steady" (the deployment line, words from `core/delivery/brief.py` `_REGIME_PLAIN`), weekly
  "Ideas · underweight sectors", sign-in "1 view", the chat seed and the Ask-why question ("Why did
  our view of X change ..."). The stored text is unchanged.
- **Written case per holding:** a row under each holding whose digest row has `plain` (PR-007):
  Why, What would change our mind, What happens next (`.sa-holding-case`); none if no `plain`.
- **Scorecard sign (PR-002 F3):** a check with "too few to judge" reads "– Too few to judge: ..."
  (neutral), only a clear check keeps "✓".
- Docs: PRODUCT_MAP, TECHNICAL_DESIGN (Screens, three lists), UI_SPEC, TEAM_TESTING_GUIDE (new
  case 11-R). Architecture map regenerated; both pages rebuilt.
- Tests: `tests/frontend/member_screens.test.mjs` (nav with Ideas on desktop, phone and owner;
  Ideas content, empty, down, odd answer, phone and Ask why; no internal word on every member
  screen; old-scripts renders also over `3249b65`), `no_invented_figures.test.mjs` (holding case;
  no internal word with every fold open; changed wording).

## Checked so far

- `member_screens.test.mjs`: 14 of 14 passed. `no_invented_figures.test.mjs`: after wording
  fixes the 4 failing cases and the new ones passed by name (6); the whole file was not run again
  after the last fixes. `check_broad_except`: OK. Not run: the old-code failing check of the new
  tests, the responsive audit (needs the seeded dev server), the guarded full suite.
- **Opus check of Sonnet's code: done on this diff (base `3249b65`, uncommitted tree)**; findings below. Any code change after it needs the check again on the change.

## Left to do (the next session, in this order)

1. Fix the Opus findings below (F1 to F5 before commit; F6 to F14 fix if cheap, else BACKLOG).
2. `git diff HEAD --stat`; run `npm run test:frontend:screens`, then the guarded suite
   (`.stockai/bin/python scripts/ci/guarded_suite.py`, background) and the guards; the responsive
   audit if the dev server can be seeded (`scripts/ui_responsive_audit.mjs`, `ideas` is in its list).
3. Not done by choice: the SA-051 hero's mixed moments (stocks at the valuation, cash live):
   the figures come from `/portfolio/performance`; label or fix on the server: add as BACKLOG
   B-217 (low: a display of money already right per field, no buy, sell, size or grade moves).
4. Commit once to `main` (code and records), STATE (`status` done, receipt, `PR-010-W1` row in
   STATE and `config/milestones.yaml`, owner's walk-through guide 11-R), HANDOFF, SESSION_LOG.
   Push waits for the window.

Uncommitted (branch `main`, base `3249b65`): `src/frontend/prototypes/{ideas.jsx (new),index.html,
sw.js,home.jsx,portfolio.jsx,weekly-view.jsx,auth.jsx,data.jsx}`, `services/api/routes/ui_data.py`,
`scripts/ui_responsive_audit.mjs`, `tests/frontend/{member_screens,no_invented_figures}.test.mjs`,
`docs/{PRODUCT_MAP,TECHNICAL_DESIGN,TEAM_TESTING_GUIDE}.md`, `src/frontend/UI_SPEC.md`,
`docs/architecture-map/{model.json,TREES.md,index.html,atlas.html}` and this receipt.

## Opus check

Verdict: **accept with fixes**; nothing critical or high. It ran `member_screens` 14 of 14 and 10
changed or new cases of `no_invented_figures` 10 of 10, and found no write route or guard changed.
Findings (the reviewer's numbering):

- **F1 medium:** Ideas says "We drop it if it closes at or below ₹X"; no code drops the idea.
  `sizing.entry_check` only refuses that day's buy (outcome `invalidated`, `autopilot.py:581`); it is
  bought later once the close is back above the line. Reword ("We do not buy it at or below ₹X") on
  the screen, the page intro, TECHNICAL_DESIGN, PRODUCT_MAP, guide 11-R and the receipt text above.
- **F2 medium:** acceptance criterion unmet: server text still shows internal words on Today:
  Weekly ("Shelf ideas against the Nifty after they were shelved", `results.py:1220,1228`; "Conviction
  check", `results.py:1376`, `audit/ideas.py:466-497`) and Brief "Your stocks" ("(shelf idea)",
  `brief.py:661,994,1632`). Fix on the server strings (the email shares them) or pass `l.label`,
  `l.text` (`weekly-view.jsx` WVScorecard) and `it.head` (`brief-view.jsx:176`) through `saPlainWords`.
- **F3 medium:** the member "no internal word" test scans mostly "unavailable" cards (`liveApi()`
  answers no `/delivery/*` or `/portfolio*`); the Portfolio scan runs as the owner. Give the member
  run real delivery and portfolio data (a scorecard with `idea_quality` and `conviction_check`, a brief
  item with group `shelf`, digest rows with `plain`).
- **F4 medium:** the scorecard sign has no test: `SCORECARD` (`no_invented_figures.test.mjs:745`) has
  only a `clear` check. Add a `not_enough` line; assert "– Too few to judge", no tick.
- **F5 medium:** the holding "case" shown is the daily review's sentences (PR-007), not PR-005's case
  (`one_line`, `invalidation`, `watch_next` from `GET /portfolio/cases`, `portfolio_api.py:241`).
  A HOLD's "Why" reads "none of our selling rules has been met". Show PR-005's fields, with the
  review's words as labelled fallback, or record the departure from the card as a decision.
- **F6 low:** `saPlainWords` garbles: "shelf idea" gives "ideas idea", "the shelf's" "the ideas's"
  (`sizing.py:225` text reaches the trade history). Replace specific phrases first, then `shelf`; add a
  direct unit test of the function; "shelving" and "verdictless" are missed.
- **F7 low:** "As recorded:" lines now show reworded text; relabel or show stored text to the owner only.
- **F8 low:** the Ideas filter matches exact strings; buy doors normalise (`band_verdict`,
  `plain_verdict`); normalise in `ideasToShow` (latent: all 39 active ideas standard on 28 Nov).
- **F9 low:** the list includes ideas a buy door refuses (already held, dive over 30 days, gate,
  unnamed sector); soften the copy or mark held stocks.
- **F10 low:** demo mode says "The server did not answer" (untrue; "Try again" does nothing).
- **F11 low:** the holding case row looks detached (row borders; `.holdings-table-scroll td` padding
  `!important` on phones; hover on the first row only).
- **F12 low:** reasons still say "market mood MACRO_CRISIS" / "NORMAL"; map the codes via `PF_MOOD`.
- **F13 low:** no one-line meanings for BUY, HOLD, SELL, ADD, TRIM, EXIT, SWITCH (card: "each with a
  one-line meaning").
- **F14 low:** "List updated" date can be a day early (UTC date part); format in Asia/Kolkata.
- **F15 info:** PRODUCT_MAP and TECHNICAL_DESIGN list PR-010 as Done and repeat F1 and F2's claims;
  fix them with the code; keep STATE `todo` until the commit.

The reviewer's scratch probe: `/tmp/claude-1000/s/325997086733/scratchpad/probe/probe.mjs` (may be gone).


## Second session: the fixes (autopilot `1207-0106-p5`, Sonnet 5.5, from 01:06 IST Mon 7 Dec 2026)

Built across two sessions (`1207-0038-p4` built it and had its first Opus check; this one fixed the
findings, had them checked again, ran the suite and committed). F1 to F6, F8, F10, F12, F14 fixed;
then a second Opus check (below) found R1 to R11, fixed here except R11.

- **F1/R7** Ideas reads "We do not buy it at or below: a close of ₹X or lower (a line set from its usual
  price swings when it was researched)"; the intro says an idea can still be passed over on the day. The
  Weekly Ideas fold says "not bought at or below X" (was "invalid below"). Docs reworded.
- **F2/R1** the weekly scorecard and switch text, the brief's "Your stocks", "Needs attention" and ideas
  lines, and the digest's reasons pass through `saPlainWords` (the server's strings and the email are
  unchanged). News (`it.what`) is not reworded. **F3** the member "no internal word" test serves real
  weekly, brief, digest, portfolio answers with the stored internal words (`WORDY`, an unworded digest row,
  an advisor flag, a discovery add, a switch suggestion and candidate) and opens every fold and detail.
  **F4** a `not_enough` check reads "– Too few to judge" (test).
- **F5, R3-R6** each holding's case: why and "what would change our mind" from the investment case
  (`GET /portfolio/cases`), only the case of this buy date (`opened_on` = `buy_date`), the price line only
  while no split or bonus has changed the price basis (raw `avg_buy_price` = `adj_avg_price`; the line is in
  the buy day's rupees); "what happens next" is the review's, the case's `watch_next` only where the review
  has none (it was written at the buy); a caption says whether the case was written when we bought it or
  after, and whether the review filled a part. A failing `/portfolio/cases` changes nothing else.
- **F6, F12, R2, R8** `saPlainWords`: narrow rules (market mood only after "market regime" or a capitalised
  code; "shelf" only as "shelf idea(s)", "shelf verdict(s)", "the/our/discovery shelf"; "verdict" not after
  court, tribunal, SC, NCLT or jury); one mood table `SA_MOOD`. Direct test, with the ordinary words it must
  leave alone ("tax regime", "off-the-shelf", "shelf life", "Supreme Court verdict").
- **F8/R9** the band verdict is read as the buy doors read it (trim, upper case); the model's verdict
  case- and spelling-blind. **F10** demo copy; **F14** a timestamp as its day in India.
- **Recorded, not fixed:** F7, F11 (B-218), F13 (B-219), the SA-051 hero's mixed moments (B-217), and
  **R11 (B-220)**: any member can call `POST /discovery/shelf/{symbol}/promote` (older than the story, no
  screen calls it): the card's hard-review question is answered here: PR-010 adds no write and no route.
- **Checks:** `npm run test:frontend:screens` 71 of 71 passed on the diff the second Opus check read, after
  an earlier run with one failure of FIX-032's watchlist test (a timing race that passed alone and in the
  run before; no code it uses changed). `test:frontend:atlas` passed after the pages were rebuilt. The first
  Opus check of the fixes ran the new tests against altered copies of the frontend (old `saPlainWords`,
  HEAD's weekly and brief views, ticks everywhere, cases ignored): each fails on its own old code.

## Handover (autopilot `1207-0106-p5`, at the context budget)

Not committed; everything is in `main`'s working tree (base `3249b65`): the files listed above plus
`src/frontend/prototypes/{brief-view,digest-view}.jsx`, `docs/planning/PI-2026-09/BACKLOG.md` (B-217 to B-220),
the rebuilt map pages and this receipt. **The second Opus check** (R1-R10 fixes) found two more, N1 (the member
test's folds did not open) and N2 (a bare "crisis regime" slipped through): N2 is fixed in `saPlainWords`
(`crisis regime` to `market crisis`, with a rules-test row), N1 is half fixed: the test now clicks the visible
folds and asserts what each carries is shown, and that assertion fails for `QCAND` (Weekly's "Ideas ·
underweight sectors" fold). **Exact next step:** find why (the fold did not open, or `c.entry_low`/`conviction`
fixture shape; `weekly-view.jsx` `cands`), fix the test or fixture, run `no member screen shows an internal
word` and the rules test; then **the Opus check of this last change is still owed** (the N1/N2 edit is small:
`data.jsx` one rule, `ideas.jsx` a comment, `member_screens.test.mjs` the fold loop); then
`npm run test:frontend:screens` (71 of 71 passed before the N1/N2 edit), the guarded suite in the background,
`check_broad_except`, commit once to `main`, STATE (`done`, `PR-010-W1` row and `config/milestones.yaml`,
owner's walk-through guide 11-R), HANDOFF, SESSION_LOG. Push waits for the window. The receipt's
"Checks" line above says 71 of 71 on the diff the second check read; that is true for that diff only.

## Third session (autopilot `1207-0203-p6`, Sonnet 5.5, from 02:03 IST Mon 7 Dec 2026), handed over at its budget

**Done in this session** (all uncommitted on `main`'s tree, base `3249b65`):

- The failing fold check was the test's own fault (`locator.all()` skipped every second fold); it now
  uses element handles. The owed Opus check of N1/N2 then said **accept with fixes**: Digest's
  "As recorded" fold was not proved open; Alerts checked nothing; duplicate fixture keys; the crisis
  rule damaged "post-crisis regime". All fixed.
- **A real gap that check led to:** the Alerts tab drew the server's words raw, and every account
  receives "added to the research shelf … (conviction 0.82)". `inbox.jsx` now words message, title,
  headline, status and next step (`docs`, a path, stays raw); new rule "research shelf". The test
  failed before the change. Re-check of these fixes: **accept**, no findings. Emails and push keep the
  server's words: B-221.
- Self-review of the whole story diff (this session's, as the finishing session must): two stale quotes
  fixed (TECHNICAL_DESIGN "New buys at the last review", guide 11-N).
- Two card items that had only been deferred are built: one line saying what Buy, Hold and Sell mean
  (`SA_VIEW_MEANINGS`, under the holdings and Today's watchlist), and the hero line "Valued as of
  <date>; cash and capital added are live" (SA-051 input). B-217 and B-219 rewritten.
- Named tests on the current code: 8 of 8 passed (`internal word|plain|SA-051|valuation|Valued|portfolio|hero`
  in the two member test files).

**Opus check of those two items: accept with fixes. NOT yet fixed (the next step):**

1. **Medium:** each screen needs the meanings of its own words. The watchlist (`home.jsx` about line
   883) shows STRONG BUY, BUY, NEUTRAL, SELL, STRONG SELL (no Hold; Neutral unexplained). The holdings
   table shows the advisor's HOLD, ADD, TRIM, EXIT, SWITCH, NOT REVIEWED (Buy and Sell only without a
   digest row), and under autopilot a TRIM or EXIT really sells, which nothing says. Check each
   sentence against the code. This also closes B-219: update it.
2. **Low:** the hero line names two live figures; Realized P&L, costs, the tax estimate and the
   Holdings count are live too. Reword (test about line 1000 of `no_invented_figures.test.mjs`,
   TECHNICAL_DESIGN Screens, guide 11-R).
3. **Low, older than the story:** with no value history "Valued as of today" can be false: B-222.
4. **Nit:** on a phone the watchlist's line sits above the cards; move it below `.ticker-cards-wrap`.

**Then, in this order:** the Opus check of those fixes (resume or a fresh one; **owed**); `npm run
test:frontend:screens` (not run since N1/N2); the responsive audit (a card criterion, never run: start
`stub_server.py 8001`, then `node scripts/ui_responsive_audit.mjs --out <scratch>` and again with
`--live`. The stub was in this session's scratchpad: a single-threaded static server of
`src/frontend/prototypes` answering `/auth/login`, `/auth/me`, shelf, portfolio, digest, performance,
others 503; write it again if gone. Do not start the real server: it writes under `data/`); rebuild the
map and Atlas pages (TECHNICAL_DESIGN changed after the last build); the guarded suite in the
background; `check_broad_except`, `check_handoff_size`, `check_watches`; add to this receipt the card's
"member-visible sections before and after" list (not yet written); commit once to `main`, saying
"accepted without a fresh-session review"; STATE (`done`, `PR-010-W1` eyes row for guide 11-R, also in
`config/milestones.yaml`), HANDOFF, SESSION_LOG. Push waits for the window.

Files added to the uncommitted list by this session: `src/frontend/prototypes/inbox.jsx` (plus further
edits to `data.jsx`, `ideas.jsx`, `home.jsx`, `portfolio.jsx`, both member test files, TECHNICAL_DESIGN,
TEAM_TESTING_GUIDE, BACKLOG).

## What a member sees, before and after (card criterion)

| | Before (`3249b65`, after PR-040) | After PR-010 |
|---|---|---|
| Navigation | Today, Portfolio, Ask; Settings and Sign out in the account menu | Today, Portfolio, **Ideas**, Ask; the same account menu |
| Today | Hero; "Your brief" (Brief, Digest, Weekly, Alerts); four market tabs | The same sections, in plain words; one line of meanings under the watchlist |
| Portfolio | Hero; holdings ("Agent take"); the last review's buys; trade history; closed trades; "Recent verdict changes" | The same sections ("Our view", "Recent changes of view"), plus a written case under each holding and one line of meanings under the table |
| Ideas | none | New: the ideas we would buy next, display only |

**Reduction.** The split of 17 Nov moved the removals to PR-040, which took member screens from 6 to 3
and Home's sections from 7 to 6 ([its receipt](PR-040.md)). PR-010 removes no section: it adds one
screen (Ideas, the card's fourth) and a case row per holding. Against the product before both stories,
members went from 6 screens plus the chat to 3 (Today, Portfolio, Ideas) plus Ask and Settings.

## Fourth session (autopilot `1207-0424-p7`, Sonnet 5.5, from 04:24 IST), handed over at its budget

**Done** (all uncommitted on `main`'s tree, base `3249b65`):

- The four findings fixed: `SA_ACTION_MEANINGS` under the holdings (research line only where a research
  view is shown), the watchlist's own line, the hero line, the phone order; B-219 closed.
- **Opus check of those fixes: accept with fixes** (M1: the Buy line hid that a watchlist Buy can be bought
  under autopilot; L1: "Strong" described a score it is not; a nit). All fixed; **re-check: accept**. Left to
  BACKLOG: B-217 (the "% today" badge), B-223. **No Opus check is owed on the code as it stands.**
- On the final code: `npm run test:frontend:screens` **73 of 73**; the responsive audit, demo and `--live`,
  **passed** (9 screens, 10 inner tabs, 4 widths) against a scratch stub server serving canned answers (its
  alerts from `scripts/seed_fixture_ui.py`'s constants); Portfolio and Ideas screenshots at 390 px looked at.
- Map regenerated and both pages rebuilt. The before-and-after list is written above.
- This session read every non-test code diff of the story and found nothing more to change (the test and
  document diffs not re-read).

**Left, in this order** (a finishing session self-reviews the whole story diff, then runs the checks):
the guarded suite in the background; `check_broad_except`, `check_handoff_size`, `check_watches`; commit once
to `main` ("accepted without a fresh-session review"); STATE (`done`, `implementation_receipt`, the eyes watch
`PR-010-W1` for guide 11-R, also in `config/milestones.yaml`; `scripts/docs/archive_done_tasks.py`), HANDOFF
(this story's lines), SESSION_LOG. Push in the window or by the runner.

Uncommitted: every file `git status` lists on `main` (28: code, tests, documents, the map, STATE, HANDOFF and
its archive, BACKLOG; this receipt is untracked: `git add` it). A code change after this reruns the Opus check,
the screens tests and the audit.

## Fifth session: accepted (autopilot `1207-0457-p8`, Sonnet 5.5, from 04:57 IST Mon 7 Dec 2026)

**Accepted without a fresh-session review** (light lane). Built across five sessions: `1207-0038-p4`,
`1207-0106-p5`, `1207-0203-p6`, `1207-0424-p7`, `1207-0457-p8`.

- Self-review of the whole story diff (code, member screens test, documents): no app code changed here,
  so the last Opus check, the 73 screens tests and the responsive audit still stand for it. The
  `no_invented_figures` test diff was not re-read; its cases ran in the suite.
- Fixed, documents and map text only: "three screens" or "Today, Portfolio and Ask" still stood in
  README, CODEBASE, the curated map (`M10-interface.yaml`, with a new `ideas.jsx` line; `atlas.yaml`'s line
  count for M10.3, 9 to 10, no money rule in it), the Atlas answer `m103-roles` and guide 11-M; the open
  checks `PR-040-W1` and `PR-001-E1` quoted the old words. Map and both pages rebuilt; Atlas tests 126 of 126.
- B-220's trigger is met (production has a member account, MOD-9): [FIX-053](../stories/FIX-053.md) added,
  decision path, next after the two overdue watch reads.
- Watch `PR-010-W1` (eyes, guide 11-R; STATE and `config/milestones.yaml`).
- **Full suite through the memory guard: PASS** (9,434 passed, 5 skipped, 1 xfailed; browser 62 passed;
  peak anon 1,937 MB). Guards exit 0: broad-except, handoff size, watches, deletions. The tree it ran on
  differs from the commit only by this section.
- Not pushed by the phase.

## PR-010-W1: passed (OPS-008, 30 Dec 2026)

Checked by Claude on the deployed code with a read-only copy of production's data ([how](OPS-008.md)): member: four tabs; ideas with a price to pay and a no-buy line and no buy button; a holding shows Why, What would change our mind, What happens next; the explaining lines are there; none of the five internal words; weekly checks read 'Too few to judge'.
