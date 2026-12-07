# FIX-053 — implementation receipt: only the owner may promote a shared shelf idea

**Story:** [FIX-053](../stories/FIX-053.md), P2, from BACKLOG B-220 (PR-010's review, R11).
Profit-path step: **invest** (who may take an idea out of every account's idle-cash buying).

**Lane: decision path** (the card's): it decides who may change what every account can buy.
**Status after this phase: `review_required`.** The hard review from `REVIEW.md` follows in a
fresh conversation; only its acceptance merges `story/FIX-053` to `main`.

## Phase

- **Implementation** (autopilot `1207-0734-p11`, code-server, Opus 5.5 at xhigh, Mon 7 Dec 2026
  from 07:34 IST). Baseline **`c8d3cdd`** (`main`). **Revision for review: `9034441`** on
  `story/FIX-053` (local only, one commit).
- **Production:** one read-only read (step 4, below), at the owner's standing word, CLAUDE.md
  section 9. Nothing written, run, spent, pushed, deployed or sent.
- Box check "nothing new" at the start; the daily health line for 6 Dec was already written.

## Decisions taken in this phase (routine, listed for the reviewer)

- **`require_owner`, not a member-scoped promote** (step 1's choice). The code shows no member
  flow that needs promote: no screen calls the route (PR-010's Ideas is display only,
  `src/frontend/prototypes/ideas.jsx` line 3), no chat tool does, and a member already adds a
  stock to their own watchlist with `POST /portfolio/watchlist` or `PUT /ui/watchlist`.
- **The parameter keeps its name `user`**, so the owner's call passes the same `user_id` to
  `ShelfStore.promote` as before, and FIX-026's direct call of the route function
  (`test_sector_naming_fix026.py`) is unchanged.
- **The machine key now promotes, onto the owner's watchlist**, as it already runs and drops.
  Before, with login required (production), a key-only call got 401; with login off, an
  anonymous call acts as the owner, as before. Nothing calls promote with the key.
- **A member is refused before the shelf is read**, so a 403 says nothing about whether a stock
  is on the shelf (a member gets 403 for a stock that is not on it too).
- **The route-walk test reads the discovery router's own routes** (FastAPI from 0.137 keeps
  included routes on the router, FIX-012) and checks that the app's published schema lists no
  other write under `/discovery`, so a route added elsewhere cannot slip past it.

## What was built (on `story/FIX-053`)

| Where | Change |
|---|---|
| `services/api/routes/discovery_api.py` | `promote_idea` takes `Depends(require_owner)` instead of `get_current_user`; the module and route docstrings say why (the idea's status is every account's) |
| `tests/unit/test_shelf_promote_owner_only_fix053.py` (new) | 13 tests through the real app, below |
| `CODEBASE.md` | The discovery route table said "optional key" for every route (stale since M0.1): reads need a session, every write is owner or machine key, and why |
| `docs/TEAM_TESTING_GUIDE.md` | Case 06-B: a member's promote is refused and changes nothing; the owner's works as before |
| `docs/architecture-map/` | Regenerated (`model.json`, `TREES.md`: the inspected revision only) |

## Step 2 and the hard review's question [code inspection]

**No other route or chat tool promotes, drops or edits a shared idea for a member.**

- **Who writes the shelf:** `ShelfStore`'s mutations are called by `run_discovery_cycle`
  (Saturday's job; `POST /discovery/run`, owner), `paper_lane.run_paper_reviews` (the
  scheduler), and the promote and drop routes. Both routes now take `require_owner`.
- **Every other write route** in `services/api/routes/`: the 13 chat tools (`_CHAT_TOOLS`,
  `get_live_price` to `get_portfolio_brief`) only read. `ui_data`'s writes (agent weights and
  tasks, categories, the five managed-ticker routes) are owner-only; `PUT /ui/watchlist` writes
  the caller's own watchlist. `portfolio_api`'s member routes (holdings, watchlist, CSV import)
  write the caller's portfolio and the managed list (`promote_symbol`), no shelf idea. The
  scheduler, audit, ops, delivery-run and deposit triggers are owner-only.
- **A lead, not a write (for the reviewer to judge):** a member's `POST /analyse` adds rows to
  the score history and the verdict-shadow log. `with_model_verdicts` reads that log for an
  idea that keeps no `model_verdict`, on its dive day or the next, matching by symbol and score
  to four decimals; two matching rows with different verdicts leave the idea without one, and
  it is not bought (fails closed). A member's analysis of a shelf stock that day with the
  identical score and another verdict would do that [inferred unlikely; not traced further].
  `with_history_identity` reads the score history the same way [not traced]. No BACKLOG entry.

## Tests [local reproduction]

- **New:** `tests/unit/test_shelf_promote_owner_only_fix053.py`, **13 tests**, through the real
  app with real sessions (an owner and a member), the real shelf (MUTECO and AUROPHARMA active),
  portfolios and managed list in the test's own folder, login required as in production:
  - a member (403) or an anonymous caller (401) promoting MUTECO, `muteco`, AUROPHARMA or a
    stock not on the shelf: the refusal does not mention the shelf, both ideas stay active,
    neither watchlist nor the managed list gains a stock, and **no byte** of the shelf, its
    event log, any portfolio or the managed list changes (8 cases);
  - the owner promotes as before (200, the idea promoted, the owner's watchlist and the managed
    list gain MUTECO, the member's does not); the machine key promotes onto the owner's
    watchlist; the owner still gets 404 for a stock not on the shelf, with nothing written; a
    member still reads the shelf;
  - every write route under `/discovery` takes `require_owner`, and the published schema lists
    no other.
- **On the old route** (`c8d3cdd`'s `discovery_api.py` with the new tests): **6 fail** (the four
  member cases: 200 and the idea promoted; the machine key: 401; the route walk: promote lacks
  `require_owner`), 7 pass (anonymous was already 401 with login required; the owner's path;
  the reads).
- **Related files** (`test_discovery_api.py`, `test_sector_naming_fix026.py`,
  `test_discovery_shelf.py`) with the new one: 88 passed.
- **Full suite** on `9034441`, through the memory guard: **PASS** (guard verdict exit 0): 9,447 passed, 5 skipped, 1 xfailed in the main step (441 s, peak anon 1,463 MB); 62 browser tests passed (1,079 s, peak anon 1,946 MB); finished 08:05 IST.
- **Guards:** broad-except OK (129 grandfathered), deletions OK (44 listed), architecture map
  matches the code, KT docs errors [], watches OK (65 open), handoff size within 8,192.

## Production read (step 4) [measured production evidence]

At the owner's standing word (CLAUDE.md section 9): a read-only probe
(`analysis_data/fix053/promote_probe.py`, piped through `railway ssh`, counts only), Mon 7 Dec
about 07:55 IST. Accounts: 1 owner, 1 member. `shelf_events.jsonl`: 104 added, 59 dropped,
14 re-dived, **0 promoted ever** (by anyone). The shelf: 45 active ideas, 59 dropped. So no
member (and no owner) has promoted an idea; nothing to undo.

## Self-review [code inspection; not the fresh review]

- `require_owner`'s paths: an owner session passes; a member gets 403; an anonymous call gets
  401 with login required and acts as the owner with it off (every owner route's posture,
  unchanged); the key acts as the owner (`PORTFOLIO_DEFAULT_USER_ID`).
- `get_current_user` is still used by the two reads. `ShelfStore.promote`, the pipeline and
  what is bought are unchanged; the only change in behaviour is who may call promote.

## Limits and what the reviewer should look at

- The tests run with login required. With it off, an anonymous call acts as the owner: the
  global posture, not this story's.
- The verdict-shadow lead above.

## Review input

- Baseline `c8d3cdd`, revision `9034441` (`story/FIX-053`, local only, one commit).
- `git diff c8d3cdd 9034441 | sha256sum` =
  `fa23cbcb735e1e0fa7f5e93aa07649edd588b207c35e92bb797e8f8689ed0dc0` (6 files, +201 −13).
- Manifest [FIX-053-manifest.json](FIX-053-manifest.json) (git blob and SHA-256 per file):
  review-input SHA-256 `a8f90b0b895cbbf68f5607fcc92bc3e7425a687a3109ceaf3b5da2dfcf2ce569`;
  `kt_manifest.py verify … --rev 9034441`: mismatches [].

## Production check (proposed, added with acceptance)

`FIX-053-W1`, read-only, once, a week after the deploy: the deployed revision contains the fix,
and the probe above counts no `promoted` event by a member's account since the deploy.
