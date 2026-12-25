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

### Next step (as written in phase 1; phase 2's list below replaces it)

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

## Phase 2, 11 Dec 2026 (autopilot 1211-2217-p7, Opus 5.5): the code is written, its tests are not

Handed over at the context budget. Base revision `f379784f`. **The code is uncommitted, on branch
`story/SA-041`** (which holds no commit of its own): seven changed files and two new ones. `git diff`
without the new files has SHA-256 `f57b4863efeb63c4...`.

| File | What was added |
|---|---|
| `core/ops/status.py` (new) | `build_status()`: the report and its verdict; `watch_report(full=)` |
| `scripts/ops/fetch_status.py` (new) | the command: standard library only, exit 0, 1, 2, and 3 for no answer |
| `services/api/routes/ops_api.py` | `GET /ops/status`, kept 10 s, 30 authorized calls a minute per worker |
| `services/api/auth.py` | `require_status_reader`, `_ops_read_token` |
| `core/ops/witness.py` | `status_not_red`; `_enqueue` split out of `_queue_ping` |
| `services/scheduler/python/scheduler.py` | `registered_triggers()`; `_tell_witness_status` at the end of the watchdog job |
| `core/ops/watchdog/degradation.py` | `open_issues()` split out of the `ipo_capture_current` check, which now uses it |
| `config.yaml`, `settings/base.py` | `ops.status_enabled`, `ops.status`, `ops.witness.status_green` |

### The open point, settled with one production read (11 Dec, ids and states only)

Four watchdog entries are open. Three have stood for weeks (`backup_recoverable`,
`error_backlog_triaged`, `sector_keys_named`); the fourth, `ipo_verdicts_visible_gate`, has told nothing
yet. So an open alert is AMBER except for a short list, `ops.status.standing_alerts`, which is shown
without a colour. An entry on that list still colours when it is critical or could not be answered.
A second read showed where briefs, end-of-day files and the search counter are kept.

### Decisions added to phase 1's, or changed

- **A critical job that is not scheduled is AMBER**, not "off" (changes decision 3): a broken
  `FEEDBACK_CRON` also leaves the daily review unscheduled, and that must not read GREEN.
- **telemetry.db is opened read-only on its own connection**, so the report cannot write it, and a job's
  `note` is never selected.
- **A fault of a job outside the ten colours for 7 days.** Without that, the monthly scorecard's partial
  run of 1 Dec would keep December AMBER.
- **A source with no success in 2 to 4 calls is AMBER**; in 5 or more, RED. A call refused today for lack
  of credit is AMBER even when others worked.
- **What the restore drill flagged has a line of its own**, since the standing list would hide it. A
  failed drill already fails the backup job.
- **A token under 16 characters counts as unset.** New kinds of warning set no colour themselves; the
  watchdog's open alert about them does.

### What was checked, and what was not

- 353 existing tests of the changed parts pass (degradation, after-job, witness, job runs, watchdog job,
  auth, error backlog).
- Run in an empty folder, the report is AMBER with nine reasons, and wrote no file.
- **Not done:** no test of the new code exists, the route and the command have never been run, and the
  full suite, the guards, the map and the documents are all still to do. Nothing here is verified beyond
  the two lines above.

### Next step

1. On `story/SA-041`, read the uncommitted diff, then write `tests/unit/ops/test_ops_status_sa041.py` (and
   one for the command). `test_watchdog_degradation_sa034.py` has helpers to reuse (`box`, `ran`, `_book`).
   - A healthy world is GREEN. Then each row of the design's section 6 with its quiet twin.
   - For every critical job, at every hour of a day, a deleted last run is never GREEN. Each section made
     unreadable is never GREEN.
   - The auth matrix: none, wrong, right, blank, short, equal to `SCHEDULER_KEY`, the scheduler key itself,
     owner, member, all with `AUTH_REQUIRED` on and off. The token must not open `/ops/errors`. A bad
     `watch_report` value must answer an outsider 401, not 422.
   - No file or database change; the seeded private values appear nowhere, also with `watch_report=true`.
   - The command against a stub server: the four exit codes, a redirect not followed, the token in neither
     output. The witness: RED sends no ping, AMBER and GREEN send one.
2. Look at these, seen while writing and not settled:
   - at 06:30 the watchdog job has no row of its own yet, so the verdict it asks for is always at least
     AMBER. The ping still goes out; decide whether the job in hand should be left out;
   - `registered_triggers()` logs the scheduler's 27 INFO lines once per process;
   - whether production's last drill flagged anything (`data/backups/backup_status.json`, a count only):
     if it did, AMBER would stand;
   - about 40 short database connections per report.
3. Documents: `docs/modules/M12-operations.md`, the witness runbook, TECHNICAL_DESIGN, a runbook in place
   of the `railway ssh` probe, KT section 10, HANDOFF; regenerate the map and both pages. Then the watch
   row, the full suite, the guards, commit to the branch, `review_required`.

## Phase 3, 11 Dec 2026 (autopilot 1211-2227-p8, Opus 5.5): the report, the route and the ping are tested

Handed over at the context budget. Base revision `7cb8554a`. **Everything is uncommitted, on branch
`story/SA-041`**: eight changed files and three new ones (`core/ops/status.py`,
`scripts/ops/fetch_status.py`, `tests/unit/ops/test_ops_status_sa041.py`). `git diff` without the new
files has SHA-256 `ae7746d0ff228deb...`; the new ones, in that order, `f95bdb1501896d97...`,
`94e27341c4935f29...`, `f5239216e8b73028...`.

### Changed in the code, from reading phase 2's diff

| What | Why |
|---|---|
| `build_status(running=...)`; the 06:30 job passes its own id, state `running` | its row is written when it ends, so the ping's verdict could never have been GREEN |
| `registered_triggers()` logs that no scheduler was started | its 27 "job: ..." lines read like a second scheduler start |
| The command replaces the token in whatever it prints, and uses no proxy for `http://` on this machine | "never prints the token" then holds even if an answer repeats it |
| `status.py`'s text names SQLite's own `-shm` and empty `-wal` files | a read-only open leaves them when no part of the app has the database open (tried) |
| `OPS_READ_TOKEN` added to `tests/hermetic.py` | a developer's own token must not reach a test |

### Tests: 111 in `test_ops_status_sa041.py`, all passing

The ten critical jobs and their times are written by hand and compared with the scheduler's.

- **Never GREEN while a critical job is missing:** Wednesday 00:15 to Sunday 23:55 every half hour. The
  healthy box is GREEN each time; without any one job's last run it is not, and it is RED from 3 to 24
  hours after the job was due.
- **The design's section 6:** every incident and its quiet twin. Unreadable, cut short, empty or missing
  stores are never GREEN and are named.
- **Nothing written:** files and rows are the same before and after, on a full and on an empty folder; no
  scheduler and no thread starts. A write through the report's connection is refused by SQLite.
- **Nothing private:** an email, a user id, a key, a prompt and a message put in every store appear in
  neither the answer nor the command's summary. Everything wrong at once is under 20 KB.
- **Who may read:** 18 combinations with `AUTH_REQUIRED` on and off; unset, blank, short or equal to
  `SCHEDULER_KEY` is closed; the token is refused by every other guarded route. An outsider gets the
  same 401 for a bad value, a switched-off route and a busy one.
- **Cheap:** one report for 10 seconds, the 31st call in a minute is 429, outsiders use none up.
- **The ping:** GREEN and AMBER ping, RED and a failure do not, and each switch stops it.

420 existing tests of the neighbouring parts pass (test boundary, degradation, after-job, watchdog job,
witness, job runs, auth, error backlog, log routes). All of these ran on the diff above.

**Settled from phase 2's list:** the job in hand (above); the log lines (above); production's last restore
drill flagged nothing (read-only, a count, at the owner's standing word, CLAUDE.md section 9), so no AMBER
stands from it; the short connections stay, since `job_runs` held 240 rows and a report is kept 10 seconds.

### Next step (replaces phase 2's list)

1. On `story/SA-041`, read the whole uncommitted diff. Then write `tests/unit/ops/test_fetch_status_sa041.py`
   for the command, which has been run only through `summary()`: a stub server on 127.0.0.1, exit 0, 1, 2
   and 3 (no network, 401, 404, 429, not a report, a bad argument, variables unset, plain http to another
   host), a redirect not followed and its target never called, `--json`, `--watch-report`, and the token in
   neither output, also when the answer repeats it.
2. Shorten `test_no_hour_is_green_while_a_critical_job_is_missing`: it takes 45 seconds of the suite. An
   hourly step halves it.
3. Documents: `docs/modules/M12-operations.md`, the witness runbook, TECHNICAL_DESIGN, a runbook in place of
   the `railway ssh` probe, KT section 10, HANDOFF; regenerate the map and both pages (the Atlas before the
   suite). Then the watch row (STATE and `config/milestones.yaml` together), the full suite through the
   guard, the guards, commit to the branch, `review_required`. The fresh review is a later session's.

## Phase 4, 11 Dec 2026 (autopilot 1211-2237-p9, Opus 5.5): the command is tested, its runbook written

Handed over at the context budget. Base revision `6f4e1f15`. **Everything is uncommitted, on branch
`story/SA-041`.** `git diff` without the new files is unchanged from phase 3 (SHA-256 `ae7746d0ff228deb...`).
The five new files:

| New file | SHA-256, first 16 |
|---|---|
| `core/ops/status.py` (not changed in this phase) | `f95bdb1501896d97` |
| `scripts/ops/fetch_status.py` | `20d2421f8c9a15d4` |
| `tests/unit/ops/test_ops_status_sa041.py` | `c0a915ec3e2ec983` |
| `tests/unit/ops/test_fetch_status_sa041.py` (new in this phase) | `e65ae8139b74e049` |
| `docs/modules/M12-status-runbook.md` (new in this phase) | `971875eba11bd4c4` |

- **Read:** the whole story diff (code and tests). One defect found, in the command: `OPS_BASE_URL` written
  `HTTP://127.0.0.1...` skipped the rule that plain http to this machine uses no proxy, so a proxy could
  read the token. The test failed first (the stub proxy was asked), then the one-line fix.
- **The command's tests: 63**, against a stub server on this machine: exit 0, 1, 2, and 3 for every kind of
  no answer (refusals 401 to 503 even when the body is a GREEN report, thirteen bodies that are not a report,
  nobody listening, no reply in time, unset variables, wrong arguments); thirteen addresses the token must not
  go to, with no network call; five redirects refused and their target never asked; the token in neither
  output, also when an answer repeats it; and as a real process with the standard library alone.
- **The hourly test** now steps one hour, at a quarter to: 24 seconds instead of 45.
- **Ran on this diff:** the two story files, 174 passed. Phase 3's 420 neighbouring tests ran on the same
  `git diff`, before this phase's changes to the new files. **Not run:** the full suite, the guards.
- **The runbook** says how to run the command, what each reason means, how to switch it on and off. It is
  not linked from anywhere yet, and no guard has read it.

### Next step (replaces phase 3's list)

1. On `story/SA-041`, the other documents. The text must say what `core/ops/status.py` does, so read it first.
   - `docs/TECHNICAL_DESIGN.md` (this is "KT"), section 10: a section on `GET /ops/status` just before
     "Operations backlog" (colours, nothing written, unreadable is never GREEN, nothing private, who may read,
     10 seconds and 30 calls a minute, the command, the 06:30 ping). In "Delivery contract", the sentence on
     the witness still says Telegram: the channel is Discord (owner, 8 Dec). In "Backups and recovery", the
     last paragraph's "Planned" lists parts that are done (SA-034, SA-035, SA-036, SA-040, SA-042, and this).
   - `docs/modules/M12-operations.md`: section 1.4 (the status check), section 2's `job_runs` row ("no product
     code reads it" is no longer true), section 6's settings (`OPS_READ_TOKEN`, `ops.status_enabled`,
     `ops.status.*`, `ops.witness.status_green`), section 8 (ask the command first, link the runbook).
   - `docs/modules/M12-witness-runbook.md`: an eleventh check, `ops_status_green`, cron `30 6 * * *`, grace
     1 hour; step 1 says "this needs 10"; what its DOWN means (RED, no verdict, or the watchdog did not end).
   - `CODEBASE.md` (the `ops_api.py` row, new rows for `status.py` and `fetch_status.py`),
     `docs/ARCHITECTURE.md` and `docs/PRODUCT_MAP.md` (one bullet each beside "Operations backlog").
2. The map's curated files: `modules/M12-operations.yaml` has no entry for `core/ops/status.py` and
   `scripts/ops/fetch_status.py` (a new M12.6, or M12.2 since `routes.yaml` gives it `/ops`; each submodule
   also needs a `lines` entry in `atlas.yaml` and a written part in `atlas/M12.yaml`), and `stores.yaml` needs
   the reader of `telemetry.db`. Then `python tools/architecture_map/model/generate.py` and
   `npm run build` in `viewer` and `atlas`, before the suite (the Atlas embeds TECHNICAL_DESIGN).
3. The watch `SA-041-W1`, in STATE and `config/milestones.yaml` together: after the token is set, the command
   prints a true report from production, a wrong token gets exit 3, and the 06:30 ping arrives.
4. Stage the new files, then the guards (`check_broad_except.py`, `check_deletions.py`, `check_watches.py`,
   `check_handoff_size.py`, `check_lock.py`, `check_kt_docs.py`), the full suite through
   `scripts/ci/guarded_suite.py`, and `autopilot.sh proof`. Commit to the branch, manifest and digest here,
   status `review_required`. The finishing session reads the whole diff itself first (built across sessions).
   The fresh review is a later session's.

## Phase 5, 11 Dec 2026 (autopilot 1211-2243-p10, Opus 5.5): the documents are written

Handed over at the context budget. Base revision `80910ee6`. **Everything is uncommitted, on branch
`story/SA-041`.** No code and no test was changed in this phase: the five new files have phase 4's digests.
`git diff` without them now has 15 files, SHA-256 `5070539d9b83bf82...`.

- **Read:** the whole story diff, code and tests, again. No defect found. One thing for the reviewer to judge:
  `/openapi.json` is public, as it is for every route, so it shows an outsider that `/ops/status` exists, its
  one-line summary and the header's name.
- **Ran:** the 111 report tests pass (with six scratch cases of the example below, since removed). **Not run:** the
  command's 63 tests (unchanged since phase 4), the full suite, the other guards.
- **Documents written:** TECHNICAL_DESIGN (section 10, "Production status", before "Operations backlog"; the
  witness is on Discord; two "planned" lists that named finished parts), `M12-operations.md` (tree, 1.7,
  sections 2, 6 and 8), `M12-witness-runbook.md` (the eleventh check, `ops_status_green`), `M10-interface.md`
  (who may ask), `ARCHITECTURE.md`, `PRODUCT_MAP.md`, `CODEBASE.md`.
- **`scripts/docs/check_kt_docs.py` fails on two links, as expected:** it looks for `core/ops/status.py` and
  `scripts/ops/fetch_status.py` at the revision TECHNICAL_DESIGN declares (`8ef6c9b21d3a`), and no commit holds
  them yet.

### Next step (replaces phase 4's list)

1. On `story/SA-041`, the map's curated files (`tools/architecture_map/model/curated/`). Nothing of it is written;
   the design is decided: **a new part M12.6, "Status"**, since M12.2 is the error backlog.
   - `modules/M12-operations.yaml`: M12.6 with `core/ops/status.py` and `scripts/ops/fetch_status.py`, its settings
     (`ops.status_enabled`, `ops.status.*`) and its tree; the module's `summary`. Two lines there are out of date:
     M12.3 says Telegram (it is Discord), M12.5 says nothing alerts on source counts (SA-034 does).
   - `routes.yaml`: `/ops/status` to M12.6. `stores.yaml`: M12.6 reads telemetry, backups, ipo and eod.
   - `atlas.yaml`, under `none`: `M12.6: {lines: N, why: "says whether production is healthy; it alerts nobody"}`;
     the build says N.
   - `atlas/M12.yaml`: M12.6's `why`, `example`, exactly three `check` and five to ten `asked`
     (`docs/architecture-map/ATLAS-SPEC.md` section 5). M12's own third check says nothing outside the product would
     notice if all of this stopped: the witness does, once its key is set.
   - The example, run through the real `build_status()` on a made-up box (weekly review due Sunday 13 Dec 18:00, no
     run): 17:55 GREEN; 18:30 AMBER, "it may still be running"; 21:00 RED, "left no run"; Monday 17:30 RED; 18:30
     AMBER; run by hand at 19:30, GREEN.
   - `modules/M10-interface.yaml`, M10.2: who may read the status, inside an existing line of its tree (a new line
     needs a rule in `atlas.yaml`).
   - Then `python tools/architecture_map/model/generate.py`, and `npm run build` in `viewer` and in `atlas`.
2. The watch `SA-041-W1`, in STATE and `config/milestones.yaml` together: after the token is set, the command prints a
   true report from production, a wrong token gets exit 3, and the 06:30 ping arrives.
3. Stage the new files; the guards (`check_broad_except.py`, `check_deletions.py`, `check_watches.py`,
   `check_handoff_size.py`, `check_lock.py`); the full suite through `scripts/ci/guarded_suite.py`. Commit to the
   branch, then set TECHNICAL_DESIGN's declared revision to that commit and run `check_kt_docs.py`;
   `autopilot.sh proof`. Manifest and digest here, status `review_required`. The finishing session reads the whole
   diff itself first. The fresh review is a later session's.

**Rollout, after the fresh review:** as in phase 1. The check `ops_status_green` can be made through
Healthchecks.io's own API with the key already on this box, so it need not wait for the owner.

## Phase 6, 14 Dec 2026 (autopilot 1214-1221-p2, Opus 5.5 at xhigh): the map, the watch, the guards; the suite is not green

`story/SA-041` rebased onto `main` at `06f5d731` without a conflict (phase 5's parked WIP commit `feae433d`
became `8e5997fb`). The story was built across six sessions: phases 1 to 5 (autopilot 1211-2212-p6,
1211-2217-p7, 1211-2227-p8, 1211-2237-p9, 1211-2243-p10) and this one, which finished it.

- **Self-review of the whole story diff, as the finishing session.** Read whole: `core/ops/status.py`,
  `scripts/ops/fetch_status.py`, the gate `require_status_reader`, the route, the witness ping, the
  scheduler's hook and `registered_triggers()`, `degradation.open_issues`, the settings. Of the 174 story
  tests: every name, and the hourly never-GREEN sweep and the auth matrix whole. No defect found. For the
  reviewer to judge: (1) the route builds a report under the same lock that counts reads, so while a build
  runs (at most one per 10 s) other reads wait; (2) the command exits 3, not by the verdict, if a valid
  report's summary cannot be formatted (its shapes come from the same version; `--json` does not format);
  (3) `/openapi.json` shows that the route exists (phase 5).
- **The map (MAP-001).** A new part **M12.6, Status** (`core/ops/status.py`, `scripts/ops/fetch_status.py`),
  its settings and a ten-line tree; `/ops/status` routes to it; it reads telemetry, backups, IPO and
  end-of-day stores. M10.2's "machine routes" line says who may read the status and lists
  `require_status_reader`. The Atlas's written part: why, a worked example, three checks, seven asked
  questions; `none` M12.6 at 10 lines ("it reads, and decides nothing"). M12's third check now names the
  witness; M12.3 says Discord, M12.5 that the 06:30 watchdog reads the source counts. The example's rows are
  phase 5's run of the real `build_status()` (above), not run again. Map regenerated, both pages rebuilt
  (the Atlas again after TECHNICAL_DESIGN's header moved).
- **The watch `SA-041-W1`**, in STATE and `config/milestones.yaml` together: the rollout (token, the
  Healthchecks.io check), then a true report from production, a wrong token refused with exit 3, and the
  06:30 ping; since 16 Dec, due 17 Dec, deadline 31 Dec.
- **TECHNICAL_DESIGN's declared revision** moved to `4959c383` (the commit with the map), edition
  2026-12-14; `scripts/docs/check_kt_docs.py`: no errors.
- **Guards:** `check_broad_except` OK (128 grandfathered), `check_deletions` OK (44 listed), `check_watches`
  (61 open, each with its STATE row), `check_handoff_size`, `check_lock` OK. `autopilot.sh proof main..HEAD`:
  0 fixes, 0 not proven (a story, no FIX id).
- **Full suite** on `43ed7607` through `scripts/ci/guarded_suite.py`: **FAIL**. Main step: 10,383 passed, 5
  skipped, **1 failed** (621 s, peak anon 1,042 MB). Browser step: 61 passed, **1 failed** (1,168 s, peak
  anon 1,500 MB).
  - **`test_provider_budget_sa035.py::test_nothing_in_the_pipeline_imports_the_reader`, fixed.** SA-035's guard
    allows only the balance job and its route to import `core/ops/provider_budget.py`; `status.py` imports it.
    It uses only `OK`, `PROVIDER`, `spend_per_day`, `serper_spend_per_day`, `assess`, `assess_serper`,
    `runway_days` and `_setting` (pure arithmetic and settings, no read, record or notice). So `status.py`
    joins the allowed list, a new test (`test_the_status_report_uses_only_the_readers_arithmetic`, by `ast`)
    holds it to those names, and a behaviour test
    (`test_ops_status_sa041.py::test_a_report_never_reads_a_balance_from_the_provider`) shows a report never
    calls a reader, a record or a notice, also with no fresh reading. Both fail when `status.py` is made to
    call `read_openrouter` (tried, reverted); both pass. Committed on the branch as `d72d686d` (WIP).
  - **`test_viewer_browser_map002.py::test_atlas_browser_suite`, not diagnosed.** The guard keeps only the
    last 4,000 characters of node's output, which hold passing subtests; the failing one is not named.
    Likely this phase's Atlas content (M12.6's written part, its seven asked questions, the changed M12
    check, or the `none` entry), since the Atlas suite passed on `main` at 12:19 IST today.
- **Manifest:** 32 files, +3,053 −99 against `main` at `06f5d731`. `git diff main...43ed7607`: SHA-256
  `ef0203bd7105f0fe...`; its file list: `e61a3af223c36fcb...`. Commits on the branch: `8e5997fb` (the code,
  tests and documents of phases 2 to 5), `4959c383` (the map and the watch), `43ed7607` (the declared
  revision), `d72d686d` (the guard test above).

**Status stays `in_progress`** (handed over at the context budget). Nothing is uncommitted: the branch
`story/SA-041` holds every change, at `d72d686d`.

### Next step (replaces phase 5's list)

1. On `story/SA-041` (rebase onto `main` first if it moved), run the Atlas's logic tests bare to name the
   failing subtest: `node --test tests/frontend/atlas.test.mjs tests/frontend/atlas_logic.test.mjs` from the
   repository's top (what `test_atlas_browser_suite` runs). Fix it (the curated
   `atlas/M12.yaml`, `atlas.yaml` or `modules/M12-operations.yaml`), then `generate.py` and `npm run build`
   in `atlas` and `viewer`.
2. The full suite through `scripts/ci/guarded_suite.py` on the exact commit, then the guards again
   (`check_kt_docs.py` too, if TECHNICAL_DESIGN moves). The finishing session reads this phase's diff
   (`06f5d731..d72d686d` beyond `8e5997fb`, which phases 5 and 6 read whole) and its own.
3. Manifest and digest here, status `review_required`. The fresh review is a later session's (Opus at xhigh,
   one that built none of it): REVIEW.md and the card's hard review, the whole diff read and the checks run by
   the reviewer; then the merge to `main`.

**Rollout, after the review accepts it (phases 1 and 5):** a random token of 32 or more characters as
`OPS_READ_TOKEN` in Railway, in a push window (a variable change redeploys), and on this box, never in a
record; the check `ops_status_green` at Healthchecks.io through its API with the key already here, before
the first ping. The Railway CLI here answers "Unauthorized" since 14 Dec (HANDOFF, "Waits for you"): the
Railway connector can set the variable instead, under the owner's beta grant of 9 Dec.

## Phase 7, 14 Dec 2026 (autopilot 1214-1259-p3, then 1214-1448-p1; both Opus 5.5 at xhigh): the Atlas's counts fixed, the suite green on `84e20fc4`, one document added after it

The first session met its account's weekly usage limit before it wrote a record; what it did is taken here from
its commit, its saved suite log and the memory guard's log. The second read the whole story and handed over at
the context budget. The story has now been built across eight sessions: phases 1 to 6 as listed above, and these two.

**By `1214-1259-p3`:**

- `story/SA-041` rebased onto `main` at `b39dd7cd` without a conflict. The commits are now `a5e6dd54` (the code,
  tests and documents of phases 2 to 5), `f3b5105e` (the map and the watch), `b1b0cf09` (the declared revision),
  `485c7222` (SA-035's guard) and `84e20fc4`.
- **The failing Atlas subtests, named and fixed (`84e20fc4`).** 121 of 126 passed. The five failures were counts
  written before M12.6 existed: 52 parts, 64 chapters, and ATLAS-6's 18 parts of M9 to M12. They now hold 53, 65
  and 19, so M12.6's written parts are checked like the others. No product file changed. After it: 126 of 126.
- `docs/architecture-map/README.md`, `ATLAS-SPEC.md` and `tests/TEST_DOCUMENTATION.md` say 53.
- TECHNICAL_DESIGN's declared revision moved from `4959c383` (not in the history after the rebase, so
  `check_kt_docs.py` failed) to `f3b5105e`, the same commit rebased. Map and both pages rebuilt.
- **Full suite on `84e20fc4`, 13:06 to 13:34 IST: PASS.** Main step 10,386 passed, 5 skipped, 1 xfailed (566 s,
  peak anon 1,043 MB); browser step 62 passed (1,115 s, peak 1,392 MB). An earlier start was stopped after 36 s,
  since `main` had been checked out in the same tree; it does not count.

**By `1214-1448-p1`:**

- **Self-review of the whole story diff at `84e20fc4`**, code, tests, documents and curated map (not the generated
  `model.json`, `TREES.md` and the two pages). No defect found in the code or the tests. The card's acceptance
  criteria each have a test or a document, except what only production can show (`SA-041-W1`).
- **One gap found and filled (`ee2190e2`):** the story had no human testing case, which AGENTS.md asks for.
  `docs/TEAM_TESTING_GUIDE.md` now has case 12-AA. It is the only change since `84e20fc4`.
- A suite started on `84e20fc4` was stopped after 62 s to add that row first; it does not count.
- **Guards on `ee2190e2`:** `check_broad_except` OK (128 grandfathered), `check_deletions` OK (44 listed),
  `check_watches` (61 open, each with its STATE row), `check_handoff_size` OK, `check_lock` OK, `check_kt_docs.py` no
  errors. `autopilot.sh proof main..HEAD`: 0 fixes, 0 not proven.
- **Not done: the full suite on `ee2190e2`.** A suite counts only for the diff it ran on, so the status stays
  `in_progress`.
- **Manifest at `ee2190e2`:** 39 files, +3,110 −114 against `main` at `b39dd7cd`. `git diff main...story/SA-041`:
  SHA-256 `fccecac9aacca07c...`; its file list `b07de0db52ba05e8...`. Nothing is uncommitted.

### Next step (replaces phase 6's list)

1. Check out `story/SA-041` at `ee2190e2`. **Do not rebase it:** `main` has moved only by this phase's records, and a
   rebase renames `f3b5105e`, the declared revision, which then needs the design, the map and both pages again.
2. Start the full suite first (`scripts/ci/guarded_suite.py`, in the background) and leave the tree alone while it
   runs. Meanwhile, self-review as the finishing session (AGENTS.md step 4). `84e20fc4..ee2190e2` is one guide row.
3. Green: the guards again, the result and manifest here, status `review_required`. Any change: the suite again.

**For the fresh review after that** (a later session, Opus at xhigh, one that built none of it): REVIEW.md and the
card's hard review. Points left to its judgement: (1) the route builds a report under the lock that also counts
reads, so while one is built (at most one per 10 s) other reads wait; (2) the command exits 3, not by the verdict, if
a valid report's summary cannot be formatted (`--json` does not format); (3) `/openapi.json` shows that the route
exists. Merge with a merge commit, which keeps `f3b5105e` an ancestor. The rollout is unchanged from phase 6.

## Phase 8, 14 Dec 2026 (autopilot 1214-1452-p2, Opus 5.5 at xhigh): the suite green on `ee2190e2`, `review_required`

The finishing session. It changed nothing on the branch: `story/SA-041` is still `ee2190e2`, not rebased, and the
story was built across nine sessions (phases 1 to 7 as listed above, and this one).

- **Full suite on `ee2190e2`** through `scripts/ci/guarded_suite.py`, 14:52 to 15:20 IST: **PASS.**
  Main step 10,386 passed, 5 skipped, 1 xfailed (533 s, peak anon 1,018 MB); browser step 62 passed (1,117 s, peak
  anon 1,531 MB). Neither step left a process behind.
- **Self-review of the whole story diff** (AGENTS.md step 4): the product code, the 175 story tests and SA-035's
  guard tests, the documents and the curated map; not the generated `model.json`, `TREES.md` and the two pages.
  No defect found. Checked beyond the diff, since the report leans on them:
  - the day of a source's row is the IST day, and a new warning's `first_seen` is UTC ISO text: both as the report
    compares them (`source_health.py`);
  - an entry the watchdog could not answer is stored at level `warning`, so it colours (`engine.py`, `fire`);
  - a fault that comes back right after its "resolved" notice can stay at level `resolved` until a weekly repeat is
    due, and the report would then not list it. Only two checks repeat weekly without speaking at once when new,
    `backup_recoverable` (while it has no off-site target) and `sector_keys_named`; both are standing alerts, which
    set no colour. So it hides no fault today; a later check of that kind would need `speak_when_new`.
- **Guards on `ee2190e2`:** `check_broad_except` OK (128 grandfathered), `check_deletions` OK (44 listed),
  `check_watches` (61 open, each with its STATE row), `check_handoff_size` OK, `check_lock` OK, `check_kt_docs.py` no
  errors. `autopilot.sh proof main..story/SA-041`: 0 fixes, 0 not proven (a story, no FIX id).
- **Manifest:** 39 files, +3,110 −114 against `main` at `b39dd7cd` (the merge base). `git diff main...story/SA-041`:
  SHA-256 `fccecac9aacca07c...`; its file list `b07de0db52ba05e8...`: both as phase 7 recorded them. Nothing is
  uncommitted.

### Next: the fresh review

A later session that built none of it (Opus at xhigh): [REVIEW.md](../REVIEW.md) and the card's hard review, on the
branch as it is. Phase 7's three points for its judgement stand, and the `resolved` case above is the fourth. Merge
with a merge commit (it keeps `f3b5105e`, the declared revision, an ancestor). The rollout is phase 6's.

## Rollout, 25 Dec 2026 (autopilot 1225-1030-p16, Sonnet 5.6; the owner's beta grant)

- 10:39 IST, push window open (to 11:20), no push running: a new 43-character token set as `OPS_READ_TOKEN` in Railway through standard input (never printed) and written, with `OPS_BASE_URL`, to `~/.ops_env` (mode 600) on this box: `. ~/.ops_env` before `scripts/ops/fetch_status.py`.
- The check `ops_status_green` made at Healthchecks.io by its API: cron `30 6 * * *`, Asia/Kolkata, grace 1 h, both channels.
- The redeploy `56154855` started 10:40 IST; same commit `faf433b` as before.
- **`SA-041-W1` (a), 10:55 IST:** the command printed a report for deploy `56154855` at `faf433b` and left with 1 (AMBER). Its three AMBER lines are true: `discovery_weekly` of 19 Dec is `partial` in `job_runs`; `discovery_signals_lit` and `new_kinds_of_warning` are open in `data/watchdog_state.json`. No user id, email, prompt or log message in the report. `/health` 200.
- **(b):** a wrong token: `HTTP 401`, exit 3.
- **Left, (c):** on 26 Dec the 06:30 watchdog's `[Scheduler] ops status:` line, and a ping on `ops_status_green` unless the verdict was RED.
