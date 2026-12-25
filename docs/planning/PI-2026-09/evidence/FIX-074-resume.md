# FIX-074 resume (autopilot 1225-2246-p35, 25 Dec 2026)

**State:** `review_required`. `story/FIX-074` = `e946b387` (main with FIX-073 merged in). Full suite passed on that commit, 25 Dec
23:33 IST; counts in [FIX-074.md](FIX-074.md). Not pushed, nothing uncommitted.

**Next:** the fresh review, by a session that built none of it: it reads the diff and the code, not this file. If `main`'s code moved
since `e946b387` (`git diff --name-only e946b387...main -- ':(exclude,glob)docs/**' ':(exclude,glob)*.md'`; PR-025 is the likely
one), merge `main` in and run the suite on that commit before the story is called done.

**On acceptance:** a watch `FIX-074-W1` (STATE and `config/milestones.yaml`): from the first review after the deploy, rows hold
`origin_score`, and a SWITCH taken has a gap of 0.15 or more to it. Delete this file.
