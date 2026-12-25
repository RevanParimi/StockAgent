# FIX-076 resume (autopilot 1225-1402-p8, 25 Dec 2026)

**Done:** designed, design checked against the code, first tests on `story/FIX-076` (`e94ed7f1`, tests only, not pushed): 4 cases,
failing as they should. Nothing uncommitted. No product code yet.

**Read, and no more** (sessions 1 and 2 both spent their budget on reading): the [receipt](FIX-076.md), "Settled in session 2" first, then
"Build sheet"; `core/audit/outcomes.py` (whole); `core/audit/store.py` lines 47-78; the branch's two test files. The receipt gives the
signatures of the rest: `horizon_in_basis(quote, record, start, decided)` returns `(close, note, gap, kind)`, `registry_break(symbol,
start, until)` a reason or "", `action_record(rows, symbol)` a frozen dataclass.

**Decided:** NSE's stored whole-market list is the source; a late one is read again into a temporary folder; a change ex on the call's day
or the next session: no grade; the three wrong rows are left out in `load_all` only where they have no `basis`; the IPO lane stays (B-363).

**Next, in order:**
1. `git switch story/FIX-076`. Write `core/audit/price_basis.py`, then the four lanes, the store and the schema comments. The 4 tests pass.
2. The other tests of the build sheet, then the pins the receipt names.
3. The production count of refusals (receipt, "To check once built").
4. Documents, the map (`generate.py`, both pages), self-review of the whole diff, commit on the branch.
5. Proof, guards and full suite after FIX-075's, from 20:30 IST while the paper's planting runs. Then `review_required`.

**Overlap:** FIX-075 adds `_lists_rows_to` to `corporate_action_list.py` and changes the map. If it is on `main`, merge `main` first and use it.

**Deadline:** live before 20 Jan 2027, when KMEW's 60-session grade falls due and would be wrong again.
