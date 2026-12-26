# FIX-093 resume (autopilot 1227-0216-p29, 27 Dec 2026)

**Done:** built, tested, self-reviewed. `story/FIX-093` is at `393156f6` (main `faa89c42` in it), local, not pushed, nothing uncommitted. Proof, the eight
guards, 2,016 related tests and 24 planted faults: [FIX-093.md](FIX-093.md), "Checks". **Its full suite runs in the clean copy since 02:48 IST.**

**Next, in order:**
1. Remove `waits_for_run` from this story's STATE row, then `autopilot.sh suite result 393156f6` (3: still running).
2. Exit 0: the fresh review, by a session that built none of it (sessions p27, p28 and p29 did), from the diff and the code, not from this file.
   Anything else: read the output it names; a change is a new commit, proof and suite.
3. If main's code moved since (`git diff --name-only 393156f6...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'` lists a file), merge main in, make the
   map and both pages again, and run a new suite before the story is called done.
4. Accepted: merge, a watch for the screen of Sat 2 Jan (STATE and `config/milestones.yaml`), this file deleted.

**Live by Sat 2 Jan 12:30 IST** (the weekly screen).

**Decided:** see the receipt. **Failing tests:** none known.
**Scripts (build box only):** `analysis_data/fix093/`: `go.sh` (new, tests, map, both, guards), `mut.py`, `mut2.py`, `live.py`.
