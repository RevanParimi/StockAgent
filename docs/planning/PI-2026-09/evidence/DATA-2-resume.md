# DATA-2 resume (phase 7 of 0101-0854-p7, 1 Jan 09:25, Sonnet; handed over at the context budget)

**Done:** committed `71aaa784` on `story/DATA-2` (base `3a65e2ab`): code, tests, docs, map, Atlas; guards OK; proof
`proven DATA-2`, 24 tests; production probe read-only: all 18 existing stores understood 100%. Opus `checker` (xhigh)
ran: **changes needed**. The full suite was stopped before it ended: **not passed**.

**Next, in order:** 1. `git switch story/DATA-2`. 2. Fix the 7 findings in
[DATA-2-implementation.md](DATA-2-implementation.md), each test first. 3. Map and Atlas build, guards, commit
(`DATA-2: ...`). 4. `autopilot.sh proof main..story/DATA-2`. 5. Packet (`bench_packet.py 3a65e2ab <card> <out>`) and a
new Opus check. 6. `autopilot.sh suite start` (while PAPER-3 runs: touch `paper/experiment/reviews.pause`, retry until
it starts, delete the file). 7. Status `review_required`: a fresh-session review before any merge.

**Watch at acceptance:** 7 days of figures against raw SQL counts in production.
**Uncommitted:** nothing. **Failing tests:** none known.
