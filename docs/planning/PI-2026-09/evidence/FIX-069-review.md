# FIX-069 — fresh-session review

Story: [FIX-069](../stories/FIX-069.md) · implementation receipt: [FIX-069.md](FIX-069.md) · lane: decision path (who can
sign in to an account). **Fresh session:** autopilot `1221-1027-p4`, Opus 5.5 at xhigh, 21 Dec 2026; it did not build the
story (built by `1221-0945-p3`). **Verdict: accepted.** Merged to `main` as `b93833b0`.

## What was reviewed

- `story/FIX-069` at `ce046237`, one commit on `c1ce6698` (the merge base). Diff digest
  `git diff c1ce6698 ce046237 | sha256sum` = `c1aae45fbf74dc58…`, the receipt's value (no drift). The merge `b93833b0`
  leaves `services/` and `tests/` identical to `ce046237` (`git diff ce046237 b93833b0 -- services tests` is empty).
- Read: the whole code and test diff, `services/api/auth.py` (`_visitor_address`, `_header_entries`, `client_address`), its
  two callers (`routes/auth_api.py:122` sign-in, `:145` password change), `user_store.reserve_login_attempt`, the
  test file's fixtures (temporary databases, a frozen clock, no network), the design paragraph and the map changes.

## The contract checked

The address the limit counts is the visitor's, as Railway's edge names it, and nothing a client writes can move it while
Railway sets that header; without a usable `X-Real-IP`, FIX-066's fallbacks hold, now over every `X-Forwarded-For` line;
caps, window, hashed keys and the account limit are unchanged.

## Independent adversarial traces

1. **One visitor behind Railway** (`X-Real-IP: v`, `X-Forwarded-For: v, e_k` with `e_k` rotating): `client_address` → `v`
   → `reserve_login_attempt(email, v)` → a `login_failures` row `("address", hash(v))` per try → the 21st wrong sign-in
   from `v`, on any account, finds 20 rows in 15 min and answers 429 with `Retry-After`. FIX-066's code counted `e_k`:
   20 tries spread over many keys, and each key shared by every visitor on that edge address.
2. **A client sends its own `X-Real-IP`**: if Railway replaces it, or adds its own after it (a later line or a later
   comma entry), the edge's value is counted. If Railway kept a client's value as the last one, a client could choose
   the counted address. Code cannot settle this; the production probe does (made-up public values), as the card says.
3. **Where requests come from:** the service has one domain, `stockagent-ai.up.railway.app` (`railway domain list`,
   read-only), no custom domain or CDN, so members and the probe pass the same edge. Railway's request log of
   FIX-066-W1 (the builder's extract, counts re-read here): 28 tries, one `srcIp` (a global IPv4), two edge regions.
4. **Header shapes** (a direct probe of `client_address`): absent or empty → fallback; spaces stripped; a mapped IPv4
   unwrapped; IPv6 counted by its /64; private, shared (100.64/10), loopback and multicast values → fallback; a value
   with a port, brackets or a trailing comma → fallback (the probe would show it as a fail); header names match in any
   case; three `X-Forwarded-For` lines read as one list; 5,000 private entries → the connection address, at once.

## Tests

- The 5 new tests (section 6 of `tests/unit/test_sign_in_fix066.py`) run through the HTTP route and assert 401/429/200,
  with expected answers that follow from the caps, not from the code. With `c1ce6698`'s `auth.py` put back: **4 failed**
  (200 where 429 is due) and the fallback test passed, as the receipt says.
- Four wrong implementations written for this review, each caught: the first `X-Real-IP` entry (2 tests fail); any
  `X-Real-IP` entry from the right (1); `X-Forwarded-For` before `X-Real-IP` (1); one constant address (5).

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| — | — | — | No critical, high, medium or low finding. | — |

Not a finding, recorded so a later reader knows: when `X-Real-IP` is missing or unusable, the limit quietly falls back
to the rightmost `X-Forwarded-For` entry, which on Railway is the rotating edge address (FIX-066-W1's failure). That is
the card's "keep the present fallbacks"; `FIX-069-W1` checks the first deploy, and the probe must use made-up **public**
addresses (a private one is skipped and proves less).

## Documentation

`docs/TECHNICAL_DESIGN.md` (sign-in paragraph) describes the reviewed order; the map (`model.json`, `TREES.md`) and the
Atlas page are regenerated. `TEAM_TESTING_GUIDE.md` 11-X tests the account limit (unchanged); its status note now names
FIX-069 and its watch. The per-address limit is engineering's probe, not a human case.

## Commands and results (detached worktree at `ce046237`; the merge adds records only)

- `pytest tests/unit/test_sign_in_fix066.py`: 28 passed. With the base `auth.py`: 4 failed, 1 passed (the new tests).
- `tests/unit/architecture_map/test_guard.py`: 123 passed. Guards: broad-except OK (128 grandfathered), deletions OK
  (49), lock OK, map `check.py` OK; on `main` after the records: watches, HANDOFF size, resume (below).
- Not run again: the guarded full suite (the builder's run on `ce046237`: 10,739 passed, 5 skipped, 1 xfailed, browser
  62 passed); the runner's pre-push suite runs on `main`'s tip. No stress test was run.

## Production verification (`FIX-069-W1`, after the push and deploy)

As the receipt's plan: 22 wrong sign-ins on 22 made-up `example.invalid` emails → 429 by the 21st, the run's rows under
one address key; after 16 min, 22 more, each with a different made-up public `X-Real-IP` and `X-Forwarded-For` → still
429 by the 21st. A fail is a FIX card. `production_verification`: pending deployment.
