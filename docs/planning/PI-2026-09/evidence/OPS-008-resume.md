# OPS-008 resume (phase 1: 30 Dec, 1230-0101-p9)

**Done:** six watches closed (receipt [OPS-008.md](OPS-008.md)); local replay built and walked; B-406 to B-408 filed.
**Decisions:** screens are judged on the app's code over a read-only data copy, not by signing in to production; a miss is a
B-nn unless it misleads a decision.
**Files:** `analysis_data/ops008/` (git-ignored): `setup.sh` (run it first; it needs `app/`), `replay.mjs`, `walk.mjs`,
`shots/*.txt|png`, `app/data` (the copy of 30 Dec 01:05; if gone, copy again: receipt "How"). `setup.sh` makes accounts once:
to restart, delete `app/data/users.db*` first; the guest book already sits under the old member id (re-copy if needed).
**Next:** `PR-001-E1` and `PR-007-E1` first (deadline 31 Dec), then the receipt's "Left" list, in its order.
