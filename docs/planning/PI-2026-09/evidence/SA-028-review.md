# SA-028 step 1: fresh-session review

**Verdict: accepted**, for `b69f5f74` against base `026df8c2`, step 1 (the browser client) only. No critical or high
finding. One medium: fix it before the merge if that is cheap; it does not hold the merge while production runs one container.

Reviewed 31 Dec 2026 in a cloud session that built none of it. Card and diff were read first, the builder's receipt after.
Diff digest: `git diff 026df8c2 b69f5f74 | sha256sum` = `925431ff…6c517b8486`. No code was changed.

## The card's pass rule

| Point | Result | What shows it |
|---|---|---|
| Every screen's image is the same | **Met** | 17 screens at phone and PC size, two old runs and two new. 32 of 34 images are byte-identical in at least one old/new pair, or differ by at most 9 of 255 levels in a few pixels. The two RL Monitor images differ between two old runs as well; the PC pair, read side by side, differs only in the clock. |
| The chat's safety tests are green | **Met** | `test:frontend:screens` 29 of 29; my own cases are below. |
| Phone first view in half the time or less | **Met** | 9.59 s before, 1.07 s after (medians of 5, one machine, taken in turn); 1,794 KB before, 233 KB after. |

Timing set-up: Pixel 7 profile, processor 4 times slower, server holding each answer 100 ms and sending 10 Mbit/s, gzip, no
service worker yet. Other hosts' connections, the real server's answer times and a real phone are not in it. The receipt has
7.75 s and 0.71 s from another harness; the ratio agrees, the seconds do not transfer.

## Findings

| # | Severity | Where | Finding |
|---|---|---|---|
| R1 | **Medium** | `src/frontend/prototypes/sw.js:86` (`keep`), `:97` (install), `:196` (`keptFirst`) | **An HTML answer under an `/assets/` name is kept for good, and the app stays blank.** The previous image has no `/assets` route, so it answers those names with `index.html` and status 200. The worker checks only the status. Reproduced: v25 phone, new page and `sw.js`, `/assets` answered by the old image: blank, `Unexpected token '<'`. Still blank on the next two opens after the server was whole; only a build with another version repaired it, on its first open. The old worker asked the network first, so it healed by itself. **When:** requests must reach the old image after the new `sw.js` did: more than one container, or going back during the seconds of an install. The second case heals when the phone next opens the old image (tested); it stays only if the same new image returns first. The runbook limits the service to one replica, hence medium. **Suggested:** in `keep` and in the install, refuse an `/assets/` answer whose content type is not JavaScript or CSS, with a test. |
| R2 | Low | `sw.js:94-102`, `:118` | A worker whose install was cut never tries again. The app works online, but `/index.html` is not in its cache until the next build, so offline depends on an older cache; a new user in that state has no offline page. |
| R3 | Low | `sw.js:117`; receipt, "What changed" | "The last whole version stays for offline" holds from one built version to the next. On this first deploy the v25 worker itself keeps the new page, so after a torn deploy the offline page was the new one, not the old. It drew in my test (only Settings had failed). A missing core file would leave it blank offline until one good online open. |
| R4 | Low | `scripts/frontend/build.mjs:67-73` | A page left open signed out across a deploy, where the owner then signs in: the old operator names answer 404, and Logs says "This operator screen could not load. Reload the page to try again." A reload fixes it. Acceptable; the message is right. |
| R5 | Nit | `index.html:299`, `:529` | Demo mode only: if `demo-fixtures.js` fails before the app script runs, the event has already passed and the page stays blank, against the comment "no sample, and a page". Reproduced with a 404 and the app script 700 ms late. |
| R6 | Nit | `services/api/server.py` (`spa`) | The page itself (14.7 KB) is still sent uncompressed; only `/assets` is gzipped. |

R1 is not on the decision path. If it is not fixed before the merge, R1 to R3 go to BACKLOG.md as one entry; its trigger: a
second container, or a report of a blank app after a deploy.

## What was tried

- **Service worker**, with my own server, which copies the real one's fallback to `index.html`: v25 to v26 (one reopen,
  draws); a torn install, offline, online again, offline again (always drew); back to v25, offline there, forward to the
  same build, offline (all drew; the first open after going back was still compiling at 5 s, as the old app does); a page left open (R4).
- **Login**, real server in the image's folder layout, background jobs off: the sign-in page draws with no page error, a wrong
  password gives "Invalid email or password.", no operator file is asked for. Only the two Google Fonts hosts are asked outside.
  Successful sign-in ran against a stand-in API only (mine, and the `member` suite).
- **Sanitizer**: marked missing, DOMPurify missing, DOMPurify swapped for a pass-through, HTML in its place, chat-markdown.js
  missing: text is escaped in all five. With both present, `onerror`, `javascript:` and `data:` do not survive.
- **Operator screens**: a member's browser asks for none; the worker lists none. The files themselves are public to anyone who
  knows the name, exactly as before; the data behind them is guarded by the API, which this diff does not touch.
- **Build**: the client stage ran in Docker from the pinned Node 24 image (the sandbox's proxy certificate added); its output is
  byte-identical to Node 22's here, version `v26-0c0115a7`. The lock adds 27 packages, all esbuild 0.28.2 from the npm registry
  with hashes; no existing version or hash moved. The running stage copies only `/client/dist`, plus the build script with `scripts/`.
  The build stops, and leaves no older output, on a missing screen, operator file or stylesheet, a syntax error, an unknown
  script host, a wrong worker entry and a missing integrity hash. A checkout still serves the source page without a build.
- **Routes**: twelve odd or escaping paths, plain and encoded, never left the folder. JavaScript, CSS, JSON and PNG types are
  right. Page, `sw.js`, manifest and icons are `no-cache`; `/assets` is immutable for a year; a missing asset is 404 without it.
  A client that asks for no compression gets the plain bytes; range, HEAD and 304 are right.
- **Planted faults**, each in a scratch copy: 11 of 11 caught (integrity check off, development React, integrity attribute gone, no
  long cache, no gzip, older caches dropped after a torn install, built page kept, version without its hash, demo wait gone,
  operator loader never done, no reopen). The last is caught by `app_update.test.mjs`, not by the new file. No test covers R1.
- **Suites**: `test:frontend` screens 29, member 17 (3 skipped: old revisions are not in this shallow clone), figures 72, atlas
  149, ui 14, all passing. Python: the client build, lock, chat boundary and watch-path files 58 passed, 1 skipped; the catch-all,
  member screens and map files 209 passed, 2 skipped. `check.py` of the map passes. Python 3.13, not the image's 3.11.
- **Not exercised**: the running stage's `apt-get` and `pip` steps, a real phone, Safari, Railway, the full suite.

## What the merge must watch for

1. **Railway's watch paths, before or with the merge**: add `/package.json` and `/package-lock.json` in the service's settings.
   The runbook's list has them; the live setting does not change by itself.
2. Keep one replica. Do not go back and forward again within minutes (R1).
3. Merge onto a `main` that changed no `.jsx`, `index.html` or `sw.js` since `026df8c2`, or rerun the browser suites on the result.

## What only the first deploy can show, in this order

1. The build log: `Built 28 files, version v26-…`, with `npm ci` passing on Railway's builder.
2. `/`: no `text/babel`, every script under `/assets/`. One `/assets/` file: JavaScript type, `immutable`, compressed.
3. A phone that already had the app: the first open shows the new one (one reload is normal), then airplane mode (row 11-AA).
4. The owner's Operator → Logs, and one chat answer with a table and a link.
5. A blank page with `Unexpected token '<'` is R1. Remedy: a new build whose worker version differs.

Production verification: `pending_deployment`. Step 2 (Python packaging), the card's Python criteria and the
Content-Security-Policy stay open. STATE and HANDOFF were not touched here, by this session's instructions; the merge records them.
