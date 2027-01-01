# LEARN-1 resume (1 Jan 2027)

Branch `story/LEARN-1`, commit `32095397` (local). Detail: [receipt](LEARN-1-implementation.md). The owner said yes on 1 Jan ('Go ahead'): finish it. Merge main into the branch first (DATA-3 is on main now).

**Next step, in order**
1. `tests/unit/test_reasons_learn1.py`, the dive test: add `"lane": "dive"` to the `SizeGradeStore(...).append` row (diagnosed, not run).
2. `scripts/audit/reasons_check.py`: `sheet` = 20 rows with a held or failed reason, showing reasons and facts only; `score` = rows
   whose second reading gives the same right / wrong / mixed (16 of 20 passes).
3. Documents: TECHNICAL_DESIGN (near YARD-1), `docs/modules/M11-measurement.md`, the human testing cases.
4. Atlas: `npm ci && npm run build` in `tools/architecture_map/atlas` (new settings).
5. Self-review. Look at: a subject that fails every night stays first in the queue and could hold up the rest.
6. Proof (`proof main..HEAD`), packet and Opus check (owed), full suite, watch `LEARN-1-W1` (first night's rows, then the blind check).
