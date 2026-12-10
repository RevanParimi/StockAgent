# FIX-056 — fresh-session review: anonymous callers cannot read an account's stocks

**Story:** [FIX-056](../stories/FIX-056.md), P1, decision path (who can read an account's data,
AGENTS.md step 4). Implementation receipt: [FIX-056-implementation.md](FIX-056-implementation.md).

**Review context: fresh session.** Autopilot `1208-2246-p6`, code-server, Opus 5.5 at xhigh, Tue
8 Dec 2026 from 22:46 IST. This session built none of the story (built by `1208-2059-p4`,
finished by `1208-2141-p5`) and read only the card, the receipt, the diff and the code it touches.

**Verdict: accepted** for revision `1ee6631`. Merged to `main` as **`23079cd`** (`--no-ff`), with
N1 below fixed in the merge. Push pending (the 9 Dec 00:10 window, after the runner's pre-push
suite).

## Input verified

- Baseline `031c3b2`, revision `1ee6631` (`story/FIX-056`, two commits: `ef06c6a` the fix,
  `1ee6631` the Atlas floor).
- `git diff 031c3b2 1ee6631 | sha256sum` = `b4aa64fabc59f15ec05bb79d5b63773b1850d8c3dafb7db2bc0cf5bb0e42b66f`:
  the receipt's digest.
- Manifest `FIX-056-manifest.json`, sha256 `d9a13abd…825be` (the receipt's);
  `scripts/docs/kt_manifest.py verify --rev 1ee6631 docs/planning/PI-2026-09/evidence/FIX-056-manifest.json`:
  14 files, no mismatch.
- No drift: `origin/main` is still `dbd6ba2` (fetched 22:51 IST); `main`'s commits after
  `031c3b2` (`32e4d2a`, `68790be`) are records only, and the merge had no conflict.

## Contract checked (the card)

1. `GET /ui/watchlist` with no user: an empty list in the same shape, never the default user's; a
   signed-in user reads their own.
2. `GET /ui/tickers/managed`: a sign-in is required; `origin`, `cadence` and `promoted_at` go only
   to the operator role. The role check used is recorded.
3. `GET /ui/bootstrap`: an anonymous caller's `WATCHLIST` names no list read from a file.
4. The owner's screens work as before when signed in; an anonymous visit sees an empty list, not an
   error page.
5. Out of scope (SA-032): the `/analytics`, `/ui/rl`, `/history` reads and `/openapi.json`.

## Traced independently

- **The auth helpers at `1ee6631`** (`services/api/auth.py`). `get_current_user_optional`: a
  `Bearer` token resolves or raises 401; any other header, or none, is no session (the owner
  passthrough, id `primary`, with sign-in off; `None` with it on). `get_current_user_or_machine`:
  the exact `SCHEDULER_KEY` gives the owner passthrough, else `get_current_user` (401 for none or
  invalid). `require_owner` admits `role == "owner"`; the managed route makes the same check on the
  resolved user, so the operator role is the owner role and the machine key (recorded in the KT,
  CODEBASE and the code's docstring).
- **Adversarial example A (input to every consumer).** A production-like world (sign-in required,
  Atlas on and off, the key set): the managed list holds `QMGDHELD` (`origin: held`, promoted
  2 Nov, switched off), the owner holds `QOWNHELD` (not in the managed list), the member watches
  `QMEMWATCH`; all three get a fresh BUY analysis. An anonymous GET of each of the 13
  parameterless `/ui` reads: none names `QOWNHELD`, `QMEMWATCH` or either account's watchlist;
  `/ui/tickers/managed` and `/ui/logs` answer 401; `/ui/watchlist` answers the empty shape.
  `/ui/bootstrap` and `/ui/market/summary` name `QMGDHELD` in their market figures, with no origin,
  cadence or date: a shared stock by FIX-010's rule (O1 below).
- **The screens and the browser.** The fetch wrapper (`index.html`, about 145-160) adds the session
  and any saved key to every same-origin request, so the owner's Logs and Analytics screens send
  the session, and `data.jsx`'s bootstrap fetch does too: a signed-in viewer's `WATCHLIST` is what
  it was. A 401 clears a session only when the request carried one. `home.jsx` replaces
  `window.WATCHLIST` with `/ui/watchlist`'s answer; `agents-page.jsx:735` reads it on a signed-in
  screen (unchanged; B-240).
- **Other callers of the managed read:** `git grep 'tickers/managed'` outside the docs and tests
  finds only `ui_data.py` and a comment in `log_buffer.py`: no server job or script reads it
  without a session, so nothing that ran before now meets a 401.
- **The default-user fallback:** `git grep PORTFOLIO_DEFAULT_USER_ID` in `services/api` and
  `src/backend` at `1ee6631` finds only the owner passthrough (`auth.py:41`), the owner's sign-up
  (`auth_api.py:74`) and the setting; no route keeps `or settings.PORTFOLIO_DEFAULT_USER_ID`.
- **Probes (a scratch test file in a detached worktree, not committed), all passed:** a member with
  a wrong machine key gets the member fields; the key alone reads an empty watchlist and
  `WATCHLIST` (the key is not an account, as the Atlas's M10 table says); a member with sign-in
  off gets the member fields; `Basic abc` and `Token x` read as no session (empty, 401 on the
  managed list); `Bearer ` with an empty token is a 401 on the watchlist and the managed list and
  an empty `WATCHLIST` on the bootstrap; a revoked member session is a 401 on the watchlist and the
  managed list and an empty `WATCHLIST`. No response named a private symbol or the words `origin`,
  `cadence` or `promoted_at`.

## Tests

- **They fail for the original defect:** the new file against `031c3b2`'s `ui_data.py`: **14
  failed, 12 passed** (reproduced here; the receipt's figure). The 14: the anonymous watchlist (4),
  the anonymous bootstrap (2), the anonymous managed list (2), the member's fields (2), the invalid
  session (2), the sweep of every `/ui` read (2). The 12 that pass on both pin what must not
  change.
- **Expected results come from the card, not the code:** seeded symbols; the empty shape and the
  four member fields are the card's; the MARUTI suggestion follows from seeded scores (0.55, then
  BUY 0.72); the sweep reads the route list from the router, so a new `/ui` read joins it.
- **Boundaries:** the real app with every router and middleware, real sessions in a real
  `users.db`, real portfolio files; yfinance replaced by a module that raises. Reads only: no
  SMTP, push or model path is reachable.
- **Not exercised by the story's tests:** the sweep seeds no fresh analysis of a private stock, so
  a private symbol reaching a market figure would pass it unseen; probe A covered that case once
  (none named). The screen checks read the screens' source, not a browser; no screen and no
  browser sink changed, so no browser run was needed (REVIEW.md step 4).
- **The Atlas floor (`1ee6631`, 19 → 18):** read, not re-measured. The loss is one held-out
  question, explained and recorded (B-241); the golden 40 still score 30; no text was bent to the
  question, as ATLAS-7 decided. Accepted as recorded.

## Findings

| ID | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| N1 | low (docs) | `CODEBASE.md` route tables, rows `GET /ui/bootstrap`, `GET /ui/watchlist`, `GET /ui/tickers/managed` | The living route table still gave all three as open ("None") and said nothing of the new rule; the receipt checked ARCHITECTURE and CHAT_ARCHITECTURE, not CODEBASE | **Fixed in the merge `23079cd`**: "session optional" (bootstrap, watchlist) and "session or machine key" (managed), each with its rule. No build or check reads CODEBASE.md |
| O1 | low (confirmed by probe A; product policy) | `ui_data.py` `_shared_symbols` (about 305-321), used by `bootstrap` (about 976) and the market reads | An anonymous caller still learns the managed list's names once they are analysed, through the shared-stock reads: probe A's `QMGDHELD` is named by `/ui/bootstrap` and `/ui/market/summary`. In production 33 of the 50 managed entries came from holdings (2 Dec). No origin, cadence or date goes with it, so the card's harm (which stocks a book holds, and since when) is closed; the names are shared stocks by FIX-010's rule, and B-178 gives the public research reads to SA-032 | **[BACKLOG](../BACKLOG.md) B-242**, trigger: SA-032 promoted, or the app shown to anyone outside the owner |
| O2 | low (the receipt's own) | `_bootstrap_viewer` | A request that carries a token while `users.db` cannot be read gets a 500 from the bootstrap (only an HTTP error is caught) | Not changed: `/auth/me` and every signed-in route fail the same way, so the page is unusable either way |

**None critical, high or medium.**

## FIX-006

FIX-056 meets [FIX-006](../stories/FIX-006.md)'s acceptance 1 (the anonymous watchlist read, no
portfolio folder created), 2 (signed-in, sign-in off and Atlas off unchanged), 4 (through the
real HTTP stack: two accounts, anonymous, a forged token, a query naming the default user) and
5 (PRODUCT_MAP, KT section 10, guide case 11-S). Its sweep (acceptance 3) remains; its card now
says so. It stays last, by the owner's word of 11 Oct.

## Commands and environment

- Code-server, `.stockai` Python, node; a detached worktree at `1ee6631` for the review tests,
  removed afterwards.
- `.stockai/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_anonymous_reads_fix056.py`
  with its nine neighbours (`test_api_auth_lockdown`, `test_watchlist_save_fix032`,
  `test_score_history_fix010`, `test_ui_no_invented_figures_pr001`, `test_atlas_singletons`,
  `test_idea_supply_pr004`, `test_m0_require_owner`, `test_m0_auth_dependency`,
  `test_shelf_promote_owner_only_fix053`): **535 passed, 1 skipped** (43 s).
- The same story file with `031c3b2`'s `ui_data.py`: 14 failed, 12 passed. The probes: 18 passed.
- `node --test tests/frontend/atlas_logic.test.mjs`: 65 tests, 0 failed.
- On the merge `23079cd`: `tools/architecture_map/model/check.py` matches;
  `scripts/docs/check_kt_docs.py` no errors; `check_broad_except.py` OK (129 grandfathered).
- **Full suite on `23079cd`** through the memory guard (`scripts/ci/guarded_suite.py`):
  **PASS**: main step 9,734 passed, 5 skipped, 1 xfailed (550 s, peak anon 1,519 MB); browser step 62 passed (1,181 s, peak anon 2,071 MB); no process left behind (log: `analysis_data/fix056/suite_23079cd.log`).
- **Production:** nothing read, written, run or spent.

## Acceptance

| Card item | Verdict |
|---|---|
| 1. `/ui/watchlist`: no user, an empty list in the same shape; a signed-in user their own | met (tests; probes A, D, H, I) |
| 2. `/ui/tickers/managed`: sign-in required; `origin`, `cadence`, `promoted_at` to the operator only; role check recorded | met (`role == "owner"`, `require_owner`'s; the key acts as the owner) |
| 3. `/ui/bootstrap`: an anonymous `WATCHLIST` names no list from a file | met |
| 4. The owner's screens as before when signed in; anonymous: an empty list, not an error page | met (the fetch wrapper sends the session; both screens read `tickers` with `[]` as the default) |
| Steps 1-5 (reproduce with two accounts, shapes kept, invariant tests, living docs, suite and guards) | met; CODEBASE.md completed in the merge (N1) |
| A fresh review accepts it | **accepted** (this review) |

## Production

`production_verification`: **pending_deployment** (the merge waits for the 9 Dec 00:10 window).
Watch **`FIX-056-W1`** (STATE `pending_production_checks` and `config/milestones.yaml`, 9 to
11 Dec): after the deploy that carries `23079cd`, read-only, with no session, from here: an
anonymous `GET /ui/watchlist` (pass: exactly `{"watchlist": [], "tickers": []}`), `/ui/bootstrap`
(pass: `WATCHLIST` holds 0 symbols) and `/ui/tickers/managed` (pass: 401). Counts and status codes
only in this receipt. Fail: a FIX card. The owner's screens: guide case 11-S.

## Production

**`FIX-056-W1`: passed.** Read 9 Dec 2026 (autopilot 1209-0832-p1, read-only, at the owner's standing word, CLAUDE.md section 9): three GETs with no session and no key after the 9 Dec deploy: /ui/watchlist 200, exactly empty; /ui/bootstrap 200, WATCHLIST 0 symbols; /ui/tickers/managed 401. Probe output (counts only): `analysis_data/watches-1209/` (git-ignored). Production verification: **verified**.
