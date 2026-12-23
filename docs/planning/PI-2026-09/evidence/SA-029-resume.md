# SA-029 resume (23 Dec 2026, after phase 4, `1223-1644-p7`)

**Done:** parts A to D and all unit tests (F), parked on `story/SA-029` (`971483bc`, main `c546fe3e` merged in). 78 protections taken out one at a
time each turn a test red. Part E is read: PID 1 in production is a shell that ignores SIGTERM. **Suite, map, documents, `proof`, self-review have not run.**

**Read next:** [the receipt](SA-029-implementation.md), "Phase 4", "Still to do" (files and line numbers); then "Phase 2" and "Phase 3", which win over the
build sheet.

**Files to open**
- `Dockerfile` line 43
- `core/ops/background_owner.py` (docstring), `core/ops/readiness.py` (docstring): the words the documents need
- `services/api/server.py`, from "The background work" to the end of `lifespan`
- the map's and documents' files named in "Phase 4"

**Failing tests:** none known (touched files pass; the suite has not run).

**Exact next step:** `git checkout story/SA-029`, `git merge main`; a test that the Dockerfile's `CMD` starts uvicorn with `exec`, seen red, then the fix;
the map (`python tools/architecture_map/model/generate.py`, both pages), the documents, B-107 and B-109, SA-037's note, watch `SA-029-W1`; then suite,
checks, `autopilot.sh proof main..HEAD`, self-review of the whole diff (four sessions), `review_required`.
