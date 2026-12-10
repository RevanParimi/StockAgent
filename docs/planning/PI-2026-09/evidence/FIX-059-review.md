# FIX-059 — fresh review: revenue is read from "Operating Revenue" when "Total Revenue" is gone

**Story:** [FIX-059](../stories/FIX-059.md), P0, decision path (the owner's word of 8 Dec 2026
~17:55 IST). **Verdict: accepted** for revision `4734485`; merged to `main` as **`dbd6ba2`** with
one comment and design-text correction (N1). No critical, high or medium finding.

## Review context

- **Fresh session**: autopilot `1208-1911-p1`, code-server, Opus 5.5 at xhigh, Tue 8 Dec 2026 from
  19:11 IST. This session did not implement the story (implementation: `1208-1820-p10`).
- **Input verified:** baseline `66dbfdc`, revision `4734485` (`story/FIX-059`).
  `git diff 66dbfdc 4734485 | sha256sum` = `0a454a9f…7b5b7562d6180`, as the receipt records (8
  files, +285 −11). `scripts/docs/kt_manifest.py verify --rev 4734485` on
  [FIX-059-manifest.json](FIX-059-manifest.json): 8 files, no mismatch, review input sha256
  `a7d15968…f7e1f68a29e345e7c239b1e7f7a5aa`. No drift.
- **Production:** nothing read, written, run or spent before the push. Yahoo's public statements
  were read from the box with yfinance 1.3.0 (the pinned version, the same as production).

## Contract checked

When Yahoo's quarterly statement lists no "Total Revenue", revenue is read from "Operating Revenue"
(after "Total Revenue" and "Revenue", exact names only); the fundamentals status follows the same
rules as before (SA-002, FIX-003), so a statement Yahoo lists in full reads `ok` again and one with
no revenue row still reads `fallback` and makes the gate abstain; the row used is named in the
reason; the analyst's prompt text does not change.

## Independent examples

1. **Is "Operating Revenue" the figure "Total Revenue" held?** [measured, 8 Dec ~19:20 IST] A probe
   of 15 listings (SUZLON, TCS, RELIANCE, ITC, BPCL, MARUTI, TATASTEEL, HDFCBANK, INFY, AAPL,
   YESBANK, IDFCFIRSTB, RBLBANK, FEDERALBNK, PAYTM): every one lists "Operating Revenue" and
   neither "Total Revenue" nor "Revenue". The **June 2026 quarter**, read on 2 Oct under "Total
   Revenue" (FIX-003's probe, its fixtures) and today under "Operating Revenue", is the same figure
   for all six listings both reads cover: TCS ₹72,275 Cr, YES Bank 4,655.98, IDFC First 8,283.72,
   RBL 2,577.29, Federal Bank 4,405.53, Paytm 2,448.00. For every non-bank listing, gross profit +
   cost of revenue − operating revenue = 0.00 Cr in each of the five listed quarters: the row is the
   statement's top line (ITC and BPCL, the excise-heavy ones, list no separate excise row).
   TCS's June 2025 quarter reads ₹63,437 Cr, the figure the receipt cites.
2. **From statement to decision** [code]: `get_financials` (reads the row, returns `revenue_row`) →
   `get_fundamentals_result` (status, reason) → `bundle_builder._fetch_fundamentals` (text, status,
   reason, as-of) → the prompt gets the section's **text only** (`sections[name] = _cap(result.text)`),
   so the note never reaches the analyst; the status goes to `section_status` → the data-health
   record (`essential_unusable` from statuses) → `decision_gate` ("essential fundamentals=…") →
   the 16:30 review's `data_gated` and the advisor's data gate. The reason is stored in
   `section_provenance` (log_store) and read by no verdict. `get_peer_margins` reads through
   `get_financials`. No other module reads a Yahoo statement (searched: `income_stmt`,
   `balance_sheet`, `cashflow`, `quarterly_financials`, `earnings`, the labels).
3. **Reviewer's own shapes** (a scratch test in a detached worktree, not committed; 8 passed):
   "Total Revenue" listed again with its newest quarter blank beside a filled "Operating Revenue"
   reads `fallback` (one row for every quarter; growth never mixes rows; see O1); "Operating
   Revenue" blank in every quarter reads `fallback`, "no quarter fully reported"; the near names
   "operating revenue", "Operating Revenues", "Total Operating Revenue", "Cost Of Revenue" and
   "Reconciled Cost Of Revenue" are never revenue (`revenue_row` None, `fallback`); a reported
   zero newest revenue reads `ok` with "EBITDA Margin: 0.0%" and no division error.
4. **Lookback:** `FINANCIALS_LOOKBACK_QUARTERS` is 4, so the blank fifth quarter several listings
   show today (ITC, BPCL, YES Bank, Paytm) is never read.

## Tests

- The new tests' expected values are written by hand (figures, text, margins), not from the code;
  every provider is patched by the SA-002 fixtures, whose autouse guard fails any non-loopback
  connection. The end-to-end class runs the real bundle, health record and gate.
- Reproduced: on the revision (detached worktree) the new file and its two neighbours, **238
  passed**; with `66dbfdc`'s fetcher, the new file **20 failed, 8 passed** (the 8: fallback and
  "Total Revenue" cases the old code already read right).
- Guards on the revision: `check_broad_except.py` OK (129 grandfathered); `check_kt_docs.py` no
  errors; the architecture map's `check.py` matches; `check_deletions.py` OK (44).
- On the merge `dbd6ba2`: the same 238 passed; the Atlas page rebuilt (unchanged: the section is
  not cited there); map and KT checks clean. **Full suite** through the memory guard (`scripts/ci/guarded_suite.py`) on `dbd6ba2`: **PASS** (exit 0), 19:16-19:45 IST: main step 9,678 passed, 5 skipped, 1 xfailed in 598 s (peak anon 1,523 MB); browser step 62 passed in 1,144 s (peak anon 2,006 MB); no process left behind.

## Findings

| # | Severity | Where | Finding | Disposition |
|---|---|---|---|---|
| N1 | nit (docs) | `services/data/fetchers/fundamentals.py:74-77`; `TECHNICAL_DESIGN.md` "Revenue rows" | Both said the figures match "where both were read (TCS's June 2025 quarter, ₹63,437 Cr)"; no recorded read listed that quarter under both rows (the receipt: from memory of TCS's result) | Fixed in the merge: both cite the measured matches (TCS's June 2026 quarter ₹72,275 Cr under both rows, and five more listings). Comment and text only |
| O1 | low, latent | `get_financials`, the revenue rows | If Yahoo lists "Total Revenue" again with its newest quarter blank (a partial restore) beside a filled "Operating Revenue", the section reads `fallback` and the gate abstains for every such stock: 7 Dec again, from the other side. Reproduced with a fixture; not seen (no listing has "Total Revenue" today). Reading one row for every quarter is deliberate (growth never mixes rows) | [BACKLOG B-238](../BACKLOG.md), with its trigger |
| O2 | recorded | the reason | While Yahoo lists no "Total Revenue", every fundamentals reason carries the note. Intended (provenance); no verdict reads it | None |

Seen again, already recorded: INFY's statement in US dollars shown as ₹ Cr ("₹514.50 Cr" for its
Sep 2026 quarter) and HDFCBANK's newest quarter 30 Jun 2025: B-236 (a), (b).

## Documentation

`TECHNICAL_DESIGN.md` ("Revenue rows", the bank bullet), `TEAM_TESTING_GUIDE.md` 02-S and the
architecture map describe the reviewed behaviour; N1 corrected the one unsupported example.

## Not exercised

A live analysis or review in production: that is `FIX-059-W1`, after the deploy. Production's
data-health rows and the 8 Dec review record were not read.

## Acceptance checklist

- Card step 1 (read "Operating Revenue", name the row): met. Step 2 (only "Operating Revenue" `ok`
  in Crores; both keep "Total Revenue"; neither stays `fallback`): met, tested and reproduced.
  Step 3 (other readers): met, rechecked here. Step 4 (decided and recorded): B-237 (b).
- Tests fail on the original defect: yes (20 of 28). Expected values independent: yes.

## Push and deploy (the owner's word for this story)

- The card's rule: push at once, the owner's word for this story ("forced push" means push now,
  never `git push --force`), clear of any job within 40 minutes, never into the 16:30 review, the
  full suite on the exact commit first. At 19:45 IST the box check read "nothing new";
  `origin/main` was still `cbc00ed` (a fast-forward); the 19:00 jobs had finished (production's log,
  counts only: bhavcopy sync 19:00:05, IPO deep dive 19:00:52) and the next job runs at 23:00.
- **Pushed 19:46 IST**, `cbc00ed..dbd6ba2`. It carries the accepted work that waited for the 9 Dec
  window too: FIX-042 (`f52475c`), FIX-057, FIX-058 and their records (decided: `main` holds only
  accepted work, and FIX-059 cannot go out alone).
- **Deploy:** Railway `136a1e20`, commit `dbd6ba2`, **SUCCESS** by 19:47 IST (the previous
  `6cbfca60` REMOVED); `/health` 200, status "ok". **CI:** run 48079398613 in progress at 19:48 IST; the next phase reads it (AGENTS.md).
- The records commit after it waits for the 9 Dec 00:10 window.

## Follow-up state

`FIX-059` **done**; `production_verification` `pending_observation`; `FIX-059-W1` reads the first analyses
and the 16:30 review after the deploy. The 7 Dec review's 42 gated stocks (and 8 Dec's, if gated)
were never reviewed: a rerun (`POST /scheduler/daily-review?review_date=<date>`) writes
production and waits for the owner's word ("Waits for you"; recommended yes, oldest first).

## Production

**`FIX-059-W1`: passed.** Read 10 Dec 2026 (autopilot 1210-0903-p4, read-only, at the owner's standing word, CLAUDE.md section 9): data-health rows since the 8 Dec deploy: fundamentals ok in 43 of 43 (before it, since 7 Dec: 48 ok, 42 fallback); the 43 reasons name the "Operating Revenue" row, 0 fallbacks. The 9 Dec 16:30 review (session 8 Dec): required 43, completed 42, skipped 1 (no forecast row, B-253), data_gated 0; no gate row of any kind since the deploy. PASSED.
Probes and their output (counts only): `analysis_data/fix059w1/` (git-ignored). Production verification:
**verified**.

**The 7 Dec rerun (the owner, 9 Dec: "go ahead as per recommendation"): not run, put back to the owner.**
The recommendation was "oldest first". It was made before the 9 Dec 16:30 run reviewed 8 Dec's session, so
that order is gone. Measured 10 Dec, read-only: 41 stocks have a review for 8 Dec and none for 7 Dec, and 28
of them are held (29 holdings). From the code, a rerun now would:

1. grade 7 Dec against a verdict made after 9 Dec's close (the daily job makes it one session after; the
   gated stocks have no usable verdict from 8 Dec: the gate withheld all 42);
2. revise the remaining forecasts' confidence, the streak and the 7-day accuracy of those 28 holdings on
   top of the newer review. The advisor reads the streak and the accuracy at its next run, and the
   confidence from the run for 10 Dec's session (`confidence_at` undoes revisions made after the close
   it decides at): buys and sells could move on a review made days late;
3. through the documented route, add a second set of advice rows for 7 Dec (29 exist), rewrite that day's
   digest from today's portfolio, and send a digest dated 7 Dec and any sell alerts, none of them traded.

Against that it fills one session's grades, in observe mode, where no weight moves. Not running it can be
changed later; running it cannot be undone once the 16:30 review builds on it. How large the confidence
change would be was not measured. The route's faults are B-256. New recommendation: leave 7 Dec unreviewed.
