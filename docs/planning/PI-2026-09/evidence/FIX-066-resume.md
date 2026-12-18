# FIX-066 resume (phase 1 handed over, 18 Dec 2026 05:50 IST)

**Done:** the whole product change and its tests, green, **uncommitted** in the tree (branch `story/FIX-066` exists at
`c612c3cd` with no commits; `git switch story/FIX-066` carries the diff). Design and decisions: receipt part "Design".

**Files:** `services/data/stores/user_store.py` (schema +2 tables ~68-90; constants ~92-104; `password_matches`,
`set_password` ~200-225; owner code ~340-390; limit ~393-460); `services/api/auth.py` (posture check, `client_address`,
`bearer_token`, ~31-110); `services/api/routes/auth_api.py` (signup, login, `/auth/password`); `services/api/server.py`
(lifespan first step); `scripts/ops/owner_token.py` (new); `src/frontend/prototypes/{auth,settings}.jsx`; tests:
`tests/unit/test_sign_in_fix066.py` (new, 23), 8 older files, `tests/frontend/member_screens.test.mjs` (+2 at the end).

**Failing tests:** none known (not yet run: full suite, screens suite, guards).

**Next, in order:**
1. `git switch story/FIX-066`; read `git diff` and the two new files.
2. Bump `src/frontend/prototypes/sw.js` VERSION v22 → v23; run the screens suite (`npm run test:frontend:screens`).
3. Docs: CODEBASE.md ~409 (auth paragraph, table row `POST /auth/password`); TECHNICAL_DESIGN §10 (a sign-in paragraph
   near 4879; 4564 "first signup takes the default id"); TEAM_TESTING_GUIDE new 11-T; BACKLOG B-180 ((a) and (c) settled,
   (b) open); docstrings `core/delivery/alerts.py` ~451, `tests/unit/test_operator_notices_owner_only_fix008.py` ~140;
   `scripts/seed_fixture_ui.py:7` and `scripts/ui_responsive_audit.mjs:25` start with `AUTH_REQUIRED=true`.
4. Map: curated route + script, Atlas `M10.yaml:79` step; `generate.py`, `check.py`; rebuild the Atlas page.
5. Stage new files; guards; guarded full suite (background); commit on the branch; `autopilot.sh proof main..HEAD`.
6. Records on main: `review_required`, this file replaced for the reviewer.
