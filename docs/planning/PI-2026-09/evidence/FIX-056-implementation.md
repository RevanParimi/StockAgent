# FIX-056 — implementation receipt: anonymous callers cannot read an account's stocks

**Story:** [FIX-056](../stories/FIX-056.md), P1, the owner's word of 8 Dec 2026 ("fix the anonymous
reads first", the narrow fix; SA-032 stays stretch). Origin: BACKLOG B-178 (MOD-10, measured on
production 2 Dec). Profit-path step: none directly; the owner's word: the book's contents stay
private.

**Lane: decision path** (the card's): who can read an account's data (AGENTS.md step 4).
**Status: `in_progress`, handed over at the context budget (TOKEN-2).** The code is committed on
`story/FIX-056` (`ef06c6a`), but the full suite on it **failed** in one browser test (below), so it is
not yet `review_required`. **Next step:** run the Atlas browser suite with its full node output (a
scratch pytest wrapper, as for earlier browser tests), find the failing subtest, fix it on
`story/FIX-056` (amend or a second commit), rebuild the Atlas, run the full suite again through the
guard, refresh the digest and manifest below, then set `review_required`. That session self-reviews
the whole story diff (a story built across two sessions; the receipt names both).

## Phase

- **Implementation** (autopilot `1208-2059-p4`, code-server, Opus 5.5 at xhigh, Tue 8 Dec 2026
  from 20:59 IST). Baseline **`031c3b2`** (`main`). **Revision: `ef06c6a`** on `story/FIX-056`
  (local only, one commit).
- **Production:** nothing read, written, run or spent.
- Box check "nothing new"; triage: 0 causes pending (8 Dec's list already worked); the health line
  for 7 Dec was already written.

## What was built

| Where | Change |
|---|---|
| `services/api/routes/ui_data.py` `get_watchlist` | No user id gives `{"watchlist": [], "tickers": []}` (200) before any store is read: never the default user's watchlist (the `or settings.PORTFOLIO_DEFAULT_USER_ID` fallback is gone) and never the legacy file's. A signed-in user reads their own, as before |
| `get_managed_tickers` | Takes `get_current_user_or_machine`: a session or the machine key, else 401 while sign-in is required. **Role check used:** `user.get("role") == "owner"`, the check `require_owner` makes (`auth.py:164-180`); the machine key resolves to the owner passthrough. The owner and the key get every field; anyone else gets each entry's `sym`, `name`, `sector`, `enabled` only (`_MANAGED_MEMBER_FIELDS`, a whitelist: a field added later reaches the operator only) |
| `bootstrap` + `_bootstrap_viewer` | No user gives `WATCHLIST: []`, and the suggestions leave out no stock on account of a watchlist (they excluded the file's list, which named it by omission). An invalid or expired token reads as no token here (the market data still loads; the boot check sends the browser to the sign-in) |
| `_shared_symbols` docstring | The managed names go to every signed-in account |
| `tests/unit/test_anonymous_reads_fix056.py` (new) | 26 tests, below |
| `tests/unit/test_api_auth_lockdown.py` | A stale comment ("GET endpoints stay ungated ... pre-login") rewritten; its assertion (sign-in off: 200) is unchanged |
| Docs | KT (`TECHNICAL_DESIGN.md`) section 10 "Interface and chat rendering": the three reads' rule with an example, and the shared-stocks bullet; `M10-interface.md`: item 1, the B-178 row, table 1.1 (counts with the `995c101` figures kept), check 7, open question 1; `PRODUCT_MAP.md`: the "one exception remains" sentence replaced; `TEAM_TESTING_GUIDE.md` case 11-S; the Atlas's M10 example table and two notes (`curated/atlas/M10.yaml`); the map's model regenerated and both pages rebuilt. `ARCHITECTURE.md` and `CHAT_ARCHITECTURE.md` say nothing of these reads: unchanged. The PDF is not rebuilt (owner's rule) |

Not changed (SA-032's): the `/analytics`, `/ui/rl` and `/history` reads, `/openapi.json`. No screen
changed: both screens that read the managed list already read `tickers` with `[]` as the default
(`logs.jsx:255-258`, `analytics.jsx:284`, `:293`), and the fetch wrapper drops a session only on a
401 to a request that carried one (`index.html:154-161`). The service worker never caches `/ui`
(`sw.js:43-44`), so an answer that now depends on the viewer is never served from a cache.

## Tests

Written from the card's rule, not from the code: two seeded accounts with different lists (owner
QOWNWATCHA, QOWNWATCHB, holding QOWNHELD; member QMEMWATCH), the legacy file (QFILEWATCH, MARUTI),
a managed list with `held` and `watchlist` origins, dates and one extra field. Through the real app
(`services.api.server.app`: every router and middleware), real sessions in a real `users.db`, real
portfolio files, sign-in required, the machine key set; yfinance replaced by a module that raises.
Each test runs with Atlas on and off.

| Test | What it holds |
|---|---|
| `test_an_anonymous_watchlist_read_is_empty_and_never_the_default_user_s` (×2 queries) | 200 and exactly the empty shape; no symbol of either account or the file; also with `?user_id=primary`; no portfolio folder created |
| `test_an_anonymous_bootstrap_names_no_watchlist_and_hides_none_by_it` | `WATCHLIST == []`; no private symbol; MARUTI (on the file, BUY 0.72 and rising) is suggested, as for any viewer with no list |
| `test_an_anonymous_managed_list_read_is_refused_and_names_nothing` | 401; no managed symbol, origin, cadence, date or extra field in the body |
| `test_each_account_reads_its_own_watchlist` | Atlas on: the owner's two, the member's one, nothing else; Atlas off: the legacy global list for both, as before |
| `test_a_signed_in_bootstrap_keeps_its_watchlist` | the owner's bootstrap: the file's list, MARUTI not suggested (unchanged) |
| `test_the_operator_reads_the_whole_managed_list` (owner, machine key) | the file's entries, every field |
| `test_a_member_reads_the_managed_names_without_origin_cadence_or_dates` | same symbols in the same order; each entry exactly `sym`, `name`, `sector`, `enabled` |
| `test_an_invalid_session_is_still_refused_where_it_was` | a bad token: 401 on the watchlist and the managed list; 200 with `WATCHLIST: []` on the bootstrap |
| `test_with_sign_in_off_no_session_is_still_the_owner` | `AUTH_REQUIRED` off: the full managed list, the file's `WATCHLIST`, the owner's watchlist (unchanged) |
| `test_no_anonymous_ui_read_names_an_account_s_stock` | every parameterless GET of the `/ui` router (13 today, read from the router), anonymous with `?q=Q`: no private symbol and no `origin`, `cadence` or `promoted_at` |
| `test_the_operator_screens_show_an_empty_list_on_a_refused_read` (×2) | both screens still read `tickers` with `[]` as the default |

- **On the old code (`031c3b2`'s `ui_data.py`, the new tests): 14 failed, 12 passed** (the 12 pin
  what must not change: signed-in reads, the operator, sign-in off, the screens).
- On the revision: the new file, 26 passed; with the neighbours
  (`test_api_auth_lockdown`, `test_watchlist_save_fix032`, `test_score_history_fix010`,
  `test_ui_no_invented_figures_pr001`, `test_atlas_singletons`, `test_idea_supply_pr004`,
  `test_m0_require_owner`, `test_m0_auth_dependency`, `test_shelf_promote_owner_only_fix053`):
  **510 passed**.
- Command: `.stockai/bin/python -m pytest -q -p no:cacheprovider tests/unit/test_anonymous_reads_fix056.py`
- **Full suite** on `ef06c6a` through the memory guard (`scripts/ci/guarded_suite.py`): **FAIL: main step 9,734 passed, 5 skipped, 1 xfailed (543 s, peak anon 1,508 MB); browser step 1 failed, 61 passed (1,237 s, peak anon 2,031 MB): tests/unit/architecture_map/test_viewer_browser_map002.py::test_atlas_browser_suite. The failing subtest's name fell outside the 4,000 characters the test keeps (log: analysis_data/fix056/suite_ef06c6a.log); suspect this story's Atlas edit (curated/atlas/M10.yaml: a sixth row in the M10 example table, new notes)**
- **Guards:** `check_broad_except.py` OK (129 grandfathered); `check_kt_docs.py` no errors;
  `tools/architecture_map/model/check.py` matches; `check_watches.py` OK; `check_deletions.py` OK;
  `check_handoff_size.py` OK.

## Decisions taken (routine, CLAUDE.md section 2)

- **An empty list, not a 401, for the anonymous watchlist** (FIX-006's recommendation and the
  card's): the route is optional-sign-in and the home page shows an empty pane, not an error.
- **Anonymous gets an empty watchlist with Atlas off too:** the global file is the owner's list in
  a one-user setup; `_own_symbols` already said an anonymous request owns nothing. A signed-in
  member with Atlas off still reads the global file (global by design, out of scope).
- **The managed list: 401 for anonymous, a whitelist for a member.** The card says "a sign-in is
  required"; the whitelist (the four fields the screens read) keeps a field added later from
  reaching a member. `get_current_user_or_machine`, not `get_current_user`, so the machine key
  keeps reading it.
- **The bootstrap reads an invalid token as none**, so an expired session still loads the market
  data; the watchlist and managed list keep their 401 for a bad token (unchanged).
- **The suggestions use the same (empty) list** for an anonymous caller: otherwise the file's
  stocks would be named by their absence.

## Self-review (same conversation; not a fresh review)

- `get_current_user_optional` with no token: the owner passthrough with sign-in off, `None` with it
  on; the new early return keys on the user id, so a dict without one also reads as anonymous.
- The managed GET under sign-in off: no token is the owner (full list, as before); a member token
  gets the whitelist; an invalid token now gets 401 where the open route answered 200. In the
  browser that only happens with a stale token, which the fetch wrapper then drops (M0's rule
  everywhere else).
- `_bootstrap_viewer` calls `get_current_user_optional`, which tags the request's model spend with
  the user (Atlas on); the bootstrap spends none.
- **Left as it was, low, recorded:** a signed-in viewer's bootstrap `WATCHLIST` is the legacy
  global file (production: none, so the built-in 5) with Atlas on too, not the viewer's own list;
  nothing writes that file with Atlas on (`PUT /ui/watchlist` writes the account's portfolio), and
  the home pane replaces it once `/ui/watchlist` answers. B-240.
- **SA-032's, not this story's:** the managed list's names still go to every signed-in member (the
  shared-stocks rule, FIX-010); a name outside the built-in universe says some account holds,
  watches or added it, without saying which or since when.
- **FIX-006** (planned, "do this story last"): its anonymous `/ui/watchlist` case (acceptance 1, 2
  and 4) is what this story does and tests; its sweep of other default-user fallbacks (acceptance
  3) and PRODUCT_MAP note (5, done here) remain. The review may narrow FIX-006 to its sweep.

## After the merge (for the review phase)

- Push in the next window (00:10-06:20 IST), the full suite on the exact commit first.
- Watch `FIX-056-W1` (to add on acceptance, STATE row and `config/milestones.yaml` together): after
  the deploy, read-only, the three anonymous GETs on production (`/ui/watchlist`,
  `/ui/bootstrap`'s `WATCHLIST`, `/ui/tickers/managed`): pass if the first two hold 0 symbols and
  the third answers 401; counts only in the receipt. The owner's screens: case 11-S.

## Review input (of `ef06c6a`; refresh after the fix)

- Baseline `031c3b2`, revision `ef06c6a` (`story/FIX-056`, local only, one commit).
- `git diff 031c3b2 ef06c6a | sha256sum` =
  `df938879d19c55b13a8b194335bb9a1935f340b27fd585c59f5ac54c6aff7bbe` (12 files, +420 −39).
- Manifest: [FIX-056-manifest.json](FIX-056-manifest.json), review input sha256
  `6a6888c41b73bbf03a760815ac52da1854096c27d7b718336dbc6c5a18ff1bcf`; verify with
  `scripts/docs/kt_manifest.py verify` on the revision.
