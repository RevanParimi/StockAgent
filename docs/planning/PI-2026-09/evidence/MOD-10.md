# MOD-10 — receipt: the deep dive into M10, Interface

Lane: **light** (documents and planning records: `docs/modules/`, the backlog, the module README's status
row; **one test made deterministic** (below); no product code, setting, job or data changed; no buy, sell,
size, grade, ledger arithmetic or account write). **Accepted without a fresh-session review.** Card: [MOD-10](../stories/MOD-10.md). Profit-path
step: none directly (an owner request of 29 Nov 2026); what it found sits on **protect** (who can read an
account's stocks) and on **measure** (a failed chat turn recorded as an answer).

## Phase (2 Dec 2026)

Autopilot `1202-2003-p4`, code-server, from about 20:03 IST; **Sonnet 5.5 built, an Opus subagent checked the
claims** (the card). Base **`995c101`**; `origin/main` was `040f217`, an ancestor of the base, so nothing to
rebase (16 commits unpushed before this one). The box check read "nothing new" at the start and before the
commit. It is outside the push window (about 23:45 IST), so **push pending (next window 00:10 IST, 3 Dec)**.

## What was done

- [docs/modules/M10-interface.md](../../../modules/M10-interface.md), by the folder's template: all nine
  sections plus a "Read this first" block and a route table (91 handlers by what each checks), each fact
  marked measured, read from code, reproduced or inferred. README's status row links it.
- **BACKLOG B-178 to B-187** (below). No card: every finding is latent (the app has had no signed-in use
  since 27 Nov) or a choice; B-178 is SA-032's, a stretch card only the owner promotes, so it is a "Waits for
  you" line in HANDOFF, not a new card.
- `docs/modules/DELETIONS.md`: one sentence in the "A deleted account's data" row (`analyse_usage` rows and
  the invite's `used_by` stay). Nothing else of M10's was missing from LOG-2's list.
- HANDOFF.md's current section and STATE.json (MOD-10 done, `next_task` MOD-11, `next_phase`).

## What it found

| Entry | Finding | Evidence |
|---|---|---|
| **B-178** | **Anonymous callers read an account's stocks**: `GET /ui/watchlist` falls back to the default user (21 stocks from production), and `GET /ui/tickers/managed` returns 50 entries, 33 `origin: held`, each with its date; plus 8 `/analytics`, 5 `/ui/rl`, 2 `/history` routes and `/openapi.json` (82 paths), 30 of 91 handlers in all with no sign-in although `AUTH_REQUIRED` is `true` | `ui_data.py:1185-1193`, `:3777-3783`; 33 anonymous GETs; repro R1 |
| **B-179** | The service worker answers `/auth/me` and `/auth/invites` from its cache (stale-while-revalidate): the boot code reads who is signed in from the earlier answer | `sw.js:39-43`, `:119-136`; a real Chromium |
| **B-180** | Wrong passwords: no throttle, no log (20 in a row, 36 to 53 ms each); signup tells registered from new emails (409 vs 403); on an empty `users.db` the first signup, with no invite, is the owner with id `primary` | `auth_api.py:64-101`; repro R2, R3, R4 |
| **B-181** | A chat turn that fails with anything but a rate limit shows canned text about MARUTI or TATAMOTORS as the answer, saves it and counts it | `ui_data.py:3328`, `:3730-3740`; repro R5, R6 |
| **B-182** | One chat message started 3 research runs while the analysis quota stayed 0; no length limit; a failed stream is re-sent to `/ui/chat` | `ui_data.py:2129`, `:3197-3216`; repro R7 |
| **B-183** | Public market routes call Yahoo on every request, no cache | `ui_data.py:237`, `:365-405` |
| **B-184** | Account deletion leaves `analyse_usage` rows and the id in `invites.used_by` | `user_store.py:192-198`; repro R9 |
| **B-185** | `check_scheduler_key` has no caller; the map and a docstring describe a gate that is not there | `auth.py:23-30`, `ui_data.py:41` |
| **B-186** | The app loads from two CDNs and ships React's development build; some screen text states what nothing checks | `index.html:95-108` |
| **B-187** | The chat's words are checked for nothing but disclaimer labels; the brief's are checked for banned words and figures | `ui_data.py:3560-3568`, `:3014-3194` |

Also recorded in the deep dive: 91 handlers by class (30 no sign-in, 3 optional, 31 signed in, 1 WebSocket,
1 user-or-key, 25 owner-or-key); production's two accounts, two sessions (last used 27 Nov 08:05 UTC),
two invites (one used), 5 member chat turns (October), 35 chat model calls since 16 Jul (2 in the last
14 days), 13 access lines in the console archive from 30 Nov to 2 Dec before my probes.

## Production reads (at the owner's standing word, CLAUDE.md section 9)

`railway ssh` from StockAgent against deploy `b8643fd5` (commit `040f217`), 2 Dec 2026 about 23:10 to
23:35 IST, and **33 anonymous GET requests** to the public URL (32 in one run, the managed list once more in a second), one each: scripts and outputs in
`analysis_data/mod10-reads-1202/` (git-ignored, on the build box).

- The `railway ssh` probes (`m10_probe1.py`, `m10_probe2.py`) printed counts, sizes, dates, status words and
  the values of four non-secret flags (`AUTH_REQUIRED`, `CHAT_DAILY_QUOTA`, `ATLAS_ENABLED`,
  `SCHEDULER_ENABLED`); whether `SCHEDULER_KEY` is set (a boolean, never the key). No address, user id,
  session token, invite code, chat text or company name was printed. Each opened SQLite `mode=ro`, imported
  no product module and ran with logging off. Nothing was written, deleted, sent or spent: no model call.
- The anonymous GETs (`m10_anon.py`, `m10_anon2.py`) print the status and a count or size, never a symbol,
  a price or a name. They read only what the public URL gives anyone. The 30 paths that are 401 for an
  anonymous caller were asked once each, with no body.
- **What the reads did to the app:** the 33 requests are among the 37 access lines of 2 Dec in the console
  archive (probe 2 counted 46 lines in all, 13 of them before my probes: 12 health checks and one
  discovery run), so section 1.3 and the doc's "Read this first" count the 13, not the 46.

## The Opus check (fresh subagent, general-purpose, model opus, effort xhigh; no production access; the 100-thread rule was in its brief)

Verdict: **accept after fixes**; 15 findings, all fixed or recorded in this commit; the fixes were not sent
back to it. It confirmed the 91 handlers and the class counts (30, 3, 31, 1, 1, 25), the 82 OpenAPI paths,
that production runs the same M10 code as `995c101` (the diff over the listed paths is empty), the scrypt and
SHA-256 design, the signup order (409 and 403), the first signup as owner, the optional-sign-in fallback, the
chat constants (4 rounds, 45 s, 2 tries, 12 messages, 700/600 tokens, 13 tools), that the brief tool reads only
the caller's book, every [M] number against the probe outputs ("13 = 12 health + 1 discovery run" included),
the DELETIONS sentence, and the repros (it re-ran R1 to R9 from scratch folders: same answers, repository
untouched, processes peaked at 87).

| # | Finding | What I did |
|---|---|---|
| 1 | Missing: `GET /ui/bootstrap` returns `WATCHLIST` from the legacy `data/watchlist.json` with no check | probed (read-only): **no such file in production**, bootstrap returned the built-in 5 [M]; added to B-178, 1.1, section 2, check 7 (`m10_probe3.py`) |
| 2 | Wrong: B-183's figures (`/ui/tickers` is 8 not 16; `/ui/trending` calls no Yahoo; `/ui/watchlist` fetches a price only for built-in stocks; `/ui/nifty-ranges` omitted) | B-183 rewritten from the code |
| 3 | `/ui/chat` shows canned text for every error (rate limit too); a bad tool argument raises outside any model call and leaves no `llm_calls` failure row; `_mock_reply` spans `:3328-3336` | section 7, B-181 and "Read this first" 4; "not seen" now says the second path is not ruled out |
| 4 | Overstated "at most 4 rounds, 45 seconds": a final call has no deadline, tool runs and the pre-router sit outside the budget | "Read this first" 4 |
| 5 | Overstated "every finding is latent" and "a chat turn leaves nothing but the access line" | B-178 is **live, measured**; "no log line of their own", with the rows each leaves |
| 6 | B-179's effects understated: the next account sees the earlier email; a cached 200 hides an expired session; the email and invite codes stay in the cache after sign-out | doc, section 2, B-179 |
| 7 | [M] readings: `MAX(last_seen)` is the newer of two sessions; a sign-out deletes the row; "33 held with `promoted_at`" was [C]; "6 off" had no origin split; the WARNING count is from `app_logs`; anonymous use before 30 Nov is invisible | probed: sessions last seen 27 Nov 08:05 and 26 Nov 17:34 UTC; 33 held (28 on, 5 off) all with `promoted_at`, 17 without origin (16 on); section 8 check 3 rewritten; wording narrowed |
| 8 | 1.1: the invite routes refuse a member in their body (27 owner-only in effect); `/events` limits a member; the 200 list also holds the optional routes and files; the namespace list returns 404 only under its prefixes | rewritten |
| 9 | B-185: `check_scheduler_key` has unit tests; the dead gate is also in `CODEBASE.md:375-382`, `auth.py:1-10` and the curated yaml; the walkthrough cite was `TREES.md:1031` | rewritten with the five texts and the right paths |
| 10 | Overstated "either CDN down blanks the page": only unpkg does | section 7 (two rows), B-186 |
| 11 | B-187's framing: the check runs on the stream only; "tone, not advice" conflicts with the legal note; production has a member | rewritten; "(tone, not advice)" dropped |
| 12 | Mis-cites: scrypt `user_store.py:34`; R9 does not bear on B-180; token and trace cites | fixed |
| 13 | Section 4: the `sw.js` cache row unexplained; a bad-invite signup deletes the user row it created; archiving beyond 12 runs on every write; `owner_ids`, ETL and backup missing in section 2; "one copy" | fixed |
| 14 | Evidence: the [M] window; the managed list was fetched twice; the repro outputs were not saved; the glob skips `.well-known` | window now to 23:45 IST, 34 GETs described exactly, outputs saved to `out/repro.txt`, `out/repro2.txt`, glob noted |
| 15 | B-183 to B-186 lacked the "no buy, sell, size or grade changes" sentence; "ever" for 5 member turns | added; "recorded" |

On B-178's lane the check judged a BACKLOG entry pointing at SA-032 **defensible** (SA-032's acceptance already
covers it; promoting a stretch card is the owner's call) but asked that the entry say the exposure is live, say
why it is not a card, and offer two ways out. All three are now in B-178 and HANDOFF's "Waits for you": **promote
SA-032**, or **approve a narrow FIX** for the proven leak.

Not verified by it: `m10_sw.mjs` (it did not run a browser, by the box rule); the production commit and deploy at
probe time (taken from HANDOFF, `040f217`, Railway `b8643fd5`); `LLM_MODEL_FAST` in production (the doc now says
"a later model"); which origin the 6 disabled entries have (probed after: 5 held, 1 without origin).
Where its report and my reading differed I read the code: the repro timing it saw (50 ms) and mine (53, then 36
on a later run) are all one wrong password's cost, so the doc says "36 to 53 ms".

## Tests and guards

No test was written for the findings (nothing here runs; they are BACKLOG entries). `analysis_data/mod10-reads-1202/`
holds the local reproductions: `m10_repro.py` (R1 to R7: the first signup, the enumeration, the anonymous
watchlist, no lockout, the canned reply, the chat's analyses outside the quota), `m10_repro2.py` (R9: what
an account deletion leaves) and `m10_sw.mjs` (R8: the service worker in a real Chromium). The Python ones
refuse to run inside the repository, run from a scratch folder with no network (outbound sockets refused)
and print only made-up data; the repository stayed clean (`git status --short` showed the documents only).

**A flaky test met and fixed.** The first guarded run (23:42 to 00:03 IST) failed on one test in the main
step: `tests/unit/test_daily_review_outcomes_sa004.py::test_a_timed_out_review_is_failed_and_a_finished_one_still_counts`
(9,154 passed, 1 failed; the browser step passed, 62). Run alone it failed **5 of 20 times**, so it is a race in
the test, not something this change touched. Cause: with three workers, a worker may have taken B off the queue
but not yet marked it running when A and C have finished; the harvest's `cancel()` then succeeds and B reads
"not started (cancelled)" instead of "timeout". The fix (6 lines, test only) makes the fake `as_completed` wait
until B has really started (an Event set at the top of `slow`). After it: **0 failures in 60 runs alone**, and
the file with `test_scheduler_portfolio_hook.py` (the other user of the pattern; it asserts only 1 of 2
produced, so it was immune) passes (69). It mattered because the runner runs the full suite before a push, so
a 1-in-4 flake would have held 17 commits, FIX-047 among them (deploy needed by 5 Dec). Production code is unchanged; the same
race there only chooses between two labels for a task that never produced anything.
A second Opus subagent (xhigh, no production access, the 100-thread rule in its brief) reviewed this diff:
**accept**, no fixes. It confirmed the diagnosis from `concurrent.futures` (the queue is first in, first out, a
future is marked running only when its worker starts the item, so `cancel()` can still succeed on a taken
item), reproduced it on demand with a 0.5 s delay before B's start (the old test fails, the new one passes),
showed that the new wait leaves no race (`slow` runs only after the state is RUNNING), that the `assert` inside
the fake fails loudly (it is raised outside the inner try, the run is recorded failed and re-raised; a B that
never starts fails the test after 10 s, it does not pass silently; `test_review_runs_sa036_d.py:672` uses the
same pattern), that the other two users of the pattern are immune (one worker; a count-only assertion), and
that production is unaffected (both labels are "failed"; only the reason text differs). Two older nits, left
alone: `cf.wait([A, C])` has no timeout (a broken pool would hang the test), and `release.wait(10)` could give
a false failure, never a false pass, on a stall of over 10 s.

`.stockai/bin/python scripts/ci/guarded_suite.py` **twice**: the first run (23:42 to 00:03 IST, before the test fix)
failed on that one test; the second, 00:09 to 00:33 IST on the staged tree with the fix: **PASS.** Main step 9,155
passed, 5 skipped, 1 xfailed (482 s); browser step 62 passed (947 s). Peak anon 1,300 MB in the main step and
1,803 MB in the browser step (limit 2,400); no process left behind. Box check "nothing new" at the start, before
the suites and before the commit.

Guards on the staged tree: broad-except OK (132 grandfathered), deletions OK (44 listed), watches OK (54 open,
each with its STATE row), KT docs OK (no broken link), the architecture map matches the code. Code changed:
one test file (`git diff --cached --stat` lists it, the documents and the planning records). Where the Opus
check and my own reading differed I checked the code and used what it showed.

## Manifest

| File | Lines +/- |
|---|---|
| `docs/modules/M10-interface.md` | 226 / 0 |
| `docs/modules/DELETIONS.md` | 1 / 1 |
| `docs/modules/README.md` | 1 / 1 |
| `docs/planning/PI-2026-09/BACKLOG.md` | 10 / 0 (B-178 to B-187) |
| `docs/planning/PI-2026-09/HANDOFF.md` | 20 / 9 |
| `docs/planning/PI-2026-09/STATE-tasks-archive.json` | 7 / 0 |
| `docs/planning/PI-2026-09/STATE.json` | 10 / 11 |
| `tests/unit/test_daily_review_outcomes_sa004.py` | 6 / 0 (one flaky test made deterministic) |
| `docs/planning/PI-2026-09/evidence/MOD-10.md` | this receipt |

**Base revision** `995c101`. **Diff digest** (sha256 of `git diff --cached --binary 995c101` without this
receipt): `1a58196a5131bb46fcb204ba7eda4dfe774cbece5031d70c8f9120cfa947bd49`.

Scratch outside the repository (git-ignored): `analysis_data/mod10-reads-1202/` (the route table, 3 production
probes, 2 anonymous-GET scripts, the repros and the service-worker test, and their outputs in `out/`).
**Nothing pushed**: push pending (next window: it is open now, 00:10 to 06:20 IST; the runner pushes after its
own full suite, between phases).

## Production

Not applicable: documents and one test. The commit deploys with the runner's next push (FIX-047 needs it by 5 Dec).

