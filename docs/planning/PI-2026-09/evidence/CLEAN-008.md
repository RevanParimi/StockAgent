# CLEAN-008: clean-up review of the project folder

## Step 1, the list (24 Dec 2026, account b's second lane; recorded 25 Dec)

Steps C8 (Sonnet) and C8V (a fresh Opus session) of `devops-product/b-24dec/STEPS.md`. Reads only: nothing moved or deleted.
**The list is accepted**, after the reviewer's corrections in the file itself: all 11 "remove" items hold (one smaller); of
5 "archive" items 3 were partly wrong and would have broken CI.

- `devops-product/docs/CLEANUP-LIST.md` (sha256 `801ff5720f48…`), every path in `cleanup-known.json` beside it.
- Size: about 0.56 GB can go, most of it old scratch copies (`analysis_data/kt_20260915/test_checkout_*`).

## R11's first half, done early (25 Dec, autopilot `1225-0732-p10`)

The list's one urgent item: copies of a production read lay untracked and not ignored in the public harness repository.
agent-harness `9b54816` ignores `analysis/` (the tracked `analysis/ctx1/` stays tracked). `git log --all` shows no other
file under `analysis/` was ever committed. **The four copies are not moved yet**: step 2.

## Left

- **Step 2:** the clean-up from the reviewed list. Look again at the items it marks so (R6, R7). R1 comes back unless the
  script that makes it is fixed (B-311). Moving frees no space: deleting waits for the owner's yes (the list's Q9).
- **Step 3:** the monthly check in `evening.py` (a script, no model). Logs and data are never deleted.
