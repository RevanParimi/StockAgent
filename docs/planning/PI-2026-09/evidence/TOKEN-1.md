# TOKEN-1: fewer tokens a phase and a status question

Autopilot `1203-2320-p6`, code-server, 3 Dec 2026 23:20 to 4 Dec IST. **Lane: light** (build-box
operations and planning tools: no buy, sell, size, grade, ledger or access change).
**Sonnet 5.5 built at `xhigh`, an Opus 5.5 subagent checked at `xhigh`** (owner, 24 Nov).
**Accepted without a fresh-session review.** Base `b63d720`. Card: [stories/TOKEN-1.md](../stories/TOKEN-1.md).

## What changed

| Step | In the repository | On the box (outside git) |
|---|---|---|
| A. Status without a chat | `TOKEN-1-E1` (the owner's phone) | `autopilot/status_page.py`: `autopilot.sh status` as a page on `127.0.0.1:8766`, shown by code-server behind its login at `/proxy/8766/`; run only when looked at, at most once in 30 s, one request at a time, all output escaped, no script. `autopilot.sh page`; `start` and each phase bring it up; one line in `~/devbox/boot.sh`. `CLAUDE.md` section 7 records "close my old sessions" |
| B. Phase brief | `scripts/docs/phase_brief.py`: the box check, git, STATE's top fields, stories in flight and ready, one story's row, watches due, HANDOFF's "Now"; under 6 KB; STATE never whole | `protocol.md`: every phase starts with it, then reads the rest of HANDOFF once |
| C. Batch reads | `AGENTS.md` steps 1 and 3 | `protocol.md` |
| D. Effort by lane | - | `autopilot.sh`: light phases `high`; Opus (decision-path) phases and any story awaiting a fresh review `xhigh`; the Opus diff check unchanged at `xhigh`. README, `CLAUDE.md` section 7 |
| E. HANDOFF to 8 KB | `scripts/ci/check_handoff_size.py` (CI guards job, and a test of the real file); the current section cut from 9,289 bytes to under 8,192, the old title, "Now", "Waits for you", "Watched" and FIX-041's entry moved word for word to the archive; `AGENTS.md` step 5 | - |

Also: `CODEBASE.md` and technical design "Continuous integration" name the new guard; the
architecture map's model regenerated; `autopilot/token_report.py` gained `--since` and one decimal.

## Checks

- **Autopilot tests** (`python3 -B -m unittest discover -s /home/coder/project/autopilot/tests`):
  87 passed before the change, 99 after (12 new in `test_token1.py`: effort by lane on the real
  runner in the sandbox, the page's escaping, failure, hang, cache, paths and methods, `page` and
  `start`, a taken port).
- **Story tests** `tests/unit/test_phase_brief_token1.py` (20); the Atlas logic tests 65 of 65 (the
  design edit needs no Atlas rebuild).
- **Live:** the page answered 200 with the same lines as `autopilot.sh status`; code-server's
  `/proxy/8766/` without a login answered 302 to `/login`; the boot line was run in the boot's
  bare environment and started the page. The brief on the real repository printed 5.4 KB.
- **Not checked here:** the page on the owner's phone (`TOKEN-1-E1`); a real box restart; whether
  any session has the `archive_session` tool (this one has none).

## The Opus check: accept after fixes

Nothing critical or high.

| Finding | Result |
|---|---|
| M1 the watches' 750-byte cap hid the owner's-eyes watches from 7 Dec | Fixed: counts first, past deadline and eyes always named, reads named within 7 days of their deadline and counted beyond; a test with 65 watches |
| M2 the protocol made the standing rules optional | Fixed: the rest of HANDOFF is read once in every phase; `AGENTS.md` says so |
| M3 the HANDOFF cut changed the Order line's meaning and dropped facts | Fixed: Order, Box and unpushed-commit lines and the smaller facts restored; the old "Watched" archived |
| L1 a missing box check read as "not on this device" in an autopilot phase | Fixed: exit 11, held, when `AUTOPILOT_RUN_ID` is set |
| L2 "HELD: change nothing" read as binding manual sessions | Fixed wording |
| L3 cut or unshown row fields were not named | Fixed: named above the fields |
| L4 the size guard's message told a session to move entries that must stay | Fixed wording |
| L5 `TOKEN-1-W1` could not be measured as written | Fixed: `--since`, one decimal, a second baseline; the phone check is its own watch `E1` |
| L6 "status page started" was logged for a page that died on a taken port | Fixed, tested |
| L7 records disagreed until the commit | Closed by this commit |
| L8 a fresh review asked for on a light story would have run at `high` | Fixed: a story awaiting review keeps `xhigh`, tested |
| Nits | Fixed: the double space, the repeated archive phrase, the CI-line test, the tests' proxy. Left: a `todo` story of another scope is not listed as ready (AGENTS.md step 2 says `planned`; none exists) |

## The baselines (counts only, `token_report.py`)

| | Phases | Calls | Peak context | Re-read |
|---|---|---|---|---|
| The card (3 days to 3 Dec) | 43 | 259 | 355K | 55M |
| 3 Dec 12:00 to 23:15, before this change | 9 | 178 | 233K | 28.4M |

**The card's target (27.5M or less) is close to what the nine phases before the change already
did**, so meeting it would not by itself show that this story helped. `TOKEN-1-W1` records both.

## Incident: the phase waited about seven hours

At 23:38 IST the runner alerted that this phase had waited 5 minutes on a permission prompt; the
phase went on at about 06:30. The call made at that moment was the file-read tool on
`~/devbox/boot.sh`, outside the session's folders (inferred from the order and times; the prompt
itself was not seen). **Cost: the 4 Dec 00:10 to 06:20 push window passed**, so `main`'s waiting
commits go at 5 Dec 00:10 unless the owner says to push earlier. The one line added to that file
was the owner's word of 3 Dec.

## Residual

- The status page is one more always-on process (a small Python server).
- `TOKEN-1-W1` and `E1` are build-box watches; production's Sunday report will name them too.
- "close my old sessions" is a written rule only.

## Suite and digest

- **First guarded run** (4 Dec 06:48): main failed on one test, `test_the_repositorys_watches_load_and_name_real_checks`:
  a watch that needs the owner's eyes must name a testing-guide case. Guide 12-W added and named.
- **Second guarded run** (4 Dec 07:14 to 07:40, on the committed content): **PASS**. Main 9,264
  passed, 5 skipped, 1 xfailed; browser 62 passed. Anon peak 1,902 MB, from 951 MB at the start;
  926 MB after.
- **Guards:** broad-except, deletions, watches (60 open), KT documents, architecture map, HANDOFF size: OK.
- **Diff digest** (sha256 of `git diff --cached --binary b63d720` without this receipt):
  `92468ea91321eb611fbeb7b2c7ddab2adfe3d25facae40dca687b6f5d146b2a9`.

## Files outside git (first 16 hex of SHA-256, as accepted)

- `autopilot/autopilot.sh` `3e85085e038ecd59`
- `autopilot/status_page.py` `7c1acf41aa1039df`
- `autopilot/tests/test_token1.py` `c8824b5dff6461f9`
- `autopilot/protocol.md` `5bc5dcfb3c96532b`
- `autopilot/README.md` `e2af778f152a9feb`
- `autopilot/token_report.py` `fb15cd881e0fabfc`
- `CLAUDE.md` `028abb004f9d7989`
- Backups from before the change: `autopilot/backups/*.bak-20261203` (and `token_report.py.bak-20261204`).

## Production read, 22 Dec 2026: TOKEN-1-W1 (passed)

Pass. 6 phases of 5 Dec: median 15.4M tokens re-read a phase per transcript line (limit 27.5M), 126 calls, peak context 191K. A pass, not a measure of how much TOKEN-1 alone saved.

Read 22 Dec 2026 by a manual session (read-only, the owner's word); filed by autopilot 1222-1947-p5.

## TOKEN-1-E1: passed (OPS-008, 30 Dec 2026)

Checked by Claude on the deployed code with a read-only copy of production's data ([how](OPS-008.md)): localhost:8766 answers 200 and draws at phone size with no sideways scroll, reloading every 60 s; code-server's /proxy/8766/ without a login redirects to /login. The logged-in view through the proxy was not opened.
