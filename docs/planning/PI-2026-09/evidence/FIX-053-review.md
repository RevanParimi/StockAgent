# FIX-053 — fresh-session review: only the owner may promote a shared shelf idea

**Story:** [FIX-053](../stories/FIX-053.md), P2, decision path (who may take an idea out of every
account's idle-cash buying). Profit-path step: **invest**.
**Verdict: accepted.** Reviewed revision **`9034441`** (`story/FIX-053`), merged to `main` as
**`576409a`**.

## Review context

- **Fresh session:** autopilot `1207-0818-p1`, code-server, Opus 5.5 at xhigh, Mon 7 Dec 2026 from
  08:18 IST. It built none of FIX-053 (built by `1207-0734-p11`).
- **An earlier review was cut short.** Autopilot `1207-0807-p12` began this review at 08:07 IST,
  merged `story/FIX-053` into `main` as `576409a` at 08:11 and started the full suite; the runner
  was stopped ("stop now") at 08:12, before it wrote any record. Its suite ended on the stop
  signal (`guard.log` 08:12:28: "stopped by signal 15", 56 s in; not a test failure). `main` was
  not pushed. Under TOKEN-2's rule this session read the whole diff and ran every check itself; that
  session's transcript served only as leads. Its merge holds exactly the reviewed diff (below), so
  it stays; a rejection would have reverted it.

## Input verified

| What | Result |
|---|---|
| `git diff c8d3cdd 9034441 \| sha256sum` | `fa23cbcb…0dc0`, as the receipt (6 files, +201 −13) |
| `git diff f359887 576409a \| sha256sum` (what the merge brought to `main`) | `fa23cbcb…0dc0`, identical |
| `kt_manifest.py verify FIX-053-manifest.json --rev 9034441` | mismatches [], review-input SHA-256 `a8f90b0b…c569`, as the receipt |
| The six files' blobs at `9034441` and at `576409a` | identical, all six |

## Contract checked

A member's or an anonymous caller's `POST /discovery/shelf/{symbol}/promote` is refused and
changes nothing (the shared idea stays active, no watchlist or managed-list change); the owner's
call works as before; the machine key promotes onto the owner's watchlist; every write under
`/discovery` is `require_owner`. Card's hard question: no other route or chat tool promotes, drops
or edits a shared idea for a member.

## The hard question, traced independently [C]

- **Every writer of the shelf** (`ShelfStore.save`, `_event` and the methods that call them):
  `run_discovery_cycle` (the Saturday job, `scheduler.py:773`, and `POST /discovery/run`,
  `require_owner`), `run_paper_reviews` (only inside that cycle, `core/discovery/__init__.py:316`),
  and the promote and drop routes, both `require_owner` now. No other file opens `shelf.json` or
  `shelf_events.jsonl` to write (the other readers: `ui_data.py:316`, `portfolio_api.py:228`, the
  brief, weekly, events, peers, watchdog, index watch and the pipeline only load).
- **The scheduler's three write routes** (`scheduler_api.py:289, 324, 397`) take `require_owner`.
- **The 13 chat tools** (`ui_data.py`, dispatcher `:2980-3009`) only read, and none touches the shelf.
- **The frontend** never calls promote: Ideas (`ideas.jsx`) only reads `GET /discovery/shelf`.
- **The discovery router is mounted once** (`server.py:518`).
- **The implementer's lead (a member's analysis and the verdict-shadow log): no finding.**
  `with_model_verdicts` and `verify_model_verdicts` read shadow rows only for an idea with no
  `model_verdict`, and only rows written on its dive day or the next. A new dive with no model
  verdict is never shelved (`verdict_wait`, "a missing verdict refuses too"; `apply_deep_dives`), so
  such ideas are the ones shelved before PR-047, with past dive days. A shadow row's `ts` is the
  server's clock (`verdict_shadow.py:65`), so a member's analysis today cannot match those days.
  And a conflicting row would only fail closed (not bought). `with_history_identity` needs a score
  history row whose first 800 characters of thesis equal the dive's, which a member cannot write.

## Adversarial examples (the reviewer's own, not committed)

`tests/unit/test_review_fix053_reviewer_cases.py` in a detached worktree of `576409a` (kept, ignored,
at `analysis_data/fix053/test_review_fix053_reviewer_cases.py`: copy into `tests/unit/` to run), on the
story's `world` fixture: the real app with every router and middleware, real owner and member
sessions, login required, the machine key set, a shelf with MUTECO (top) and AUROPHARMA. Each
refused case also checks that every byte of the shelf, its events, the portfolios and the managed
list is unchanged, and that the owner's next review would still be offered both ideas (active, then
`with_history_identity` and `with_model_verdicts`, the way `core/portfolio/pipeline.py:256-264` reads
them, and `verdict_wait` empty).

| Case | Expected (from the card) | On `576409a` | On the old route |
|---|---|---|---|
| Member + wrong key / empty key / key with a trailing space | 403, nothing changes | pass (3) | fail (3): 200, MUTECO promoted |
| Member, no machine key configured, empty key header | 403 | pass | fail |
| Invalid bearer session | 401 | pass | pass (already refused) |
| Member via `/promote/` (trailing slash) | not reached | pass | pass (never routed) |
| Member via `%20MUTECO%20` and `MuTeCo` | 403 | pass (2) | fail (2) |
| Member with login off (`AUTH_REQUIRED` false) | 403 | pass | fail |
| The card's example to the consumer: after a member's call MUTECO is still offered; the owner's own promote then takes it out | as stated | pass | fail |
| Member deletes or runs | 403, 403 | pass | pass (already owner-only) |

**11 cases: 11 pass on the fix; 8 fail on the old route** (the 3 that pass were refused before).

## Tests and checks run

- **Focused** (worktree of `576409a`): the reviewer's 11 cases, the story's 13 tests,
  `test_discovery_api.py`, `test_sector_naming_fix026.py`, `test_discovery_shelf.py`:
  **99 passed** (20.9 s).
- **Old route** (`c8d3cdd`'s `discovery_api.py` in the worktree, restored after): the story's
  tests **6 fail, 7 pass**, as the receipt says; the reviewer's 8 fail.
- **Full suite on `576409a`** through the memory guard: **PASS** (guard verdict exit 0): main step 9,447 passed, 5 skipped, 1 xfailed (432 s, peak anon 1,493 MB); browser step 62 passed (1,120 s, peak anon 2,070 MB); 08:22 to 08:48 IST, `main` clean at `576409a`.
- **Guards** on the final records tree: broad-except OK (129 grandfathered), KT docs errors [], architecture map matches the code, watches OK (66 open), deletions OK (44 listed), handoff 8,156 of 8,192 bytes; the 18 test files that read STATE, milestones, HANDOFF, BACKLOG, the guide, the module pages and the cards: 647 passed.
- **Tests that mirror the code?** No. The story's tests assert outcomes through the app (status,
  every file's bytes, watchlists, the managed list, the published schema), not the dependency's
  name alone; the route walk is a guard against a new unguarded route. Mocked boundaries: only
  `resolve_company_name` (a name lookup); no network, SMTP or push call is reachable from the route.
- **Not exercised:** production (the deploy waits for the window; `FIX-053-W1` reads it); a real
  browser (no screen calls promote).

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| L1 | low (docs) | `docs/modules/M10-interface.md:64, :67` | The handler table (read from the code at `995c101`) lists promote among the signed-in handlers (31) and `/discovery` "run and shelf removal (2)" among the owner's | Fixed in the records commit with a dated note: promote is owner or machine key since FIX-053 |
| — | process | `main` | `576409a` was merged before its suite and records (the stopped session) | Not a code finding: `main` was not pushed; this review re-ran everything on `576409a` |

No critical, high or medium finding. Living documents: `CODEBASE.md`'s discovery table and guide
case 06-B describe the reviewed behaviour; KT never stated promote's access and stays true;
`PRODUCT_MAP.md:538` counts routes only. Guide 06-B's status note now says accepted.

## Acceptance checklist

- [x] The new tests fail on the old code (6) and pass on the new.
- [x] The full suite and the guards pass (above).
- [x] Fresh-session review: this file.
- [x] The hard question answered: no other route, job entry or chat tool writes the shelf for a member.

## Decision and follow-up

**Accepted.** FIX-053 is `done`; B-220 closed. `production_verification`: `pending_deployment`
(the runner's next push of `main` in a job-free window, from Tue 8 Dec 00:10 IST, after the full
suite on that commit).

**`FIX-053-W1`** (read-only, once, from a week after that deploy; deadline three days later):
`analysis_data/fix053/promote_probe.py` through `railway ssh` (counts only): (a) the deployed
revision contains `576409a`; (b) an anonymous `GET /discovery/shelf` answers 401 (sign-in still
required); (c) `shelf_events.jsonl` holds no `promoted` event whose caller is a member since the
deploy. Pass: (a), (b) and (c). Fail: a FIX card.

## Production: FIX-053-W1 passed (2026-12-25 06:17 IST)

Read by autopilot 1225-0611-p9 (read-only, CLAUDE.md section 9), at the owner's standing word.

Deployed faf433b contains 576409a; anonymous GET /discovery/shelf answers 401; shelf_events.jsonl has no promoted event since 8 Dec.
