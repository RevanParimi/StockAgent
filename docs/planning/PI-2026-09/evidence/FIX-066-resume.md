# FIX-066 resume (built, review required, 18 Dec 2026)

**Done:** the whole story, committed on `story/FIX-066` (`2e8bdde2`, one commit on top of main `3aad1631`); guarded full
suite, screens suite, guards and proof passed on it (receipt, part "Phase 2"). Nothing uncommitted.

**Decisions:** receipt part "Design" (1-5) and phase 2's self-review list. The reviewer reads the diff and the code
itself (`git diff main...story/FIX-066`); this file is not its source.

**Files:** `services/data/stores/user_store.py` (schema 79-91; constants 95-103; `password_matches`, `set_password`
207-226; owner code 334-396; limit 398-458); `services/api/auth.py` (36-100); `services/api/routes/auth_api.py`
(signup 85-117, login 120-129, `/auth/password` 132-153); `services/api/server.py` (lifespan, first step);
`scripts/ops/owner_token.py`; `src/frontend/prototypes/{auth,settings,sw}.*`; `tests/hermetic.py`; tests:
`tests/unit/test_sign_in_fix066.py`, 8 older unit files, `tests/frontend/member_screens.test.mjs` (last 2 tests).

**Failing tests:** none.

**Next:** fresh-session review (Opus, xhigh; decision path): `git switch story/FIX-066`; review against the card's
"Done when"; on accept, merge to main, records to done (archive script, this file deleted), push in the window; then
production verification per the receipt's plan.
