# Form compiler v1 — FWS 1.0

The compiler is a pure, offline Python tool. It never renders HTML, downloads media, updates user history or contacts GitHub. It reads the canonical exercise YAML and program YAML and produces a versioned registry plus portable JSON bundles. Existing schema and logical workout data are unchanged.

## Setup

Requires Python 3.10+ and the packages in requirements.txt. Run from this package's root:

```sh
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/form.py --help
python scripts/form.py build
python -m unittest discover -s tests -v
```

The default build searches `programs/*.yaml` and `exercises-*.yaml` relative to the project root (not working directory). Source assets are relative to the library file that declares them. Keep the existing flat layout, or supply explicit paths.

## CLI examples

```sh
# Validate all four libraries together, including cross-library references.
python scripts/form.py validate exercises-upper.yaml exercises-lower.yaml exercises-cardio.yaml exercises-mobility.yaml

# Validate a source plan against the full exercise library.
python scripts/form.py validate programs/hybrid_calisthenics_v2.yaml --library exercises-*.yaml

# Validate a standalone bundle, as a future browser importer must do.
python scripts/form.py validate data/programs/hybrid_calisthenics_v2.json

# Validate registry and every referenced bundle, including identity/name.
python scripts/form.py validate data/registry.json --data-root data

# Build into a clean staging directory, without changing the existing registry.
python scripts/form.py build --out build/data

# Build one newly authored plan, retaining previously registered versions.
python scripts/form.py build --program programs/hybrid_calisthenics_v2.yaml --library exercises-*.yaml --out data

# Validate a historical session without requiring its original program.
python scripts/form.py validate tests/fixtures/example-session.json

# Validate a session against available program context.
python scripts/form.py validate tests/fixtures/example-session.json --program tests/fixtures/example-program.yaml
```

The last example requires an exact snapshot match to the supplied program, not just its ID. If you have an activation, supply `--activation path.json` as well. A validator exit code of 0 means accepted; 1 means invalid input or I/O error; argparse uses 2 for invalid command syntax. `--schema` is a global flag before the subcommand. On Windows shells without glob expansion, enumerate library paths explicitly or use the default build.

## Data flow and API

`read_document(path)` → `Compiler.structural(document)` → `Compiler.load_libraries(paths)` → `Compiler.compile(program, exercise_index, embedded_asset_index)` → `Compiler.validate_bundle(bundle)` → `build(...)` → versioned JSON plus registry.

`Compiler.compile()` expects indices returned by `load_libraries()`. `Compiler.validate()` dispatches all six FWS document kinds. `Compiler.validate_bundle()` is independently callable with a standalone portable bundle. Errors raise `Invalid` (a ValueError subclass); I/O errors can propagate from the Python API. The CLI reports them and returns nonzero. No files are published until all input programs and prior registry entries have passed validation.

## Output and immutability

New programs use `data/programs/<id>--<version>.json`. Existing registered bundle paths (including `hybrid_calisthenics_v2.json`) are retained for compatibility. Registry paths are relative to the data root. Object keys and unordered exercise/asset indices are sorted; workout, phase, block, entry and schedule order is retained. The same source data yields identical JSON bytes on repeat builds in the tested environment. Previous program versions stay in the registry even if their source YAML is removed. Rebuilding an identical version is allowed; changing a prescription, schedule, referenced exercise revision or media content under an existing version is rejected. Changed exercises require a new revision. For new source programs, bump the version before rebuilding. Do not delete the previous data directory simply to bypass conflicts.

Validation checks happen before writes, and individual files are written using atomic replacements, with the registry written last. This is not a multi-file transaction or a concurrent-writer locking scheme; use one build at a time and publish from a clean Git working tree. A fresh output directory cannot enforce immutability against a registry that was not provided. Preserve prior published data in version control for CI.

## Validation rules and implementation decisions

- Strict parsing: no duplicate keys, YAML anchors/aliases/explicit tags, merges, unquoted date scalars, nonfinite numbers or non-JSON data. PyYAML SafeLoader scalar resolution is used (quote strings such as `on`, `yes` and dates).
- Structural checks: existing Draft 2020-12 schema and format checker; unknown fields, wrong types and schema versions fail. Semantic checks: ordered ranges, unique scoped IDs, schedule collisions across overlapping weeks, finite cycle bounds, valid references, circuit rules, loading/tracking compatibility, exact revision closure.
- Libraries are validated jointly; identical cross-library declarations may deduplicate; conflicting ones fail. Image references are resolved across the group. Closure walks alternatives, progressions and explicit substitutions with cycle detection. Only the exact reachable exercise and asset sets are emitted and accepted in portable bundles.
- Path policy: normalized relative paths using ASCII letters, digits, dot, underscore and hyphen; no traversal, percent escapes, backslashes, absolute paths or symlinks below the designated root. The root is a trusted caller-selected directory. No protection against hostile concurrent filesystem modifications is claimed.
- Media policy: strict base64, PNG/JPEG/WebP content detection and decoding with Pillow, MIME equality, <=2 MiB decoded per image, <=4096 px per dimension, static single-frame images, <=20 MiB input document and serialized bundle. Source SVG conversion is intentionally not implemented: supply pre-rasterized images. External links must use HTTPS, videos must use an allowed YouTube host. No network calls, no playback checks, no license verification.
- Historical sessions: exact snapshot IDs, timestamp chronology, local date in IANA timezone, valid set/round/side keys, optional measured values and loading conventions. Actual reps may exceed the target. For a substitute to be authorized and independently verifiable after a library is removed, explicitly list it in the entry's `substitutions`; library alternatives are recommendations only. For substituted exercises, the snapshot schema does not record a separate loading prescription, so the validator cannot fully verify their actual loading method; explicit basis is required if weight is logged. When context is supplied, checks include program identity, snapshot equality, schedule slot and activation identity.
- Standalone source program validation without `--library` cannot resolve exercise references. Registry validation without `--data-root` only validates metadata and path syntax. Neither is equivalent to a full build. Historical validation without an original program cannot authenticate that the snapshot is genuine. The Python validator is not a replacement for validation in the future JavaScript importer.

## Migration note

The previous training YAML contained auto-generated anchors and aliases. The specification prohibits them. This package expands those aliases in the trusted existing source program; parsed data, program version, prescriptions, and schema are unchanged. The regenerated portable bundle is semantically identical to the previous exported bundle after sorting unordered collections. A fixed reference digest in the tests protects against inadvertent changes.

## Next step

Implement the browser renderer and browser-side schema/semantic validation from the same fixtures, then implement IndexedDB and history migration. No frontend or GitHub Actions workflow is included in this compiler release. No exercise-science or online tutorial verification is performed by the compiler.
