# PR-044 resume (autopilot 1223-0955-p1, 23 Dec 10:00 IST)

**Done:** the design only. [PR-044.md](PR-044.md) holds the figures, the decisions, the rule fixed before any data and
the build sheet (10 steps). No code, no branch, no test yet. Failing tests: none.

**Decisions not to reopen:** strong dates only, 30 days; 6 items x 1,000 characters, block 5,000, outside the bundle's
cap; the section's status stays Serper's; half the dives are a control group (MODEL-1 would spoil a plain before and
after); one Exa call a dive; on at deploy after the fresh review.

**Next step:** `git switch -c story/PR-044`, then build steps 1 to 10 in order, tests first. Step 1 drops Parallel from
`search_shadow.engines`. Commits led by `PR-044`, `autopilot.sh proof main..HEAD`.
The full suite waits for `flock -n ~/work/q/l true`; until then park the code as a commit on the branch. Ends at
`review_required`.

**Files (lines on b6579df3):**
- `services/data/fetchers/search_shadow.py`: `search_web` 311-370, `reserve_call` 401-428, `record_shadow` 460-503
- `services/data/context/bundle_builder.py`: bundle 187-240, `_fetch_company_news` 310, `build_sector_bundle` 619
- `src/backend/shared/pipeline/base_orchestrator.py`: resets 98 and 127, `analyse` 198, `_run_unified` 652
- `core/discovery/deep_dive.py`: 215-270; `core/discovery/dive_record.py`: `_dive_row` 105
- `core/discovery/__init__.py`: 223-250; `src/backend/shared/schemas/discovery.py`: 61
- `core/audit/idea_lanes.py`: `dive_calls` 352; `core/audit/ideas.py`: 87-150, 210; `core/audit/report.py`: 97, 212
- `tests/unit/test_search_shadow_pr043.py`: `_bundle` 467 and `TestAnalysisPath` 504 are the patterns to copy
