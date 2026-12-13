# Form / 02 — Generic website renderer

## Scope

Form / 02 is a static, mobile-first browser application for the published FWS 1.0 program registry and portable bundles. It preserves the compiler, schema, canonical YAML libraries and hybrid training program from the previous release. It is not a permanent workout log yet. No live repository or existing browser storage is changed.

## Run and publish

From the repository root (Python 3.10+):

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/form.py build --out docs/data
python -m http.server 8000 --directory docs
```

Open http://localhost:8000/ in a browser. Do not double-click index.html: module and fetch requests require HTTP(S). The `docs/data` directory is already populated, so the build is only necessary after changing source programs. GitHub Pages: commit the whole repository, then Settings → Pages → Deploy from a branch → main → /docs. Use the actual repository branch name if different. The website uses relative paths and has no absolute root URL assumptions. `docs/.nojekyll` is included. Only `docs/` should be published. Never add personal session export files to the public repository unless you intentionally want them published.

When adding a program, add its YAML under `programs/` and any necessary exercise and asset definitions to the source libraries. Run `python scripts/form.py build --out docs/data`. Retain the previous published `docs/data` bundles and registry to preserve immutable versions. Commit the source updates and generated docs/data outputs together. The original `data/` directory remains a compiler reference/build baseline; the site reads only `docs/data`. The schema copy in docs/data is currently identical to the root schema; if a future schema version is supported, update both the schema and the browser guard deliberately. No JavaScript edit is needed for additional valid FWS 1.0 plans within the renderer's stated limits.

## Architecture

- `docs/index.html`: static app shell, program selector, dashboard, workout region and timer.
- `docs/css/style.css`: Form visual identity, responsive weekly schedule, workout cards and controls.
- `docs/js/model.js`: bounded JSON fetch, FWS-specific structural guard, registry/path checks, bundle indexes and render-safety semantic checks, target/metric derivation, immutable session snapshot construction, temporary `MemorySessions` repository.
- `docs/js/app.js`: safe DOM construction using textContent and explicitly validated links; program switching, week preview, workout cards, set logs, substitutions, technique guides, rest timer, downloads. No exercise or workout IDs appear in frontend code.
- `docs/data/fitness.schema.json`: read-only FWS 1.0 structural contract.
- `docs/data/registry.json` and `docs/data/programs/`: Python-generated runtime files.

The UI is data-driven. Categories are labels; metrics are derived from target type, loading and the tracking list, with the schema's numeric and enum constraints. Published bundles are checked before rendering. The small browser guard is tailored to the schema's keyword subset, not a fully general JSON Schema implementation. It does not duplicate all Python semantics (e.g. exact dependency closure, strict duplicate-key parsing, full embedded-image decode and dimension checks, comprehensive format validation). Direct import of arbitrary files is intentionally unavailable until validation parity and conflict handling are implemented. The Python compiler remains authoritative for published data. The renderer refuses files larger than 20 MiB and workouts with more than 1000 side-specific set records as a UI resource safeguard. External illustrations are loaded only by explicit click; video links open externally. No arbitrary HTML or JS is interpreted from program data.

## Training flow

1. Select any registry program and version. The dashboard displays weekly slots, including rest, optional sessions, multiple activities per day and explicit week filters. Week selection is a template preview rather than calendar activation.
2. Choose a scheduled slot or an ad hoc workout from the library. Each draft is keyed by program ID/version, workout ID, schedule slot (or ad hoc), and selected week for scheduled slots. Switching between cards or plans preserves drafts in memory.
3. Tap set buttons for quick completion or expand individual set forms. Missing measurements are omitted, not converted to zero. A completed set may have no measured values, per FWS. Unilateral set pairs have separate left and right records. The progress bar counts required set pairs (including scheduled warm-ups), with optional sets tracked separately. This is completion progress, not hypertrophy volume.
4. Sequence blocks render exercises in order. Circuit blocks render entries round by round with the prescribed between-entry and between-round rest controls, no extra rest after the final round. The timer is manual and deadline-based; it is not guaranteed to alert when the phone is asleep.
5. Technique sections contain the exercise library's cues, errors, precautions, pictures, muscles and video links. Technique checkmarks are temporary UI aids, not recorded performance metrics. Library alternatives are descriptive; only entry-level permitted substitutes are selectable. Substitutions retain the original prescription, with a warning to confirm suitability. Substituting after logging clears that entry's prior set data after confirmation. External substitutes can select their actual load convention; changing it clears logged weights after confirmation.
6. Export a draft or finished session to JSON at the bottom of the workout. The original workout snapshot is preserved, alongside planned and actual exercise ID/revision/name snapshots and the performed set records. The start timestamp is the time the draft was first opened; the actual local date and timezone are from the device. Finishing exports a completed record without fabricating missing sets. The on-screen draft remains editable until reset. It is not automatically stored on disk. A download prompt is not proof that the user saved the file.

## Storage boundary and next step

All sessions are temporary in-memory state, not localStorage or IndexedDB. A reload, tab close, or OS eviction can lose unsaved data; export before leaving. The browser's unload warning is best-effort, particularly on mobile. No history page, migration of the old localStorage app, direct program/backup import, calendar activation, offline service worker, automatic progression, sync or GitHub Actions are included in this stage. App icons and manifest are provided, but actual iOS installation has not been tested. No database or backend is required.

Next step: replace the MemorySessions repository with a versioned IndexedDB adapter, persist draft/session records and program activations, add history and validated backup import/export, and design migration from legacy logs. Browser-side direct program import and full validation parity can then be added with the same model and renderer.

## Testing

Compiler: `python -m unittest discover -s tests -v`.

Optional Chromium UI tests:

```sh
pip install playwright
python -m playwright install chromium
python tests/renderer_smoke.py
```

To use system Chromium: `python tests/renderer_smoke.py --chromium /usr/bin/chromium`. For restricted environments use `--simulated`: it inlines the shipped HTML/CSS and JavaScript with simulated file fetch responses rather than testing actual network/module loading. The test adds a temporary compiler-generated second program featuring an unrelated workout ID, two circuit rounds, distance, attempts, open practice, unilateral repetitions and week-specific scheduling. It does not publish that fixture or modify the real program. Tests also export a real session and validate it with the original Python compiler. The test values are fictitious. See `RENDERER_TEST_RESULTS.txt` for this release's test output.
