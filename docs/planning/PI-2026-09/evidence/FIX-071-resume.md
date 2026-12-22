# FIX-071 resume (autopilot 1222-2118-p6, 22 Dec 21:40 IST)

**Done:** code and tests, uncommitted in the checkout on `main`. Decisions and results: [FIX-071.md](FIX-071.md). No failing test.

**Uncommitted:** `services/data/fetchers/bulk_block.py` (docstring, 72, 201-214, 227-280, 288-338), `nse_client.py` (32-35),
`core/discovery/{__init__ (107-115), insider, screen, ipo_tracker}.py`, `tests/unit/test_deal_cache_age_fix071.py` (new),
`test_bulk_block_fix039.py`, `test_discovery_fetchers.py`.

**Next, in order:**
1. `git switch -c story/FIX-071` (the diff comes along). Read the whole diff.
2. Living docs, same commit: TECHNICAL_DESIGN about 3727-3740 (screen) and 4229-4231 (IPO tracker); M2-data 270; M6-discovery 164
   and the failure table about 296; CODEBASE; Atlas `M2.yaml` 274-276 and `M6.yaml` 264 ("a failed bulk and block fetch ... adds no
   error" is now wrong); `config/milestones.yaml` action of `discovery_signals_lit` (deals asked twice, dark once over a week old);
   guide 06-Z (add the deals); BACKLOG B-310 (deals now asked twice; action list and IPO lists still once).
3. `python tools/architecture_map/model/generate.py`, rebuild both map pages (docs/architecture-map/README.md), broad-except guard (stage the
   new test first), watches, KT docs, handoff size.
4. Commit on the branch; `autopilot.sh proof main..HEAD`; guarded full suite. The paper reviews (`tmux -L replay`, `q1`) hold the
   suite lock until 23:10, maybe 23:55; the 00:10 push runs a suite too: not beside either.
5. Receipt complete, `review_required`, records on `main`. Fresh review next; live before Sat 26 Dec 12:30.

**On acceptance:** watch `FIX-071-W1`, the first Saturday run after the deploy: `tries`, `window` and `refresh_error` in
`data/market_cache/bulk_block.json`; the deals fresh, or the run and one notice name them.
