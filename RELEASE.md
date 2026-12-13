# Form / 04 release notes

## Implementation
- Browser direct import/export uses the existing FWS 1.0 portable bundle. It checks JSON syntax, duplicate keys, nesting and size, schema structure, prescription ranges, dependency closure, schedule consistency, allowed media hosts, Base64 encoding, raster headers/dimensions and browser image decoding. The Python compiler remains authoritative; browser decoding and format support are not guaranteed identical to Pillow for all edge cases.
- IndexedDB v2 adds a local `programs` object store and version-aware transactional import. It preserves the previous v1 store names/data. Backup v2 includes imported bundles; v1 backups and finalized FWS session imports remain compatible. Same identity with different content or exercise revision/image conflicts are rejected; an identical repeat import is idempotent. Imports stay local. The selected program preference uses localStorage when available.
- The generic renderer uses one program selector for published and imported plans. No modifications to the FWS schema, source exercise definitions, actual training prescriptions, or prescribed weekly schedule were made.
- `build_site.py` validates baseline artifacts, compiles all YAML programs, validates registry/bundles, copies an explicit allowlist into a clean release directory and generates a content-hashed service worker. External links are not cached. New service workers do not forcibly replace live workout pages. Cache scope includes the website path. Normal Pages deployment serves the artifact root, not the repository root or the source files.
- GitHub Actions verifies the clean build, compiler tests, reference browser tests and every published workout in the generated site before deploying default-branch pushes or default-branch manual runs. Existing browser data is not part of the CI artifact. Regression fixtures are frozen separately from mutable source programs so adding future plans does not invalidate reference assertions.

## Verification boundaries
The environment allowed local Python builds and simulated Chromium UI tests but blocked HTTP browser navigation (`net::ERR_BLOCKED_BY_ADMINISTRATOR`). The existing transactional IndexedDB test double was used for storage and import integration tests, not actual browser disk persistence. Live HTTP + native IndexedDB + offline service-worker smoke tests are included and invoked by GitHub Actions, but were not executed successfully in this environment. No GitHub deployment was performed. Actual iPhone Safari / home-screen behavior, storage quotas, media playback and upgrade from an installed legacy service worker remain device-specific checks. All original video-provenance caveats still apply. The private training history database is initialized in the browser; it is not seeded with fictitious workout records. Source exercises and the reference program remain unchanged.

## Test commands
```sh
pip install -r requirements.txt -r requirements-test.txt
python -m playwright install --with-deps chromium
python scripts/build_site.py
python -m unittest discover -s tests -v
python tests/renderer_smoke.py
python tests/history_smoke.py
python tests/import_smoke.py
python tests/offline_smoke.py
python tests/published_smoke.py
```
Simulated versions of renderer/history/import/published tests accept `--simulated --chromium /path/to/chromium`. These use real Chromium rendering with intercepted data and an in-memory IndexedDB double, not live navigation or actual disk durability.
