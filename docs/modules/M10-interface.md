# M10 Interface: deep dive

Card [MOD-10](../planning/PI-2026-09/stories/MOD-10.md). How each fact was found:

| Mark | Meaning |
|---|---|
| **[M]** | Measured by read-only reads on 2 Dec 2026, about 23:10 to 23:45 IST: production (commit `040f217`, live since 04:12 IST, Railway deploy `b8643fd5`). SQLite files opened `mode=ro` and the console archive read through `railway ssh` (counts, dates, flag values and names only: no address, user id, session token, invite code, chat text or company name was printed), and **34 anonymous GET requests to the public URL** (one each, except the managed list twice and `/ui/bootstrap` once more at the end; no sign-in, no body; counts and sizes printed, never a symbol or a price). Accounts are called A (the owner's) and B (the member's) |
| **[C]** | Read from the code at `995c101` (main). `git diff --stat 040f217 HEAD` over `services/api/`, `src/frontend/`, `user_store.py`, `chat_session_store.py` and the `Dockerfile` is empty: production runs the same M10 code. `config.yaml` and `base.py` differ in SHADOW-1 settings only. Cites are the same in both |
| **[L]** | Reproduced on the build box with the real routes, a scratch folder, no network and no production (`analysis_data/mod10-reads-1202/m10_repro.py`, `m10_repro2.py`; the Opus check re-ran both from scratch folders and got the same answers; a wrong password took 36 to 53 ms across the runs), or in a real Chromium against a local server (`m10_sw.mjs`; the check read it and did not run it) |
| **[I]** | Inferred from [C] or [M]. Not seen happen |

## Read this first

M10 is the front door: **91 handlers** in 15 files (14 route files and `server.py`, counted by decorator; the curated map lists 17 routes for 10.1), a sign-in built on two SQLite files, a web app of 23 files that the server hands out as they are, and a chat assistant that spends model money. It changes no buy, sell, size, grade or ledger row; what it can start is a research run, a review, a discovery run or an account change, and only the owner can start most of those. Six things hold the rest together.

1. **Production demands a sign-in (`AUTH_REQUIRED` is `true` [M]), yet 30 of the 91 handlers answer anyone**, and two of them name an account's stocks. `GET /ui/watchlist` takes an optional sign-in, and with none it falls back to the owner's id: an anonymous request got **21 stocks** in production [M], 3 of 3 locally [L] (`ui_data.py:1185-1193`). `GET /ui/tickers/managed` has no check at all and returns 50 entries, **33 marked `origin: held`, each with its `promoted_at` date** [M] (28 of the 33 are on and 5 are off; the other 17 have no origin, 16 on): the stocks a book holds or has held (M5 switches a sold stock off and keeps it) and about when each joined the list (`ui_data.py:3777-3783`; `promotion.py:153`). A third read, `GET /ui/bootstrap`, returns `WATCHLIST` from the legacy file `data/watchlist.json` (`ui_data.py:499-509`, `:1053`); production has no such file, so it returned the built-in default of 5 [M], and it would name a list if the file existed. The other open reads are research data on the shared stocks: 8 `/analytics` routes (2,106 rows [M]), 5 `/ui/rl` routes, 2 `/history` routes. The route table is in 1.1. **This is B-178**; the story that covers it is SA-032, a stretch card only the owner can promote. **FIX-056 (8 Dec 2026, the owner's "fix the anonymous reads first") closes the three reads [C]:** with no user, `GET /ui/watchlist` answers an empty list in the same shape (never the default user's, never the file's) and `GET /ui/bootstrap`'s `WATCHLIST` is empty (an invalid token reads as none there, so the market data still loads); `GET /ui/tickers/managed` needs a session or the machine key (401 otherwise), and only the operator role (`role == "owner"`, the check `require_owner` makes; the key acts as the owner) gets `origin`, `cadence` and `promoted_at`: a member gets each entry's `sym`, `name`, `sector` and `enabled` only. The two screens that read it show an empty list on the 401. The other open reads stay SA-032's.
2. **Sign-in is sound at its core and has three gaps.** Passwords are scrypt-hashed with a salt, session tokens are stored only as SHA-256 hashes, the comparison is constant-time (`user_store.py:109-132`). But **nothing slows or records a wrong password** (20 in a row, 36 to 53 ms each, no lockout [L]; no log line, `auth_api.py:96-101`); **signup tells a visitor whether an email is registered** (409 for a registered email, 403 for a new one, with any made-up invite code [L]); and **on an empty `users.db` the first signup, with no invite, becomes the owner with the default id `primary`** [L] (`auth_api.py:69-79`), the id that owns `data/portfolio/primary`. `users.db` has no copy off the volume (the nightly backup stays on it, B-7), so a lost volume file is an open door [I]. Production holds 2 accounts. **B-180.**
3. **The service worker serves two account routes from its cache.** `sw.js` lists the paths it never caches and forgets `/auth`, so `GET /auth/me` and `GET /auth/invites` are answered stale-while-revalidate: the page sees the answer before the last one. Seen in Chromium: `/auth/me` returned the earlier user, `/ui/agents/tasks` (listed) was fresh [L]. The boot code takes that answer as who is signed in and whether the Operator tools show (`index.html:434-437`); the Invite screen shows the old list after a new code is made. Three more effects follow from the same cache: the next account on that browser sees the earlier account's **email** (`/auth/me` carries it, `settings.jsx:111`); a cached 200 hides an expired session from the boot check, which expects a 401 (`index.html:428-439`); and the account's email, the owner's invite codes and the `/events` and `/audit` answers stay in the cache on the device after sign-out [I]. **B-179.**
4. **The chat's guard rails are sound; its failures and its limits are not.** One message gets at most 4 tool rounds and then one last call with no deadline (so up to 5 model calls, each with up to 2 tries a model), a 45-second budget that is checked before each round and in the retry waits (a tool run or the pre-router is outside it), 13 tools, and a brief tool that reads only the caller's own book (`ui_data.py:3350-3352`, `:3633-3720`, `:2938-2976`). But a failed turn (a bad key, an empty credit) shows canned text as the answer, saves it as the assistant's turn and counts it against the quota [L] (**B-181**; `/ui/chat` does this for every error, the stream for every error but a rate limit); and one message started **3 research runs while the separate analysis quota stayed at 0** [L], with no length limit on the message (**B-182**).
5. **The web app has been idle.** The two sessions on file were last used on 27 Nov at 08:05 UTC and 26 Nov at 17:34 UTC (the row of a signed-out session is deleted, so this is the last use of the sessions that are still open), the console archive, which starts on 30 Nov, holds **13 access lines from 30 Nov to 2 Dec before my probes** (12 health checks and one discovery run), the chat made 35 model calls since 16 Jul and 2 in the last 14 days, and member B's chat was used 5 times, all in October [M]. So there has been no signed-in use since 27 Nov, and what is latent is the use of each finding below; **B-178's exposure is live now and measured**, and the rest matters when a second member joins or the app is shown to someone. (Anonymous use between 27 and 30 Nov cannot be seen: the archive starts on 30 Nov.)
6. **The interface writes almost no log of its own.** Of the sign-in code only "owner account created" and "account deleted" reach the log (`auth_api.py:77`, `:146`); a new member, a wrong password, an invite used, a chat turn write **no log line** of their own: only uvicorn's access line (a proxy address, no user), a row in `users.db` for a signup or an invite, `llm_calls` rows for a chat turn (with the user id when Atlas is on: 22 of 35 have one [M]) and the turn's text in `chat_sessions.db`. The in-memory log the owner's Logs screen shows is per worker and lost at a restart (section 3).

**What this deep dive found, each a BACKLOG entry** (nothing reaches a buy, sell, size or grade; no code changed):

| Entry | In one line | Reaches money? |
|---|---|---|
| **B-178** | Anonymous reads name an account's stocks: the owner's watchlist (21), the managed list's `held` origin (33) and dates; `/ui/bootstrap` would name the legacy list (none in production). **Live now**, not latent; closed by FIX-056 (8 Dec 2026) | no (privacy; "who can read an account's data" is decision-path by AGENTS.md) |
| **B-179** | The service worker answers `/auth/me` and `/auth/invites` from its cache | no |
| **B-180** | No throttle or log for wrong passwords; signup names registered emails; first signup on an empty `users.db` is the owner | no (an open door only if the file is lost) |
| **B-181** | A failed chat turn shows canned text as the answer, saves it and counts the turn | no (a wrong sentence) |
| **B-182** | Chat starts research runs outside the analysis quota; no length limit; a failed stream is re-sent | model spend, bounded by 30 turns a member a day |
| **B-183** | Public market routes call Yahoo on every request, with no cache and no limit | no |
| **B-184** | Account deletion leaves `analyse_usage` rows and the id in `invites.used_by` | no |
| **B-185** | `check_scheduler_key` has no caller; the map and a docstring describe a gate no route uses | no |
| **B-186** | The app loads React's development build and Babel from two CDNs; some screen text states what nothing checks | no |
| **B-187** | The chat names buy and sell picks and a "lean" for tomorrow; nothing checks its words the way the brief's are | no (tone, not advice) |

## 1. In one tree

```
M10 Interface: who may ask, what they see, what they can start
├── 10.1 API routes ........ 91 handlers, 14 route files + server.py (server.py:511-524, :531-587)
│                           one FastAPI app, 2 workers (Dockerfile CMD), CORS "*" without cookies
│                           the static app and an SPA fallback are served by the same process
├── 10.2 Identity .......... bearer sessions: auth.py, auth_api.py, users.db (user_store.py)
│                           roles owner and member; the machine key X-Scheduler-Key acts as the owner
│                           quotas: chat turns and analyses a day for members; the owner is exempt
├── 10.3 Screens ........... src/frontend/prototypes, 23 files in the image, no build step
│                           React 18 and Babel from unpkg, marked and DOMPurify from jsDelivr
│                           member screens in index.html's list; operator screens loaded for the owner only
│                           sw.js: a shell cache, an installable app and web push
└── 10.4 Chat assistant .... POST /ui/chat/stream (+ /ui/chat), ui_data.py:3197-3755
                            13 tools, a pre-router, a 4-round loop, chat_sessions.db for 12 messages
```

TREES.md and the curated map (`M10-interface.yaml`) have the flow, and [CHAT_ARCHITECTURE](../CHAT_ARCHITECTURE.md) the chat's own design. What follows is what they do not show.

### 1.1 Who may ask: the 91 handlers by what they check **[C]** (the AST of every route file, `route_table.py`)

| Check | Handlers | Which |
|---|---|---|
| **No sign-in** | 28 (30 at `995c101`) | `POST /auth/signup`, `/auth/login`; `/health`, `/tickers`, the SPA catch-all; `GET /delivery/push/public-key` (a public key, by design); **8 `/analytics/*`** (incl. `rl-export` and the Power BI feed); **5 `/ui/rl/*`**; **2 `/history/*`**; **7 `/ui`**: `agents`, `agents/tasks`, `trending`, `tickers`, `market/summary`, `nifty-ranges`, `categories` (`bootstrap` and `tickers/managed` moved below by FIX-056, 8 Dec 2026) |
| Optional sign-in | 4 (3 at `995c101`) | `GET /ui/watchlist` (no user: an empty list; it fell back to the owner before FIX-056, B-178), `GET /ui/bootstrap` (no user, or an invalid token: an empty `WATCHLIST`; since FIX-056), `GET /ui/search`, `GET /ui/learnings` (both fall back to "owns nothing": `ui_data.py:322-346`) |
| Signed in (`get_current_user`) | 30 (31 at `995c101`) | `/portfolio/*` (12), `/delivery` brief, weekly, alerts, push subscribe and unsubscribe (5), `/discovery` shelf, latest screen (2; promote moved to the owner's row by FIX-053, 7 Dec 2026), `/events/{sym}` (a member only for stocks they may see, `events_api.py:51`), `/analyse` (+ analysis quota), `/auth` logout, me, invites, delete (5; the two `/auth/invites` handlers refuse a member in their body, `auth_api.py:119-120`, `:126-127`, and `DELETE /auth/account` refuses the owner, `:134-136`), `/ui/feedback`, `/ui/chat`, `/ui/chat/stream` (+ chat quota), `PUT /ui/watchlist` (the owner only on the older, Atlas-off branch) |
| WebSocket token | 1 | `/ws/stream` (analysis quota; the token rides in the subprotocol `sa.bearer`, `auth.py:112-140`) |
| User or machine key | 2 (1 at `995c101`) | `GET /audit/summary`; `GET /ui/tickers/managed` (since FIX-056: the owner and the key get every field, a member each entry's `sym`, `name`, `sector` and `enabled`) |
| Read-only token or an owner's session (`require_status_reader`) | 1 (since SA-041, 11 Dec 2026) | `GET /ops/status`: `X-Ops-Token` equal to `OPS_READ_TOKEN`; the machine key is refused, and so is no sign-in also while `AUTH_REQUIRED` is off |
| **Owner or machine key** (`require_owner`) | 26 (28 owner-only routes in effect, with the two invite routes; 25 at `995c101`) | `/scheduler/*` (4), `/ops/*` (3), `/delivery` run-brief, run-weekly, outbox (3), `/discovery` run, promote and shelf removal (3; promote since FIX-053, 7 Dec 2026), `/portfolio` run-advisor and deposit (2), `/audit/backfill`, and 10 in `/ui` (agent weights and tasks, categories, the five managed-ticker writes, `/ui/logs`, `/ui/logs/stream`) |

Production, anonymous GETs [M]: the 401s are `/auth/me`, `/portfolio`, `/delivery/brief/latest`, `/delivery/outbox`, `/ops/errors`, `/scheduler/status`, `/ui/logs`, `/audit/summary`, `/discovery/shelf` and `/events/MARUTI`; the 200s are the 30-handler list's reads, the two optional-sign-in reads (`/ui/watchlist`, `/ui/learnings`), the static files, and `/docs`, `/redoc` and **`/openapi.json` (82 paths)**, which any visitor can read. A path under one of the listed namespaces that is not a route answers 404; any other path, `auth/` and `audit/` included, gets the HTML page and a 200 (`server.py:569-587`: the list has `ui/`, `api/`, `scheduler/`, `analytics/`, `portfolio/`, `discovery/`, `events/`, `delivery/`, `history/`, `ws/`, `analyse`, `ops/`). The owner's operator screens' source files (`agents-page.jsx` and the rest) are also served to anyone; the app hides them, the server does not (KT section 10; the guard is `require_owner` on every write and on the logs).

### 1.2 How a request is identified **[C]**

```
Authorization: Bearer <token>
├── valid session (not expired) ─► that user; last_seen is written (every call, user_store.py:225-228)
├── a token that is invalid or expired ─► 401, always (even with AUTH_REQUIRED off)
├── no token and AUTH_REQUIRED false ─► the owner ("primary"): every owner route is open
├── no token and AUTH_REQUIRED true ─► None ─► 401 on a signed-in route
│                                          or whatever an optional route does with None
└── X-Scheduler-Key equal to SCHEDULER_KEY ─► the owner, on require_owner and the audit read only
    (SCHEDULER_KEY unset: no key matches; there is no "open" mode, see B-185)
```

Cites: `auth.py:60-99`, `:164-180`. Production has `AUTH_REQUIRED=true` and `SCHEDULER_KEY` set **[M]**. `get_current_user_optional` also tags the request's model spend with the user (`log_store.current_user_id`, `auth.py:45-57`, Atlas on).

### 1.3 The figures **[M]**

| What | Value |
|---|---|
| Accounts (`users.db`) | 2: one owner (id `primary`), one member; created 26 Jul and 11 Oct; all consented |
| Sessions | 2, **both on one account**, both 30-day, created 13 and 18 Nov, last used **27 Nov 08:05 UTC** and **26 Nov 17:34 UTC**; none expired |
| Invites | 2: 1 used, 1 unused (made 11 Oct, never expires) |
| `chat_usage` | 2 rows (member B, 11 and 16 Oct, 5 turns in all); the owner's turns are not counted |
| `analyse_usage` | 0 rows (nobody has used an on-demand analysis as a member) |
| `chat_sessions.db` | 2 rows, one session, 27 Nov; no `chat_turns_archive` table yet (the sweep has moved nothing) |
| Chat model calls (`caller 'ui_chat'`, since 16 Jul) | 35, all successful; 212,011 input and 4,526 output tokens; 33 on `qwen/qwen3.6-flash`, 2 on a later model; 22 of the 35 carry a user id; 2 in the last 14 days |
| Canned or rate-limit text in stored chat turns | 0 |
| Console archive, 30 Nov to 2 Dec (before my probes) | 13 access lines (6 on 30 Nov, 3 on 1 Dec, 4 on 2 Dec): 12 are `GET /health`, one is `POST /discovery/run` (202). The rest of the 2 Dec file's 37 lines are my own probes |
| Web folder in the image | 23 files and 2 subfolders (`.well-known`, `icons`); `sw.js` `VERSION` is `v14`; `index.html` names React's **development** build; no `.md`, `.py` or `.map` file inside |

## 2. Data it keeps

| What | Where | One row | Others read it | On the volume |
|---|---|---|---|---|
| **Accounts, sessions, invites, quota counters** | `data/users.db` (SQLite, WAL; `user_store.py:29`, `:36-73`) | `users`: id, email, scrypt hash, name, role, `created_at`, `consent_at`. `sessions`: SHA-256 of the token, user, created, expires, last_seen. `invites`: code, creator, who used it and when. `chat_usage`, `analyse_usage`: one row per user and IST day | `atlas_store.mirror_user` copies a new account into `atlas.db`; the Atlas ETL reads it; the owner list (`owner_ids`) feeds operator notices (M9) | yes; 52 KB with an 833 KB WAL [M] (every signed-in call writes `last_seen` [I]) |
| **Chat turns** | `data/chat_sessions.db` (`chat_session_store.py:41-55`) | one row a message: session, user, time, role, text | only the chat | yes; 4 KB [M] |
| **Turns it moved out** | `chat_turns_archive` in the same file (`record_archive.py`) | the same row plus a reason | **no reader**; the account's deletion erases it | yes; **the table does not exist yet in production** [M] |
| **The owner's screen settings** | `data/agent_weights.json`, `agent_tasks.json`, `category_tickers.json`, `watchlist.json` (`ui_data.py:55-68`); `managed_tickers.json` (M5) | a small JSON file each | `GET /ui/agents`, `/ui/bootstrap`; the legacy watchlist (`/ui/bootstrap` returns it whatever the Atlas setting; the routes of a signed-in account use it only when Atlas is off; **production has no such file** [M]); **no analysis reads the weights or the task flags** (KT section 10; B-25) | yes; `_write_setting` keeps what a save drops in `data/archive/<name>.dropped.jsonl` (LOG-2) |
| **Per-account data it reads** | `data/portfolio/<user>/` (M5), `data/delivery/` (M9), the score history `data/scores.db` (M3), the shelf (M6), company events (M7) | see those modules | the routes of 1.1 | yes |
| **Self-heal checkpoint** | `data/self_heal_checkpoint_<YYYY-MM>.json` (`server.py:94-114`) | the stocks the start-up finished this month | the start-up only; one file a month, never removed (M1) | yes |
| **The log ring buffer** | memory, 1,000 records a worker (`log_buffer.py:38`) | time, level, short logger name, message | `/ui/logs`, `/ui/logs/stream` (owner) | **no**: per worker, lost at a restart; the owner's Logs screen shows whichever worker answers (M1) |
| **The browser's own state** | `localStorage` and `sessionStorage`: `sa_auth_token` (30-day sessions in localStorage, 24-hour ones in sessionStorage), `sa_key` (the machine key, if typed), `sa_theme`, `sa_last_ticker`, `sa_remembered`; the service worker's two caches (`sa-shell-v14`, `sa-runtime-v14`), which also hold `/auth/me` (the account's email) and `/auth/invites` (the owner's codes) after sign-out (B-179) | a string; a response | the browser | no: on the person's device |

Who else reads `users.db`: the sign-in itself, the Atlas mirror (`auth_api.py:45-61`, a no-op while Atlas is off, which it is not in production), the delete route, `owner_ids`, the Atlas ETL and the backup (the table row above). The chat's `get_portfolio_brief` and the Inbox read the **portfolio** folder, never `users.db`.

## 3. Logs it writes

| Log | What | Survives a redeploy | Read it |
|---|---|---|---|
| **Console archive** (LOG-1, M1) | every record at INFO and above, **uvicorn's access lines** (method, path, status, the proxy's address, no user) and Python warnings; masked | **yes**, from 30 Nov | `railway ssh`, `zcat data/logs/console/<day>.log.gz` |
| `telemetry.db` `app_logs` | WARNING and above from every logger | yes | `sqlite3 -readonly` |
| `telemetry.db` `llm_calls` | one row per chat model call: `caller 'ui_chat'`, model, tokens, latency, success, **user id when Atlas is on**, error class | yes | as above |
| `telemetry.db` `cost_by_user_day` | cost a user a day (Atlas C8) | yes | as above |
| In-memory ring buffer | the last 1,000 records of one worker | **no** | the owner's Logs screen |
| Browser console | `console.warn` lines of the app | no | the person's DevTools |

**What the interface does not log [C]:** a wrong password, a new member's signup, a signup refused for a bad invite, an invite used, a logout, a chat turn's text or its tools (the tool summaries go to the browser, not the log), an owner-route 403. The two sign-in lines that exist are the owner account's creation (`auth_api.py:77`) and an account's deletion with its id (`:146`). The 401s and 403s are only uvicorn access lines, with no account. In 30 days `telemetry.db`'s `app_logs` holds no WARNING from `ui_data`, `auth` or the routes [M] (the console archive itself starts on 30 Nov). A chat model failure is a WARNING (`ui_data.py:3731`) and a row in `llm_calls`; the sign of a dead key would be failures there (0 of 35 so far [M]).

**Lost for good:** the chat's text that was older than 7 days at a start before LOG-2 step B (those turns were deleted, not archived; the live file holds one session from 27 Nov [M]); the in-memory log at each restart; any `print()` output (M1); `last_seen` before the latest call (it is overwritten).

## 4. What it deletes

Checked against [DELETIONS.md](DELETIONS.md) (LOG-2): every delete below is listed there except what is marked.

| Delete | Where | Rule | Kept where |
|---|---|---|---|
| A new user row, when the invite is refused | `auth_api.py:86-88` (`delete_user` straight after `create_user`) | a bad or used invite code | nowhere (the row never became an account; Atlas is mirrored after, `:89`) |
| A session at sign-out | `user_store.py:232-237` | the route `/auth/logout` and `/auth/account` | nowhere (a login, not a record) |
| Expired sessions | `user_store.py:240-246`, run at start (`server.py:432-438`) and nightly (`retention.py:218-221`, Atlas on) | `expires_at` past | nowhere; the 2 sessions on file are 30-day and have not expired [M] |
| Chat turns past 7 days, beyond a session's newest 12 | `chat_session_store.py:140-161`, `:204-229`; the sweep (`:204-229`) runs **at each start only** (`server.py:424-428`), the archiving beyond 12 messages on every write (`:135`) | `SESSION_TTL_DAYS = 7`, 12 messages | `chat_turns_archive` (no reader) |
| An account's rows | `user_store.py:192-198`, with `atlas_store.delete_user_completely` and `chat_session_store.delete_user_turns` | the member's own "Delete my account" (the owner is refused, `auth_api.py:134-136`) | nowhere; **it leaves `analyse_usage` rows and the id in `invites.used_by`** [L] (B-184, added to DELETIONS' account row) |
| An owner setting's old value | `ui_data.py:62-68` (`_write_setting`) | every save of weights, task flags, watchlist or categories | `data/archive/<name>.dropped.jsonl` |
| A removed managed stock's folder | `ui_data.py:3834-3862` | the owner's `DELETE /ui/tickers/managed/{sym}` | `data/archive/removed_tickers/` (M5) |
| A browser's old caches | `sw.js:54-62` (`activate`) | a new `VERSION` | nowhere: on the device (not on LOG-2's list, like the ring buffer below: nothing on the volume goes) |

**Never pruned [C]:** `chat_usage` and `analyse_usage` (one row a user a day, tiny), `invites` (never expire, are never removed; an unused one from 11 Oct is still valid [M]), `users` of a member who never deletes. **Not a delete:** `last_seen` overwritten on each call; the ring buffer's 1,001st record pushing out the first (memory only, not on LOG-2's list because nothing on the volume goes).

## 5. When it runs

| What | When | Trigger |
|---|---|---|
| Every route | when called; nothing in M10 is scheduled | a browser, a service call or the owner |
| Session sweep, chat sweep | once at each start, in the worker that wins the singleton lock (`server.py:408-438`) | a deploy or a restart; the nightly retention repeats the session sweep (Atlas on) |
| The brief, review and discovery routes (`/delivery/run-brief` and the rest) | at the owner's word | `require_owner` |
| The 202 manual runs (`/scheduler/forecast`, `/daily-review`, `/backfill`, `/discovery/run`, `/portfolio/run-advisor`) | at the owner's word, as a background task | the owner or the key; each runs the same code as the job (M3 to M6) |
| `/analyse` and `/ws/stream` | per request; one run is about 8 model calls | a signed-in user; members have 10 a day |
| The service worker's `push` handler | when a push arrives (M9) | the sender |

TREES lists no M10 job, and none exists [C].

## 6. Settings

| Setting (variable) | Repo | Production | Changes |
|---|---|---|---|
| `auth.required` (`AUTH_REQUIRED`) | false (not in `config.yaml`) | **true** [M] | whether no token means "the owner" (false) or 401 (`auth.py:71`) |
| `SCHEDULER_KEY` (environment only) | unset | **set** [M] | whether the machine key works at all (`auth.py:96-98`, `:174-176`) |
| `chat.daily_quota` (`CHAT_DAILY_QUOTA`) | 30 (code fallback; `config.yaml` has no key) | variable unset, so 30 [M] | a member's chat turns a day; owner exempt; 0 is unlimited (`ui_data.py:3197-3216`) |
| `analyse.daily_quota` | 10 (`config.yaml:165`) | 10 | a member's `/analyse` and `/ws/stream` runs a day; **not the chat's tool** (B-182) |
| `portfolio.default_user_id` | `primary` | not set; the owner's id is `primary` [M] | the id the owner passthrough, the first signup and the optional-route fallback use |
| `llm.model_fast`, `llm.model_reasoning` | M1's table | same | the chat's tool loop (fast) and its fallback after a model's two tries (reasoning) |
| `delivery.*`, `atlas.enabled` | M9, M1 | `ATLAS_ENABLED` unset, so true | the Atlas mirror, per-user telemetry, the watchlist per account |
| **In code, no switch:** session life 24 h or 30 days (`user_store.py:205`), password length 10 (`auth_api.py:22`), scrypt `n=16384` (`user_store.py:34`), chat rounds 4, tries a model 2, turn budget 45 s, history 12 messages, the tool trace sent to the browser cut at 600 characters (the model gets the whole result), answer 700 tokens in the stream and 600 in `/ui/chat` (`ui_data.py:3350-3352`, `:3414`; the token limits at `:3277`, `:3315`, `:3675`, `:3718`; the trace cut at `:3641`, `:3651`, `:3710`), `SESSION_TTL_DAYS` 7, the WebSocket's 150 s (`stream.py:57`), the ring buffer's 1,000 (`log_buffer.py:38`), the service worker's `VERSION` | | | each needs a deploy |

A value that does not parse (`AUTH_REQUIRED=maybe`) stops the app at import (M1, section 6). `uvicorn --workers 2` is in the `Dockerfile`, not a setting.

## 7. How it fails

| Failure | What happens | What tells the owner | What does not |
|---|---|---|---|
| A wrong password, many times | 401 each, 36 to 53 ms of work [L]; no lockout | an access line | nothing counts or alerts (B-180) |
| `users.db` lost or empty | the first signup is the owner with id `primary` and reads `data/portfolio/primary` [L] | nothing | that the file is empty; `/health` stays `ok` (B-180) |
| `users.db` cannot be read | `verify_password` and every session lookup raise: a 500 on every signed-in route and on sign-in [I] | the error backlog (M12) | |
| A deploy (or restart) mid-request | the connection ends; the WebSocket closes; a chat stream stops after the tokens already sent | the deploy | a half chat answer is not saved (`_session_history_append` runs after the loop) |
| The model fails, rate-limited (the stream only) | the turn says "briefly rate-limited upstream" after up to 4 tries and 2 models, and is saved and counted; **`/ui/chat` shows the canned text for this too** (`:3321-3325`) | a WARNING, an `llm_calls` row | a quota that charges the failed turn |
| The model fails, any other error (or a tool's arguments fail to parse) | **canned text about MARUTI or TATAMOTORS is shown, saved and counted** [L] (B-181; `_mock_reply` is `:3328-3336`). A bad tool argument raises outside any model call (`int(args.get("days"))` at `:2991`, `:3003`, an unguarded `json.loads` at `:3302`) and so leaves **no `llm_calls` failure row** [C] | a WARNING (the stream's), a row for a failed model call | that the reader was told something no tool produced |
| The model asks for a tool that fails | a tool that catches its own error returns an error string, which goes back to the model; `_execute_chat_tool` catches nothing (`:2910-2929`), so one that raises ends the turn in the row above; no retry of the tool | nothing | |
| A chat answer is empty | "I couldn't compose a grounded answer ... try rephrasing" (`ui_data.py:3723`) | nothing | |
| Yahoo is slow or refuses | prices read 0 and the screen shows "—" (`_fetch_yf_price` returns `(0.0, 0.0)`, `:403-404`); nothing is cached | a DEBUG line | no alert; every public call asks again (B-183) |
| A second tab, another worker | the in-flight analysis table `_hub` is per worker, so two viewers of one ticker on different workers start two runs [I] (`stream.py:74`) | | model spend |
| An old browser script after a deploy | the first open runs the new `index.html` with the previous scripts; unknown screens render as Today (KT section 10) | | until the worker's `VERSION` changes |
| unpkg is down | React and Babel do not load: a first visit shows nothing; a repeat visit uses the worker's cache-first copy (`sw.js:102-117`) | nothing | (B-186) |
| jsDelivr is down | marked or DOMPurify do not load: the app renders, and the chat shows escaped text (`chat-markdown.js:20-21`, fails closed) | nothing | (B-186) |
| The bearer token expires | a 401 on a request that sent one clears it and shows the login screen (`index.html:159-162`) | | |
| A 403 on an owner route in a browser | **a prompt asks for "the API key"** (`index.html:167-177`) unless the call opts out (`saNoKeyPrompt`) | | a member sees a prompt they cannot answer |

## 8. Check it in production (read-only)

`railway ssh` from StockAgent with a piped script (the pattern of the M9 probes); counts and flags only.

| # | Check | Healthy |
|---|---|---|
| 1 | `AUTH_REQUIRED` and `SCHEDULER_KEY`: `os.environ.get("AUTH_REQUIRED")`, `bool(os.environ.get("SCHEDULER_KEY"))` | `true` and `True` |
| 2 | `users.db` (`mode=ro`): users by role; sessions total and expired; invites unused; `chat_usage`, `analyse_usage` rows | one owner whose id is `primary`; no expired session older than a day; unused invites you recognise |
| 3 | The `last_seen` of each row in `sessions`, and the `/auth/login` lines in the console archive | within the days you used the app. A sign-out deletes its row, so an old date means no open session was used, and the login lines say who came back |
| 4 | `chat_sessions.db`: rows older than 7 days | 0 after a start; the archive table exists once any turn has moved |
| 5 | `llm_calls` where `caller = 'ui_chat'`: failures by `error_class`, last 14 days | none; a run of `auth` or `credits` failures means the chat is showing canned text (B-181) |
| 6 | The console archive's access lines by route and status (`m10_probe2.py`) | `/auth/login` 401s few; no burst of 401 or 404 from one address |
| 7 | Anonymous GETs (`m10_anon.py`): the 401 list of 1.1 stays 401; `/ui/watchlist` and `/ui/bootstrap`'s `WATCHLIST` name no stock and `/ui/tickers/managed` answers 401 (FIX-056, watch `FIX-056-W1`) | 401 on every owner or account route; empty lists |
| 8 | `curl -s https://stockagent-ai.up.railway.app/health` | `{"status":"ok"}`; it says nothing of jobs or data (M1) |
| 9 | `sw.js` `VERSION` in the image against the repository | equal after a deploy |
| 10 | The web folder holds no `.md`, `.py`, `.env` or `.map` (`m10_probe1.py`; its glob skips the hidden `.well-known` folder, which holds one JSON file) | none |

## 9. Open questions

Each is a BACKLOG entry, with the trigger that would promote it.

1. **Should anonymous callers see an account's stocks?** (B-178; answered 8 Dec 2026, "fix the anonymous reads first": FIX-056 closes the three reads, SA-032 keeps the rest.) The 21-stock watchlist and the `held` origin with dates are public today (and `/ui/bootstrap` would name the legacy list if the file existed). SA-032 (stretch) is the story; **say "promote SA-032" or "fix the anonymous reads first"**. A fix is small: no user on `/ui/watchlist` means an empty list, and the managed list needs a sign-in or loses `origin`, `cadence` and `promoted_at` for anyone but the owner (only the operator screens call it, `analytics.jsx:284`, `logs.jsx:255`).
2. **Should the service worker leave `/auth` alone?** (B-179.) Add `/auth`, `/events`, `/audit` and `/ops` to `API_PREFIXES` and bump `VERSION`. Cheap; the trigger is a second account on one browser, or the owner finding the invite list stale.
3. **Should a wrong password cost something, and should the first signup stay the owner?** (B-180.) A lockout or a delay, a log line, one answer for registered and new emails, and the owner's id made only by a deliberate setup step.
4. **What should a failed chat turn say?** (B-181.) The streaming path already tells the truth for a rate limit; the canned text is for everything else.
5. **What should one chat message cost at most?** (B-182.) A cap on tools that start research runs, a limit on the message length, no re-send after a failed stream, and a quota that does not charge a turn that failed.
6. **Should public market routes be cached?** (B-183.) A short cache (a minute) in the route would turn each visitor into one Yahoo call a minute.
7. **Should deletion erase `analyse_usage` and the invite's `used_by`?** (B-184.)
8. **Delete `check_scheduler_key`, and fix the map's sentence** (B-185) before ATLAS-6 copies it into M10's chapter.
9. **Should the app stop depending on two CDNs and a development build?** (B-186.) A build step is a change of kind (KT section 10 says "runtime browser transformation" on purpose); the owner's call.
10. **Should the chat's words be checked like the brief's?** (B-187.) The brief and the narrations are checked for banned words, invented figures and length; the chat is told to name picks and a "lean" and is checked for nothing but disclaimer labels (`ui_data.py:3560-3568`). The legal note ([LEGAL_AND_COMPLIANCE](../LEGAL_AND_COMPLIANCE.md) section 1) keeps one user and no payment as the reason the product is "a personal tool"; production already holds a member account (and the chat's context and brief tool are per caller), and personalisation is what the same section says makes advice. The check that exists runs on the stream only: `/ui/chat` returns the raw reply (`:3286-3288`, `:3317-3319`).
