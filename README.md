# Form / 04 — Personal training platform

Complete FWS 1.0 repository: 52 reusable exercise definitions and illustrations, six-workout Hybrid Calisthenics V2 program, weekly schedule, Python compiler/validator, generic mobile-first JavaScript frontend, local IndexedDB training history and program library, direct portable JSON import/export, offline service worker and automatic GitHub Pages deployment.

## Deploy (one-time GitHub setup)

1. Extract the release ZIP. Copy **its contents**, including `.github/`, `.gitignore` and `docs/.nojekyll`, to the root of your GitHub repository. Do not copy over `.git`. Before upgrading, export your existing training backup and keep any additional custom source programs and their historical compiled bundles; the ZIP includes only the agreed reference training program, not any extra programs you may have created independently.
2. In GitHub, go to **Settings → Pages → Build and deployment → Source → GitHub Actions**. Enable Pages/Actions if necessary and use a repository eligible for Pages. If an earlier custom deployment workflow exists, disable it to avoid competing deployments. This setting requires repository admin access and cannot be changed by extracting a ZIP.
3. Commit and push to your default branch (usually `main`). The included `.github/workflows/deploy.yml` compiles the source YAML into a clean `_site/` artifact, verifies it, runs compiler and browser tests and deploys **only if they pass**. Open Actions to inspect the run. The Pages URL is shown in Settings → Pages and in the `github-pages` deployment environment. If the first push occurred before the Pages setting was enabled, run the workflow manually from Actions → Validate, build and deploy Form → Run workflow (default branch).

Example from a local Git checkout after extracting the archive elsewhere:

```sh
# In your existing repository root, after backing up any custom programs:
cp -a /path/to/extracted-form/. .
git add -A
git commit -m "Upgrade to Form / 04"
git push
```

GitHub-hosted CI installs Python and Playwright Chromium itself. No personal token, cloud database, server or npm build system is required. Standard GitHub Actions/Pages limits and repository permissions apply. Pull requests and non-default branches build/test but never deploy. The previous default-branch commit's compiled program versions are compared on normal push builds once it has this release's build script. Keep old source versions (separate YAML files) or their immutable compiled bundles; increment program versions or exercise revisions for changes. This comparison checks the preceding commit, not the live deployment. If that preceding commit itself cannot build, investigate and repair the history/baseline before deploying; manual workflow runs do not perform that push-only comparison.

## Run locally

The included `docs/` is prebuilt:

```sh
python -m http.server 8000 --directory docs
```

Open http://localhost:8000/ (not `file://`). To regenerate the entire publishable site locally:

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/build_site.py
# Or create a clean, separate artifact (output directory must not exist):
python scripts/build_site.py --out _site
```

## Three ways to load training programs

- **Manual:** write FWS-compatible YAML to `programs/`, add exercise definitions to the source libraries as needed, and run `python scripts/build_site.py`. Commit the source and, optionally, regenerated `docs/data/` files.
- **Automated:** commit and push valid new YAML and required assets. GitHub Actions handles compilation, validation, tests and deployment. Keep prior versions available. Do not edit the renderer for new plans.
- **Direct on your phone:** generate a self-contained FWS `portable_program` JSON bundle, save it in Files, open Form, select **Import program JSON**, and confirm. It is validated and persisted locally. Use **Export selected program** to obtain a self-contained bundle again. Import does not publish to GitHub. An exported bundle can also be validated with `python scripts/form.py validate bundle.json`. YAML itself is not imported directly in the browser.

## Data, privacy and upgrading

The workout database in this archive consists of canonical YAML and PNG assets plus the validated portable program and registry under `docs/data/`. The private training database is created on first use in your browser's IndexedDB (`form-training-fws`, version 2). The upgrade adds a `programs` store while retaining existing `drafts`, `sessions` and `activations`. No private workout records are included in this archive or transmitted to GitHub. There is no runtime backend: the Python compiler is the build-time backend, and IndexedDB is the local data layer.

Keep the same site origin when upgrading. Export a backup before replacing files. **History & backups → Backup JSON** exports drafts, sessions, activations and locally imported programs (backup version 2); older version 1 backups and finalized FWS sessions remain supported. CSV is for analysis, not restoration. Backups over 100 MiB and portable programs over 20 MiB are rejected on import; individual illustrations are limited to 2 MiB and 4096 px per dimension. Conflicting program versions/exercise revisions are not overwritten. If a later published bundle conflicts with a locally imported identity, the app retains the local records and reports a conflict rather than silently replacing them; export a backup and issue a new version/revision to resolve it. Browser storage can be evicted; keep regular external backups, preferably in Files/iCloud Drive. Legacy Form / 01 free-text logs are not automatically converted; use the original-data export. Do not commit any private backups or exported sessions to the repo. `.gitignore` covers common backup names but cannot detect arbitrary personal data filenames.

## iPhone / offline

Open the published HTTPS site in Safari and use Share → Add to Home Screen. After the status reports that the offline cache is ready, the site shell, compiled programs and embedded illustrations are designed to work offline. Locally imported plans and training logs live in IndexedDB. External images/video links still need connectivity. On an update, save your current workout, close all Form tabs/home-screen instances and reopen to activate the new cache; updates are not forced mid-workout. Storage/persistence depends on the browser. Actual Safari/PWA behavior must be verified on your device.

## Project layout

```
.github/workflows/deploy.yml    automatic CI + Pages deployment
programs/                       canonical training-program YAML
exercises-*.yaml                modular exercise source libraries
assets/                         52 exercise illustrations
fitness.schema.json             FWS 1.0 schema
scripts/form.py                 Python compiler and semantic validator
scripts/build_site.py           clean static release builder + offline manifest
scripts/check_release.py        historical program-version protection
docs/                           prebuilt deployable frontend and runtime data
  js/model.js                   generic data model and structural guards
  js/app.js                     dashboard, tracking, history and program library
  js/storage.js                 IndexedDB v2 and transactional conflict checks
  js/imports.js                 strict JSON / portable bundle / image validation
  sw.js                         generated versioned offline cache
  data/registry.json            published program registry
  data/programs/                self-contained portable JSON bundles
tests/                          independent golden fixtures + tests
```

See `WORKOUT_FORMAT.md`, `COMPILER.md`, `RENDERER.md`, `HISTORY.md`, `RELEASE.md` and `RELEASE_TEST_RESULTS.txt`. Earlier documentation describes earlier versions and is superseded by this README and RELEASE.md where behavior differs.
