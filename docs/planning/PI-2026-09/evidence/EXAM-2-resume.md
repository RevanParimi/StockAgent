# EXAM-2 resume (2 Jan 2027, autopilot 0102-0953-p4: in progress, handed over at the context budget)

Done: all three Opus checks' findings; judges' test 68 of 68; 187 exam tests; frozen. Code:
`/home/coder/project/exam`, `master` = `613579b`, nothing uncommitted (`sittings/` is untracked run output: leave it).
Trial runs passed ([receipt](EXAM-2.md), last section). No check of the code is owed.

## Next

1. Start the full dry run detached (3 to 4 hours; its jobs wait while a full suite holds the box). Delete
   `sittings/dry.done` first:

```
tmux -L exam new -d -s dry 'cd /home/coder/project/exam; P=/home/coder/project/StockAgent/.stockai/bin/python;
$P room/sitting.py dry dry-empty empty --jobs 2 > sittings/dry.log 2>&1;
$P room/sitting.py dry dry-right right --jobs 2 --read-jobs 2 >> sittings/dry.log 2>&1; date > sittings/dry.done'
```

2. Give STATE's row `waits_for_run` (`done_file` /home/coder/project/exam/sittings/dry.done, `look_at` 6 hours on),
   point `active_task` and `next_task` at HARNESS-43, commit, end.
3. When it ends: `sittings/dry-empty/dry.json` and `sittings/dry-right/dry.json` must list nothing in
   `not_as_known` with `unmarked` 0. Then accept (receipt: "accepted without a fresh-session review"), delete this
   file. A mark under 1 in finding gaps: read it before changing anything.
