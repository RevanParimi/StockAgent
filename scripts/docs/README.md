# KT documentation tools

These tools read source and documentation without starting StockAgent.
Use the checkout's environment (`bash scripts/setup_dev.sh`); the PDF
builder also uses the repository's installed Playwright and Chromium.
Keep application/test dependencies separate from these rendering tools.

```text
python scripts/docs/build_kt_pdf.py
python scripts/docs/check_kt_docs.py
python scripts/docs/check_kt_docs.py --require-fresh-pdf
python scripts/docs/run_kt_checks.py
python scripts/docs/archive_done_tasks.py [--check]
```

**When the PDF is built (owner's rule of 17 Nov 2026).** Only when the owner
asks for it, or at the PI's end with SA-031. A story edits the Markdown and
leaves the PDF alone, so between builds the committed PDF may describe an
older Markdown.

- `build_kt_pdf.py` renders `docs/TECHNICAL_DESIGN.md` through local Chromium
  into `docs/StockAgent-Three-Loops.pdf`. Browser requests are blocked. The
  footer records the Markdown hash; private local paths are not embedded.
- `check_kt_docs.py` checks local link targets, all SA story rows/dependencies,
  possible scheduler IDs, selected repository config values, the committed PDF
  and the original PDF archive hash. A PDF older than the Markdown is reported
  as `pdf_fresh: false` and is not an error; its chapters and stories are then
  not compared. `--require-fresh-pdf` makes an older PDF an error: use it for
  the run that follows a build. Empty pages and local paths in the PDF are
  errors whatever its age. Update its explicit config
  expectations when an accepted PI change alters the documented defaults.
  It does not prove link fragments or every sentence are semantically correct.
  It also guards the KT header, using read-only local `git`. The `Code
  inspected` revision must be a commit that is an ancestor of HEAD, no newer
  than the edition date. It must contain every source file the KT links and
  every job ID in section 9's table. Linked sources changed since that revision
  are listed under `header.linked_sources_changed_since_revision`, not failed.
  Re-read the affected sections before moving the revision forward. The guard
  cannot detect changed behaviour inside a file that already existed.
- The builder and checker both hash `TECHNICAL_DESIGN.md` over
  **LF-normalized** bytes, so CRLF and LF checkouts agree on PDF freshness.
- `kt_manifest.py write|verify` records review-input manifests in
  committed-blob terms. For each file it records git's own blob id
  (`git hash-object`, compare with `git rev-parse REV:PATH`) and the SHA-256
  of those same blob bytes. It refuses to record a file whose bytes do not
  reproduce git's id. Some older files are committed with CRLF, so do not
  assume LF normalization equals the blob. `verify` checks the working tree;
  `verify --rev REV` checks a commit. Regenerate the manifest last, after
  every payload edit.
- `run_kt_checks.py` copies tracked source into a new isolated directory,
  excludes `.env` and runtime stores, disables dotenv and blocks external
  HTTP(S), sockets, SMTP, push and test subprocesses. Windows asyncio uses an
  explicitly created local socket pair; TestClient's in-process HTTP transport
  is allowed. This is a controlled harness, not an OS-level network sandbox.
  It runs the 30 existing files listed in the script, not the whole test suite.
  Run it with the checkout's own Python (`scripts/setup_dev.sh` installs it
  from `requirements.lock`), so it tests the versions production runs.

Logs, intermediate HTML and machine-readable check summaries go to ignored
`analysis_data/kt_20260915/`. Do not commit those raw diagnostics. The original
PDF archive under `docs/archive/` is preserved separately and is never touched
by these tools. After a build, inspect the output PDF and run the checker with
`--require-fresh-pdf`; the checker does not build the PDF or accept PI stories.

- `archive_done_tasks.py` (AGENTS.md step 5, owner's rule of 19 Nov 2026)
  moves a `done` story's notes from `docs/planning/PI-2026-09/STATE.json` to
  `STATE-tasks-archive.json` word for word. STATE keeps the card: identity,
  status, dependencies, receipt and commit links, origin and routed findings,
  owner decisions and `production_verification`. Other tasks' text is left
  byte for byte; the script refuses to write if any task cannot be rebuilt
  exactly from its card and the archive. `--check` reports without writing.
