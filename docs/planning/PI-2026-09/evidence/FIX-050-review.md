# FIX-050 — fresh-session review: the analyst's repo rate carries RBI's 4 Dec 2026 decision

**Verdict: accepted.** Merged to `main` as `adae3d7`; not deployed (push pending, next window
00:10 IST Sun 6 Dec 2026). No critical, high or medium finding.

## Review context

- **Fresh session:** autopilot `1205-1347-p3`, code-server, Opus 5.5 at xhigh, Sat 5 Dec 2026
  from 13:47 IST. It did not write the change; the implementing session was `1205-1303-p2`.
- **Reviewed:** `story/FIX-050` = `f2fc7b2` on baseline `8484cac`.
  `git diff 8484cac f2fc7b2 | sha256sum` = `a505a2b9…59ea8`, as the receipt says;
  `kt_manifest.py verify FIX-050-manifest.json --rev f2fc7b2`: 6 files, mismatches `[]`,
  review input `5e6394ac…231c`. No drift.
- **Production:** not read, nothing written, run or sent. One public page read (RBI's release,
  through a fetch subagent; nothing from the repository or production was sent).

## The figure, checked against RBI [independent web read, 5 Dec 13:50 IST]

RBI's page `rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116`, read whole:

| Fact | Setting at `f2fc7b2` | RBI's words |
|---|---|---|
| Release | `RBI_REPO_RATE_SOURCE`: "press release 2026-2027/1638, 4 Dec 2026" | "Press Release: 2026-2027/1638", "Date : Dec 04, 2026", "Monetary Policy Statement, 2026-27 Resolution of the Monetary Policy Committee December 2 to 4, 2026" |
| Rate | `RBI_REPO_RATE_PCT` "6.00" | para 2: "increase the policy repo rate under the liquidity adjustment facility (LAF) by 50 bps to 6.00 per cent"; para 10 the same (SDF 5.75, MSF and Bank Rate 6.25) |
| Stance | `RBI_REPO_RATE_STANCE` "calibrated tightening" | para 2: "retain the stance of calibrated tightening"; para 11: "continue with the stance of calibrated tightening" (five of six members; one for neutral, para 13) |
| Decision day | `RBI_REPO_RATE_DATE` "2026-12-04" | the 64th meeting, "December 2 to 4, 2026"; the release dated Dec 04, 2026 |
| Next decision | `RBI_MPC_DECISION_DATES` ends "2027-02-05" | para 16: "The next meeting of the MPC is scheduled for February 3 to 5, 2027" |

The source line is a faithful short quotation (rate, change, stance, release, day). The vote on
the size (one member for 25 bps) does not change the decision told.

## Contract checked

The card's acceptance: the shipped figure is RBI's 4 Dec decision (rate, stance, day); it is
current from 4 Dec 2026 to 4 Feb 2027 and old on 5 Feb 2027; the test checks the source quotes
the rate and the stance. The change is four setting lines, one test extension and two doc lines;
`macro.py` is untouched. The only consumer of the figure is `_rbi_line` (the prompt text) through
`get_macro_result` and `bundle_builder._fetch_macro_context` (the section's status, hence the
`data_health` row); nothing parses the number. The stance string is unchanged, so no prompt
wording moves.

## Independent adversarial examples [local reproduction, scratch, not committed]

`analysis_data/fix050/test_zz_fix050_review_scratch.py` (ignored), run in a detached worktree at
`f2fc7b2`. The shipped setting unpatched, the clock pinned in `macro`, Yahoo and the news search
faked; expected lines written by hand from RBI's release:

1. Through the bundle's macro section on 4 Dec 2026, Mon 7 Dec 2026 and 4 Feb 2027: one line,
   "RBI Repo Rate: 6.00% | Stance: calibrated tightening | as of the MPC decision of
   2026-12-04"; no "5.50"; status `ok`.
2. On 5 Feb 2027 and 8 Feb 2027: "unavailable", no "6.00", status `stale`, the reason names
   2026-12-04 and 2027-02-05.
3. On 3 Dec 2026: "unavailable", `fallback`, "dated 2026-12-04, after today".
4. The defect: 7 Oct's figure on Mon 7 Dec reads "unavailable", `stale` (production since the
   5 Dec 00:36 deploy).
5. Half-done updates fail `test_shipped_setting_is_consistent`, each naming what is missing: only
   the day moved (`day`); the rate left at 5.50 (`rate`); the MSF 6.25 or the SDF 5.75 copied as
   the repo rate (`rate`); the meeting's first day 2 Dec copied (`day`).
6. The shipped source names release 2026-2027/1638, "4 Dec 2026", "6.00 per cent" and the stance.

**13 passed** on `f2fc7b2`. With the baseline's settings file put back (7 Oct's figure), cases 1
to 3 and 6 **fail (7)**, and the story's own 37 tests still pass (see O1).

## Tests checked

`test_the_source_check_catches_a_half_done_update` uses RBI's words copied by hand, not the
setting; `test_shipped_figure_stands_until_the_next_scheduled_decision` derives its days from the
calendar, so it checks every future figure too. `_source_misses` stays in the test (the card's
"No other code"). No mock hides a real call: the macro tests fake Yahoo and Serper; the setting
needs no network.

## Findings

| Id | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| O1 | observation | `tests/unit/test_macro_rate_fix040.py` | The committed tests pass on 7 Oct's figure too: they check that the shipped figure is consistent and quoted, not that it is RBI's latest decision. By design: a test on the real clock would turn the suite red on a date, and the card puts that check in this review (RBI's page, above) | None |
| N1 | nit | `_source_misses` (the test) | A source that quotes both the old and the new rate ("from 5.50 per cent to 6.00 per cent") lets a rate left at 5.50 pass the rate check; the shipped source quotes only 6.00, and RBI's resolution words it "by 50 bps to 6.00 per cent" | None: the fresh review against RBI's page is the gate |

FIX-040's N2 (a decision day counts as old from the container's midnight, UTC) and B-205 (by
hand; off-cycle decisions unseen; no 2027-28 calendar) are unchanged. B-205 now names the next
update: Fri 5 Feb 2027.

## Documentation

`docs/TECHNICAL_DESIGN.md` (Data health: the example line, 6.00%, 2026-12-04) and
`docs/modules/M2-data.md` (the settings row) describe the reviewed figure; no other living doc
names the old one; `docs/TEAM_TESTING_GUIDE.md` has no repo-rate case. The architecture map
matches the code; the Atlas needs no rebuild (its section citations unchanged; the implementing
session's node logic test, 65 passed). The PDF is not rebuilt (AGENTS.md).

## Commands and results

```
git diff 8484cac f2fc7b2 | sha256sum                                  -> a505a2b9… (matches)
kt_manifest.py verify FIX-050-manifest.json --rev f2fc7b2             -> mismatches []
# a detached worktree at f2fc7b2
pytest -q test_macro_rate_fix040.py <scratch> shared/test_data_health_contract.py
  integration/test_data_fetchers.py (the repo-rate tests)             -> 206 passed (8.5 s)
pytest -q <scratch>                                                   -> 13 passed
# the same worktree, base.py from 8484cac
pytest -q <scratch> test_macro_rate_fix040.py                         -> 7 failed, 43 passed
check_broad_except OK (129 grandfathered); check_deletions OK (44); check_watches OK (61 open);
check_handoff_size OK; check_kt_docs errors []; architecture map check.py: matches
# main after the merge adae3d7
pytest -q test_macro_rate_fix040.py shared/test_data_health_contract.py <scratch> -> 205 passed
architecture map check.py: matches; check_broad_except OK
```

Not exercised here: the full suite (the implementing session's on `f2fc7b2` through the memory
guard: PASS, main 9,279 passed, 5 skipped, 1 xfailed, browser passed; the merge changes no code;
the runner runs it on the exact commit before its push); production (nothing to read before the
deploy).

## Acceptance

| The card asks | Verdict |
|---|---|
| The shipped figure is RBI's 4 Dec decision word for word (rate, stance, day), checked against RBI's page | Met: 6.00 per cent, calibrated tightening, 4 Dec 2026, release 2026-2027/1638 (table above) |
| `get_rbi_repo_rate` current 4 Dec 2026 to 4 Feb 2027, old on 5 Feb 2027 | Met: the story's test and scratch cases 1 and 2, end to end through the bundle |
| The test checks the source quotes the rate and the stance | Met, and the day (case 5) |
| Docs: KT's example line, M2's settings row | Met |
| Full suite; fresh-session review | Met: the implementing session's full suite on `f2fc7b2`; this review |

## Production check

`FIX-050-W1` (read-only, with `FIX-040-W1` in one probe, from 18:00 IST Tue 8 Dec, deadline Thu
10 Dec; the two weekday runs count from the deploy carrying `adae3d7`): in the production
container `get_rbi_repo_rate()` returns `current`, 6.00, calibrated tightening, 2026-12-04; every
`macro_context` row since that deploy is `ok` and none names "RBI repo rate"; no "[macro] RBI
repo rate not told" line in those days' console logs. Fail: any other result; it becomes a FIX
card.

## Production

**`FIX-050-W1`: passed.** Read 9 Dec 2026 (autopilot 1209-0832-p1, read-only, at the owner's standing word, CLAUDE.md section 9): get_rbi_repo_rate() in the container: current, 6.00, calibrated tightening, as_of 2026-12-04; macro_context rows of 7 and 8 Dec all ok (48 and 43); no reason names the repo rate; no 'not told' line. Probe output (counts only): `analysis_data/watches-1209/` (git-ignored). Production verification: **verified**.
