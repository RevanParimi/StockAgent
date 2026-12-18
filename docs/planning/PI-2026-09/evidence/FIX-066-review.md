# FIX-066 fresh-session review: sign-in on in production, one-time owner code, sign-in limit, password change

**Verdict: accepted.** Reviewed by autopilot `1218-0713-p10` (Opus 5.5 at xhigh, 18 Dec 2026, from 07:13 IST),
a **fresh session** that built none of FIX-066, by [REVIEW.md](../REVIEW.md). No critical, high or medium finding;
three low ones, routed to **B-304**. A harness finding of the phase (the push gate's proof after a merge) is **B-305**.

## What was reviewed

- Story [FIX-066](../stories/FIX-066.md), receipt [FIX-066.md](FIX-066.md) (phases 1 and 2), the whole diff, read
  from the code (not from the resume file).
- Baseline `3aad1631` (main), revision `2e8bdde2` (`story/FIX-066`). `git diff 3aad1631 2e8bdde2 | sha256sum` =
  `c0c2fdbbffd7c13937f43dda8b312c8191f77a4d266ec728ff7c36f1d4960249`, the receipt's value; 36 files, +995 −72.
- Drift: main moved from `3aad1631` to `79676323` by records only. Merged as **`fd9d75a1`**; `git diff 2e8bdde2
  fd9d75a1` is those 4 records files alone (HANDOFF, STATE, the receipt, the resume file), so main's code is the
  reviewed code.

## The contract checked

1. Production (`RAILWAY_ENVIRONMENT_NAME` or `RAILWAY_ENVIRONMENT` = production) does not start with `AUTH_REQUIRED` off.
2. No signup makes the owner except with an operator-minted code: once, before it expires, only while no owner exists.
3. 5 wrong passwords per account or 20 per visitor address in 15 min: the next try waits (the right one too), with a
   plain message and `Retry-After`; it signs in once the oldest failure leaves the window.
4. A signed-in user changes the password only with the old one; the other sessions end.

## Independent adversarial traces

1. **An empty `users.db` with sign-in on, a visitor signs up:** no code → `code == ""` → 403 "An invite code is
   required", nothing written. A guessed `own_…` → `redeem_owner_token`: the `UPDATE` spends 0 rows →
   `OwnerTokenRefused` → rollback → 403 before any `INSERT`, whatever the email (so no new "email taken" answer,
   unlike B-180 (b)'s invite path). Consumers of "who is the owner": `owner_ids()` stays empty; `alerts.owner_audience`
   falls back to the default user; `active_user_ids` with Atlas on and sign-in on fans out to nobody (as before). With
   a minted code: one transaction writes the owner as `primary` (the book's id), then the Atlas mirror, then a session.
2. **A spray from one address rotating the left part of `X-Forwarded-For`:** the rightmost public entry is counted;
   private, shared, loopback and link-local entries are skipped (test `the_address_is_the_rightmost_public_one`).
3. **A stolen session guessing the old password on `/auth/password`:** each wrong old password is counted under the
   account's key; the 6th try is 429 and so is the next sign-in (test `wrong_old_passwords_count_toward_the_limit`).
4. **Two workers at once** (the app runs `uvicorn --workers 2`): review probe `analysis_data/fix066-review/race_check.py`
   (ignored; 2 processes x 6 threads, 14 tasks, scratch `users.db`, no network): 12 wrong tries released together for
   one account, 3 rounds: **exactly 5 counted (401) and 7 refused (429) each round**. Two owner codes redeemed at the
   same instant in two processes, 3 rounds: **one owner, one refusal, one account each round**.
5. **The real server:** `uvicorn services.api.server:app --workers 2` with `RAILWAY_ENVIRONMENT_NAME=production` and
   `AUTH_REQUIRED=false` (scratch data folder): both workers log the refusal, "Application startup failed. Exiting.",
   and the parent stops. Production read 18 Dec (read-only, names filtered, at the owner's standing word, CLAUDE.md
   section 9): `AUTH_REQUIRED=true`, environment `production`, so the deploy starts.

## Tests

- Each acceptance test of the card exists and goes through the routes: start-up refusal through the real app's
  lifespan (before any start-up step), no owner by signup, the Nth wrong try waits and the right one signs in after the
  wait (expected `Retry-After` 900 s and "10 minutes" come from the policy, not from the code), the change needs the
  old password. No real transport: an app with the auth router alone, scratch `users.db` and `atlas.db`.
- The proof (receipt phase 2): the tests fail with the product files put back.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| 1 | low | `user_store.py` `reserve_login_attempt`; card item 3 | Anyone who knows an account's email can keep its sign-in waiting by sending 5 wrong passwords every 15 min (the receipt's accepted risk). Signed-in sessions are untouched; the only way to clear it is SQL on the box. The card's "no lockout for good" holds: every wait ends by itself. | B-304 (a) |
| 2 | low (inferred) | `auth.py` `client_address` | `request.headers.get("x-forwarded-for")` reads the **first** such header. If Railway's edge adds its own header line instead of appending to a client's, the client's value is read and a client chooses the address counted (it can then get past the address limit, or charge another address). The account limit holds either way. One-line fix: join `headers.getlist(...)`. | B-304 (b); added to the production check |
| 3 | low | tests | The two-worker claim (TECHNICAL_DESIGN: "tries sent together to both workers cannot pass the cap together") has no suite test: a change to plain `BEGIN` would pass the suite. The review probe shows it holds today. | B-304 (c) |

Seen and left as they are: the defensive `in_transaction → commit` in `reserve_login_attempt` does what the module's
other writes already do with a transaction left open, and `create_user`'s new rollback narrows that case; the
window's `DELETE … WHERE at <= ?` is not served by the `(scope, key, at)` index, but the rows it scans stay few at the
rate scrypt allows. [M10-interface.md](../../modules/M10-interface.md) (a dated read of 2 Dec) still says the first
signup is the owner: a dated record, left as written; B-180 carries the change.

## Documentation

CODEBASE (auth section, `/auth/password`, `AUTH_REQUIRED`), TECHNICAL_DESIGN (sign-in paragraph, operator notices),
TEAM_TESTING_GUIDE 11-X, B-180, the map and both pages describe the reviewed behaviour. No PDF change.

## Commands and results (all on `2e8bdde2`, a detached worktree)

- Focused: 13 auth-related unit files (`test_sign_in_fix066.py`, the 8 changed ones, `test_m0_user_store.py`,
  `test_m0_require_owner.py` and others): **484 passed** in 24 s. Browser: the 2 new `member_screens` tests: **2 passed**.
- Guards: lock, broad-except, KT docs, map `check.py`, watches, deletions, HANDOFF size, resume: **all exit 0**.
- Not run again: the guarded full suite (the builder's run on this revision: 10,696 + 62 browser passed; the merge
  adds records only, and the runner's pre-push suite runs on the merge commit).
- `autopilot.sh proof` on main after the merge and this records commit: **`proven  FIX-066: fails without the fix (1 failed, 7 passed in 1.94s), passes with it (449 passed in 29.48s)`; 0 not proven** (before this commit it said NOT PROVEN: B-305).
- Not exercised: Railway's real `X-Forwarded-For` (the production check below), a phone install of the new screens.

## Production verification (FIX-066-W1, after the push and deploy)

The receipt's plan, plus finding 2: `/health` up (the start-up check passed); `POST /auth/signup` with no code → 403;
six wrong sign-ins for a made-up `example.invalid` email → the sixth 429; 21 wrong sign-ins on made-up emails from the
box → the 22nd 429 (401: Railway names no visitor; B-304 (b) then says the address limit is off there); if 429, after
16 min (the window) the same 22 each with a made-up `X-Forwarded-For` that changes every time → the 22nd still 429
(401: the client's header is read; B-304 (b) becomes a FIX). The owner signs in as before. Only self-expiring
failure rows are written.
