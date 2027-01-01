# DATA-3 step 1, fresh review: notes, **not finished, no verdict**

**Session 1:** 1 Jan 2027, autopilot `0101-1439-p19`, Opus 5.6, fresh (it built none of DATA-3). It read the whole diff and traced the code
around it, and was cut at the context budget **before it ran any test**. These notes are leads for the next reviewer, who reads the whole
diff and runs the checks itself (owner, TOKEN-2). Nothing here accepts the story.

**Reviewed:** `0930e316..9b3f371e`, sha256 of `git diff` `cae65baa…48f1`, 30 files. The suite passed on exactly `9b3f371e` (13:59 IST: 13,397
passed, 5 skipped, 1 xfailed; 59 passed). Main had moved (`config/milestones.yaml`), so main is merged into the branch:
**`819eceb9`**, no conflict, the same 30 files (`git diff main...story/DATA-3`, sha256 `b5ef3a29…750e`). **No test has run on `819eceb9`.**

## Read in the code, and found right

| Question | Answer |
|---|---|
| Does product code read a moved log back? | No. A search of `core`, `services`, `src`, `scripts`: only `metrics_cards._run_log` (changed here) and the new command |
| Can a rename lose a row? | The writers of the seven JSON logs and of the older versions open the file by name for each row. None keeps it open, trims it or reads it back, `append_lines`' look at the last byte aside |
| Does a month go before it is safe? | `offsite_confirmed` is true only when the archive and its manifest read back. A month archived and let go in the same night is still in that night's backup, as a file |
| Is the index itself backed up? | Yes: `archive` is not in `backup.EXCLUDE_DIRS`, and no name in it looks like a secret |
| Can the backup's rota delete an object? | No: `S3Store.list` drops names with a `/`, `DirStore.list` gives files only, and `prune_remote` touches only names made like a backup |
| Do the figures change over a roll? | The months and the live file are joined into one before the card sees them, so an undated line keeps its neighbours |
| Which open watches name a moved file? | Three of the 50, the builder's list: `FIX-044-W1`, `FIX-098-W1`, `PR-021-W1`. None in `milestones.yaml`, none in the autopilot's folder |
| Does a row name an account? | No such key at the top of any of the seven JSON logs on the copy of 31 Dec. `agent_calls` keeps what was typed to find a stock: all 1,067 such rows there have a ticker's shape |

## Found so far (each read in the code, none reproduced; none removes a record)

| # | Severity | Where | What | Proposed |
|---|---|---|---|---|
| 1 | low | `TECHNICAL_DESIGN.md` "Owner configuration", near line 5787 | After a month has left, one object is its only copy, and it opens only with the key of its night. A new `BACKUP_ENCRYPTION_KEY` or bucket was harmless before (old copies age out); now it makes old months unreadable, seen only when one is read | a sentence there, and a B-nn (trigger: the key or bucket is to change) |
| 2 | low | `history.py:440` | The months of one store share one guarded step: one that fails for good (a refused row) also stops that store's later months. Named each week | B-nn (trigger: the same `archive` fault two weeks running) |
| 3 | low | `history.py:337` | If the bucket takes an object but never gives it back, each night uploads one more (`-2`, `-3`), since none is indexed. Named at 06:30 | with 2 |
| 4 | low | `metrics_cards.py:114` | The figures read the volume only, so a day whose month has left cannot be counted afresh (a lost `metrics.db`, a new measure) | with 1, or as a stated limit |
| 5 | before this story | `TECHNICAL_DESIGN.md:5818`, `:5821` | "30 nightly copies by default" and "no bucket exists yet" look out of date since DATA-1 | check, then correct with the records |

## Left for the next reviewer, in order

1. Read `git diff main...story/DATA-3` and the code itself.
2. **An independent run** (not begun): a model that writes random rows to several logs over some months, with the bucket failing, crashes
   between steps and unconfirmed backups. After each night every written line is on the volume or in the bucket, and `history()` gives
   all of them or raises. Cap threads well under 100.
3. **The copy of production's data**, without the builder's `part.py`: open the objects with `pyarrow` and the key directly and compare
   their bytes with the files in `~/work/data3/copy/restored`; compare the daily figures before and after. Print counts only.
4. The focused tests and the guards on `819eceb9`, before any suite starts.
5. `autopilot.sh suite start` on the commit to be accepted. The verdict needs that pass.
6. On acceptance: the findings above routed, the watch `DATA-3-W1` (STATE and `config/milestones.yaml`), the checks of the three watches
   changed to `<name>*.jsonl` (`FIX-044-W1` is due 5 Jan), step 2 kept open as its own phase, and the owner told to delete `~/work/data3`.
