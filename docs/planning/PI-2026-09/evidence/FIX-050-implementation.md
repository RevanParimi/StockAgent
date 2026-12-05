# FIX-050 — implementation receipt: the analyst's repo rate carries RBI's 4 Dec 2026 decision

**Story:** [FIX-050](../stories/FIX-050.md), P1, from [FIX-040's review](FIX-040-review.md)
(3 Dec 2026; N1; BACKLOG B-205). Profit-path step: **invest** (a fact in the input of every
verdict, whose score decides what is bought).

**Lane: decision path** (the card's: the fact told before every verdict). **Status after this
phase: `review_required`.** The next fresh conversation performs the hard review from
`REVIEW.md` and checks the copied figure against RBI's page; this phase's self-review does not
count as it.

## Phase

- **Implementation** (autopilot `1205-1303-p2`, code-server, Opus 5.5 at xhigh, Sat 5 Dec 2026
  from 13:03 IST). Baseline **`8484cac`** (`main`, one commit ahead of `origin/main` `45927ab`:
  FIX-051, push pending). **Revision for review: `f2fc7b2`** on `story/FIX-050` (local only,
  one commit). Only a fresh review's acceptance merges it.
- **Production:** not read, nothing written, pushed, deployed, run or sent. No paid call. Step 1
  read RBI's public pages: three web searches (one open, two limited to rbi.org.in) and two
  pages (RBI's press-release list and the release) read by a fetch subagent. The queries were
  generic; nothing from production or the repository was sent.
- Box check "nothing new"; the daily health line for 4 Dec was already written.

## Step 1: RBI's word [RBI's own page, 5 Dec]

- **Press Release: 2026-2027/1638**, "Date : Dec 04, 2026", "Monetary Policy Statement, 2026-27
  Resolution of the Monetary Policy Committee December 2 to 4, 2026":
  <https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116> (PDF
  <https://rbidocs.rbi.org.in/rdocs/PressRelease/PDFs/PR163843FDA98975D54FE597ED30D1060FD5BF.PDF>).
- Paragraph 2, verbatim: "the MPC voted to increase the policy repo rate under the liquidity
  adjustment facility (LAF) by 50 bps to 6.00 per cent." and "The MPC also decided to retain the
  stance of calibrated tightening." (paragraph 11: "continue with the stance of calibrated
  tightening"). SDF 5.75 per cent; MSF and Bank Rate 6.25 per cent.
- The vote (paragraph 12): five members for 50 bps, one (Dr Nagesh Kumar) for 25 bps. Paragraph
  13 records one member's different view on the stance (Prof. Ram Singh, neutral, as the fetch
  read it); the stance told is the MPC's decision.
- Consistent with the shipped figure: 7 Oct's 5.50 per cent plus 50 bps is 6.00 per cent. One
  third-party live blog said the same; it is not the source.
- **The calendar:** the release names the next meeting "February 3 to 5, 2027" (paragraph 16),
  the shipped calendar's last day, `2027-02-05`; RBI's MPC overview page lists the 2026-27
  dates as shipped. One search on rbi.org.in (5 Dec) found no 2027-28 schedule: not added (B-205
  keeps it).

## Steps 2 to 4: what was built

- **`src/backend/shared/config/settings/base.py`:** `RBI_REPO_RATE_PCT` "6.00",
  `RBI_REPO_RATE_STANCE` "calibrated tightening" (unchanged), `RBI_REPO_RATE_DATE` "2026-12-04",
  `RBI_REPO_RATE_SOURCE` naming the release and quoting the rate and the stance. No other code.
- **`tests/unit/test_macro_rate_fix040.py`:** `test_shipped_setting_is_consistent` also checks
  that the source quotes the rate ("N.NN per cent" or "N.NN%"), the stance and the decision day
  ("4 Dec 2026" or "4 December 2026"), through `_source_misses`.
  `test_the_source_check_catches_a_half_done_update` (8 cases, RBI's two releases copied by
  hand): both whole figures pass; only the day moved, the rate not copied, the stance not
  copied, the day not moved, and digits inside a larger number fail with what is missing.
  `test_shipped_figure_stands_until_the_next_scheduled_decision`: the card's acceptance in
  general form (for this figure: told 4 Dec 2026 to 4 Feb 2027, old on 5 Feb 2027).
- **Docs:** `docs/TECHNICAL_DESIGN.md` (Data health, the example line: 6.00%, 2026-12-04);
  `docs/modules/M2-data.md` (settings row: 4 Dec's 6.00%, FIX-050 not deployed, before it 7 Oct's
  5.50%; FIX-040 deployed 5 Dec). Architecture map regenerated (`model.json` and `TREES.md`:
  the stamp only). The Atlas needs no rebuild: its logic test passes on the changed docs.

## Tests [local reproduction]

- The card's dates on the revision: `get_rbi_repo_rate` 3 Dec 2026 `unreadable` (dated ahead),
  4 Dec `current` 6.00 calibrated tightening 2026-12-04, 4 Feb 2027 `current`, 5 Feb 2027 `old`
  ("the MPC decided again on 2027-02-05"). The line told: "RBI Repo Rate: 6.00% | Stance:
  calibrated tightening | as of the MPC decision of 2026-12-04".
- **The extended test catches what FIX-040's did not** (scratch, the real settings patched):
  baseline's 7 Oct figure PASS; only the day moved to 2026-12-04 FAIL `['day']`; day and source
  moved, rate left 5.50 FAIL `['rate']`; day and rate moved, source left FAIL `['rate', 'day']`.
  FIX-040's version of the test passed all four (the day is in the calendar, the source is not
  empty, the figure is current on its day).
- `tests/unit/test_macro_rate_fix040.py`: **37 passed** (was 28; 9 new). With the integration file's
  repo-rate tests: 41 passed.
- `tests/unit/architecture_map`: **204 passed** (12 min 46 s). Atlas logic (node): **65 passed**.
- **Full suite** through the memory guard on `f2fc7b2`: **PASS** (main 9,279 passed, 5 skipped, 1 xfailed, 431 s, peak anon 1,481 MB; browser passed, 1,025 s, peak anon 1,996 MB; nothing left running).

## Self-review [code inspection; not the fresh review]

- The four lines are RBI's words: rate 6.00, stance "calibrated tightening", day 4 Dec 2026, the
  release's number and date. The stance string is unchanged, so no prompt wording moves.
- **What changes once deployed:** every analysis is told "RBI Repo Rate: 6.00% | Stance:
  calibrated tightening | as of the MPC decision of 2026-12-04" instead of "unavailable", and
  `macro_context` returns to `ok` (it is `stale` since the 5 Dec 00:36 deploy). A rate-sensitive
  score (banks, NBFCs, real estate) may move with the hike; that is the intended fact.
- Unchanged and still true: N2 (a decision day counts as old from the container's midnight, UTC),
  an off-cycle decision is not seen, and no 2027-28 calendar (B-205).
- `_source_misses` lives in the test, as the card says ("No other code"): production does not
  check the source, the test does before anything ships.

## Choices made in this phase

- **The test also checks the decision day**, beyond the card's rate and stance: N1's own case
  (only the day moved, the rate, stance and source left at 7 Oct's) passes a rate-and-stance
  check, since 7 Oct's source quotes 5.50 per cent and the stance.
- **The check stays in the test** (the card: "No other code"); production reads the setting as
  FIX-040 built it.
- **No 2027-28 calendar:** none published (one search on rbi.org.in); B-205 keeps it.
- **M2's settings row also says FIX-040 is deployed** (5 Dec), since the row was being rewritten.
- **The watch is proposed, not added:** the review adds it with acceptance, or folds it into
  FIX-040-W1.

## Production watch (proposed, added with acceptance)

`FIX-050-W1`, read-only, the first weekday 16:30 IST review run after the deploy, one day,
counts only: `data_health` `macro_context` rows since the deploy whose reason names `RBI repo
rate` (pass: 0), and `[macro] RBI repo rate not told` lines in that day's console log (pass: 0).
Fail: any, or a rate other than 6.00 told. FIX-040-W1 (from 7 Dec) reads the same rows; the
review may fold this into it instead.

## Review input

- Baseline `8484cac`, revision `f2fc7b2` (`story/FIX-050`, local only, one commit).
- `git diff 8484cac f2fc7b2 | sha256sum` = `a505a2b9b6a5ab318adb636bb18be8aac5448c77849880582db00f9bd7159ea8` (6 files, +83 −10).
- Manifest [FIX-050-manifest.json](FIX-050-manifest.json) (per file, git blob and SHA-256):
  review-input SHA-256 `5e6394acfd0f466818d844b9821ba59e280c39e06db7506694f5f7c23bd4231c`; `kt_manifest.py verify … --rev f2fc7b2`: mismatches [].
