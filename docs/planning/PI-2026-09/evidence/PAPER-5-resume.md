# PAPER-5 resume (light; research scripts, outside git)

**Done** (29 Dec, Opus): in `/home/coder/project/paper/experiment/`, `second.py` (the way to the model, not run, no tests yet), `second_check.py`
(the check that chooses it, its rule fixed in the docstring) and its 76 questions, `runs/second-check/set.json`. No model called, nothing spent.

**Next step:** the [receipt](PAPER-5.md)'s build sheet, in its order:

1. `second_row` in `score.py`, with tests in `tests/test_score.py`; tests of `second.py`. `second_check.py ask` fails until it is there.
2. Run the check, newest model first: `<venv python> second_check.py ask moonshotai/kimi-k3.2-flash medium 1`, then `2`, then `read`. Stop at $3.60.
   Do not change the rule, the set or the two files' question once a model has answered.
3. `score.py second` and `score.py agreement`, with tests; then amendment 3 section 2b's `[FILL]` and the experiment card, section 5.
4. The Opus check, then accept (light). When the planting has 60 too, PAPER-3's step 4: the key's hash and the paste-ready text.

**Decisions:** the judge's own question, word for word; the sample is drawn from planted items only; `expt.py` is never edited (its hash is
filed); the calls run in production's container, where the key is. Reasons in the receipt.
**Tests run:** none of this phase's code (it only compiled, and the set was made). Run `paper/experiment/tests` files by name, never bare `pytest`.
**Opus check:** owed for the whole change (nothing is checked yet).
**Uncommitted:** nothing in StockAgent; `paper/` is outside git, copies of the files as they were: `archive/paper-2026-12-29/`.
