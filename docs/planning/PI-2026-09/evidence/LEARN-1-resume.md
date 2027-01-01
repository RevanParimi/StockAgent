# LEARN-1 resume (2 Jan 2027)

Branch `story/LEARN-1`, head `9fe9c41b` (local). Detail: [receipt](LEARN-1-implementation.md), "Session 2".
Built, documented, Opus check's findings fixed. **Not accepted.** Nothing uncommitted.

**Next step, in order**
1. On the branch: `git merge main` (records only). Read the whole story diff (`git diff main`): the second session self-reviews it.
2. `autopilot.sh proof main..HEAD`.
3. Packet (BASE `main`), then the full suite and a new Opus check side by side: the fixes in `9fe9c41b` are unchecked.
   Point the checker at `_price_talk` / `_AMOUNT` and `judge_due`'s waiting and caps in `core/audit/reasons.py`.
4. Merge to main; STATE `done`; watch `LEARN-1-W1` (STATE row and `config/milestones.yaml`: first night's rows, then the
   blind check with `scripts/reasons_check.py`, the reader a fresh subagent given only the sheet); HANDOFF; delete this file.
