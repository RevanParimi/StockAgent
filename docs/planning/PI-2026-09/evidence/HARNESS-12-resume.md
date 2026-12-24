# HARNESS-12 resume (25 Dec, autopilot 1225-0332-p7)

Built, checked, committed and pushed (agent-harness `92520d1`; receipt [HARNESS-12.md](HARNESS-12.md)). Nothing is
uncommitted. **Left: the card's five nights.** They start with the runner's next `start` or takeover; the runner that
was on at the commit records nothing.

**When `/home/coder/project/autopilot/shadow/done` is there (or at the look time):**
1. Remove `waits_for_run` from the story's STATE row first.
2. Read `shadow/report.txt` (and `shadow/replay.err`). Explain every difference in the receipt, by its "Reading the
   five nights" list; look for "not wholly judged" and read the night dates.
3. All explained: mark the story done. A difference that shows `decide.py` or the record wrong: a test, the fix, and
   say whether the nights count again.
4. No `shadow/` folder yet: the runner has not been started again. Set a later `look_at`.
