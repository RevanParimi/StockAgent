# The Atlas's written parts

One file a module, `<module>.yaml` (for example `M4.yaml`): why each part exists, a worked
example, three questions to check yourself and the asked questions. Everything else on an Atlas
page is read from `model.json`.

- **The format** and the writing rules are in
  [ATLAS-SPEC.md section 5](../../../../../docs/architecture-map/ATLAS-SPEC.md#5-the-written-content).
- **A part that names a file, function, setting or job that is not there stops the build**, and
  a test fails once the code moves away from what is written
  (`tools/architecture_map/atlas/src/lib/written.js`). It checks every source, every name in
  backticks, and plain words that look like code; **another plain word is not checked**, so put a
  code name in backticks. The exact rules are in the spec's section 5.
- After a change here, rebuild the page: `cd tools/architecture_map/atlas && npm ci && npm run build`.
- `golden.yaml` is kept for ATLAS-7's golden questions.

Written: M1 to M4 and their parts (ATLAS-4, `M1.yaml` to `M4.yaml`) and M5 to M8 and their
parts (ATLAS-5, `M5.yaml` to `M8.yaml`). ATLAS-6 writes M9 to M12.

A header that holds a `?` inside a `[...]` list is quoted: this build's YAML reader takes it,
Python's does not.
