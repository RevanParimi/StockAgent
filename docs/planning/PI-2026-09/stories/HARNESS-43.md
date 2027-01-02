# HARNESS-43 — The push gate runs the documents check that CI runs

Priority: **P1** · Scope: **planned** · Estimate: **1 point** (provisional) · Lane: **light** (harness tooling, no app code).
Status lives in [STATE.json](../STATE.json). Origin: the push of 2 Jan 2027, 08:41; filed by autopilot 0102-0841-p1.

| Task | What it does | Before | It helped if | After |
|---|---|---|---|---|
| HARNESS-43 (done) | a push with a broken link in the documents stops on the box | found only by CI, after the push: `e9f14e5` went red and Railway skipped its deployment | no push goes red on a check the box could have run, 31 days | on the box since 2 Jan, it holds `e9f14e5`; live, being measured until 2 Feb 2027 |

**Cause.** A story's closing commit moves its entry to `HANDOFF-archive.md` and deletes its resume file, and the moved entry still links to it.
`scripts/docs/check_kt_docs.py` finds that, but only CI runs it: the suite does not, nor does `autopilot/prepush-suite.sh`. It happened on 21 Dec
too, and a memory note did not stop it.

## What to build

- `prepush-suite.sh` runs `scripts/docs/check_kt_docs.py` with its other record checks, before the long suite, and holds the push on a failure.
- Compare CI's other document steps (`.github/workflows/ci.yml`) with that list, and add those that are missing and need nothing installed.
- Test first: a broken link in a document holds the push; whole links let it go.
