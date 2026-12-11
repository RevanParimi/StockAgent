# SA-041: implementation receipt

Card: [SA-041](../stories/SA-041.md). Design: section 5.3 of the
[observability design](../../../superpowers/specs/2026-09-24-production-observability-design.md).

## Phase 1, 11 Dec 2026 (autopilot 1211-2212-p6, Opus 5.5): selected, read and designed; no code yet

Handed over at the context budget. Base revision `7e2fc177` on `main`. No product file was changed,
no test was run, production was not read.

**Why this story and not FIX-006:** the owner put FIX-006 last ("select it only when every other
planned story is done"). SA-041 is the first planned card that is ready: SA-036 and SA-040 are done.

**Lane: decision path, in doubt.** It moves no money, but it adds a credential and a route that
answers without a login, and the card's review asks what an anonymous caller can learn. Work goes on
the branch `story/SA-041`; it stops at `review_required`.

### What the code says (read at `7e2fc177`)

| Fact | Where | What it means here |
|---|---|---|
| `require_owner` takes `SCHEDULER_KEY`, and lets an anonymous caller in as the owner while `AUTH_REQUIRED` is off | `services/api/auth.py` | neither it nor `get_current_user_optional` without a token may guard this route |
| `resolve_session` updates the session's `last_seen` | `user_store.py` | the "nothing is written" test uses the token; the session path's touch is the login layer's |
| `new_signatures()` loads 30 days of history on its first call, a write | `source_health.py`, `_seed` | it needs a way to read without loading; "not loaded yet" is then unknown, not none |
| `_get_conn()` creates `telemetry.db`; `EodStore()` and `IpoSignalStore()` create their folders | their constructors | check that the path exists first, or read without them |
| A job's row is written only when its run ends | `job_runs.py`, `_finish` | a due job with no row may still be running |
| `degradation._job_triggers()` knows five jobs; the scheduler's builder knows all of them | `degradation.py`, `scheduler.py` | `AutomobileScheduler()` starts no thread before `start()` (lines 155-262 and 612-694 read; read the rest before using it for the triggers) |
| `ops.witness.checks` names the ten jobs the witness calls critical | `config.yaml` | the list of critical jobs, so there is only one |
| A job's `note` can hold an exception's text | `job_runs.py`, `failed` | never in the payload; `witness._shortfall` shows how to keep only counts and a class name |
| `watchdog_state.json` holds `told_subjects` (for some checks, stocks people hold) | `runner.py` | give an alert's id, title, level and date only |
| An `unreadable` line of `watch_report.json` can hold an exception's text | `report.py`, `describe` | replace that line before serving it |
| Signature masking has gaps (B-267) | SA-034 | name the logger, error type, time and count, never the message's shape |

### Decisions

1. **Auth.** A new dependency of its own: `X-Ops-Token` equal to `OPS_READ_TOKEN` (compared in
   constant time), else a presented session whose role is owner. Member 403, anything else 401, also
   while `AUTH_REQUIRED` is off. An empty or blank variable means closed, and so does one equal to
   `SCHEDULER_KEY`. `X-Scheduler-Key` is not looked at.
2. **Cheap.** The report is kept for a few seconds per process, and authorized calls are limited per
   minute (429). Authentication comes first, so an outsider never sees the limit. The code base has no
   limiter today.
3. **Jobs.** Every critical job due with no row reads AMBER at once ("no result yet, may be running")
   and RED after `watchdog.degradation.job_grace_hours`, so GREEN is never said while one is missing.
   A missed or failed run is RED for 24 hours after its time and AMBER after that, until a good run:
   the 06:30 read then still sees last night's 23:30 backup. `partial` is AMBER, `skipped_by_gate` is
   fine, a job switched off is "off". A job outside the ten is at most AMBER.
4. **Sources.** RED at no success in at least N calls, today alone or over the watchdog's two days
   (so a source that broke this morning is not hidden by a good yesterday); AMBER under the watchdog's
   ratio.
5. **Balances.** RED under 2 days of runway or nothing left; AMBER where SA-035 warns, or at 80% of
   Tavily's monthly budget. One failed read is `unknown` and does not change the colour; the last good
   reading still counts. Two failed reads in a row, or none for 48 hours, are AMBER. A key with no limit
   is `unknown` and not AMBER, since that is standing today (B-197, parked by the owner).
6. **Freshness.** Reuse `ipo_capture_current`'s rule (split out a helper both use), the end-of-day
   store's newest day and the newest morning brief. Late is AMBER.
7. **Unreadable is never GREEN:** a section that cannot be read is AMBER and says so.
8. **Watch report (PR-034's routed input).** Its date and counts by default; the whole report with
   `?watch_report=true`.
9. **Command line.** 0, 1 and 2 as the card says, and **3 for "no answer"** (network, refused token,
   bad arguments: `argparse` would exit 2, which reads as RED). No redirects are followed (`requests`
   would carry the token header to another host), https only except for this machine, and only an
   exception's class is printed.
10. **Witness.** The slug gets its own setting (`ops.witness.checks` is keyed by job id). The ping goes
    out at the end of `_watchdog_job`, only when the verdict is not RED.

**Open:** whether an open watchdog alert alone makes AMBER. Some stand for weeks, which would make
AMBER permanent. Read which are open in production first (`data/watchdog_state.json`, ids and states
only), then choose: AMBER except for a short configured list, or listed without effect.

### Next step

1. Set the branch `story/SA-041`; settle the open point with that one read.
2. Tests first: the auth matrix, the design's section 6 fixtures with their quiet twins, a payload
   seeded with emails, user ids, prompt text and tokens, "no file or database changes", and the command
   line against a stub server.
3. Build `core/ops/status.py`, the route in `services/api/routes/ops_api.py`, the dependency in
   `services/api/auth.py`, `scripts/ops/fetch_status.py`, the `ops.status` block in `config.yaml`
   (switch `ops.status_enabled`), and the witness ping.
4. Documents: `docs/modules/M12-operations.md`, the witness runbook, TECHNICAL_DESIGN, a runbook in
   place of the `railway ssh` probe, KT section 10 and HANDOFF; regenerate the map and both pages. Then
   the watch row, full suite, guards, `review_required`.

**Rollout, after the fresh review:** `OPS_READ_TOKEN` in Railway and on this box (the owner's beta
grant of 9 Dec covers variables; setting one redeploys, so in the window), and the check
`ops_status_green` at Healthchecks.io before the first ping, since an unknown check would probably
answer with an error each morning (not verified).
